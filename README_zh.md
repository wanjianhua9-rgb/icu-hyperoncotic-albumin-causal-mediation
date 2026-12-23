# Concentration-Specific Effects and Causal Mediation of Hyperoncotic Albumin in Critically Ill Adults

本仓库包含投稿 *Critical Care* 论文的完整可复现代码、汇总结果表（去标识化聚合统计，不含患者个体原始数据）以及顶刊新罗马大字号矢量图与图形摘要。

## 研究简介
N = 171,498 admissions across MIMIC-IV, eICU-CRD, SICdb, and NWICU EMAR. Phase 1 early resuscitation TTE (N = 118,737) and Phase 2 sequential target-trial mediation (25,318 trials) decomposing MAKE30 harm (+8.33 pp; IDE +7.70 pp [92.5%]).

## 目录说明
- `scripts/`：多中心数据库提取、因果推断/建模及顶刊图表生成脚本（已全部去本地绝对路径，通过环境变量 `ICU_DATA_ROOT` 便携配置）。
- `results/`：论文正文与补充材料汇总结果表（CSV/JSON）。
- `figures/`：全部 300 DPI Times New Roman 顶刊矢量 PDF 图表及 16:9 插画版图形摘要（JPG/PDF）。
