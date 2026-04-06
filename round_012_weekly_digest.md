# Round 12 — Weekly Email Digest

**Date:** 2026-03-18
**目标：** 给用户每周一次 Clarity 思考回顾 — "你这周想了什么，还有什么悬而未决"
**市场价值：** 回流用户的最强手段。Clarity 现在有足够多的数据层（DNA + sessions + outcome insights），可以生成无竞品能复制的个性化周报。

---

## 竞品分析（Round 12 开始前）

**Mindsera 2.0：**
- 每周 AI 生成"心理状态报告"（基于日记）
- 但只看情绪，不看决策进展

**Rosebud：**
- 每日提醒 + intention setting
- 无跨会话综合分析，无 DNA 层

**Notion AI：**
- 无个性化摘要，用户自己整理

**Clarity 的差异：**
- Mindsera 摘要：这周你感觉如何 → 情绪
- Clarity 摘要：这周你在思考什么决策 + 哪些还没解决 + 你的 DNA 说明了什么 → **决策智慧**

---

## 做了什么

### 后端：新表 + 2 个端点

**新表 `user_emails`：**
```sql
CREATE TABLE IF NOT EXISTS user_emails (
    uid         TEXT PRIMARY KEY,
    email       TEXT NOT NULL,
    subscribed_at TEXT NOT NULL
);
```

**`POST /api/subscribe`：**
- 接收 `email` 字段，验证格式（@+.）
- `INSERT OR REPLACE` — 支持用户更新邮箱
- 返回：`{"ok": true, "message": "..."}`

**`POST /api/weekly-digest`：**
- 从 UID 读取：最近 14 天会话 + 未完成 check-ins + DNA profile
- 有内容（`has_content`）时调用 Gemini 生成 150-200 字摘要
- 返回：`{digest, subscribed_email, has_content, session_count, pending_checkins}`
- 无内容时：返回引导用户开始第一次思考的邀请文字

**Digest 格式（Gemini 生成）：**
```
This Week's Thinking — 本周思考的核心主题
Still Open — 尚未解决的决策
What Clarity Sees — DNA 视角的洞察
One Question to Sit With — 留给用户深思的一个问题
```

### 前端：Weekly Review 按钮 + Modal

**按钮位置：** Header 右侧（usage badge 左边）
```html
<button class="btn-weekly" onclick="showWeeklyDigest()">◈ Weekly Review</button>
```

**Modal 内容（`renderDigest(data)`）：**
1. 统计卡片：`session_count` 个会话 · `pending_checkins` 个 check-ins
2. Digest 正文（`**bold**` → `<strong>` 转换）
3. 邮件订阅区（已订阅显示邮箱 + 提示；未订阅显示 input + 按钮）

**Markdown 转换：**
```javascript
esc(digestText).replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
```
先 esc 再转 bold → 安全，无 XSS 风险

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| `POST /api/weekly-digest` 本地返回 200 + digest | ✅ |
| `has_content: true` + `session_count: 7` | ✅ |
| `POST /api/subscribe` 返回 `{ok: true}` | ✅ |
| 再次调用 digest，`subscribed_email` = test email | ✅ |
| rsync 部署到生产服务器 | ✅ |
| `systemctl restart clarity` → active | ✅ |
| 生产 `/api/weekly-digest` → `has_content: true, sessions: 2` | ✅ |
| 生产 `/api/subscribe` → `{ok: true}` | ✅ |

---

## 用户体验故事

```
用户周一早上打开 Clarity：
  → 看到 header "◈ Weekly Review" 按钮
  → 点击
  → 弹出 Modal：
    "7 sessions this week · 0 check-ins pending"
    "This Week's Thinking: 你本周深度思考了职业转型..."
    "Still Open: ..."
    "What Clarity Sees: 你的 DNA 显示你低估了自己的适应力..."
    "One Question to Sit With: ..."
  → 订阅邮件 → 下周一收到摘要
  → 截图发给朋友："这 AI 工具真的了解我"
```

这是竞品无法复制的 — 因为需要 Clarity 所有数据层（sessions + DNA + outcomes + check-ins）的综合分析。

---

## Clarity v1.1 — 完整护城河图（12轮后）

| 层级 | 功能 | 唯一性 |
|------|------|--------|
| 对话层 | Socratic 思考协议 | 低（ChatGPT 能做） |
| 分析层 | 4 Lenses 决策视角 | 中（Mindsera 类似） |
| 记忆层 | Thinking DNA + outcome_insights | 高（无竞品） |
| 时间层 | DNA Evolution Timeline | 极高（无竞品） |
| 检索层 | Session Search | 高（决策专属） |
| 结果层 | 30天 check-in → DNA 学习 | 极高（无竞品） |
| **回流层** | **Weekly Digest（跨层综合）** | **极高（需要所有数据层）** |

---

## 下轮（Round 13）候选

1. **Onboarding Flow** — 引导新用户完成第一次"哇时刻"（激活率）
2. **真实 Stripe 集成** — 接入真实支付（Revenue）
3. **Related Sessions** — session 结束后推荐历史相关思维过程
4. **Email 实际发送** — 接入 SendGrid/Resend，Weekly Digest 真正投递到邮箱

**推荐下轮：Onboarding Flow** — 现在 Clarity 功能非常完整，但新用户第一次打开不知道从哪里开始。一个好的 Onboarding 能把"好奇尝试"转化为"真实使用"，是现阶段提升留存的关键。
