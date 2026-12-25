# Offer Compass

Offer Compass 是一个“证据约束型”求职 Agent：从公开来源发现岗位，核对简历证据，判断岗位是否值得投，追问会改变判断的关键信息，生成可逐条审核的定制简历，并在人类确认边界内准备投递和比较 Offer。

当前版本为 **Agent V5.9**。新增逐项经历证据核对、原始输出与校验留痕、缓存及失败记录，以及带人工确认步骤的对照评测。保留岗位发现、初筛、申请包、简历审阅和 Offer 比较。

## V5.9 更新

- 修复未设置偏好时重复加分的问题。关键要求缺少具体经历时，初筛保留缺口。
- 在 Agent 工作台选择岗位，核对本次要求与经历，使用规则或显式确认后的模型核对。每项输出状态、引用行号、原文和待确认信息。
- 检查引用范围、逐字原文、否定、技能提及和新增数字、工具及职责。模型的语义关联还需人工核对。
- 每次核对保存输入范围、Prompt/Schema 指纹、原始响应、校验结果、用量与失败。缓存命中避免重复请求，刷新后可读取历史。
- 新增 24 条候选参考，分为 12 条开发、12 条验收候选，按岗位来源隔离。参考答案待项目负责人确认，当前不公布语义效果分数。

说明及验收见 [V5.9 证据匹配与评测](V5.9-证据匹配与评测.md)。本地打开 [候选参考核对页](evals/v59/review.html)，或在 GitHub 阅读[逐条核对表](evals/v59/review.md)。

## Agent 能力

- 本地 SQLite 档案、JD 分析和投递记录
- 技能熟练度与经历证据分层
- JD 多维匹配、缺口清单与投递判断
- 严格基于已知事实的简历改写，不虚构经历或数据
- Word / PDF 原件关联、逐条采纳或保留原文
- Word 原格式导出，优先使用本机 Word 生成高保真 PDF 预览
- PDF 限制修改模式与版式风险防护
- 持久化 Agent Run、状态机和工具调用轨迹
- 历史 Run 列表、刷新恢复和轨迹详情
- 自动识别 Greenhouse 与字节跳动校园招聘公开来源，按偏好筛选、去重并保存
- 全岗位免费本地初筛：偏好、JD 完整度与经历证据共同评分
- 仅对入围岗位进行可选模型深度评分，支持岗位上限、Token 预算和指纹缓存
- 岗位 → 证据 Agent → 关键追问 → 已校验简历 → 申请包的持久化流程
- 投递记录与手动状态管理；后端为申请包保留阶段事件历史
- Offer 天平：从多份 Offer 中选择任意两份，按薪资、城市、生活成本、成长空间、稳定性和个人兴趣的用户权重透明比较
- 不接触密码、验证码和最终提交的安全填写计划
- OpenAI / 阿里云百炼（Model Studio）模型配置、连通测试与实际 Token 用量展示
- 自动适配 OpenAI 与阿里云 Responses 结构化输出格式；Qwen 岗位评分关闭高成本深度思考
- V4.5 证据回归与 V5.8 来源识别、模型边界、排序、缓存和行动安全冻结评测

## 当前架构

```text
Greenhouse / 字节公开岗位 → 自动识别 → jobs.py → SQLite 岗位库
                         ↓
          scoring.py 本地初筛（0 Token）
                         ↓
    入围岗位 → OpenAI / 阿里云模型深度评分（预算＋缓存）
                         ↓
Offer Compass Agent 工作台 → ApplicationGraph
                         ↓
              V4.5 Evidence Agent Runtime
                         ↓
         关键追问 / 已校验简历补丁 / 申请包
                         ↓
           人工审阅 → 安全填写计划 → 用户提交
                         ↓
              手动状态记录 → Offer 天平 → 用户决策
```

V5 没有为了框架而强行引入 LangChain/LangGraph。流程以显式节点、持久化状态和确定性 Python 工具实现；这保留了 V4.5 的证据与事实校验边界，也方便未来替换编排框架。

V5 模块位于 `offer_compass_v5/`：

- `orchestrator.py`：可暂停、可恢复的申请流程图
- `jobs.py`：可信来源岗位发现与去重
- `model_provider.py`：模型供应商、地址白名单、连通测试和统一调用
- `scoring.py`：本地初筛、模型深度评分、Token 预算和指纹缓存
- `applications.py`：岗位级申请包和阶段历史
- `browser.py`：只生成映射、不执行提交的填写计划
- `security.py`：提示注入拦截与敏感数据遮盖
- `store.py`：有序数据库迁移
- `schemas.py`：API 输入边界

完整设计见 `Agent V5.0-V5.5 架构与边界.md`、`岗位两层评分 Prompt V5.6.md` 和 `Agent V5.8 模型与岗位来源.md`。

