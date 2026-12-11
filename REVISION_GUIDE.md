# 论文修改建议（第三轮补充实验之后）

对象：*Entry-Point Conflicts and Ranking Sensitivity in Code Evaluation: A Cangjie Case Study*（28 页稿，仓库 revision `958b7d1`）
依据：导师综合指导意见，以及本轮补充的实验与审计（提交 `a102d5e`）
写于：2026-12-11

本文件只提建议，不改稿。所有数字都来自仓库里的报告，并注明了出处；改稿时请以出处文件为准再核对一遍。

---

## 0. 总判断

1. **主线可以按导师意见切换到「输出契约不匹配」（Output-Contract Mismatch），现在已有对照实验支撑。**
   - Function-only SFT 对照把入口冲突减少了一半以上（M1 448 → 203）。
   - 原样分数上升（+3.1 pp [+0.9, +5.4]），剥离后的分数不变（−0.1 pp [−2.4, +2.2]）。
   - Standalone 下有 3 个严格反转，Function-only 下为 0。
   - 这正是导师 §5.4 预先写定的第一种结果：「主要改善了输出契约兼容性」。

2. **关于外部有效性的结论需要重写。**
   - 旧稿的「九个 API 模型零反转」只能说明：在我们的 orig 提示下，公开模型很少输出入口。
   - CangjieBench 公开归档的重评显示，在 Syntax_Constrained 提示下，公开模型之间同样出现严格反转：Code_to_Code 4/15，Text_to_Code 1/15。
   - 因此「排名敏感性取决于生成结果是否真的触发冲突」这句话，现在两个方向都有证据，而不只是一个反例。

3. **标题建议采用导师表中的第二档：**
   *Output-Contract Mismatch in Code Model Adaptation and Evaluation: A Cangjie Case Study*
   - 不建议用第三档（*When Training and Evaluation Contracts Diverge…*），原因有两条：
     - Fn 下反转消失只是描述性观察，不在预先写定的判据里；
     - Fn 仍有 203 条入口，而 CPT 为 0 条，说明 standalone 格式只解释了一部分入口行为（见 §4.3 RQ1）。

4. **投稿路线**：按导师的路线 B（受控实证研究），首选 JSS，其次 IST。这不改变导师「暂不锁定期刊」的决定，等 §6 的待办完成后再定。

---

## 1. 必须先修正的事实与一致性问题

这些硬伤在调整结构之前就该修掉，审稿人一查就会发现。

| # | 位置 | 问题 | 建议 | 出处 |
|---|---|---|---|---|
| 1.1 | §4.2 第 14 页 | 稿中写「Raw diagnostics explicitly reported a main conflict for 487」；统一环境重编并保留完整诊断后，含 `function 'main' has overload conflicts` 的是 **490** 条 | 核对两个数字的口径（存档日志是否被截断、匹配的字符串是否相同），统一成一个数并写明口径 | `results/analysis/audit_main544.md` |
| 1.2 | Data availability | revision 仍是 `958b7d1` | 改为 `a102d5e`（或投稿前最终冻结的提交），并按导师 §11 提供稳定的公开链接或匿名复现包 | — |
| 1.3 | §5.4、§6 | 稿中写「A function-only SFT arm … would address part of that uncertainty」「because we lack a function-only training arm」 | 这组对照现在已经有了，两处都要改写，见 §4.4、§4.5 | `results/analysis/fn.md` |
| 1.4 | §3.3 | 漏斗只报了 4,790 → 4,768 个任务和 19,059 个候选 | 按 §4.2(a) 补齐：原始共 19,147 个候选；S1 剔除 22 个重复任务及其 88 个候选；再写出每个配方的去重和配平步骤 | `results/analysis/ab_funnel.md` |
| 1.5 | §3.3 Table 3 | 781,268 / 767,054 是 instruction+output、未加模板时的 token 数，不是 SFT 损失实际覆盖的 token | 增加一列「监督 token（output+EOS）」：A 427,652，B 416,108；并说明 max_len 1,024 下没有行被截断 | `ab_funnel.md` 末节、`fn_notes.md` |
| 1.6 | §3.3 留出集 | 只说了按行划分 | 补一句：A 留出集的 80 个任务中有 69 个也在训练集里，B 为 71/80，所以留出集不是独立任务样本。论文没有用留出 loss 论证泛化，这句话主要是防审稿人追问 | `ab_funnel.md` |
| 1.7 | 第 10 页 | 「Appendix Appendix B」重复 | 删去一个 | — |
| 1.8 | §4.4 / Table 9 | 截断响应按冻结规则计为失败，但没说明换一种规则会怎样 | 补一句规则敏感性说明：GLM-5.3 Flash #97 的截断正文里有完整代码，照常抽取可以通过，原样 54 → 55、剥离 55 → 56；它与相邻名次的分差分别是 67 和 26，所以 F、T、τ-b 都不变。其余 5 条没有可抽取的代码 | `results/analysis/pub1a_notes.md`「补充核查」 |
| 1.9 | AI 声明 | 只写到上一轮的工作 | 按实际情况补上本轮工作：用 Claude Code 编写并运行了 Fn 数据转换与验证、4090 上的训练与生成流程、外部归档的转换与重评、544 审计的初筛，以及补充统计脚本；科学决策、判定规则和人工复核由作者完成。不遗漏，也不夸大 | — |

