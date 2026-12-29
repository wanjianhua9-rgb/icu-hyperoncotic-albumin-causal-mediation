# 危重症早期复苏与袢利尿剂去复苏阶段高渗（20%/25%）对比等渗（4%/5%）白蛋白研究

> 投稿 ***Intensive Care Medicine*（ICM）** 论文 **“Hyperoncotic (20%/25%) Versus Iso-Oncotic (4%/5%) Albumin Across Early Resuscitation and Loop-Diuretic De-Resuscitation in Critical Illness: A Four-Database Target Trial Emulation and Non-Overlapping Causal Mediation Study”** 的完整可复现代码、汇总结果表与发表级图表仓库
> *（MIMIC-IV v3.1 · eICU-CRD v2.0 · SICdb v1.0.8 · 条码给药 NWICU EMAR v0.1.0 · 共 232,916 例首次入 ICU 成年患者 · 重叠加权（ATO）目标试验模拟 + 无重叠 AGReMA 干预性中介分析 + 1,000 次患者聚类自助法 · MIT 许可）*

作者：陈峭峰、陈奕基、柯华婧、谢迎庆、金家宝、熊世轩、夏亮、万剑华\*（南昌大学第一附属医院消化内科消化重症监护室 / 江西省消化疾病重点实验室 / 江西省消化系统疾病临床医学研究中心，江西南昌 330006；\*通讯作者 ndyfy07545@ncu.edu.cn）

![图 1](figures/Figure1_Cohort_and_Temporal_Architecture.png)

## 核心发现

1. **早期复苏阶段（第一阶段，N = 121,820 例合格目标试验）**：等渗 4%/5% 白蛋白相较晶体液降低美国队列院内 30 天死亡（**−5.73 至 −6.65 pp**）与持续性 MAKE30（**−3.95 至 −6.81 pp**）；而高渗 20%/25% 白蛋白在**四个数据库中均升高持续性 MAKE30**（**+5.76 至 +7.83 pp**，均 *P* ≤ 0.015），与 4%/5% 白蛋白头对头比较亦升高（**+4.93 至 +8.90 pp**）。全部对比采用活性对照新用户设计、处方时间分布匹配，并对 14 项严格早于 *T0* 的协变量做重叠加权。
2. **袢利尿剂去复苏阶段（第二阶段，三数据库主分析 27,933 例次试验、25,484 例患者）**：合并使用 20%/25% 白蛋白**未能改善 48 小时净液体平衡**（+0.10 L；*P* = 0.526），故经液体平衡传导的间接效应为零（IIE +0.15 pp；*P* = 0.576）。持续性 MAKE30 呈非显著升高（+2.60 pp；*P* = 0.096；数据库间 *I²* = 70.0%），而**新发肾脏替代治疗（+1.45 pp；*P* = 0.028）**与**峰值肌酐翻倍型 MAKE30（+6.10 pp；*P* = 0.002）**经与液体平衡无关的通路升高——在利尿前 KDIGO-0 非少尿患者中同样升高（+8.11 pp；*P* = 0.008）。
3. **结论**：高渗 20%/25% 白蛋白在早期复苏中并不优于 4%/5% 白蛋白，在去复苏阶段也不能促进负平衡利尿，同时通过非液体平衡通路增加急性肾损伤事件。

## 数据来源（不在本仓库分发）

| 数据库 | 版本 | 基础队列 | 获取方式 |
|---|---|---|---|
| MIMIC-IV | 3.1 | 63,119 | PhysioNet 认证访问 |
| eICU-CRD | 2.0 | 127,009 | PhysioNet 认证访问 |
| SICdb | 1.0.8（欧洲萨尔茨堡） | 20,467 | PhysioNet 认证访问 |
| NWICU（条码给药 EMAR） | 0.1.0 | 22,321 | PhysioNet 认证访问 |

患者级基础/第一阶段/第二阶段抽取表与 STROBE 计数写入 `DERIVED_DIR`，**已在 `.gitignore` 排除**；仓库仅发布聚合统计表与图件。

