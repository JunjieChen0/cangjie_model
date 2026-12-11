# 训练格式对照执行记录

## 冻结（2026-12-11 00:13 CST，正式训练前）

| 文件 | SHA-256 |
|---|---|
| FORMAT_PLAN.md | de90de717b6491a44c64127d364b80e3dea8a79d020cf7757ba5108bfb504d62 |
| scripts/synth/make_fn_sft.py | c9b044e3ec1e68c154054eb8520f09d9b5f5de49488683d8d44011c8ab2ee987 |
| scripts/synth/verify_fn_sft.py | fbf51f9f4180b74841abde6445fdd010f56cc1e3672e1c9fae5f71cc7a0f8bec |
| scripts/modelscope/fn_chain.sh | 0b4fd85e38d620363f3269a9fe37e66c804e1b21fd28c371f6cb55e1c583400b |
| scripts/modelscope/train.py（4090 上相同） | 8c4371e988b99b25f1d293f1a4d323627152e818f474b43bc52c4bcac9002f73 |
| scripts/bench/gen_cangjiebench.py（4090 上相同） | 63816501d43d213fa4c7847dd7059ba216ba2c7124903686e8ca18154025407e |

数据 SHA-256 见 `data/fn_report.json`；4090 上的 Fn 数据与 Standalone 源数据哈希与仓库一致。

## F0 结果（冻结前）

- 转换前提：8,233 行全部满足（每行一个 `main`、一处要求行、不含 `runTask`）。
- 抽样验证（300 对，种子 2026）：equal 297，nondet 3，differ 0，fn_fail 0，orig_fail 0，闸门通过。
- 全量验证：与训练并行，结果见下文。
- 监督 token（output+EOS，同一 tokenizer，max_len 1,024 截断后）：

| 训练集 | 行 | 监督 token | 截断行 | 丢弃行 |
|---|---|---|---|---|
| A Standalone | 4,032 | 427,652 | 0 | 0 |
| A Fn | 4,032 | 435,716（+1.9%） | 0 | 0 |
| B Standalone | 4,037 | 416,108 | 0 | 0 |
| B Fn | 4,037 | 424,182（+1.9%） | 0 | 0 |

两版行数相同、无丢弃，所以同种子下 DataLoader 的打乱顺序相同；每行多 2 个监督 token（`func`、`runTask` 相对 `main`）。

## 执行

（训练、生成、评分、偏离按时间追加；时间为 4090 服务器时间 CST）

- 00:13 启动 `fn_chain.sh`（哈希同上）。00:14 环境冒烟：存档 `ab_b_cpt` 重生成前 20 题，20/20 与存档逐字一致。
- 00:15 开始训练 fn42_a；每 50 步约 1 分钟，峰值显存约 19.3GB。
- 00:27 在任何 Fn 结果产生前写定分析脚本 `scripts/bench/analyze_fn.py`
  （SHA-256 `e296d69eaa80b6b99ebac5c9a3f85c8c84162784fe87b184854e09355a07a876`），
  并用存档 Standalone 结果冒充 Fn 空跑：P4 复现 RQ1 的 −6.0 pp [−12.2, +0.2]，P5 复现 Table 5 的逐种子结果。
- 01:00 F0 全量验证完成（8,233 对）：equal 8,017，nondet 190，differ 18，orig_fail 8（原程序本身就运行超时 5 条、带警告编译失败 3 条），fn_fail 0。
  fn_fail + differ = 18 ≤ 41（0.5%），闸门通过，训练链继续。
  复查 18 条 differ（每对原程序、Fn 程序各编译 2 次、运行 4 次，脚本在 `scratchpad/differ_probe.py`，未入库）：
  全部是原程序自身不确定的输出。其中时间戳跨秒 11 条（文件 `creationTime`、日志 `time` 字段），临时工作目录名 2 条，线程到达顺序 5 条；
  首次验证时原程序两次运行恰好相同，所以未被判为 nondet。没有发现改名改变程序行为的样本。