---

## 2. 标题、摘要与贡献

### 2.1 摘要结构（建议约 230 词）

按「问题 → 设计 → 三组结果 → 边界 → 建议」组织。下面是英文骨架，数字请按出处再核对：

> Execution-based code benchmarks assemble a model's output with a test driver. When training data and the benchmark disagree about which side supplies the program entry point, a usable implementation can fail before any test runs. We study this *output-contract mismatch* on 164 HumanEval-Cangjie tasks. Two SFT recipes, each trained with five seeds on stand-alone programs, were scored before and after stripping a redundant `main()`. Under the original prompt, stripping reversed the recipe ordering in three of five seeds; the per-seed protocol effect ranged from −12.2 to +18.9 pp (mean absolute 9.3 pp) while the mean was near zero. A matched function-only SFT control, which moved entry logic into a named function, halved entry-pattern matches (448 to 203 of 1,640 outputs), raised raw Pass@1 by 3.1 pp (95% CI [0.9, 5.4]), left stripped Pass@1 unchanged (−0.1 pp [−2.4, 2.2]), and produced no strict reversals. An explicit prompt instruction also prevented reversals without eliminating the conflict. Nine public API models rarely emitted an extra entry under our prompt and kept their ranking, but rescoring the public CangjieBench archive found strict reversals among public models in its syntax-constrained setting. Ranking sensitivity therefore depends on whether outputs trigger the conflict, not on whether a model was fine-tuned by the evaluators. We recommend stating the output contract, reporting raw and repaired scores, and auditing per-task edits.

使用时注意三点：
- 「function-only SFT … produced no strict reversals」是描述性结果。摘要里可以写，但正文必须注明它不属于预先写定的判据。
- 「not on whether a model was fine-tuned by the evaluators」这句的力度要把握好。如果担心说得太满，可以改成「is not specific to our fine-tuned adapters」。
- 不要用「eliminates」：nomain 下仍有 65 条匹配、4 条恢复通过；Fn 下仍有 203 条匹配。

### 2.2 贡献（按导师 §8.3 控制在四项）

1. **机制证据**：用匹配的 Function-only 对照，检验 standalone 训练格式对入口冲突和分数的影响。结论是：它主要影响接口兼容性，不影响剥离后的功能正确率。
2. **排名敏感性**：在固定生成结果的前提下做配对重评，量化入口处理规则对分数和配方排序的影响，包括逐种子的协议效应 D_s 和平均绝对协议效应。
3. **方法学**：说明评测协议、显式输出契约和训练种子三者如何共同影响比较结论的稳定性，并给出基于 Eq. (1) 的轻量审计流程。
4. **适用边界**：把 API 模型（orig 提示下没有反转）和 CangjieBench 公开归档（Syntax_Constrained 下出现反转）放在一起，说明这个现象在什么条件下出现。

CPT 带来的提升、剥离用的正则、输出一致性过滤，都不单独列为贡献。

---

## 3. 研究问题重排

采用导师给出的四个 RQ。正文要明确说明新编号只是叙事上的调整：原计划（SEEDS_PLAN、MODELS_PLAN、FORMAT_PLAN、EXT_PLAN）的写定时间和内容都不变。附录给一张「原 RQ ↔ 新 RQ」对照表。

