# 最终修改方案（40 页稿 → 投 JSS 前的冻结稿）

依据：
- 导师最终验收意见（91/100，批准投 JSS；剩余 G8 复现包、G9 投稿材料）；
- JSS 作者指南：full-length 论文建议单栏少于 36 页，超出须说明理由；摘要不超过 250 词；Highlights 3–5 条，每条不超过 85 个字符（含空格），单独提交；关键词 1–7 个；投稿须提交 LaTeX 源文件，不能只交 PDF。

对象：`manuscript (5).pdf`。下文页码都指这一版。
写于：2026-12-11。本文件取代 `PAPER_REVISION_PLAN.md` 中尚未完成的部分。那份文件针对 35 页稿，投稿目标写的是 EMSE，已过时。

**原则**：不新增实验，不改结论和数字，只做文字、排版和材料。每一处改动都记进 §6 的修改清单，送导师审核时一并附上。

---

## 0. 执行顺序

| 步 | 内容 | 谁做 | 依赖 |
|---|---|---|---|
| 1 | 正文文字修改（§1） | 作者 | — |
| 2 | 附录重组，把篇幅压到 36 页以内（§2） | 作者 | — |
| 3 | 决定公开仓库地址、Zenodo 归档和权重处理方式（§3） | 作者 | — |
| 4 | 在干净环境验证复现包，填入链接，冻结最终提交号 | Claude | 第 3 步的地址 |
| 5 | 把提交号和链接写进 Data availability，编译，检查页数 | 作者 | 第 4 步 |
| 6 | 准备 Highlights、Cover Letter 和各项声明（§4） | Claude 起草，作者定稿 | — |
| 7 | 整理修改清单（§6），连同 PDF 一起送导师审核 | 作者 | 1–6 |

---

## 1. 正文文字修改（导师第七节）

### 1.1 区分 Fn 与 Std 的入口失败机制（导师 P1，第四节）

- **位置**：第 26 页，§5.2 第一段。插在「…leave other sources of entry behavior unresolved.」之后。
- **建议插入**（英文，可按文风调整）：

> The two arms also failed in different ways. In the original study, most screened matches carried the compiler's conflicting-definition message for `main` (490 of 544), whereas the first raw error for all 90 Fn recoveries rejected the `func` keyword on the entry declaration. We therefore treat both as output-contract violations rather than as one duplicate-entry mechanism.

- **全文检查**：用 PDF 搜 `duplicate`。现在出现的位置有：
  - 第 3、4 页：引用 CangjieBench 的类别，不用改；
  - 第 15 页：「the duplicate-entry diagnostic characteristic of Std」，本来就是在说 Std，不用改；
  - 第 23 页：API 那一条，不用改；
  - 第 26 页：§5.2 首句「a duplicate entry can keep…」，说的是评分干预（Std），不用改。
- 结论：没有把 Fn 恢复样本称为 duplicate 的地方，只需要插入上面这一句。

### 1.2 摘要补上平均绝对协议效应（导师 P1）

- **位置**：第 1 页摘要。插在「…with an estimated change of -0.1 points after stripping ([-2.4, 2.2]).」之后。
- **建议插入**：

> Across seeds, the mean absolute shift in the A/B gap fell from 9.27 to 1.83 points.

- **字数**：现在摘要约 199 词，加上这句约 214 词，不超过 250 词的上限。
- **注意**：这是事后的描述性结果。正文第 22 页、附录 D 已经写明了，摘要里不必再加限定语，但也不要写成「显著」。

### 1.3 κ = 0 的解释补一句（导师第 2.3 节）

- **位置**：附录 E「Agreement and consensus」段（第 36 页），插在「…so expected chance agreement equaled observed agreement.」之后。
- **建议插入**：

> The disagreement did not concern whether a recovery was valid: deletion labels agreed in every case. It concerned whether to report defects outside the available tests. Reviewer A reported four such cases and reviewer B none, which indicates different thresholds for recording untested defects. We did not relabel the original annotations.

- **注意**：导师明确要求不要为了提高 κ 而重新标注或修改原始标签。这句话只做解释。

### 1.4 删除重复句点（导师 P2）

三处都是 LaTeX 段落标题里自带了句点，而模板又自动加了一个。删掉标题里的句点即可：

| 页 | 现在 | 改为 |
|---|---|---|
| 34 | `Post hoc comparisons across seeds..` | `Post hoc comparisons across seeds.` |
| 35 | `Review design..` | `Review design.` |
| 35 | `Agreement and consensus..` | `Agreement and consensus.` |

- 改完后在源文件里搜 `\paragraph{` 和 `.}`，确认没有别的同类问题。

### 1.5 附录 E 的一处单复数（可选）

- **第 35 页**：「two on the final category of an E8 case」改为「two on the final category of E8 cases」。

---

## 2. 附录重组：把篇幅压到 36 页以内（JSS）

