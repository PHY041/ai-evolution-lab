# Round 28 — Keyboard Shortcut Hints Bar

**Date:** 2026-03-19
**主题：** Micro-interactions — Input 区域的产品级快捷键提示
**目标：** 让输入框底部在聚焦时出现 Linear/Notion 风格的键盘快捷键提示栏

---

## 核心设计理由

**"This is a serious tool" 信号：**
- ChatGPT wrapper：没有快捷键提示
- Notion、Linear：输入区域底部有精美的 `⌘↵` `⌘K` 等提示
- Clarity R28：输入框聚焦 → 底部 fade in 键盘快捷键栏

**心理效果：**
用户第一次点击输入框看到快捷键提示 → 立刻感受到"这是一个做过的产品，不是随便搭的"
→ 付费意愿↑（用户为感知品质付费，不只为功能付费）

---

## 改动内容

### CSS 升级（`.input-hint` 全面重写）

**之前：**
```css
.input-hint{font-size:11px;color:var(--muted);padding:0 13px 7px;display:none}
.input-wrap:focus-within .input-hint{display:block}
```

**之后：**
```css
.input-hint{padding:0 13px 8px;display:flex;align-items:center;gap:10px;opacity:0;transition:opacity .18s;pointer-events:none}
.input-wrap:focus-within .input-hint{opacity:1;pointer-events:auto}
.hint-item{display:inline-flex;align-items:center;gap:3px;font-size:10.5px;color:var(--muted);white-space:nowrap}
.hint-key{display:inline-flex;...;background:var(--surface);border:1px solid var(--border);border-bottom-width:2px;border-radius:3px;...}
.hint-dot{color:var(--border);font-size:10px;margin:0 1px}
```

**关键设计：**
- `opacity` transition（不是 `display:none/block`）— smooth fade in/out
- `.hint-key` 有 `border-bottom-width:2px`— 3D 按键质感
- `pointer-events:none` 当隐藏时 — 不干扰点击

### HTML 升级

**之前：** `<div class="input-hint">⌘↵ to send</div>`

**之后：**
```html
<div class="input-hint" id="inputHint">
  <span class="hint-item">
    <span class="hint-key">⌘</span><span class="hint-key">↵</span>&thinsp;Send
  </span>
  <span class="hint-dot">·</span>
  <span class="hint-item">
    <span class="hint-key">⌘</span><span class="hint-key">K</span>&thinsp;Actions
  </span>
  <span class="hint-dot">·</span>
  <span class="hint-item" id="hintVoice" style="display:none">
    <span class="hint-key">⌥</span><span class="hint-key">V</span>&thinsp;Voice
  </span>
</div>
```

### JS 变更

1. `initVoice()` — 不再覆盖 `textContent`，改为 `hintVoice.style.display = 'inline-flex'`
2. Global `keydown` handler — 新增 `⌥V` → `toggleVoice()` 绑定（使 hint 可操作）

---

## 视觉效果

```
用户点击输入框 → 0.18s fade in:

 Describe what's on your mind…
 ──────────────────────────────────────
 [⌘][↵] Send  ·  [⌘][K] Actions  ·  [⌥][V] Voice
```

每个 `[key]` 外观是浅色按钮 + 底部加粗边框 = 像真实键盘按键

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| Python 语法检查 | ✅ |
| rsync 部署 | ✅ |
| systemctl restart → active | ✅ |
| Voice hint 仅在支持语音时出现 | ✅ (`hintVoice` 初始 `display:none`，`initVoice()` 时显示) |
| ⌥V 快捷键绑定 | ✅ |

---

## 下轮（Round 29）候选

1. **真实 Stripe 集成** — Revenue 里程碑
2. **Session Tags** — AI 自动给会话打标签，按主题筛选
3. **Keyboard shortcut cheatsheet** — `?` 键触发完整快捷键一览（类 GitHub）
4. **Input character counter** — 长输入时显示字数（感知）
