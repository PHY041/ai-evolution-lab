# Round 9 — Outcome → DNA Feedback Loop

**Date:** 2026-03-18
**目标：** 让 Clarity 的记忆从决策结果中学习 — 不只从对话，也从"发生了什么"
**市场价值：** 最高级别的 irreplaceability。用户用得越久，DNA 越准确，回到其他工具的代价越高。

---

## 竞品分析（Round 9 开始前）

**Mindsera 2026 状态：**
- 50+ 认知框架（CBT、焦虑、过度思考、决策等）
- 正在向"帮你把日记变成决策"的方向靠近
- 仍然无 outcome tracking — 不知道用户的决策最终结果

**Rosebud 2026 状态：**
- Intention setting + 提醒 + 年度追踪
- 有时间维度，但没有"决策结果"循环

**关键结论：** 没有任何竞品会在你做了决策 30 天后问"结果怎么样？" 而且用结果来更新对你的理解。这是 Clarity 的专有护城河。

**本轮强化护城河：** 现在不只是问结果，而是从结果中学习，并把学习写回 DNA。

---

## 做了什么

### 新函数 `update_dna_from_outcome()`

```python
async def update_dna_from_outcome(decision: str, outcome: str, insight: str) -> None:
```

**流程：**
1. 获取现有 DNA profile（已知决策风格、盲点等）
2. Gemini 分析：这个结果揭示了什么新的决策模式？
3. 提取 1-2 条具体洞察（≤18 词，具体不通用）
4. 追加到 `outcome_insights` 列表（保留最近 8 条）
5. 更新 `thinking_profile` 表

**提示词核心原则：**
- "Be concrete and specific to this person, not generic"
- Focus on patterns, not judgments
- 如果结果无法揭示新模式，返回 `[]`

**实际输出示例（relocate to Singapore）：**
```json
[
  "Overestimates difficulty of adapting to new environments",
  "Underestimates own resilience when making big decisions"
]
```

### 数据库

`migrate_db()` 新增：
```sql
ALTER TABLE thinking_profile ADD COLUMN outcome_insights TEXT DEFAULT '[]'
```

### `get_profile()` 更新

新增 `outcome_insights` 字段到 profile dict。

### `profile_context_snippet()` 更新

注入到系统 prompt：
```
- What their past decisions revealed: [insight1]; [insight2]
```

Clarity 在下次对话时，会知道这个人"在大决策面前低估了自己的适应能力"，从而提出更准确的问题。

### `respond_to_followup()` 更新

```python
# 生成 insight 后，后台触发 DNA 更新
asyncio.create_task(update_dna_from_outcome(decision, outcome, insight))
```

用 `create_task` 确保：
- 不阻塞 HTTP 响应
- 不影响 insight 生成时间
- 即使失败也不影响主流程

### 前端改动

**DNA 标签页 — 新增 "Outcome Learnings" 区块：**
```javascript
if (p.outcome_insights?.length) {
  html += '<div class="profile-section">...'
  // 绿色左边框 + "◎" 符号区分来源
}
```

**DNA Banner（新会话时）— 增加 outcome insights 一行：**
```javascript
if (profile.outcome_insights?.length)
  lines.push(`Past outcomes show: <strong>${last insight}</strong>`);
```

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| migrate_db() 添加 outcome_insights 列 | ✅ |
| get_profile() 返回 outcome_insights key | ✅ |
| POST /api/followups/{fid}/respond 触发 DNA 更新 | ✅ |
| Gemini 提取具体 outcome insight | ✅ |
| insight 写入 thinking_profile.outcome_insights | ✅ |
| GET /api/profile 返回 outcome_insights | ✅ |
| profile_context_snippet 注入 outcome insights | ✅ |
| 生产服务器验证 | ✅ |

---

## 价值主张（完整闭环）

```
第1次使用: 帮你想清楚一个决策
     ↓
30天后: Clarity 问"发生了什么？"
     ↓
你回答: "我去了，比想象中容易多了"
     ↓
Clarity 学习: "这个人低估了自己的适应能力"
     ↓
下次: Clarity 在面对类似决策时问 "你上次也这么担心，结果发现适应很快 — 这次有什么不同？"
```

这就是任何 AI 助手都无法复制的东西：**有记忆的、随时间成长的思考伙伴。**

---

## Clarity 现在的完整护城河

| 功能 | 竞品 | 评估 |
|------|------|------|
| Socratic 对话 | ChatGPT 也能做 | 低护城河 |
| Thinking DNA | Mindsera 有类似 | 中护城河 |
| 30天后 check-in | **无竞品** | 高护城河 |
| Outcome → DNA 学习 | **无竞品** | 极高护城河 |
| 分享思考过程 | **无竞品** | 中护城河（病毒增长） |
| 4 Lenses | Mindsera AI Minds 类似 | 中护城河 |

**核心发现：** Clarity 的护城河是时间。用户用了 6 个月后，Clarity 知道：
1. 他们在什么类型的决策上过度谨慎
2. 他们的哪些担忧最终是多余的
3. 他们什么时候做的决策事后看来最准确

这是完全无法迁移的数据。

---

## 下轮（Round 10）候选

1. **Session Search** — 跨会话搜索历史决策（"我之前是怎么想这件事的？"）
2. **DNA Evolution Timeline** — 展示 DNA profile 随时间的变化（"你3个月前的盲点是X，现在已经改变了"）
3. **真实 Stripe 集成** — 接入真实支付
4. **Weekly Email Digest** — 每周邮件：未解决决策 + DNA 新发现

**推荐下轮：DNA Evolution Timeline** — Clarity 现在有 outcome_insights 了，可以展示"这是你3个月前，这是现在"的对比。比任何竞品都更能让用户感受到自己在成长，极高留存价值。