现在共 40 页：正文第 1–28 页，声明第 28–29 页，附录第 29–38 页，参考文献第 38–40 页。正文不动，只把一部分附录移到单独提交的 Supplementary material。

### 2.1 拆分方案

| 原附录 | 页数（约） | 处理 | 新编号 |
|---|---|---|---|
| A 逐种子检验与 Holm（表 A.13、A.14） | 1.5 | 移到补充材料 | S1（表 S1、S2） |
| B 评测细节：提示词原文、API 标识、复现命令（表 B.15） | 2.5 | 移到补充材料 | S2（表 S3） |
| C 数据漏斗 | 0.7 | 移到补充材料 | S3 |
| D Fn 对照细节和表 D.16 | 1.5 | **保留**（导师点名要放在论文里） | 附录 A（表 A.1） |
| E 人工审核（表 E.17、E.18） | 2.5 | **保留**（P0-1 的核心证据） | 附录 B（表 B.1、B.2） |
| F 公开归档反转与随机性（表 F.19） | 1 | **保留**（P0-2 的核心证据） | 附录 C（表 C.1） |
| G 研究问题编号对照与时间线 | 0.5 | 移到补充材料 | S4 |

- **预计**：减少约 5 页，总篇幅约 34–35 页。改完后以实际编译结果为准。如果仍然超过 36 页，再把附录 A 里的跨种子文字段也移到 S1。
- **补充材料**：用同一个 elsarticle 模板单独编译成 PDF，标题写「Supplementary material for …」，表格编号用 S1、S2…，投稿时作为 Supplementary file 上传。

### 2.2 正文里需要改的交叉引用

| 页 | 原文 | 改为 |
|---|---|---|
| 2 | Appendix G maps each question to those plans. | Supplementary Section S4 maps … |
| 8 | …documented in Appendix C. | …in Supplementary Section S3. |
| 9 | Full verification ran alongside training (Appendix D). | (Appendix A) |
| 11 | …stratified protocol in Appendix E. | (Appendix B) |
| 11 | …described in Appendix B. | …in Supplementary Section S2. |
| 16 | …intervals included zero (Appendix D). | (Appendix A) |
| 18 | 表 7 标题：…CIs appear in Appendix A. | …in Supplementary Section S1. |
| 19 | …review results appear in Appendix E. | Appendix B |
| 22 | Appendix D gives the per-pair counts… | Appendix A |
| 24 | Appendix F documents the repeat runs… | Appendix C |
| 25 | 图 4 标题：see Appendix F … Table F.19. | Appendix C … Table C.1 |
| 27 | The repeat-run analysis in Appendix F… | Appendix C |
| 28 | Data availability：Appendix B and the reproduction guide… | Supplementary Section S2 and … |
| 29 | AI 声明末尾：(Appendix E) | (Appendix B) |

- 如果交叉引用都用 `\ref{}` 写，附录编号会自动更新；只有手写的「Appendix X」需要逐处改。改完后在 PDF 中搜 `Appendix`、`Table A.`、`Table E.`、`Table F.`，确认没有残留旧编号。
- 原附录 D、E 里引用 Appendix B（复现命令）或 Appendix A 的地方，也要改为指向 S1、S2。

---

## 3. Data and Code Availability 与权重（导师 P0，第 7.1 节）

### 3.1 需要作者决定的三件事

**已定（2026-12-11）**：GitHub 公开仓库 https://github.com/JunjieChen0/cangjie_model；Zenodo 一条记录，含仓库快照和 23 个 adapter，DOI 10.5281/zenodo.25087236（已预留，记录发布后生效）；许可证为代码 MIT，数据与权重 CC BY 4.0。下面三项保留作记录。

1. **公开仓库地址**：GitHub 公开仓库，或者在双盲投稿时用匿名链接（JSS 默认单盲，请以投稿系统的设置为准）。
2. **固定版本归档**：用 Zenodo 关联 GitHub，对最终提交打一个 release，拿到 DOI。
3. **LoRA 权重**：在两种做法中选一种。
   - **A（推荐）**：把 20 个 adapter（Std 10 个、Fn 10 个），以及 CPT adapter，上传到 Hugging Face 或 Zenodo（Zenodo 单条记录上限 50 GB）。导师认为「超过 GitHub 单文件上限」不能作为不公开的理由。权重现在在 4090 服务器上，上传需要作者的账号。
   - **B**：不公开权重。那就要在声明里写明复现范围：没有权重时，哪些能复现、哪些不能（见下面的模板）。

### 3.2 建议的段落（定稿时替换方括号里的内容）

> The experiment repository is available at https://github.com/JunjieChen0/cangjie_model and archived at https://doi.org/10.5281/zenodo.25087236 (revision [最终提交号]). It contains benchmark and training-data records, archived generations and verdicts, analysis scripts, the review protocol, both independent annotation files, the consensus labels, and SHA-256 checksums. All reported statistics can be recomputed from archived records with Python alone; re-execution requires the Cangjie SDK 1.0.6 and stdx 1.0.0.1, available from the official distribution channels. The public-archive analyses additionally require the upstream CangjieBench archive at revision 68ed8f1. The same archive contains all 23 LoRA adapters (the CPT adapter and every SFT adapter used in the paper), so archived generations can also be regenerated without retraining.

