# Round 11 — Session Search

**Date:** 2026-03-18
**目标：** 让用户找回自己之前的思考 — "我之前是怎么想这件事的？"
**市场价值：** 直接回应 Reflection 的 Natural Language Search。Clarity 的搜索专注于决策内容，不是情绪检索。

---

## 竞品分析（Round 11 开始前）

**Reflection.app 最新：**
- "Natural Language Search" — "When was the last time I felt frustrated?"
- 语义搜索（但针对情绪/日记，不是决策）
- 这在 2026 年开始成为 AI 工具的标配

**Clarity 的反击策略：**
- Reflection 搜索："When did I feel X?" → 情绪时间线
- Clarity 搜索："What was I thinking about [career/money/relationship]?" → **决策历史**
- 差异：Clarity 搜索的是"你的思维过程"，不是"你的情绪状态"

---

## 做了什么

### 后端：新端点 `GET /api/search?q={query}`

```python
@app.get("/api/search")
async def search_sessions(q: str = ""):
    # 2-char minimum, LIKE pattern across title + messages
    # Returns: [{id, title, created_at, snippet}] × 15
```

**技术细节：**
- 参数化 SQL → 防注入
- `DISTINCT` sessions → 避免同一会话被多条 message 命中导致重复
- Snippet 提取：找到匹配的 message，截取命中词前后 30/100 字符
- 返回最多 15 条结果，按 `updated_at DESC` 排序

### 前端：会话列表搜索框

**位置：** Sessions 标签页顶部，在 "History / + New" 行下方

**行为：**
- 输入时 debounce 280ms → 调用 `/api/search`
- 结果替换 session list（保留点击打开会话功能）
- `Escape` 键清除搜索 → 恢复正常会话列表
- 切换到其他标签页后返回 Sessions → 自动清除搜索

**高亮：** `hlMatch()` 函数 — 逐字匹配后用 `<mark class="hl">` 高亮命中词

**UI 细节：**
- Placeholder：`Search decisions…`（定位于决策，不是日记）
- 无结果时："No sessions found. Try different keywords."

### 新 CSS 类

```css
.search-wrap, .search-input, .search-result-snippet, mark.hl
```

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| `GET /api/search?q=` → `{results:[]}` | ✅ |
| 1字符查询 → 空结果 | ✅ |
| 合法查询返回 200 + `results` 数组 | ✅ |
| 搜索框 + handleSearch + hlMatch 在页面中 | ✅ |
| 生产服务器 `/api/search?q=decision` → 200 | ✅ |
| systemctl restart clarity → active | ✅ |

---

## 用户体验故事

```
用户 6 个月后打开 Clarity：
  "我记得我之前想过要不要跳槽，当时 Clarity 帮我想清楚了，我想回顾一下..."

  → 在 Sessions 搜索框输入 "job"
  → 立刻看到 3 个相关会话 + 每个会话的内容摘要
  → 点击 → 看到自己 6 个月前的完整思维过程
  → "这就是当时我最担心的事情，现在已经不一样了"
```

这是 Notion 做不到的（Notion 没有 AI 思考记录）。
这是 Reflection 做不到的（Reflection 没有决策内容）。
这是 ChatGPT 做不到的（ChatGPT 没有持久历史）。

**只有 Clarity 能让用户找回自己 6 个月前的决策思维过程。**

---

## Clarity v1.0 — 完整护城河图

| 层级 | 功能 | 唯一性 |
|------|------|--------|
| 对话层 | Socratic 思考协议 | 低（ChatGPT 能做） |
| 分析层 | 4 Lenses 决策视角 | 中（Mindsera 类似） |
| 记忆层 | Thinking DNA + outcome_insights | 高（无竞品） |
| 时间层 | DNA Evolution Timeline | 极高（无竞品） |
| 检索层 | Session Search（决策历史） | **高（Reflection 有但不是决策）** |
| 结果层 | 30天 check-in → DNA 学习 | **极高（无竞品）** |

---

## 下轮（Round 12）候选

1. **Weekly Email Digest** — 每周邮件：未解决决策 + DNA 新发现（回流用户）
2. **Onboarding Flow** — 引导新用户完成第一次"哇时刻"（提升激活率）
3. **真实 Stripe 集成** — 接入真实支付（Revenue）
4. **Related Sessions** — 当前 session 完成后，自动推荐历史上相关的思维过程

**推荐下轮：Weekly Email Digest** — 现在 Clarity 有了足够多的数据层，可以做一个高价值的周报邮件：你本周思考了哪些决策、哪些 check-in 要到期了、你的 DNA 有什么新变化。这是竞品无法复制的，因为这需要 Clarity 所有层级的数据。
