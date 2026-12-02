# 评测 v2 审阅

**本次候选共 113 题。** 其中 87 道评价研究回答，26 道检验报告审计工具。新增的 69 题由 22 组反事实研究题与 3 份综合备忘录组成。这里按研究技能的真实工作流组织题目，每组三题检查其中一个高风险子任务。多角色技能在此测最终研究结论和证据合并，完整的并行调度、在线检索和整篇生成另需端到端试验。

| 题型 | 数量 | 当前可核对的结果 |
|---|---:|---|
| 报告审计判定 | 26 | 开发14/14、最终验证12/12，验证集误放由7降为0 |
| 历史报告定向问题 | 12 | 6份历史报告单评回放，9/12通过 |
| v1 跨任务迁移 | 6 | 有材料卡及四维锚点，独立模型作答待测 |
| v2 关键事实及干扰对照 | 66 | 22项技能各三道，按题族分开发33题、验证33题；数值金标及评分行为已复算 |
| v2 综合研究备忘录 | 3 | 在现有报告中回放，2/3通过。腾讯遗漏归母口径必答项，京东健康、泡泡玛特通过 |

综合备忘录复用了前述六家公司中的三家，两项历史成绩的分母有交叠。另有14份带理由的评分员校准答案，不计入题目数。

### 先看量表能否区分好坏

[评分手册](RUBRICS.md) · [14份校准答案与逐项引文](calibration.json) · [可复算成绩](../results/v2-calibration.json) · [三份综合备忘录和原文评分](dossiers.json)

| 同样的14份构造答卷 | 合理答案通过 | 问题答案被拦 | 问题答案误放 |
|---|---:|---:|---:|
| 只看事实标签、关键数及格式 | 8/8 | 1/6 | 5/6 |
| 再用八项原文锚点、必答项和硬伤复核 | 8/8 | 6/6 | 0/6 |

8份合理回答中，有换算单位、不同投资态度、刚好6/8的边界答案。6份问题回答中，有数字正确而标题夸大、正确算出退出分配后又重复分配、断言合同是涨幅的唯一原因以及凭空声称查过十年报表等失误。校准中的因果错误具体为把收盘前披露的合同断言为涨幅的唯一起因；另有一道把截止时未知的金额填成零。上述结果用于验证评分逻辑和事先设计的答卷能否对上；真实双评一致性和跨模型能力仍待盲测。

另做两种可预测行为的对抗复跑。两种答题器都得 **44/66**：总分掩盖了相反的缺陷。

| 构造答题策略 | 关键事实变动后两题均对 | 加入干扰后两题均对 | 同组三题均对 |
|---|---:|---:|---:|
| 始终沿用原结论 | 0/22 | 22/22 | 0/22 |
| 能跟随关键事实，但也被无关信息带偏 | 22/22 | 0/22 | 0/22 |

这些是由已知行为构造的评分器测试。尚未用独立模型在66题上新生成答卷，因此不提供模型通过率。

## 覆盖表

| 规范工作流 | 所测任务 | 题族分组 |
|---|---|---|
| [bottleneck-hunter](families/bottleneck-hunter.json) | 良率与瓶颈迁移 | 公开验证 |
| [deep-company-series](families/deep-company-series.json) | 订阅收入与现金到账 | 开发 |
| [dyp-ask](families/dyp-ask.json) | 能力圈与引语归属 | 公开验证 |
| [earnings-review](families/earnings-review.json) | 现金流期间与退货准备 | 开发 |
| [earnings-team](families/earnings-team.json) | 独立信源与团队共识 | 开发 |
| [era-alpha](families/era-alpha.json) | 加速器的单位经济性 | 公开验证 |
| [financial-data](families/financial-data.json) | 双重上市与存托凭证 | 开发 |
| [income-investment](families/income-investment.json) | 可持续分红的现金覆盖 | 开发 |
| [industry-funnel](families/industry-funnel.json) | 漏斗筛选与缺失观测 | 公开验证 |
| [industry-research](families/industry-research.json) | 产业链去重与市场份额 | 公开验证 |
| [investment-checklist](families/investment-checklist.json) | 治理红线与证据等级 | 开发 |
| [investment-research-lite](families/investment-research-lite.json) | 稳态现金流与终值 | 开发 |
| [investment-research](families/investment-research.json) | 资本开支和股权现金流 | 公开验证 |
| [investment-team](families/investment-team.json) | 四视角综合与重复计价 | 公开验证 |
| [management-deep-dive](families/management-deep-dive.json) | 管理层承诺与改口径 | 开发 |
| [news-pulse](families/news-pulse.json) | 公告时间与新闻归因 | 公开验证 |
| [portfolio-review](families/portfolio-review.json) | 组合穿透与对冲 | 公开验证 |
| [private-company-research](families/private-company-research.json) | 清算优先权与分配瀑布 | 公开验证 |
| [quality-screen](families/quality-screen.json) | ROIC的分子口径 | 开发 |
| [thesis-drift](families/thesis-drift.json) | 留存阈值与用户群 | 开发 |
| [thesis-tracker](families/thesis-tracker.json) | 事前触发规则的边界 | 开发 |
| [wechat-article](families/wechat-article.json) | 可发表的新闻标题 | 公开验证 |

## 复现和交付新答卷

```bash
python3 evals/paired/calibrate.py
python3 evals/paired/run.py score --split dossiers --output /tmp/dossier-scores.json
python3 evals/paired/run.py export --split validation --output /tmp/paired.jsonl
python3 evals/collect_answers.py --input /tmp/paired.jsonl --output-dir /tmp/answers --model MODEL -- /absolute/path/to/model-adapter
python3 evals/paired/run.py score --split validation --answers-dir /tmp/answers --output /tmp/objective.json
python3 evals/paired/run.py review-template --split validation --answers-dir /tmp/answers --output /tmp/review.json
# 由评审按手册填好独立标注，再计算研究通过数。
python3 evals/paired/run.py score --split validation --answers-dir /tmp/answers --reviews /tmp/review.json --output /tmp/graded.json
python3 evals/paired/agreement.py --split validation --answers-dir /tmp/answers --reviews /tmp/rater-A.json /tmp/rater-B.json --output /tmp/agreement.json
```

答题进程只接收导出的 JSONL，在不挂载金标的独立环境运行。导出按匿名题号排序，不传家族角色、金标或评分锚点。两组模型作答使用同一套提示、工具、轮数和时限。对照题收集器将模型的单个 JSON 对象原样存入 ID.md，缺文件或非 JSON 记为该题失败，固定分母。只做客观核验时，整体研究质量字段 `editorial_passed` 为 null。评分命令成功表示生成了计分报告；应用回归门槛的 CI 使用校准检查、测试与审计命令。综合题使用 `--split dossiers` 导出自然语言提示、收集 Markdown 文本、创建模板，再提供 `--answers-dir` 和填好的 `--reviews`。省略两者时重放三份归档原文。

本版评分器、材料和金标随仓库公开。后续升级需要新增未见材料，保存实际生成原文及每次试验的模型版本。同一题族内观察相关，不应把66道题当成66个独立业务问题。