| 新 RQ | 问题 | 归入的现有内容 | 新增内容 |
|---|---|---|---|
| RQ1 | 模型适配和训练输出格式如何影响代码生成性能和入口行为？ | 原 RQ1（Base → CPT → SFT、Table 4、ClassEval） | Fn 对照的 P1–P4；CPT 的 M1 为 0、Base 为 13 |
| RQ2 | 入口处理规则如何影响评测结果和训练配方排序？ | 原 RQ2 的前半部分（Table 5、Fig. 1、Eq. 1、seed 42 案例）、统一环境审计（Table 6） | D_s 与 MAE；544 审计的 E1–E8 分类；137 条改名样本；未匹配样本的召回检查 |
| RQ3 | 显式输出契约能否缓解入口冲突？训练配方的比较是否对随机种子敏感？ | 原 RQ2 的后半部分（nomain）、原 RQ3（Table 8、留一种子） | 跨种子 t 区间、Holm 校正、M3-sym、先导种子与新增种子分开报告；Fn 的 P5 |
| RQ4 | 入口冲突及其对排名的影响，在公开模型中是否仍然存在？ | 原 §4.4（Table 9） | CangjieBench 公开归档重评；截断规则敏感性 |

A/B 过滤的结果放进 RQ3 作为辅助分析，小节标题不再使用「No consistent advantage for output-agreement filtering」。

---

## 4. 逐节修改建议

### 4.0 Introduction

- 第一段不动（HumanEval → MultiPL-E → EvalPlus → 程序组装失败）。
- 第三段先定义 output contract，再引出 output-contract mismatch：训练时学到的输出形式，与下游任务要求的交付形式不一致。不要用 contract leakage 这个说法。
- 第四、五段原来讲两个干预（剥离、nomain），现在要再加上训练侧的 Function-only，变成三个。可以用一句话说清三者的分工：剥离固定生成结果，只改评分；nomain 固定 adapter，只改提示；Fn 固定任务和监督内容，只改训练格式。
- RQ 换成 §3 的四个，贡献按 §2.2 写。
- 删掉「The original study addresses three research questions, retaining the numbering of the replication plan」，改为说明新旧编号的对应关系。

### 4.1 Related work

- **§2.2 补上 CangjieBench Table 3 的分设置比例**（导师已核实）。重复定义占失败样本的比例（T2C / C2C）：Direct 0.0% / 0.1%，Syntax-Constrained 8.9% / 10.2%，RAG-Code 0.0% / 0.0%，RAG-Docs 4.5% / 3.7%，Agent 0.0% / 0.0%。
  - 接着说明我们与它的区别：它报告的是错误占比；我们关心的是，固定同一批生成结果、只改入口处理规则时，排序会不会变。
  - 同时预告：我们对它的公开归档做了这项配对重评（RQ4）。
- 我们的 0.135%（1/742）不能直接和 8.9% 比较，因为导师 §8.1 列出的六个维度都不相同。只能说「Direct 条件下的低比例与我们 API 实验的结果并不矛盾」。
- **§2.3** 增加一句：在低资源语言里，执行引导的数据合成（MultiPL-T、SelfCodeAlign）常常产出完整程序，但这并非必然，也可以用外部测试驱动或函数级包装器（这是导师纠正的第二点）。

### 4.2 Study design（原 §3）

建议的小节顺序：任务与条件 → 数据漏斗 → 训练条件（含 Fn）→ 提示与评分协议 → 统一环境审计 → 公开模型与公开归档 → 统计计划。

**(a) 数据漏斗。** 正文放下面这张简表，完整表放附录。

| 阶段 | A：任务 / 行 | B：任务 / 行 |
|---|---|---|
| 候选池（任务去重后） | 2,820 个任务至少有一个可编译候选 | 2,197 个任务至少有一个输出一致的候选 |
| 代码去重（按 `code_hash` 跨任务全局去重，保留先出现的） | 2,361 / 5,579（少 459 个任务） | 1,852 / 4,119（少 345 个任务） |
| token 配平（A 按种子 49 随机剔除行，直到与 B 相差 ≤ 2%） | 2,118 / 4,114（少 243 个任务） | 不剔除 |
| 按行留出 82 行后的训练集 | 2,107 / 4,032 | 1,843 / 4,037 |

