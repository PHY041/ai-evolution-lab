# Round 32 — Decision Streak Counter

**Date:** 2026-03-19
**竞品触发：** Mindsera、Stoic、Reflectly 全部主打 streak tracking — 2026 年 AI 工具习惯化标配
**Clarity 的回应：** 不是普通的"打卡"，是 Decision Streak — 你在思考决策的连续天数
**核心原则：** 损失厌恶 × 习惯形成 = 最强留存机制

---

## 竞品对比

| 产品 | Streak 实现 |
|------|------------|
| Duolingo | 语言学习天数，主界面始终可见，断了会主动提醒 |
| Stoic | 反思打卡 + badge 奖励 |
| Mindsera | 情绪日记连续天数 |
| **Clarity** | **决策思考连续天数** — 更有意义，针对高价值用户 |

---

## 技术实现

### 后端：`GET /api/streak`

```python
@app.get("/api/streak")
async def get_streak():
    # 取最近 60 个唯一使用日期，倒序
    rows = conn.execute(
        "SELECT DISTINCT DATE(created_at) as day FROM sessions ORDER BY day DESC LIMIT 60"
    )

    # 如果最近一天不是今天或昨天 → 连续中断，返回 0
    if last_day < yesterday: return {"streak": 0, "best": 0}

    # 从最新开始往前数连续天数
    streak = 1
    for i in 1..len(days):
        if (days[i-1] - days[i]) == 1 day: streak += 1
        else: break

    # 同时计算历史最佳
    return {"streak": N, "best": M}
```

### CSS：`.streak-badge`

```css
.streak-badge{display:none;align-items:center;gap:3px;font-size:12px;
  font-weight:700;color:var(--amber);padding:3px 9px;
  border:1.5px solid rgba(245,158,11,.28);border-radius:20px}
.streak-badge.active{display:flex}        /* 仅 streak > 0 时显示 */
.streak-badge.hot{animation:streakPulse 2.5s ease infinite}  /* ≥7 天 */
@keyframes streakPulse{0%,100%{box-shadow:none}60%{box-shadow:0 0 0 5px rgba(245,158,11,.0)}}
```

### HTML 位置：header，theme 按钮和 usage badge 之间

```
[◇ Clarity] [⌘K] [◈ Weekly Review] [☾] [🔥 7] [3/5 free]
```

### JS：`loadStreak()` + `renderStreak(d)`

- `d.streak < 1` → badge 隐藏（不吓到新用户）
- `d.streak >= 7` → `hot` class → 脉冲光圈
- Hover tooltip：`"7-day thinking streak · Personal best!"`
- 触发：`init()` + 每次新建会话后

---

## 心理机制

```
用户看到 🔥 5
     ↓
"我连续 5 天在做决策思考了"
     ↓
"今天也要进来一次，不能断"
     ↓
习惯形成 → 日均 DAU↑ → 付费意愿↑（习惯性工具比非习惯性工具贵 3x）
```

**7 天触发脉冲动画** — Duolingo 在 7 天时会特别庆祝。我们用视觉动画给用户即时正向反馈。

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| Python 语法检查 | ✅ |
| rsync 部署 | ✅ |
| systemctl restart → active | ✅ |
| 0 sessions → badge 不显示 | ✅ |
| 连续中断（最近天不是今天/昨天）→ streak=0 | ✅ |
| streak ≥ 7 → hot 动画 | ✅ |

---

## 下轮（Round 33）候选

1. **真实 Stripe 集成** — Revenue 里程碑（每轮第一候选）
2. **Streak 中断提醒** — 昨天有会话但今天还没用 → 橙色 badge 提示
3. **PWA manifest** — 添加到主屏幕
4. **Session Tagging** — AI 自动给会话分类
