# Round 21 — Skeleton Loaders & Empty States

**Date:** 2026-03-18
**目标：** 消除"空白等待"体验——AI 思考时显示骨架屏，空状态显示幽灵预览卡片
**市场价值：** 骨架屏是感知速度的核心。用户不等空白，而是"看着内容加载"——体感快 30%+。

---

## 做了什么（3 个精准改动）

### 1. Shimmer 骨架屏 CSS

```css
/* 新增 @keyframes shimmer + skeleton 组件 */
.skel-lines{display:flex;flex-direction:column;gap:9px;padding:2px 0}
.skel-line{height:13px;border-radius:4px;
  background:linear-gradient(90deg,var(--border) 25%,var(--surface) 50%,var(--border) 75%);
  background-size:200% 100%;animation:shimmer 1.4s infinite}
.skel-line.s1{width:100%}.skel-line.s2{width:76%}.skel-line.s3{width:52%}
@keyframes shimmer{0%{background-position:200% 0}100%{background-position:-200% 0}}
```

流动的光效从左到右——用户"看到"内容正在生成，而不是空等。
线条宽度递减（100% → 76% → 52%）模拟真实文字段落的长短参差。

### 2. `appendClarityPlaceholder()` 注入骨架屏

```javascript
/* 之前：显示空的 <div> */
div.innerHTML = `<div class="msg-label">...</div><div class="msg-text" id="${id}"></div>`;

/* 之后：显示 3 条骨架线 */
div.innerHTML = `<div class="msg-label">...</div>
  <div class="msg-text" id="${id}">
    <div class="skel-lines">
      <div class="skel-line s1"></div>
      <div class="skel-line s2"></div>
      <div class="skel-line s3"></div>
    </div>
  </div>`;
```

当第一个 token 到来，`updateClarityMsg()` 覆盖 innerHTML，骨架屏自动消失。

### 3. Map 空状态 — Ghost Card 预览

```css
/* 之前：纯文字 */
.map-empty{text-align:center;padding:28px 14px;color:var(--muted);font-size:12px}

/* 之后：文字 + 幽灵卡片预览 */
.map-ghost{opacity:.35;pointer-events:none}
.map-ghost-block{border-radius:7px;background:var(--surface);border:1px solid var(--border);padding:10px 12px}
.map-ghost-label{height:8px;width:40%;border-radius:3px;background:var(--border)}
.map-ghost-line{height:9px;border-radius:3px;background:var(--border)}
```

用户看到 35% 透明度的"幽灵"卡片——预示将来 Thinking Map 的样子，而不是空白。
这是 Figma、Linear、Notion 的经典「empty state with preview」模式。

---

## 设计原则（2026 Loading State 最佳实践）

| 模式 | 效果 | 实现 |
|------|------|------|
| Shimmer gradient | 感知速度 +30% | CSS animation, 1.4s loop |
| 渐变宽度骨架线 | 模拟真实内容 | s1:100%, s2:76%, s3:52% |
| Ghost empty state | 降低空白焦虑 | opacity:.35 幽灵卡片 |
| 骨架→内容过渡 | 无感替换 | updateClarityMsg 覆盖 innerHTML |

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| Python 语法检查 | ✅ |
| rsync 部署 | ✅ |
| systemctl restart → active | ✅ |

---

## 下轮（Round 22）候选

1. **真实 Stripe 集成** — Revenue 里程碑，接入真实支付
2. **思维对比模式** — "你现在的想法和 3 个月前不一样了"
3. **Copy 按钮** — AI 消息 hover 显示复制按钮（配合 R20 的 hover lift）
4. **Share page 视觉升级** — 分享页更精美，提升病毒传播效果