导师追问的「B 少了 354 个任务」可以这样解释清楚：其中 345 个任务的所有候选都和更早出现的代码重复，在代码去重这一步被去掉；另外 9 个任务只出现在留出集里。

**(b) 新增小节：Function-only 训练格式对照。**
- **转换规则**：把每行唯一的行首 `main(` 改写成 `func runTask(`；instruction 里的要求行改成「不要编写 main 函数；把程序入口逻辑写在 func runTask() 中」。函数体原样保留，所以导师 §5.1 担心的「删掉 main 就把监督内容也删了」不会发生。
- **匹配情况**：两版数据行数相同（A 4,032 行，B 4,037 行），8,233 行全部可以转换，没有排除任何任务。所以可以直接拿存档的 Standalone adapter 作对照，满足导师 §5.3 的要求。同一种子下数据打乱顺序完全相同；LoRA、学习率、epoch、解码设置和评测环境都不变。
- **训练预算**：实际差异是监督 token 多了 1.9%（A 427,652 → 435,716，B 416,108 → 424,182），原因是每行多出 `func`、`runTask` 两个 token。按导师 §5.2 的要求如实报告，不要写成「完全相同」。
- **F0 语义验证**：
  - 方法：把 8,233 对「原程序 / 改写后程序」都编译运行，比较输出。
  - 结果：输出一致 8,017 对，原程序本身输出不确定 190 对，不一致 18 对，原程序本身就失败 8 对，改写后失败 0 对。
  - 那 18 对不一致逐条重跑核查过，全部来自原程序自身的不确定性：时间戳 11 对、临时目录 2 对、线程顺序 5 对。
  - 闸门要求「不一致 + 改写失败」不超过 0.5%（41 对），实际是 18 对，通过。
- **冻结**：FORMAT_PLAN 和各脚本的 SHA-256 在正式训练前就记录下来了；分析脚本在任何 Fn 结果产生之前写定，并且用 Standalone 数据空跑验证过。
- **偏离与分阶段**：导师 §5.3 建议分 F1、F2、F3 三个阶段推进。FORMAT_PLAN 的做法是：42A、42B 跑完后只做技术检查，不看通过率，然后按固定顺序跑完五个种子。这一点要在正文如实写出。
- 出处：`FORMAT_PLAN.md`、`results/analysis/fn_notes.md`、`data/fn_report.json`、`results/fn_f0/`。

**(c) 新增小节：CangjieBench 公开归档重评。**
- 数据：上游提交 `68ed8f1c…`，HumanEval 部分共 56 个格子（2 个任务 × 5 种方法，每个设置 4 到 6 个模型）。
- 做法：上游基准文件的哈希与本仓库一致；在统一环境下按原样和剥离两种口径重评，不调用任何模型。
- 统计：在每个「任务 × 方法」设置内统计 F、T、τ-b，以及按题同步重采样得到的 P(F≥1)。计划在评分之前写定（EXT_PLAN）。
- 必须写明：Syntax_Constrained 的参考文本里含有 `main()` 示例，所以不同方法之间 M1 的差异只作描述，不作因果解释（导师 §8.1）。
- 出处：`EXT_PLAN.md`、`results/analysis/ext_notes.md`。

**(d) 统计计划。** 在原有内容基础上补充以下几项：
- D_s = Δstrip − Δraw，用配对 bootstrap 求区间；
- 平均绝对协议效应 MAE。它的区间只作描述，因为绝对值的 bootstrap 分布会偏向正值；
- 跨种子 t 区间，属于探索性分析，自由度为 4；
- Holm 校正：在每个「提示 × 口径」内对 5 个种子分别校正；
- 原 M3 保留不变，另加 M3-sym 作为敏感性分析；
- 先导种子（42、7）和新增种子（1、2、3）分开报告，并注明新增种子不是独立的外部验证。

### 4.3 Results

#### RQ1：模型适配与训练格式

- 保留 CPT 从 2 题到 66 题的提升（Table 4），以及 SFT 低于 CPT 的结果（orig 剥离口径 −6.0 pp [−12.2, +0.2]）。
- **新增一段讲入口行为从哪里来，这是机制论证的关键：**
  - orig 提示下，Base 有 13 条匹配，CPT 为 0 条；
  - 十个 Standalone adapter 合计 448 条，平均每个 44.8 条；
  - 十个 Function-only adapter 合计 203 条，平均每个 20.3 条，而且没有一条包含 `runTask`。
  - 建议这样写：在本设置下，standalone 格式大约能解释 SFT 后新增入口行为的一半；另一半在训练数据完全不含 `main` 时依然出现。这与导师的判断一致：「独立程序式 SFT 是病根」只能算部分成立的合理假设，不能写成已经证实。
  - 一个可能的解释（只是推测，必须标明）：Fn 的训练目标仍然是带驱动逻辑的完整程序，只是入口换了名字。模型学到的可能是「写一段驱动代码」，而不只是「写 main」。
