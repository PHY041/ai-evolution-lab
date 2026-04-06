# Round 8 — 4 Lenses (Multiple Perspectives)

**Date:** 2026-03-18
**目标：** 直接反击 Mindsera 2.0 的 "AI Minds" 功能，但用决策导向的方式做到更好
**市场价值：** 用户在做重要决策时，最需要的是不同视角的挑战，而不是通用的名人金句

---

## 竞品分析（Round 8 开始前）

**Mindsera 2.0 最新功能：**
- "AI Minds" — 让 Marcus Aurelius、著名哲学家/企业家角色评论你的日记
- 自然语言框架搜索
- 长期洞察连接

**问题：** Mindsera 的"Minds"是通用的。让 Marcus Aurelius 评论你的日记，他说的是他的通用哲学，不是针对你的具体决策。

**Clarity 的反击：** 4 Lenses — 每个视角都是从你的实际对话内容中提取的，专门针对你在讨论的具体问题。
- vs Mindsera: "Aristotle would say persevere" (通用)
- vs Clarity: "The Devil's Advocate: 你认为失去稳定收入是最大风险，但你在 5 年中从未验证过任何人是否愿意为这个 SaaS 付钱" (具体)

---

## 做了什么

### 后端：新端点 `/api/sessions/{sid}/perspectives`

```python
@app.post("/api/sessions/{sid}/perspectives")
async def get_perspectives(sid: str):
```

**流程：**
1. 取最后 12 条消息（不是全部，控制 token）
2. 一次 Gemini 调用（`thinking_budget=0`，非流式）
3. 要求返回严格 JSON：`{stoic, devil, entrepreneur, analyst}`
4. 用 `re.search(r'\{[\s\S]+\}', raw)` 健壮地提取 JSON

**4 个视角：**
| 视角 | 关注点 |
|------|--------|
| ⚖ The Stoic | 什么是可控的？什么需要接受？ |
| ☠ Devil's Advocate | 反对当前思路的最强论点？隐藏风险？ |
| 🚀 The Entrepreneur | 最快速低成本的验证实验是什么？ |
| 📊 The Analyst | 最关键的缺失数据/证据是什么？ |

**实际输出示例（真实 Gemini 回复）：**
```json
{
  "stoic": "用户对失去稳定收入的恐惧是决定辞职后无法控制的外部因素；他们应该专注于他们能控制的事情——验证和开发 SaaS 想法。",
  "devil": "最强反对论点是：仅凭'感觉卡住'和'有个想法'不足以放弃 5 年积累的资历和稳定收入，尤其是没有任何市场验证的情况下。",
  "entrepreneur": "最快低成本的测试：创建一个描述 SaaS 想法的简单 landing page，投放少量精准流量，收集邮件或预购来验证市场需求。",
  "analyst": "最关键的缺失数据：潜在客户的客观证据——他们是否有这个痛点、现在用什么解决，以及愿意为这个 SaaS 付多少钱。"
}
```

### 前端改动

**"◈ Lenses" 按钮（map panel header）：**
- 与 Share/Export 并排
- 有 AI 回复后才显示
- 新会话时隐藏

**4 Lenses 展示（map body 新区域）：**
- 加载时：`"◈ Generating 4 lenses…"` loading 提示
- 完成后：2×2 card grid（每个 lens 一张卡片）
- 每个卡片：彩色 label + 具体内容
- 存在于 map body 底部（与 Thinking Map 区分）

**色彩系统：**
- ⚖ Stoic：蓝色（冷静、接受）
- ☠ Devil：红色（挑战、风险）
- 🚀 Entrepreneur：绿色（行动、生长）
- 📊 Analyst：琥珀（数据、分析）

### 新增 import

```python
import re  # 健壮 JSON 提取
```

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| `POST /api/sessions/{sid}/perspectives` 返回 200 | ✅ |
| 无 AI 回复的 session 返回 400 | ✅ |
| 不存在的 session 返回 404 | ✅ |
| 实际 Gemini 回复质量（决策具体性）| ✅ |
| 前端 lensesBtn 显示/隐藏逻辑 | ✅ |
| 生产服务器验证：http://101.47.159.90/ | ✅ |

---

## 竞争优势分析

**Clarity 4 Lenses vs Mindsera AI Minds：**

| | Mindsera AI Minds | Clarity 4 Lenses |
|--|-------------------|-----------------|
| 内容来源 | 历史人物的通用哲学 | 你的具体对话内容 |
| 相关性 | 低（通用建议） | 高（对话定制） |
| 决策价值 | 装饰性（感觉有深度） | 实用性（挑战盲点） |
| 使用场景 | 日记 | 决策 |

**关键差异：** Clarity 的 4 Lenses 是从对话中*生长出来*的，不是套用预设框架。每次看到的 "Devil's Advocate" 都是不同的，都是针对你的问题的。

---

## 下轮（Round 9）候选

1. **Outcome → DNA 回流** — check-in 结果更新 DNA profile，让 profile 随时间变得更准确
2. **真实 Stripe 集成** — 接入真实支付（需要 HTTPS 或 Stripe 的 redirect 模式）
3. **Session Search** — 跨会话搜索历史决策（长期用户痛点）
4. **Weekly Digest email** — 每周发邮件：你的 3 个未解决决策 + DNA 新发现

**推荐下轮：Outcome → DNA 回流** — 用户用了 8 轮功能，但 DNA profile 还是单向的（只从对话中学，不从结果中学）。加上这个，Clarity 的 irreplaceability 会再上一个台阶。
