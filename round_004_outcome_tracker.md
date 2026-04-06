# Round 4 — Decision Outcome Tracker

**Date:** 2026-03-18
**目标：** 让 Clarity 成为第一个追踪决策结果的思考工具
**市场价值：** 无竞品有此功能 — 数据壁垒 + 用户粘性的双重护城河

---

## 竞品分析（Round 4 开始前）

| 竞品 | 定位 | 有 Outcome Tracking？ |
|------|------|----------------------|
| Mindsera | AI 日记 + 情绪洞察 | ❌ |
| Rosebud | 情绪日记 + 模式识别 | ❌ |
| Reflection.app | AI 引导日记 | ❌ |
| Clarity v0.3 | 决策前思考工具 | ❌（本轮解决）|

**结论：所有竞品都是"当下快照"，没有时间维度上的决策结果追踪。**

Lenny 框架验证：用户在 Clarity 上的 Investment（Nir Eyal Hook Cycle）= 思考历史 + 决策结果。用得越久，留存价值越高。没有竞品在做这件事。

---

## 做了什么

### 数据层
新增 `decision_followups` 表：
```sql
CREATE TABLE decision_followups (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id      TEXT REFERENCES sessions(id),
    decision        TEXT NOT NULL,       -- Gemini 提取的决策摘要
    followup_date   TEXT NOT NULL,       -- 创建后 30 天
    status          TEXT DEFAULT 'pending',
    outcome         TEXT DEFAULT '',     -- 用户填写的结果
    insight         TEXT DEFAULT '',     -- Gemini 生成的反思洞察
    created_at      TEXT NOT NULL,
    updated_at      TEXT DEFAULT ''
);
```

### 后台决策检测
`detect_and_schedule_followup(session_id)` — 每次 AI 回复后自动触发：
- 等待 4 秒（不阻塞主流程）
- 去重检查（每个 session 只建一个 followup）
- Gemini 分析对话：是否在讨论具体决策？
- 若是，提取一句话决策摘要，写入 DB，设置 30 天后 check-in
- 使用 `thinking_budget=0` 避免 Gemini 2.5 Flash 思考 token 消耗（关键 bug fix）

### 结果洞察生成
`generate_outcome_insight(decision, outcome, profile, days)` — 用户填写结果后触发：
- 结合决策、结果、用户 DNA profile
- 生成 2-3 句个性化分析（不是通用建议）
- 同样使用 `thinking_budget=0`

### 3 个新 API 端点
- `GET /api/followups` — 列出所有 follow-ups（JOIN session title）
- `POST /api/followups/{id}/respond` — 保存结果 + 生成洞察
- 现有 `DELETE /api/sessions/{sid}` 扩展 — 同时清理 followups

### UI 重构
- 3 标签侧边栏：Sessions | My DNA | **Check-ins**
- Check-ins 标签：待处理时显示红色数字 badge
- 每个 check-in 卡片：决策文字 + 到期日期（overdue/upcoming/ready 状态色）
- 点击"How did it go?"展开文本框，提交后显示 Clarity 的反思洞察

---

## Debug 记录

1. **Bug**: Gemini 2.5 Flash 洞察文本截断（"This outcome suggests the individual made"）
   - **Root cause**: `max_output_tokens=180` 被 CoT thinking tokens 消耗完，没有剩余 budget 给实际输出
   - **Fix**: 在所有非流式 Gemini 调用中加 `thinking_config=types.ThinkingConfig(thinking_budget=0)`
   - **学习**: 2.5 Flash 默认开启思考，short output 调用必须显式关闭

2. **Bug**: `resp.text` 有时为 None
   - **Fix**: fallback 到 `resp.candidates[].content.parts[].text` 手动拼接

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| 会话后自动检测决策 | ✅ 7秒内创建 followup |
| GET /api/followups | ✅ 返回 decision + session_title |
| POST /api/followups/1/respond | ✅ 保存 outcome + 生成完整洞察 |
| 去重：同 session 不重复创建 followup | ✅ |
| UI：Check-ins 标签 + badge | ✅ |
| UI：表单展开/提交/洞察显示 | ✅ |
| thinking_budget=0 修复截断 | ✅ |

---

## 价值主张（用产品语言）

> "30 days later, Clarity asks: You were deciding [X]. What happened?"

这是 Clarity 区别于所有竞品的核心时刻：
- **第一次使用**：帮你想清楚一个决策
- **30 天后**：闭合循环，反思结果
- **积累之后**：你的 DNA profile 包含了"你做决策的方式 + 这些决策的实际结果"

没有任何工具在做这件事。这就是 irreplaceability。

---

## 下轮（Round 5）

**推荐：公网部署** — 把 Clarity 部署到 101.47.159.90，发给真实用户测试。
没有真实用户的反馈，以上所有功能都只是假设。