- **新增 Fn 与 Std 的对照表**（数据来自 fn.md）：

| 指标（orig，10 对） | Standalone | Function-only | Fn − Std |
|---|---|---|---|
| M1 合计 | 448 | 203 | 10 对中 9 对下降 |
| 原样 Pass@1 | — | — | +3.1 pp [+0.9, +5.4] |
| 剥离 Pass@1（平均通过题数） | 56.1/164 | 55.9/164 | −0.1 pp [−2.4, +2.2] |
| 相对 CPT（剥离） | −6.0 pp [−12.2, +0.2] | −6.2 pp [−12.4, +0.3] | — |

- **结论按 FORMAT_PLAN §6 来写**：训练格式主要影响输出契约兼容性，不影响剥离后的功能正确率。SFT 相对 CPT 的差距在 Fn 下没有缩小，所以输出格式解释不了这部分差距。
- **例外要照实写出**：种子 3 的 A 组 M1 持平（25 → 25）；种子 2 的 B 组只从 72 降到 64。逐对看剥离后的差异，正负各 5 对，方向不一致。
- nomain 提示下 Fn 的结果放进附录：M1 从 65 降到 23；原样 +1.3 pp，剥离 +1.6 pp，两个区间都包含 0。

#### RQ2：排名敏感性

- 保留 Table 5、Fig. 1、Eq. (1) 和 seed 42 案例。
- **新增 D_s 表（orig）**：

| 种子 | D_s（pp） | 95% 配对 bootstrap |
|---|---|---|
| 42（先导） | +18.90 | [+12.80, +25.61] |
| 7（先导） | −8.54 | [−13.41, −4.27] |
| 1（新增） | −12.20 | [−18.29, −6.71] |
| 2（新增） | +6.10 | [+0.61, +11.59] |
| 3（新增） | +0.61 | [−3.05, +4.27] |

  - 有符号平均为 +0.98 pp [−1.71, +3.54]；MAE 为 9.27 pp [6.83, 12.20]（区间仅作描述）。
  - 关键的一句话：平均效应接近零，并不代表单次比较不受影响。五个种子中有四个的 D_s 区间不含 0，而且方向不一致。
  - nomain 下 MAE 只有 0.49 pp，可以作为对照写一句。
  - 出处：`results/analysis/seed_stats_extra.md`。
- **用 544 审计替换现在 Table 6 的叙述**（也可以作为 Table 6 的补充）：
  - 重新编译的判定与存档判定 544/544 一致；
  - 剥离后的分类：E1 140、E2 0、E3 66、E4 246、E5 30、E6 2、E7 37、E8 5，另有 U 18（剥离规则没有改动的样本）；
  - 原样中含目标函数的 389 条，剥离后全部保留了目标函数；被删除的片段里没有目标函数；剥离后不再残留 `main(`；
  - E6 只有 2 条，起因是模型输出本身的大括号不配平。这 2 条剥离前后都判失败，判定不变；
  - 剥离后仍有入口冲突的 7 条，全部属于 U；
  - 写法上要说明：这份分类是自动初筛，E1 的 140 条由两位作者各自独立复核（见 §6）。复核完成后再写进论文。
- **新发现，建议放进正文：第二种接口不匹配。**
  - 匹配样本中有 137 条，原样里根本没有目标函数，因为模型改了函数名，例如把 snake_case 改成 camelCase。
  - 剥离对这类样本无效，0 条恢复。其中 111 条属于 E4，57 条的第一个错误就是目标函数未声明。
  - 这直接支持「输出契约」这个上位概念：入口是一种契约，函数名也是一种契约。
- **召回检查**（导师 §7.2）：3,720 条没有匹配 M1 的输出中，原样诊断里出现入口冲突的为 0 条。

#### RQ3：缓解措施与种子敏感性

