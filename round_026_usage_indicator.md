# Round 26 — Progressive Usage Indicator

**Date:** 2026-03-19
**主题：** Premium SaaS 付费转化优化（第二轮）
**目标：** 把"剩余次数"从文字变成视觉倒计时 — 让用户感受到资源正在消耗

---

## 核心设计原理

**Loss aversion > gain framing**:
- 旧版："3/5 free today" — 中性，用户不紧张
- 新版：3 个已填满的蓝点 + 2 个空点 = 视觉感知资源在消耗

**Progressive urgency cascade**:
| 剩余次数 | 状态 | 颜色 | 文字 | 动画 |
|---------|------|------|------|------|
| 4-5 left | 正常 | 蓝色点 | "4/5 free" | 无 |
| 3 left | 正常 | 蓝色点 | "3/5 free" | 无 |
| 2 left | 注意 | 琥珀色 | "2/5 left" | 无 |
| 1 left | 紧急 | 红色 + 放大 | "1 left · Upgrade →" | 脉冲闪烁 |
| 0 left | 上限 | 红色 | "Limit reached · Upgrade" | 脉冲闪烁 |

---

## 做了什么

### CSS — 新增 dot 组件 + 状态动画

```css
/* Dot 指示器 */
.usage-dots { display: inline-flex; gap: 3px; align-items: center; margin-right: 5px }
.usage-dot  { width: 5px; height: 5px; border-radius: 50%; background: var(--border) }
.usage-dot.used { background: var(--accent) }           /* 蓝色 — 已用 */
.usage-dot.mid  { background: var(--amber) }            /* 琥珀 — 2 剩余时已用点 */
.usage-dot.low  { background: var(--red); transform: scale(1.15) }  /* 红色放大 */

/* Badge 状态 */
.usage-badge.mid { border-color: var(--amber); color: var(--amber) }
.usage-badge.low { border-color: var(--red); color: var(--red); animation: pulseBadge .9s ease infinite }
@keyframes pulseBadge { 0%,100%{opacity:1} 50%{opacity:.65} }
```

### JS — 升级 `renderUsageBadge(u)`

```javascript
// 建 5 个 dot，前 used 个填满（颜色随状态变）
// label 三态：正常 → "left" → "Upgrade →"
```

**改动文件：** 纯前端，`renderUsageBadge()` 函数 + CSS，不改 API

---

## 转化逻辑

```
用户使用 3 次 → 还剩 2 次 → 看到琥珀色提示 → 心理上开始考虑升级
用户使用 4 次 → 还剩 1 次 → 红色脉冲 "1 left · Upgrade →" → 强烈升级意愿
用户使用 5 次 → "Limit reached" → 点击弹出 paywall modal
```

**关键时机：** 大多数付费决策发生在"最后一次免费使用前"，不是触墙之后。

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| Python 语法检查 | ✅ |
| rsync 部署 | ✅ |
| systemctl restart → active | ✅ |

---

## 下轮（Round 27）候选

1. **真实 Stripe 集成** — 最直接的 revenue 里程碑
2. **Related Past Decisions** — 当前会话关联历史决策（护城河）
3. **Typography second pass** — 进一步提升排版质感
4. **Streak counter** — "连续 X 天使用" 习惯信号
