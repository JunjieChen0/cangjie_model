# 人工审核一致性（协商前独立标注）

由 `scripts/bench/review.py stats` 生成。两人都已完成的条目：301/301。κ 按维度分别计算；类别高度不均衡时 κ 可能偏低或不可定义，须结合原始一致率与混淆矩阵阅读。

**archive / Tier 1 · deletion**：n = 147，原始一致率 1.000，Cohen's κ = 1.000

| A \ B | Y | N | ? | A 合计 |
|---|---|---|---|---|
| Y | 145 | 0 | 0 | 145 |
| N | 0 | 2 | 0 | 2 |
| ? | 0 | 0 | 0 | 0 |
| B 合计 | 145 | 2 | 0 | 147 |

**archive / Tier 1 · mechanism**：n = 140，原始一致率 0.971，Cohen's κ = 0.000

| A \ B | entry_only | entry_plus | other | uncertain | A 合计 |
|---|---|---|---|---|---|
| entry_only | 136 | 0 | 0 | 0 | 136 |
| entry_plus | 4 | 0 | 0 | 0 | 4 |
| other | 0 | 0 | 0 | 0 | 0 |
| uncertain | 0 | 0 | 0 | 0 | 0 |
| B 合计 | 140 | 0 | 0 | 0 | 140 |

**archive / Tier 1 · e6_origin**：n = 2，原始一致率 1.000，Cohen's κ = 不可定义（两人标签全落在同一类）

| A \ B | introduced | pre_existing_revealed | unknown | A 合计 |
|---|---|---|---|---|
| introduced | 2 | 0 | 0 | 2 |
| pre_existing_revealed | 0 | 0 | 0 | 0 |
| unknown | 0 | 0 | 0 | 0 |
| B 合计 | 2 | 0 | 0 | 2 |

**archive / Tier 1 · final_cat**：n = 7，原始一致率 0.857，Cohen's κ = 0.696

| A \ B | E3 | E4 | E5 | E7 | unclassifiable | A 合计 |
|---|---|---|---|---|---|---|
| E3 | 4 | 0 | 0 | 0 | 0 | 4 |
| E4 | 0 | 0 | 0 | 0 | 0 | 0 |
| E5 | 0 | 0 | 0 | 0 | 0 | 0 |
| E7 | 0 | 0 | 0 | 0 | 0 | 0 |
| unclassifiable | 1 | 0 | 0 | 0 | 2 | 3 |
| B 合计 | 5 | 0 | 0 | 0 | 2 | 7 |

**fn / Tier 1 · deletion**：n = 6，原始一致率 1.000，Cohen's κ = 不可定义（两人标签全落在同一类）

| A \ B | Y | N | ? | A 合计 |
|---|---|---|---|---|
| Y | 6 | 0 | 0 | 6 |
| N | 0 | 0 | 0 | 0 |
| ? | 0 | 0 | 0 | 0 |
| B 合计 | 6 | 0 | 0 | 6 |

**fn / Tier 1 · mechanism**：n = 1，原始一致率 1.000，Cohen's κ = 不可定义（两人标签全落在同一类）

| A \ B | entry_only | entry_plus | other | uncertain | A 合计 |
|---|---|---|---|---|---|
| entry_only | 1 | 0 | 0 | 0 | 1 |
| entry_plus | 0 | 0 | 0 | 0 | 0 |
| other | 0 | 0 | 0 | 0 | 0 |
| uncertain | 0 | 0 | 0 | 0 | 0 |
| B 合计 | 1 | 0 | 0 | 0 | 1 |

**fn / Tier 1 · final_cat**：n = 5，原始一致率 1.000，Cohen's κ = 不可定义（两人标签全落在同一类）

| A \ B | E3 | E4 | E5 | E7 | unclassifiable | A 合计 |
|---|---|---|---|---|---|---|
| E3 | 5 | 0 | 0 | 0 | 0 | 5 |
| E4 | 0 | 0 | 0 | 0 | 0 | 0 |
| E5 | 0 | 0 | 0 | 0 | 0 | 0 |
| E7 | 0 | 0 | 0 | 0 | 0 | 0 |
| unclassifiable | 0 | 0 | 0 | 0 | 0 | 0 |
| B 合计 | 5 | 0 | 0 | 0 | 0 | 5 |

**fn / Tier 2 · deletion**：n = 20，原始一致率 1.000，Cohen's κ = 不可定义（两人标签全落在同一类）

| A \ B | Y | N | ? | A 合计 |
|---|---|---|---|---|
| Y | 20 | 0 | 0 | 20 |
| N | 0 | 0 | 0 | 0 |
| ? | 0 | 0 | 0 | 0 |
| B 合计 | 20 | 0 | 0 | 20 |

**fn / Tier 2 · mechanism**：n = 20，原始一致率 1.000，Cohen's κ = 不可定义（两人标签全落在同一类）