- 保留 nomain 的结果、Table 7、Table 8 和留一种子分析。
- 措辞要改：把「reduced the conflict without eliminating it」放在这一节最显眼的位置，免得读者以为 nomain 已经解决了问题。
- **新增跨种子 t 区间（探索性）**：
  - orig 剥离口径：平均 +0.61 pp，种子间 SD 7.18，区间 [−8.30, +9.52]；
  - nomain 剥离口径：平均 −0.37 pp，区间 [−9.16, +8.42]；
  - 与任务 bootstrap 并列时，要说明两者估计的东西不同：t 区间固定题目，近似反映训练种子的变异；任务 bootstrap 固定已经训练好的模型。
- **单种子显著性不稳定**：nomain 剥离口径下，种子 1 为 −9.76 pp（p = 0.0166），种子 3 为 +9.76 pp（p = 0.0139），方向相反，却都名义显著。
  - 结论写成：基于单个训练种子的任务配对检验，不足以支持「跨种子稳定占优」的判断。不要把两者都说成假阳性。
- **Holm 与 M3**：
  - orig 下，原 M3 为 4/5，M3-sym 为 4/5，经 Holm 校正后的 M3-sym 为 3/5；nomain 下三者都是 0/5。
  - 另外把严格反转、平局变化、显著性获得、显著性丢失分别计数列出。
- **Fn 的 P5**：Standalone 下严格反转 3/5，Function-only 下 0/5；原 M3 从 4 降到 1。要标明这是描述性比较，FORMAT_PLAN 没有把它列为判据。

#### RQ4：适用边界

- **API 模型部分保留**（Table 9；F = 0，T = 0，τ-b = 1.000），并补上截断规则敏感性（见 §1 第 1.8 条）。
- **新增公开归档部分**：正文放下面的汇总表，逐模型明细放附录。

| 设置 | 模型数 | M1 合计 | F | τ-b | P(F≥1) |
|---|---|---|---|---|---|
| T2C Direct | 6 | 0 | 0/15 | 1.000 | 0.000 |
| T2C Syntax_Constrained | 6 | 88 | 1/15 | 0.867 | 0.844 |
| T2C RAG(Code) | 6 | 1 | 0/15 | 1.000 | 0.000 |
| T2C RAG(Doc) | 6 | 85 | 0/15（T = 1） | 0.966 | 0.360 |
| T2C Agent | 4 | 0 | 0/6 | 1.000 | 0.000 |
| C2C Direct | 6 | 0 | 0/15 | 1.000 | 0.000 |
| C2C Syntax_Constrained | 6 | 94 | 4/15 | 0.467 | 0.977 |
| C2C RAG(Code) | 6 | 0 | 0/15 | 1.000 | 0.000 |
| C2C RAG(Doc) | 6 | 66 | 0/15 | 1.000 | 0.449 |
| C2C Agent | 4 | 0 | 0/6 | 1.000 | 0.000 |

  - 可复现性：我们环境下的原样判定与上游的 `passed` 逐题比对，56 个格子里 55 个是 164/164 一致，另 1 个为 163/164。
  - 所有格子里，「原样通过、剥离后反而失败」的情况都是 0。
  - 一个有代表性的例子：C2C Syntax_Constrained 中，gpt-5 有 80 条匹配，原样通过 73 题，剥离后通过 142 题，排名从第 5 升到第 1。
  - 出处：`results/analysis/ext.md`、`results/ext/`。
- **本节结论要改写**：边界不在于「公开模型还是自训模型」，而在于「输出是否大量触发了冲突」。
  - 同一批公开模型，在 Direct 设置下排名不变，在 Syntax_Constrained 设置下出现反转。
  - 这与 CangjieBench 自己报告的各设置重复定义比例方向一致。
  - 但不能写成「语法参考导致了入口」，只能说两者同时出现。

### 4.4 Discussion

- **§5.1「两个分数各自测什么」保留**，加一句：Fn 的结果说明，原样分数的提升可以完全来自接口兼容性，而功能正确率并没有变。所以只看原样分数挑选配方，挑出来的可能只是「更守格式的配方」。
- **新增「机制：证据等级」小段。** 导师要求区分已证实的和待验证的，建议分三档：
  - **已有证据**：
    - 冲突会让可用的实现在测试运行前就失败（544 审计，E1 140 条）；
    - 改变入口处理规则会改变配方排序（3/5 个种子，D_s）；
    - standalone 训练格式会增加入口输出（Fn 对照，448 → 203）。
  - **部分支持**：
    - Fn 下反转消失（描述性）；
    - 入口行为中约有一半与训练格式无关（Fn 仍有 203 条，CPT 为 0 条）。
  - **未验证**：
    - 语法参考中的 `main()` 示例诱发了入口；
    - SFT 相对 CPT 的差距是来自任务分布，还是来自优化过程。
