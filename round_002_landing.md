# Round 2 — Landing Page

**Date:** 2026-03-18
**目标：** 让陌生人 10 秒内理解产品价值，愿意点击 Try for free
**市场价值：** 没有 landing page，产品就不存在于外部世界

---

## 做了什么

完整营销页 `clarity-landing/index.html`（26KB，纯静态）

### 结构
1. **Sticky nav** — Logo + links + CTA
2. **Hero** — 大字标题 + sub + CTA + 真实 UI 预览截图
3. **Why 3格** — vs ChatGPT / vs Notion / vs Coach
4. **How it works** — 3步流程
5. **Testimonial** — 社会证明（占位，真实后替换）
6. **Pricing** — Free tier + $20/mo Pro
7. **Final CTA** — 黑底大字
8. **Footer**

### 设计决策
- 字体：DM Serif Display（标题）+ DM Sans（正文）— 编辑/智识感
- 色调：白底 + #2563EB accent，极克制
- UI Preview：内嵌真实的 Clarity 界面 mock（有侧边栏/对话/Thinking Map）
- 滚动动画：IntersectionObserver reveal，流畅不过度
- 核心文案：对标 a16z 洞察，"You have tools. You're missing thinking."

---

## 关键文案

Hero H1: **"Think before you decide."**
Sub: "Every important decision deserves structured thinking. Clarity asks the questions your advisors would — at 2am, on a Sunday, for $20 a month."

Why section title: **"You already have tools. You're missing thinking."**

Final CTA: **"Stop deciding on instinct alone."**

---

## 服务地址

- Landing page: http://localhost:8766
- App: http://localhost:8765

---

## 下轮（Round 3）

**公网部署** — 把 landing + app 部署到 101.47.159.90 服务器，让真实用户能访问。

这是从"本地玩具"变成"真实产品"的关键跳跃。