## V4.5 兼容层

当前工具：

- `get_candidate_profile`
- `parse_job_description`
- `retrieve_resume_evidence`
- `assess_job_fit`
- `create_clarifying_question`
- `record_candidate_clarification`
- `generate_resume_patches`
- `verify_resume_patches`

当前状态：`jd_received` → `evidence_retrieval` → `clarification_required` / `fit_assessed` → `rewrite_generated` → `ready_for_review` / `verification_failed`。

详细设计见 `Agent V4.3 安全改写与证据协议.md`。

## 固定回归与语义评测

| 检查 | 范围与结果 |
|---|---|
| 工程测试 | 36 项通过，包括真实 HTTP 接口和并发缓存检查 |
| V4.5 证据兼容回归 | 12/12 固定用例通过，见 [报告](evals/results/v4.5-baseline.md) |
| V5 来源、缓存与行动安全回归 | 13/13 固定用例通过，见 [当前报告](evals/results/v5.9-baseline.md) |
| V5.9 开发集规则诊断 | 12 条全部完成，参考待确认，效果指标保持空值 |
| V5.9 模型语义对照 | 待参考确认与模型调用授权后执行 |

用例与边界见 [V5.9 验证记录](evals/results/v5.9-verification.md)。固定回归用于检查已知行为，模型缓存等场景使用模拟响应。语义对照会单独记录真实模型、数据版本和失败项。

V5.8 另有来源自动识别、模型地址白名单、岗位去重、免费初筛、深度评分缓存、Graph 暂停、申请包、表单权限、网页提示注入和 PII 遮盖评测。两组评测都会在 CI 中执行。

Offer 天平当前采用透明、确定性的加权规则，尚未建立独立的冻结评测集；它是辅助用户比较的决策工具，不替用户作出最终选择。

## 本地启动

需要 Windows 和 Python 3.7+。Word 高保真预览需要安装 Microsoft Word 及 `pywin32`；不可用时会自动回退到网页近似预览。

```powershell
python offer_compass_server.py --port 8765 --open
```

或双击 `启动 Offer Compass.cmd`。

如需使用阿里云百炼模型，双击 `启动 Offer Compass - 阿里云模型.cmd`。首次输入的兼容模式 Base URL、模型名和 API Key 会在连接测试成功后，使用 Windows DPAPI 加密到本机 `data/model-credentials.bin`，只允许当前 Windows 用户解密；不会写入数据库、浏览器或 Git。后续启动直接复用，不再重复输入，也不会自动跳转外部浏览器。如需替换业务空间、Base URL 或 Key，双击 `重新配置 Offer Compass - 阿里云模型.cmd`。没有配置模型时，免费本地初筛仍然可用；只有点击“深度评分入围岗位”才会调用所配置的模型并产生模型侧 Token 用量。

访问 <http://127.0.0.1:8765/>。用户档案默认保存在本地 `data/offer-compass.sqlite3`，不纳入 Git。

## 测试

```powershell
python -m unittest -v test_agent_runtime.py test_v5_platform.py test_evidence_matching.py test_matching_http.py
python evaluate_agent.py
python evaluate_v5.py
python evaluate_matching.py --protocol-check
node .offer-review-qa.cjs
```

测试覆盖 Agent 状态恢复、工具轨迹、证据引用、安全改写、Word / PDF 预览、逐条审阅、文件导出和数据库恢复。

岗位抓取目前支持 Greenhouse 企业公开招聘页和字节跳动校园招聘公开页；登录、验证码和最终投递不由 Agent 代替用户完成。投递状态目前由用户手动更新，尚未自动同步招聘网站或邮箱，也没有自动提醒。隐私遮盖覆盖常见手机号、邮箱和令牌样式，不等同于完整的数据防泄漏系统。

## Prompt 工程

- `Offer Compass 工程 Prompt（MVP）.md`：产品流程、状态与实现边界
- `简历修改 Agent Prompt V3.md`：证据约束、改写边界与审核逻辑
- `简历修改 Agent Prompt V4.3.md`：工具调用、证据分级、结构化补丁和独立校验协议
- `Agent V4.5 运行历史与评测.md`：任务恢复、轨迹界面、评测指标与基线边界
- `Agent V5.0-V5.5 架构与边界.md`：岗位发现、申请包、浏览器协助、安全与兼容策略
- `求职申请 Agent Prompt V5.5.md`：跨搜岗、判断、改写、填写和人工审批的统一 Prompt 边界
- `岗位两层评分 Prompt V5.6.md`：免费初筛、付费深评、Token 预算、缓存与证据边界
- `Agent V5.8 模型与岗位来源.md`：模型选择、连通测试、来源自动识别与失败边界

## 隐私

不要将真实简历、联系方式、头像、本地数据库或 API Key 提交到公开仓库。