- **新增「轻量审计流程」**（导师 §9），把 Eq. (1) 落成四步：
  1. 写明契约：驱动程序提供哪些声明；
  2. 用固定规则检测违反契约的输出，并记录每题做了什么编辑；
  3. 同时报告原样分数和修复后分数，以及每个模型的恢复数 r 和丢失数 ℓ；
  4. 比较两个系统时，报告 (r_B − ℓ_B) − (r_A − ℓ_A) 是否大到足以跨过原有的分差。
  - 定位为实践建议，不称为通用框架，也不声称适用于所有语言。
- **§5.2「对基准报告的影响」**：加入公开归档的例子，说明这个问题会直接改变已发表的模型排行。
- **§5.3**：把关于训练格式的部分改成引用 Fn 结果，删掉「需要 function-only 对照」的说法。
- **§5.4**：把「A function-only SFT arm … would address part of that uncertainty」改为：Fn 对照显示，训练格式没有缩小与 CPT 的差距，因此剩下的几种解释（任务分布、优化过程、能力遗忘）仍然无法区分。

### 4.5 Threats to validity

- **删除**：「because we lack a function-only training arm …」。
- **新增以下几条：**
  - **Fn 的构念**：改名只去掉了入口的名字，没有去掉「完整程序」这种目标形态，`runTask` 里仍然是驱动逻辑。所以 Fn 对照检验的是「入口声明」这一项契约，而不是「函数级监督」本身。占位名 `runTask` 是任意选的，没有换别的名字做敏感性分析。
  - **Fn 的设计偏离**：按 FORMAT_PLAN 直接跑满了五个种子，没有按导师的 F1/F2/F3 分阶段停下来评估；不过中途没有看通过率。
  - **审计**：E1–E8 是按剥离后的第一个错误自动分类的。cjc 可能在报出第一批错误后就停止，所以「新出现的错误」不一定是剥离引入的，这样的样本有 9 条。
  - **外部归档**：只用了 HumanEval 部分，没有纳入 ClassEval、Python 和 Pass@10；提示和解码条件沿用上游，我们没有复现生成过程；每个设置只有 4 到 6 个模型。
  - **种子**：先导种子 42、7 参与了假设的形成；t 区间只有 4 个自由度。
- **结论有效性**：M3-sym 和 Holm 校正都是事后增加的敏感性分析，原 M3 保持不变。

### 4.6 Conclusion

三句话就够：
1. 训练与评测的输出契约不一致，会让实现在测试运行之前就失败，并让训练配方的比较出现排序反转。
2. 修正训练格式或在提示中写明契约，都能减少这类冲突，但都不能完全消除；而且修正训练格式并不改变剥离后的功能正确率。
3. 这种敏感性只在输出确实大量触发冲突时出现，公开模型在某些提示条件下也会出现。因此评测者应当写明契约、同时报告两种分数，并公开逐题的编辑记录。

### 4.7 附录

| 附录 | 内容 | 来源 |
|---|---|---|
| A | 逐种子统计（现有的 Table A.10），加上 D_s、Holm 校正和 M3-sym | `seed_stats_extra.md` |
| B | orig 和 nomain 提示的中文原文和英文译文、代码抽取规则、解码参数、模型 ID 表（请求 ID、返回 ID、渠道、截断数）；没有公开默认温度的，一律写 *Provider default; exact value unavailable* | `results/analysis/protocol.md` |
| C | 完整的数据漏斗和各文件的 SHA-256 | `ab_funnel.md` |
| D | Fn 转换规则、F0 验证结果、逐对结果表（orig 和 nomain） | `fn_notes.md`、`fn.md` |
| E | 544 审计的分类、第一个错误的分布、人工复核记录 | `audit_main544.md` |
| F | 公开归档的逐设置、逐模型结果表 | `ext.md` |
| G | 原 RQ 与新 RQ 的对照表，以及各计划文件的写定时间 | 各计划文件 |

