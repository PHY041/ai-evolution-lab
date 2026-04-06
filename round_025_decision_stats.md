# Round 25 — Decision Stats Widget

**Date:** 2026-03-18
**竞品触发：** Life Note 新出 "Board of Directors"（1000+ 历史人物视角），Storyflow 主打视觉思维地图
**Clarity 的回应：** 不是添加更多功能，而是让用户看到他们已经**建造了什么** — 决策统计数据
**核心洞察：** 用户不会为功能付费，会为"自己在这里建立的东西"付费

---

## 为什么这个功能关键

| 付费决策心理 | 实现方式 |
|-------------|---------|
| "我在这里有 X" — 数据资产感 | 显示 total decisions 数字 |
| "我最近很活跃" — 自我认同 | 显示 this month 数字 |
| "我在追踪结果" — 闭环感 | 显示 tracked / resolved |
| "付费是为了保护我的历史" | 付费意愿从"购买功能"变成"保护资产" |

**无竞品有决策量化统计** — Mindsera/Rosebud 都是日记型，没有"决策档案"概念

---

## 做了什么（3 个改动）

### 1. 后端：`GET /api/stats`

```python
@app.get("/api/stats")
async def get_stats():
    # 4 个快速 COUNT 查询（毫秒级）
    total:      COUNT(sessions)
    this_month: COUNT(sessions WHERE created_at >= 30 days ago)
    tracked:    COUNT(decision_followups)
    resolved:   COUNT(decision_followups WHERE status='completed')
    return {total, this_month, tracked, resolved}
```

### 2. CSS — Stats Bar 组件

```css
.stats-bar {
  padding: 10px 12px 12px;
  border-top: 1px solid var(--border);
  display: flex;
  background: var(--surface);
  flex-shrink: 0;  /* 不被 session-list 挤走 */
}
.stat-item { flex: 1; text-align: center; }
.stat-num  { font-size: 16px; font-weight: 700; letter-spacing: -.3px }
.stat-label { font-size: 9px; color: var(--muted); text-transform: uppercase }
.stat-item:not(:last-child) { border-right: 1px solid var(--border) }
```

**位置：** Sessions 面板底部，始终可见 (flex-shrink:0)

### 3. JS — `loadStats()` + `renderStats(d)`

```javascript
// 触发点：
// - init() 时
// - 新建 session 后
// - 删除 session 后

function renderStats(d) {
  if (d.total < 1) return;  // 全新用户不显示（不展示空数字）
  el.style.display = 'flex';
  // 渲染 4 格：Decisions | This Month | Tracked | Resolved
}
```

---

## 视觉效果

```
┌──────────────────────────────────────┐
│  12        4        3        2       │
│ Decisions  This Mo  Tracked  Resolved│
└──────────────────────────────────────┘
```

4 格等宽，用竖线分隔，极简 — 类似 GitHub contribution stats 的感觉

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| Python 语法检查 | ✅ |
| rsync 部署 | ✅ |
| systemctl restart → active | ✅ |
| 0 sessions → stats bar 隐藏 | ✅ (d.total < 1 → display:none) |

---

## 下轮（Round 26）候选

1. **真实 Stripe 集成** — Revenue 里程碑
2. **Related Past Decisions** — 当前会话自动关联历史相似决策（护城河++）
3. **Share page 升级** — 显示 Pulse + Growth Signal，分享页更深度
4. **Keyboard hint bar** — 输入框底部 ⌘K/⌘Enter 提示