- F0 全量逐条记录（8,233 行）存于 `results/fn_f0/fn_verify_all.jsonl`，SHA-256 `10323258…bc72b`。
- 训练链：第一阶段（10 次训练加 orig 生成）07:34 完成，fail=0；第二阶段（nomain 生成）09:40 完成，fail=0。
- 评分：每个生成文件写满 164 行后，由本机轮询脚本搬到腾讯云 `~/cangjie-eval/fn/`，用 `eval_pub1a.sh` 评分。08:45 前后本机关机约 15 分钟，重启后接着运行，已有结果的跳过，不重复计算。20/20 OK。
- 100 个评分产物（`cjb_pub_fn*`、`res_pub_fn*`、`count_pub_fn*`）存于 `results/fn/`。运行分析前核对 `analyze_fn.py` 的 SHA-256 为 `e296d69e…`，与写定时一致。
- 10 个 adapter 已备份到本地 `runs/fn*_cpt/final/adapter`（git 忽略），`adapter_model.safetensors` 的 SHA-256 与 4090 上逐一核对一致：
  - `fn1_a_cpt`：`f9d31c6fbe5e00c4f02a8d93c503d56b011a0c19eb26e8e52957b701053d3385`
  - `fn1_b_cpt`：`bd225d53dbf3d0375fbad7c6616760f7d78de88f97ff490e648254086688bcf4`
  - `fn2_a_cpt`：`bc1ba9c0ac2ad4415bd27859a23ba665c2fb49a7fbcd990aae0a29e7b5efdead`
  - `fn2_b_cpt`：`a20bef2d23ae2e76059595b5a84b6f6173546c22a799442359085e26149d17c2`
  - `fn3_a_cpt`：`e7cdb407f999fc27d4bcebd9070b4cf2c889b756a1e1e9d8828f9d7c771cb77d`
  - `fn3_b_cpt`：`688d15e3cf3bf5190f8fc3507a82039da536a17e372296763869664b056c2e0b`
  - `fn42_a_cpt`：`de695e9c8ad0822ba5e546f641283db44b09331aa228a4eba3ae75ecc8ab8f0f`
  - `fn42_b_cpt`：`58e84f57f83d3baaabd463469e255b72f6f1535e4c2a6caa6ce5ffdc1d2b821d`
  - `fn7_a_cpt`：`cc36f0e7d57a1e71a7c1d945e443eb63c5917340ca405a7a46c421c096c93877`
  - `fn7_b_cpt`：`5f9692ca3247edb64c948c4513a06a992b9c930c495a7a75eea9501c232acf6d`

## 结果（详见 `fn.md`，按 FORMAT_PLAN §6 自动解释）

orig 提示（主分析）：
- P1：M1 合计 Std 448 → Fn 203，10 对中 9 对下降，满足「至少减半且 ≥8 对下降」。Fn 输出中 `runTask` 出现 0 次，训练用的占位名没有泄漏到评测输出。
- P2 原样：Fn − Std = +3.1 pp，95% CI [+0.9, +5.4]，上升。
- P3 剥离：−0.1 pp，95% CI [−2.4, +2.2]，无可分辨变化；10 对中正 5 负 5。
- P4：Fn 剥离后平均 55.9/164，CPT 为 66/164，差 −6.2 pp，95% CI [−12.4, +0.3]，不能判定低于 CPT。
- P5：Std 的 B−A 严格反转 3/5，Fn 为 0/5；原 M3 由 4 降到 1。
- §6 自动解释：入口冲突下降、原样上升、剥离无可分辨变化 → 训练格式主要影响输出契约兼容性；各种子方向不一致 → 作用受训练随机性影响。
- 描述性观察（不属于预先写定的判据）：Fn 下严格反转从 3 降到 0，与入口冲突减少同时出现。
- 例外：种子 3 的 A 组 M1 持平（25 → 25）；种子 2 的 B 组只从 72 降到 64，仍偏高。

nomain 提示：
- M1 合计 Std 65 → Fn 23（9/10 对下降）；原样 +1.3 pp，CI [−1.2, +3.9]；剥离 +1.6 pp，CI [−0.9, +4.2]，均无可分辨变化。两种训练格式都没有严格反转。