| A \ B | entry_only | entry_plus | other | uncertain | A 合计 |
|---|---|---|---|---|---|
| entry_only | 20 | 0 | 0 | 0 | 20 |
| entry_plus | 0 | 0 | 0 | 0 | 0 |
| other | 0 | 0 | 0 | 0 | 0 |
| uncertain | 0 | 0 | 0 | 0 | 0 |
| B 合计 | 20 | 0 | 0 | 0 | 20 |

**ext / Tier 1 · deletion**：n = 107，原始一致率 1.000，Cohen's κ = 不可定义（两人标签全落在同一类）

| A \ B | Y | N | ? | A 合计 |
|---|---|---|---|---|
| Y | 107 | 0 | 0 | 107 |
| N | 0 | 0 | 0 | 0 |
| ? | 0 | 0 | 0 | 0 |
| B 合计 | 107 | 0 | 0 | 107 |

**ext / Tier 1 · mechanism**：n = 100，原始一致率 1.000，Cohen's κ = 不可定义（两人标签全落在同一类）

| A \ B | entry_only | entry_plus | other | uncertain | A 合计 |
|---|---|---|---|---|---|
| entry_only | 100 | 0 | 0 | 0 | 100 |
| entry_plus | 0 | 0 | 0 | 0 | 0 |
| other | 0 | 0 | 0 | 0 | 0 |
| uncertain | 0 | 0 | 0 | 0 | 0 |
| B 合计 | 100 | 0 | 0 | 0 | 100 |

**ext / Tier 1 · final_cat**：n = 7，原始一致率 0.857，Cohen's κ = 0.720

| A \ B | E3 | E4 | E5 | E7 | unclassifiable | A 合计 |
|---|---|---|---|---|---|---|
| E3 | 4 | 0 | 0 | 0 | 0 | 4 |
| E4 | 0 | 0 | 0 | 0 | 0 | 0 |
| E5 | 0 | 0 | 2 | 0 | 0 | 2 |
| E7 | 0 | 0 | 0 | 0 | 0 | 0 |
| unclassifiable | 1 | 0 | 0 | 0 | 0 | 1 |
| B 合计 | 5 | 0 | 2 | 0 | 0 | 7 |

**ext / Tier 2 · deletion**：n = 20，原始一致率 1.000，Cohen's κ = 不可定义（两人标签全落在同一类）

| A \ B | Y | N | ? | A 合计 |
|---|---|---|---|---|
| Y | 20 | 0 | 0 | 20 |
| N | 0 | 0 | 0 | 0 |
| ? | 0 | 0 | 0 | 0 |
| B 合计 | 20 | 0 | 0 | 20 |

**ext / Tier 2 · mechanism**：n = 20，原始一致率 1.000，Cohen's κ = 不可定义（两人标签全落在同一类）

| A \ B | entry_only | entry_plus | other | uncertain | A 合计 |
|---|---|---|---|---|---|
| entry_only | 20 | 0 | 0 | 0 | 20 |
| entry_plus | 0 | 0 | 0 | 0 | 0 |
| other | 0 | 0 | 0 | 0 | 0 |
| uncertain | 0 | 0 | 0 | 0 | 0 |
| B 合计 | 20 | 0 | 0 | 0 | 20 |

**pub1a / Tier 1 · deletion**：n = 1，原始一致率 1.000，Cohen's κ = 不可定义（两人标签全落在同一类）

| A \ B | Y | N | ? | A 合计 |
|---|---|---|---|---|
| Y | 1 | 0 | 0 | 1 |
| N | 0 | 0 | 0 | 0 |
| ? | 0 | 0 | 0 | 0 |
| B 合计 | 1 | 0 | 0 | 1 |

**pub1a / Tier 1 · mechanism**：n = 1，原始一致率 1.000，Cohen's κ = 不可定义（两人标签全落在同一类）

| A \ B | entry_only | entry_plus | other | uncertain | A 合计 |
|---|---|---|---|---|---|
| entry_only | 1 | 0 | 0 | 0 | 1 |
| entry_plus | 0 | 0 | 0 | 0 | 0 |
| other | 0 | 0 | 0 | 0 | 0 |
| uncertain | 0 | 0 | 0 | 0 | 0 |
| B 合计 | 1 | 0 | 0 | 0 | 1 |

## 共识标签与升级判断（PROTOCOL.md §4）

- archive / Tier 1（147 条）：删除 {'Y': 145, 'N': 2}；恢复机制 {'entry_only': 136, 'entry_plus': 4}
- fn / Tier 1（6 条）：删除 {'Y': 6}；恢复机制 {'entry_only': 1}
- fn / Tier 2（20 条）：删除 {'Y': 20}；恢复机制 {'entry_only': 20}
  - 自动可判的升级条件：未触发（系统性缺陷与影响反转结论的情形须人工判断）
- ext / Tier 1（107 条）：删除 {'Y': 107}；恢复机制 {'entry_only': 100}
- ext / Tier 2（20 条）：删除 {'Y': 20}；恢复机制 {'entry_only': 20}
  - 自动可判的升级条件：未触发（系统性缺陷与影响反转结论的情形须人工判断）
- pub1a / Tier 1（1 条）：删除 {'Y': 1}；恢复机制 {'entry_only': 1}