---

## 5. 措辞红线

下表包括导师 §2 的六条，以及本轮新增的几条：

| 不要写 | 改成 |
|---|---|
| standalone SFT is the root cause | standalone formatting accounts for about half of the post-SFT entry emissions in this setup |
| function-only SFT eliminates entry conflicts / reversals | reduced matches from 448 to 203; no strict reversals were observed in the five seeds（描述性） |
| nomain solves the conflict | nomain prevented reversals in these seeds; 65 matches and 4 recovered passes remained |
| the format explains the SFT shortfall relative to CPT | the function-only control did not narrow the stripped-score gap to CPT |
| single-seed tests have a high false-positive rate | single-seed paired tests did not support stable cross-seed conclusions |
| syntax references induce extra entry points | extra entries and reversals co-occurred with the syntax-constrained setting; the reference text contains a `main()` example, so we do not attribute cause |
| public models are insensitive to harness assembly | under our prompt, the nine API models rarely triggered the conflict |
| contract leakage | output-contract mismatch |

---

## 6. 投稿前仍需完成

| 事项 | 负责人 | 状态 |
|---|---|---|
| E1 的 140 条由两位作者各自独立复核，记录分歧和处理方式；E6、E8 共 7 条一起复核 | 两位作者 | 未开始；清单见 `audit_main544.md` 的「人工复核清单」 |
| 核对 487 与 490 的差异（§1 第 1.1 条） | 作者 | 未开始 |
| 稳定的公开链接或匿名复现包（L1–L3 必须完成） | 作者 | 未开始 |
| L4：是否公开 adapter。本地 `runs/` 里已有 25 个正式 adapter（含 10 个 Fn），哈希都已核对；如果不公开，要写明原因 | 作者决定 | 权重已备份 |
| 在干净环境中重算全部主表（`seed_replication.py`、`analyze_fn.py`、`analyze_ext.py report`） | 可以交给我做 | 未开始 |
| 改稿后逐一核对论文中的数字 | 作者改完稿后，可以交给我对照仓库核对 | — |
| 确定期刊和文章类型 | 作者与导师 | 上面各项完成后再定 |

---

## 7. 数字速查与出处

| 数字 | 值 | 文件 |
|---|---|---|
| Base / CPT 的 M1（orig） | 13 / 0 | `results/cangjiebench/cjb_{base,cpt}_HE.jsonl`（匹配 `\bmain\s*\(`） |
| Std / Fn 的 M1 合计（orig） | 448 / 203 | `results/analysis/fn.md` |
| Std / Fn 的 M1 合计（nomain） | 65 / 23 | `fn.md` |
| Fn − Std，原样 / 剥离（orig） | +3.1 [+0.9, +5.4] / −0.1 [−2.4, +2.2] | `fn.md` |
| Fn 相对 CPT（剥离，orig） | −6.2 [−12.4, +0.3] | `fn.md` |
| 严格反转数 Std / Fn（orig） | 3 / 0 | `fn.md` |
| D_s 范围；MAE（orig） | −12.20 至 +18.90；9.27 [6.83, 12.20] | `seed_stats_extra.md` |
| 跨种子 t 区间，剥离（orig / nomain） | [−8.30, +9.52] / [−9.16, +8.42] | `seed_stats_extra.md` |
| 544 审计：E1/E3/E4/E5/E6/E7/E8/U | 140/66/246/30/2/37/5/18 | `audit_main544.md` |
| 改名样本 | 137 条，恢复 0 条 | `audit_main544.md` |
| F0 验证（一致 / 不确定 / 不一致 / 原程序失败 / 改写后失败） | 8,017 / 190 / 18 / 8 / 0（共 8,233） | `fn_notes.md` |
| 监督 token，Std → Fn | A 427,652 → 435,716；B 416,108 → 424,182 | `fn_notes.md` |
| 公开归档：F≥1 的设置数 | 2 / 10；C2C Syntax 为 F = 4/15，τ-b = 0.467 | `ext.md` |
| 公开归档与上游判定一致 | 55/56 格完全一致，1 格为 163/164 | `ext.md` |
| 截断规则敏感性 | GLM-5.3 Flash 原样 54 → 55、剥离 55 → 56，F/T/τ-b 不变 | `pub1a_notes.md` |
