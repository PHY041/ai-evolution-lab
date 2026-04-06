# Round 18 — Typography Upgrade

**Date:** 2026-03-18
**目标：** 用 Linear/Notion 级别的字体排版让 Clarity 感觉像真正的产品，不是 side project
**市场价值：** 字体排版是"第一秒判断质量"的核心信号。antialiased + 更强的字重层次 = 立刻感知专业感。

---

## 做了什么（6 个精准改动）

### 1. Body Font Smoothing（影响全局）

```css
body {
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  text-rendering: optimizeLegibility;
  font-feature-settings: 'cv01', 'cv09';  /* Inter 特殊字形：更圆润的 a, 更清晰的 9 */
}
```

**效果：** 所有文字从"屏幕像素感"变成"印刷感"。这是 Linear、Notion、Vercel 都在用的基础设置。

### 2. Logo 字重升级

```css
/* 之前 */ font-weight: 700; letter-spacing: -.3px
/* 之后 */ font-weight: 800; letter-spacing: -.4px
```

Logo 更有分量，更像品牌，不像导航链接。

### 3. Welcome Screen Headline 升级

```css
/* 之前 */ font-size: 21px; font-weight: 700; letter-spacing: -.3px
/* 之后 */ font-size: 26px; font-weight: 800; letter-spacing: -.7px; line-height: 1.2
```

从"提示文案"升级为"品牌宣言"级别的大标题。Welcome icon 改为 accent 色（品牌蓝）。

### 4. Session 列表标题

```css
/* 之前 */ font-size: 12.5px; font-weight: 500
/* 之后 */ font-size: 13px; font-weight: 600; letter-spacing: -.1px
```

列表项更易扫描，历史决策记录更有"档案感"。

### 5. AI 消息文字行高

```css
/* 之前 */ line-height: 1.7
/* 之后 */ line-height: 1.75; letter-spacing: .01em
```

轻微增加字间距让长文段落更易读（Socratic 追问通常 3-5 句话）。

### 6. Thinking Map 文字

```css
/* 之前 */ font-size: 12.5px; color: #444  (硬编码颜色)
/* 之后 */ font-size: 13px; color: var(--text); opacity: .8  (支持暗色模式)
```

Map 内容在暗色模式下现在正确显示，不再是强制浅灰。

---

## 设计原则（Linear/Notion 字体系统）

| 层级 | 规则 | Clarity 实现 |
|------|------|-------------|
| 标题 | 800 weight, tight tracking | welcome-title: 26px/800/-.7px |
| 品牌 | 800 weight, -.4px tracking | logo: 15.5px/800/-.4px |
| 正文 | 400-500, comfortable line-height | msg-text: 15px/1.75 |
| 标签 | 700-800, uppercase, wide tracking | labels: 10-11px/700+/+.5px |
| 辅助 | 400, muted color | dates/hints: 10-11px/muted |

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| Python 语法检查 | ✅ |
| 本地：antialiased + welcome-title 26px/800 | ✅ |
| rsync 部署 | ✅ |
| systemctl restart → active | ✅ |

---

## 下轮（Round 19）候选

1. **Skeleton loaders** — AI 响应前骨架屏，感知速度 +30%
2. **真实 Stripe 集成** — 接入真实支付
3. **Share page 视觉升级** — 分享页更精美，提升病毒传播效果
4. **Empty state 优化** — 各个空状态更有引导性
