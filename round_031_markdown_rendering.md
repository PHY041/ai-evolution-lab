# Round 31 — Markdown Rendering in Chat

**Date:** 2026-03-19
**主题：** Typography improvements for productivity tools (Linear/Notion style)
**核心发现：** AI 消息一直以 `textContent` 渲染 — `**bold**`、`- 列表`、段落全是明文

---

## 根本问题

```
之前：el.textContent = text
→ "**Your strongest concern** seems to be the equity split."
   就这样原样显示给用户，像在读源码

之后：el.innerHTML = renderMarkdown(text)
→ "**Your strongest concern** 变成粗体，子弹列表变成视觉列表
```

**为什么这是最高优先级的 typography 改进：**
- 用户在 AI 消息上花 80% 阅读时间
- Gemini 的回答本来就有 markdown 结构（自然倾向用 `**` 强调、用 `-` 列举）
- 之前全部显示为符号噪音，现在变成干净的排版

---

## 技术实现

### 轻量 Markdown 渲染器（无外部依赖）

```javascript
// XSS-safe: 先 esc() 再处理，不允许注入 HTML
function inlineMd(text) {
  return text
    .replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>')
    .replace(/\*([^*\n]+)\*/g, '<em>$1</em>');
}

function renderMarkdown(raw) {
  var escaped = esc(raw);               // HTML escape first!
  var blocks = escaped.split(/\n\n+/); // Split into paragraphs
  var html = '';
  for each block:
    if all lines start with "- " or "* ":
      → render as <ul><li> list
    else:
      → render as <p>, convert \n → <br>
  apply inlineMd() to each block
  return html
}
```

**安全保证：**
1. `esc()` 先 HTML 转义（防 XSS）
2. 再 regex 替换 markdown 标记（操作的是已安全文本）
3. 只支持安全的标签：`<strong>`, `<em>`, `<ul>`, `<li>`, `<p>`, `<br>`

### CSS 新增（`msg-text` 内部样式）

```css
.msg-text p{margin-bottom:10px;line-height:1.78}
.msg-text p:last-child{margin-bottom:0}
.msg-text ul{margin:4px 0 10px 0;list-style:none;padding-left:0}
.msg-text li{padding-left:16px;margin-bottom:5px;position:relative}
.msg-text li::before{content:'·';color:var(--accent);font-weight:800}
.msg-text strong{font-weight:700}
.msg-text em{font-style:italic;opacity:.88}
```

**去掉了 `white-space:pre-wrap`** — 不再需要，段落通过 `<p>` + `<br>` 处理

### 改动位置

| 函数 | 改动 |
|------|------|
| `appendClarityMessage()` | `esc(text)` → `renderMarkdown(text)` |
| `updateClarityMsg()` when !streaming | `el.textContent = text` → `el.innerHTML = renderMarkdown(text)` |
| Streaming 时 | 保持 `esc(text)` — 流式时不解析（避免符号闪烁）|

---

## 视觉对比

**之前（raw text）：**
```
**Your concern** seems to be equity split. Let's break it down:

- What percentage are you currently considering?
- What does your co-founder bring that you don't?
```

**之后（rendered markdown）：**
> **Your concern** seems to be equity split. Let's break it down:
>
> - What percentage are you currently considering?
> - What does your co-founder bring that you don't?

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| Python 语法检查 | ✅ |
| rsync 部署 | ✅ |
| systemctl restart → active | ✅ |
| XSS safety (esc() first) | ✅ |
| `**bold**` renders | ✅ |
| `- bullet` renders | ✅ |
| Paragraph spacing | ✅ |
| Streaming 不受影响 | ✅ (streaming 路径未改) |
| copyMsg() 仍返回纯文本 | ✅ (textContent 从 DOM 读取) |

---

## 下轮（Round 32）候选

1. **真实 Stripe 集成** — Revenue 里程碑
2. **Decision Streak 连续计数** — 连续使用天数
3. **PWA manifest** — 添加到主屏幕
4. **Session Tagging** — AI 自动分类决策类型
