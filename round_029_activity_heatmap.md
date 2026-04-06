# Round 29 — Decision Activity Heatmap

**Date:** 2026-03-19
**竞品触发：** Reflection.app 新推出"Pattern Recognition across entries" — 模仿 Clarity 核心
**Clarity 的回应：** 不只是识别模式，而是让用户**看到自己的思考历史** — 不可复制的数据资产感
**主题：** 护城河强化 — 数据积累可视化

---

## 核心设计理由

**GitHub 的 contribution graph 是最强的留存工具之一：**
- 用户看到绿色方格的积累 → 不舍得中断 → 继续使用
- Clarity 的热力图 = "你在这里思考了这么多" → 付费保护数据动机↑

**无竞品有此功能：**
- Mindsera/Rosebud：无历史活跃度可视化
- Reflection.app：有模式识别，但无时间轴活跃图
- ChatGPT：完全无

---

## 改动内容

### 后端：`GET /api/activity`

```python
@app.get("/api/activity")
async def get_activity():
    cutoff = (datetime.utcnow() - timedelta(days=91)).date().isoformat()
    with get_db() as conn:
        rows = conn.execute(
            "SELECT DATE(created_at) as day, COUNT(*) as cnt FROM sessions "
            "WHERE created_at >= ? GROUP BY day",
            (cutoff,)
        ).fetchall()
    return {"days": {row["day"]: row["cnt"] for row in rows}}
```

### CSS — Activity 热力图组件

```css
.activity-grid{
  display:grid;
  grid-template-rows:repeat(7,10px);
  grid-auto-flow:column;          /* 周为列，星期为行 */
  grid-auto-columns:10px;
  gap:2px
}
/* 4 级颜色深度（0 → 浅蓝 → 中蓝 → 深蓝 → 全蓝） */
.activity-cell.l1{background:rgba(37,99,235,.22)}
.activity-cell.l2{background:rgba(37,99,235,.48)}
.activity-cell.l3{background:rgba(37,99,235,.74)}
.activity-cell.l4{background:var(--accent)}
.activity-cell.future{opacity:.07}   /* 未来日期淡化 */
```

### JS — `loadActivity()` + `renderActivity(days)`

**算法：**
```
startDate = 今天 - today.getDay() - 12*7  (上一轮的 Sunday，12 周前)
for week 0..12:
  for dayOfWeek 0..6:
    date = startDate + week*7 + dayOfWeek
    → CSS class based on count(date)
```

- `grid-auto-flow:column` 让每列对应一周（CSS grid 自动按列填充）
- Hover title：`"2026-03-15: 2 sessions"`
- 底部统计：`"14 active days · 23 sessions in 13 weeks"`

### HTML

DNA 面板顶部新增 `#activityContent` div，在 DNA profile 内容之上

---

## 视觉效果

```
◈ DECISION ACTIVITY

Sun  □ □ □ ▪ □ □ □ □ □ □ █ □ □
Mon  □ ▪ □ □ □ ▪ □ □ □ □ □ □ □
Tue  □ □ □ □ ▪ □ □ ▫ □ □ □ □ □
Wed  □ □ ▪ □ □ □ □ □ █ □ □ □ □
Thu  □ □ □ □ □ □ □ □ □ ▪ □ □ □
Fri  ▪ □ □ □ □ □ □ □ □ □ □ □ ▪
Sat  □ □ □ □ □ □ □ □ □ □ □ □ ░

14 active days · 23 sessions in 13 weeks
```

（□ = 空，▪ = 1次，▫ = 2次，█ = 3+，░ = 未来）

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| Python 语法检查 | ✅ |
| rsync 部署 | ✅ |
| systemctl restart → active | ✅ |
| 新用户（0 sessions）→ 空格子显示（仍然有视觉激励）| ✅ |
| 切换到 DNA tab → 自动加载 | ✅ |
| 未来日期 → opacity .07（几乎不可见）| ✅ |

---

## 下轮（Round 30）候选

1. **真实 Stripe 集成** — 直接变现，Revenue 里程碑
2. **Decision Streak 连续计数** — 连续使用 X 天 → 习惯信号
3. **PWA 安装支持** — 添加到主屏幕，从网页变 app
4. **Clarity Wrapped** — 月度决策总结病毒传播卡片
