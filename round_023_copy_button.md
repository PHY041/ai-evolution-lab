# Round 23 — Copy Button on AI Messages

**Date:** 2026-03-18
**目标：** 让每一条 AI 回复都可以一键复制 — ChatGPT、Claude、Linear 都有这个，没有就是 side project
**市场价值：** "能复制 = 我在用这个内容" = 用户在从 Clarity 提取价值 = 付费意愿信号

---

## 为什么这轮做这个

| 产品 | Copy 按钮 |
|------|----------|
| ChatGPT | ✅ hover 显示 |
| Claude | ✅ hover 显示 |
| Notion AI | ✅ hover 显示 |
| Linear | ✅ hover 显示 |
| Clarity R22 之前 | ❌ 无 |

用户需要复制 Clarity 的追问、洞察、4 Lenses 内容时，只能手动选文字。这是"side project"的典型特征。

---

## 做了什么（3 个精准改动）

### 1. CSS — 悬浮 Copy 按钮

```css
/* msg-clarity 变为相对定位容器 */
.msg-clarity { position: relative; }

/* Copy 按钮默认隐藏，hover 时显现 */
.msg-copy-btn {
  position: absolute; top: 12px; right: 14px;
  opacity: 0; transition: opacity .12s, color .12s, border-color .12s;
  background: var(--bg); border: 1px solid var(--border);
  border-radius: 5px; padding: 3px 8px;
  font-size: 10px; font-weight: 600; color: var(--muted);
  cursor: pointer;
}
.msg-clarity:hover .msg-copy-btn { opacity: 1; }

/* ✓ Copied 状态：绿色 */
.msg-copy-btn.copied { color: var(--green); border-color: var(--green); }
```

### 2. JS — `copyMsg(btn)` 函数

```javascript
function copyMsg(btn) {
  const text = btn.closest('.msg-clarity')?.querySelector('.msg-text')?.textContent || '';
  navigator.clipboard.writeText(text).then(function() {
    btn.textContent = '✓ Copied';
    btn.classList.add('copied');
    setTimeout(function() {
      btn.textContent = 'Copy';
      btn.classList.remove('copied');
    }, 1500);
  }).catch(function() {});
}
```

### 3. 两个注入点

**加载历史消息时** (`appendClarityMessage`):
```javascript
div.innerHTML = `....<button class="msg-copy-btn" onclick="copyMsg(this)">Copy</button>`;
```

**流式响应完成后** (`updateClarityMsg` streaming=false):
```javascript
// 流结束 → 自动注入 Copy 按钮
const msgDiv = el.closest('.msg-clarity');
if (msgDiv && !msgDiv.querySelector('.msg-copy-btn')) {
  const btn = document.createElement('button');
  btn.className = 'msg-copy-btn';
  btn.setAttribute('onclick', 'copyMsg(this)');
  btn.textContent = 'Copy';
  msgDiv.appendChild(btn);
}
```

---

## 设计细节

| 状态 | 外观 |
|------|------|
| 默认 | 不可见（opacity:0） |
| hover msg | Copy 按钮出现（opacity:1，120ms transition） |
| hover btn | 鼠标进入按钮区域 |
| 点击后 | "✓ Copied"，绿色边框 + 文字，1.5s 后复原 |

**位置**：右上角 top:12px right:14px — 不遮挡内容，不影响布局

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| Python 语法检查 | ✅ |
| rsync 部署 | ✅ |
| systemctl restart → active | ✅ |

---

## 下轮（Round 24）候选

1. **真实 Stripe 集成** — Revenue 里程碑
2. **Share page 显示 Pulse + Growth Signal** — 分享页更深度，增强病毒传播
3. **Keyboard shortcuts hint** — 底部显示 ⌘K / ⌘Enter 快捷键提示
4. **Session title auto-rename** — AI 自动给会话命名（而不是时间戳）
