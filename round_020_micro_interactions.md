# Round 20 — Micro-interactions & Animations

**Date:** 2026-03-18
**目标：** 让每一次交互都有反馈感——按钮有弹性，输入框有光晕，切换有动画
**市场价值：** 微交互是"感知质量"的核心组成。用户感受不到的改变 = 没有改变。用户感受不到原因的改变 = 感觉很高端。

---

## 做了什么（6 个精准改动）

### 1. 输入框 Focus 光晕

```css
/* 之前：只有边框颜色变化 */
.input-wrap:focus-within { border-color: #93c5fd }

/* 之后：边框 + 蓝色光晕 */
.input-wrap:focus-within {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-bg);  /* 3px 蓝色光环 */
}
```

用户点击输入框时，有清晰的焦点状态 — 像 Linear 的输入框。

### 2. 发送按钮 — 蓝色 + 悬停上浮

```css
/* 之前：黑色按钮，简单 hover */
.btn-send { background: var(--text); }
.btn-send:hover { background: #333; }

/* 之后：品牌蓝 + 上浮阴影 + 点击回弹 */
.btn-send { background: var(--accent); font-weight: 600; transition: all .14s }
.btn-send:hover:not(:disabled) {
  background: #1d4ed8;
  transform: translateY(-1px);
  box-shadow: 0 3px 12px rgba(37,99,235,.28);
}
.btn-send:active:not(:disabled) { transform: translateY(0) scale(.97); }
```

### 3. Session 列表左侧 Accent 条

```css
/* 之前：只有背景色变化 */
.session-item:hover { background: var(--bg) }
.session-item.active { background: var(--accent-bg) }

/* 之后：左侧 2px 蓝色条滑入 */
.session-item { border-left: 2px solid transparent; transition: border-left-color .12s }
.session-item:hover { border-left-color: var(--border) }  /* 灰色预览 */
.session-item.active { border-left-color: var(--accent) }  /* 蓝色确认 */
```

这是 VS Code、Linear、GitHub 的经典导航模式。

### 4. AI 消息悬停提升

```css
.msg-clarity { transition: box-shadow .15s }
.msg-clarity:hover { box-shadow: var(--sh), 0 4px 22px rgba(0,0,0,.07) }
```

AI 回复悬停时轻微提升 — 暗示可交互性（未来可添加复制按钮）。

### 5. Sidebar 标签页切换淡入

```css
.sidebar-pane.active { animation: paneIn .14s ease }
@keyframes paneIn {
  from { opacity: 0; transform: translateY(4px) }
  to   { opacity: 1; transform: translateY(0) }
}
```

切换 Sessions / DNA / Check-ins 时有 140ms 的淡入+上滑 — 不突兀，感觉顺滑。

### 6. 按钮点击回弹

```css
.btn-new:active { transform: scale(.95) }
.btn-respond:hover { transform: translateY(-1px) }
.btn-respond:active { transform: scale(.97) }
```

所有 CTA 按钮都有点击时的"按下去"反馈 — Haptic 的视觉替代品。

---

## 设计原则（2026 AI 界面微交互）

| 类型 | 时长 | 效果 |
|------|------|------|
| 焦点反馈 | 150ms | 光晕 glow |
| 悬停状态 | 140ms | 上浮 1px + 阴影 |
| 点击确认 | 即时 | scale(.97) |
| 内容过渡 | 140ms | fadeIn + translateY(4px) |
| 列表高亮 | 120ms | 左侧 accent 条 |

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| Python 语法检查 | ✅ |
| 本地：paneIn、send hover、session border-left | ✅ |
| rsync 部署 | ✅ |
| systemctl restart → active | ✅ |

---

## 下轮（Round 21）候选

1. **Empty state 优化** — 各个空状态更有引导性（最后一个 UI loop 主题）
2. **真实 Stripe 集成** — Revenue 里程碑
3. **思维对比模式** — "你现在的想法和 3 个月前不一样了"
4. **Copy 按钮** — AI 消息 hover 显示复制按钮（配合 R20 的 hover lift）
