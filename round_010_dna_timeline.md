# Round 10 — DNA Evolution Timeline

**Date:** 2026-03-18
**目标：** 展示用户的思维模式随时间的变化 — "你3个月前 vs 现在"
**市场价值：** 最高级别的留存驱动力。用户看到自己在成长，就永远不会离开。

---

## 竞品分析（Round 10 开始前）

**Reflection 2026：**
- "Weekly/Monthly Pattern Analysis" — 本周你的情绪趋势
- 显示"你这周比上周更焦虑"的统计图表
- 关注的是数据波动，不是性格成长

**Life Note：**
- 定位"long-term personal growth"
- 有 history，但没有"你改变了什么"的对比

**关键差异：**
- 竞品：时间序列数据（"这周vs上周"）→ 统计
- Clarity：性格弧线（"你曾经有这个盲点，现在你已经超越了它"）→ 叙事

Reflection 的分析是数据的。Clarity 的进化时间线是故事的。"你3个月前低估了自己的适应能力，现在这个模式已经改变了" — 这是竞品无法做到的。

---

## 做了什么

### 新 DB 表 `dna_snapshots`

```sql
CREATE TABLE IF NOT EXISTS dna_snapshots (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    snapshot    TEXT NOT NULL,  -- JSON of full DNA profile at that moment
    created_at  TEXT NOT NULL
);
```

### 新函数 `save_dna_snapshot(profile: dict) -> None`

**逻辑：**
1. 如果 profile 为空（没有内容），跳过
2. 提取关键字段：blind_spots, decision_style, recurring_tensions, outcome_insights 等
3. 查最近一次快照 — 如果 blind_spots + decision_style + outcome_insights 完全相同，跳过（防止噪音）
4. 否则插入新快照
5. 保留最近 12 个快照（自动清理旧的）

**触发时机：** 在 `analyze_and_update_profile()` 成功更新 DB 后调用。

### 新 API 端点 `GET /api/profile/timeline`

返回最近 8 个快照（最新的在前）：
```json
{
  "snapshots": [
    {
      "blind_spots": ["..."],
      "decision_style": "...",
      "outcome_insights": ["..."],
      "created_at": "2026-03-18T..."
    }
  ]
}
```

### 前端：`loadTimeline()` + `renderTimeline()`

**加载时机：**
- `init()` 启动时加载
- 切换到 DNA 标签页时刷新

**渲染逻辑（< 2 快照 → 隐藏）：**

1. **"Then vs Now" Diff 卡片（绿色渐变背景）：**
   - 取最旧快照 + 最新快照做对比
   - Decision Style 变化：旧（删除线）→ 新
   - "Newly Aware Of"：新增的 blind spots（黄色标签）
   - "Grown Past"：消失的 blind spots（绿色删除线标签）
   - "New Learnings"：新增的 outcome insights（绿色左边框）

2. **时间线条目（最近4条，最新在上）：**
   - 每条：日期 · 当时的核心描述
   - 最新的圆点用 accent 色（蓝色），旧的用灰色

**UI 位置：** DNA 标签页 → profile 内容下方 → `#timelineContent` div

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| `dna_snapshots` 表通过 `init_db()` 创建 | ✅ |
| `save_dna_snapshot({})` 空 profile 不保存 | ✅ |
| `save_dna_snapshot(profile)` 保存第一条快照 | ✅ |
| 相同 profile 重复调用 = 不重复保存 | ✅ |
| 不同 profile 保存新快照 | ✅ |
| `GET /api/profile/timeline` 返回 200 + snapshots | ✅ |
| 前端页面包含 loadTimeline, renderTimeline, timelineContent | ✅ |
| 生产服务器验证：http://101.47.159.90/api/profile/timeline | ✅ |
| systemctl restart clarity 成功 | ✅ |

---

## 价值主张（长期留存机器）

```
第1次使用（今天）:
  Clarity 学到 → "你在做大决策前过度分析细节"
       ↓
3个月后（N次使用后）:
  Clarity 发现 → "你现在已经能在不确定性中行动了"
       ↓
用户在 DNA 标签页看到:
  ┌─────────────────────────────────────────────┐
  │ ◎ 2026-01-15 → 2026-03-18                  │
  │ Decision Style                              │
  │  ~~analytical but paralyzed under stakes~~ │
  │  now decisive even with incomplete info    │
  │ Grown Past                                 │
  │  [over-analyzes before acting]             │
  └─────────────────────────────────────────────┘
```

用户看到这个，会做什么？他们会截图发给朋友 → 病毒增长。
用户看到这个，会删除 Clarity 吗？不可能。

---

## 与竞品的关键差异

| | Reflection | Life Note | Clarity |
|--|------------|-----------|---------|
| 时间维度 | 周/月统计 | 历史记录 | **性格弧线** |
| 变化呈现 | 情绪折线图 | 过去的日记 | **"你已经超越了这个盲点"** |
| 用户感受 | 数据分析 | 回忆 | **个人成长叙事** |
| 截图价值 | 低 | 无 | **高（可分享的成长故事）** |

---

## Clarity 现在的完整护城河（10轮后）

| 功能 | 竞品 | 评估 |
|------|------|------|
| Socratic 对话 | ChatGPT 能做 | 低护城河 |
| Thinking DNA | Mindsera 类似 | 中护城河 |
| 30天后 check-in | **无竞品** | 高护城河 |
| Outcome → DNA 学习 | **无竞品** | 极高护城河 |
| 分享思考过程 | **无竞品** | 中护城河（病毒增长）|
| 4 Lenses | Mindsera AI Minds 类似 | 中护城河 |
| **DNA Evolution Timeline** | **无竞品** | **极高护城河（留存）** |

---

## 下轮（Round 11）候选

1. **Session Search** — 跨会话搜索历史决策（"我之前是怎么想这件事的？"）
2. **真实 Stripe 集成** — 接入真实支付
3. **Weekly Email Digest** — 邮件提醒：未解决决策 + DNA 新发现
4. **Onboarding Flow** — 引导新用户完成第一次"哇时刻"的结构化流程

**推荐下轮：Session Search** — 现在有了 10 轮功能，用户数据量增加，跨会话搜索可以解决"我之前想过这个问题，我想找回来"的高频痛点。