## 目录结构

```text
icu-hyperoncotic-albumin-causal-mediation/
├── config/paths.example.env          # 复制为 config/paths.env 后编辑
├── scripts/
│   ├── _paths.py                     # 全部路径的唯一入口（环境变量驱动）
│   ├── extract_all_4db_icm.py        # 四库时间零点对齐抽取与 STROBE
│   ├── run_causal_mediation_icm.py   # ATO 目标试验、AGReMA 中介、1,000 次自助法
│   └── generate_icm_figures.py       # 主图 1–5 与 ESM 图 S1–S3（350 dpi PNG + 矢量 PDF）
├── results/                          # 聚合表（可公开）
├── figures/                          # 发表图件
├── CITATION.cff、LICENSE、README.md、README_zh.md、requirements.txt、run_all.sh
```

## 快速开始

**仅用已发布的聚合结果重生成图件**（无需原始数据库）：

```bash
git clone https://github.com/wanjianhua9-rgb/icu-hyperoncotic-albumin-causal-mediation.git
cd icu-hyperoncotic-albumin-causal-mediation
python -m pip install -r requirements.txt
bash run_all.sh
```

**从原始数据库端到端重算**（需 PhysioNet 认证）：

```bash
cp config/paths.example.env config/paths.env
# 编辑 ICU_DATA_ROOT（如镜像结构不同再改各库覆盖变量），随后：
set -a; source config/paths.env; set +a
bash run_all.sh --full          # 抽取 -> 建模 -> 图件
```

患者级产物写入 `D8_DATA_DIR`（默认 `derived/`，已忽略），聚合表写入 `RESULTS_DIR`，图件写入 `FIGURES_DIR`。建模阶段主要耗时在 1,000 次患者聚类自助法。`config/paths.env` 切勿提交。

- **端到端已验证。** 用本仓库脚本重跑，`run_causal_mediation_icm.py` 可逐字节复现全部 12 张表（534 秒，含 1,000 次聚类自助法），`generate_icm_figures.py` 可像素级复现全部 8 张图（2026-12-29 验证）。

## 结果清单

**主要展示项**：Table 1 四库基线；Table 2 第一阶段复苏目标试验（高渗 vs 晶体液、等渗 vs 晶体液、头对头）；Table 3 第二阶段因果中介（各中介与结局的总效应、间接效应、直接效应）；Table 4 中介亚组及 *P*<sub>interaction</sub> 与 BH-FDR *q* 值；Figure 1–5。

**补充表**：S2 第一阶段敏感性套件（稳定 IPTW、单一浓度、固定 24 h 地标、完整复测肌酐、eICU 床旁确认输注）；S3 各库平衡与有效样本量；S4 第二阶段各组分与敏感性；S5 头对头与 NWICU EMAR；S6 安全护栏与工具变量三角验证；S7 第二阶段协变量平衡；S8 工具变量平衡诊断；`master_icm_summary.json`（STROBE 计数、异质性、ATO 校验）。

**ESM 图**：S1 第一阶段分库平衡与敏感性；S2 第二阶段协变量平衡；S3 医院层面工具变量与平衡。

稿件/ESM/投稿信构建器与 Word 三线表构建器未包含在本次发布中；投稿文档中的全部数值均可由 `results/` 经上述脚本复现。

## 数据与代码可用性

代码：本仓库（MIT）。聚合表与图件：已包含。患者级数据：不可再分发——请在完成所需培训与数据使用协议后，从 PhysioNet 获取 MIMIC-IV 3.1、eICU-CRD 2.0、SICdb 1.0.8 与 NWICU 0.1.0，再执行 `bash run_all.sh --full`。

## 引用与许可

引用格式见 `CITATION.cff`，请同时引用论文与本研究仓库。许可为 MIT，详见 `LICENSE`。

英文版见 [`README.md`](README.md)。