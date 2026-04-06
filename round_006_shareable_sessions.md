# Round 6 — Shareable Sessions

**Date:** 2026-03-18
**目标：** 让 Clarity 的思考会话可以分享给任何人 → 病毒增长机制
**市场价值：** 用户分享 = 零成本获客。每次分享 = 一次广告。

---

## 竞品分析

**Mindsera** 的病毒机制：用 Dall-E 生成代表用户日记的"AI艺术图"，用户分享图片到 Twitter/Instagram。
**问题：** 图片不携带信息，看到的人不知道产品能为他们做什么。

**Clarity 的差异：** 分享的是**思考过程本身**。
访客看到：这个人在考虑是否辞职创业 → Clarity 帮他识别出"核心矛盾 = 安全感 vs 自主权" → "隐藏假设 = 他认为现在不是最好的时机" → "关键问题 = 如果你知道成功率是 40%，你还会这么犹豫吗？"

看到这个的人会想："这比我自己想的清楚多了。我也要试试。"

---

## 做了什么

### 数据层
`migrate_db()` 函数 — 安全地为存量数据添加列：
```python
for stmt in [
    "ALTER TABLE sessions ADD COLUMN share_id TEXT",
    "ALTER TABLE sessions ADD COLUMN is_public INTEGER DEFAULT 0",
]:
    try:
        conn.execute(stmt)
    except sqlite3.OperationalError:
        pass  # Column already exists
```

### 3 个新端点
- `POST /api/sessions/{sid}/share` — 生成 share_id，设 is_public=1，返回 share URL
- `DELETE /api/sessions/{sid}/share` — 设 is_public=0（隐私保护）
- `GET /s/{share_id}` — 服务端渲染完整分享页

### 分享页设计 (`SHARE_PAGE_TEMPLATE`)
```
nav bar (sticky): ◇ Clarity logo + "Start thinking →" CTA
hero: 会话标题 + 日期 + "Thinking Session" badge
map section: 2列 card grid (Core Tension / Hidden Assumption / Key Question / Next Move)
conversation: 完整对话，user/AI 区分样式
CTA section: 黑底大字 "Think before you decide." + 注册按钮
```

**OG tags** — 支持 Twitter/LinkedIn 富文本预览

### UI 改动
- map panel header 新增 "↗ Share" 按钮（蓝色，与 Export 并排）
- 点击后 POST 生成链接
- 显示 modal：URL input + Copy 按钮 + "Preview the shared page" 链接
- 新会话时自动隐藏，有 AI 回复后自动显示

### 帮助函数
- `html_escape()` — XSS 防护
- `extract_map_section()` — 从 AI 文本提取各结构化区块
- `build_share_page()` — 服务端渲染完整分享 HTML
- `share_not_found_html()` — 404 时的优雅提示页

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| POST /api/sessions/{sid}/share 返回 share_url | ✅ |
| GET /s/{share_id} 返回完整页面 | ✅ |
| 页面包含 map-grid | ✅ |
| 页面包含对话内容 | ✅ |
| 页面包含 CTA 按钮 | ✅ |
| 无效 share_id 返回 404 页面 | ✅ |
| 生产服务器验证：http://101.47.159.90/s/30eca020d11c | ✅ |
| migrate_db() 不破坏存量数据 | ✅ |

---

## 病毒机制分析（Lenny 框架）

**发现渠道（Acquisition):** 用户分享链接 → 朋友打开 → 看到高质量思考输出 → 点 CTA → 注册

**为什么会分享？**
- 用户有 "pride" 想展示自己的思考深度
- 思考过程本身对读者有价值（vs. 空洞的"我用 AI 写了一首诗"）
- 分享链接是 "proof of work" — 展示用户在认真对待自己的决策

**关键设计决策：**
- 分享页面 CTA 文案："Start your own session →"（不是"注册"，而是"体验"）
- 不要求登录就能查看（降低分享的心理阻力）
- 页面展示完整分析（不截断 → 读者能真正感受到价值）

---

## 下轮（Round 7）

**推荐：Usage Limit + Stripe paywall**

现在有：
- 公网访问 ✅
- 病毒增长机制 ✅ (Share links)
- 产品功能深度 ✅ (DNA + Outcome Tracker)

缺少：
- **变现** — 有流量没收入，不可持续

下轮目标：实现免费 5 次/天的实际 enforcement + Stripe $20/月 Pro 付费。