- 原稿中「The LoRA adapters exceed GitHub's per-file limit and are outside the repository snapshot」这句要删掉，改为上面 A 或 B 的写法。

### 3.3 复现范围（导师列的四条，需要在 §3.2 或 REPRODUCE.md 里能对上）

| 导师要求 | 现状 | 由谁、怎样确认 |
|---|---|---|
| 统计结果能独立重算 | REPRODUCE.md 第 0 级，只需 Python | Claude 在干净环境逐条运行，核对输出逐字一致 |
| 归档代码能独立重新评测 | REPRODUCE.md 第 1 级与评测脚本 | Claude 在评测机的空目录里抽一个单元重评 |
| 训练数据与训练配置能重新构造 | 漏斗脚本、split 脚本、训练配置都在仓库 | Claude 核对 split 能重建并与 checksum 一致 |
| 没有权重时说明复现范围 | 取决于 §3.1 的选择 | 作者写进声明 |

---

## 4. 投稿材料（导师 P0，G9）

### 4.1 Highlights（单独的可编辑文件，文件名里要含 highlights）

草稿（已核对每条不超过 85 个字符）：

1. Extra main() entries in generated code can reverse code-model rankings（70）
2. Removing extra entries reversed 3 of 5 seed-paired training-recipe comparisons（78）
3. Function-only training halved entry matches and shrank A/B-gap shifts（69）
4. Rescoring 9,184 public outputs moved gpt-5 from fourth to first place（69）
5. Two authors independently confirmed all 282 reviewed recovered passes（69）

- 第 3 条特意没有写「80%」：这个数字来自事后的描述性分析，放进 Highlights 容易被理解成主要结论。

### 4.2 Cover Letter（Claude 可以起草）

要点：
- 研究问题与贡献，一段话写清楚；
- 为什么适合 JSS：实证软件工程，涉及评测可靠性；
- 说明没有一稿多投；
- 如果最终页数仍超过 36 页，附一句篇幅说明。

### 4.3 声明与格式核对

- [ ] **Declaration of competing interest**：当前稿件里没有，需要补上。Elsevier 期刊要求提交；没有利益冲突，就写标准的「无」声明。
- [ ] **Funding**：当前稿件里没有，需要补上。没有资助，也要写明「This research did not receive any specific grant…」，或按实际情况填写。
- [ ] Data availability（§3）、CRediT、生成式 AI 声明：已有。核对 CRediT 中 Yuyao Jiang 是否需要加 Writing – review & editing。
- [ ] 关键词：现有 7 个，已经到上限，不要再加。
- [ ] 投稿时提交 LaTeX 源文件、图片文件和补充材料 PDF。
- [ ] 参考文献大小写：「How I」「Evaluating」已显示正确；Cheng et al. (2026) 的标题「Can LLM…」也请核对一下。

---

## 5. 不要改的内容

- 所有数字、表格数值和结论措辞都已经由导师复核，与仓库一致（本次核对见下方附注）。
- 人工审核的原始标签和共识标签。
- gpt-5 的名次：保持「fourth to first」。导师上一轮写的「第五名」有误，这一轮导师自己也改过来了。

---

## 6. 送导师审核时附上的修改清单（模板）

| # | 位置（新稿页码） | 修改内容 | 对应导师意见 |
|---|---|---|---|
| 1 | 摘要 | 加入平均绝对协议效应 9.27 → 1.83 pp | 第七节第 4 项 |
| 2 | §5.2 | 区分 Std 重复入口与 Fn 非法入口声明 | 第七节第 3 项 |
| 3 | 附录 B（原 E） | 补充 κ = 0 的解释，原始标签不变 | 第 2.3 节 |
| 4 | 附录 | 原 A、B、C、G 移到补充材料，正文页数降到约 35 页 | JSS 篇幅要求 |
| 5 | Data availability | 补充仓库 URL、DOI、最终提交号和权重说明 | 第七节第 1 项、第 7.1 节 |
| 6 | 附录 | 删除三处重复句点 | 第七节第 5 项 |
| 7 | 声明 | 补充 competing interest 和 funding | 第七节第 6 项 |
| 8 | 投稿材料 | Highlights、Cover Letter | 第七节第 6 项 |
| 9 | 仓库 | 干净环境复现验收报告（Claude 出具） | 第七节第 2 项 |

---

附注（2026-12-11，Claude 核对 `manuscript (5).pdf` 的结果）：
- 已核对与仓库一致：摘要；表 5、6、11、12；表 D.16 的全部行；表 E.18、F.19；附录 D 的跨种子区间；第 6 节的「9 条」；附录 B 的中文提示词。
- Data availability 引用的 `3a8af47` 之后，仓库只多了两次文档提交，都不涉及数据和脚本。
