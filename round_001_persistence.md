# Round 1 — Persistence + Session Management

**Date:** 2026-03-18
**目标：** 让产品有留存基础 — 用户的思考历史不丢失
**市场价值：** 没有持久化，没有用户粘性，谈不上付费

---

## 做了什么

### SQLite 数据层
- `sessions` 表：id, title（自动从第一条消息提取）, created_at, updated_at
- `messages` 表：session_id, role, content, created_at
- 流式响应完成后才落库（避免部分写入）

### 7 个 REST API 端点
完整的会话 CRUD + 流式思考 + Markdown 导出

### UI 重构
- 左侧会话列表（带删除按钮）
- 点击历史会话恢复完整对话
- Thinking Map 从最后一条 assistant 消息重建
- 导出按钮（session 激活后显示）

---

## Debug 记录

1. **Bug**: 端口 8765 被旧进程占用，新服务器报 `[Errno 48]`
   - **Fix**: `lsof -ti:8765 | xargs kill -9` 清干净后重启
   - **Root cause**: `pkill` 没完全杀死，nohup 新进程绑定前旧的还活着

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| POST /api/sessions | ✅ 返回 session_id + title |
| GET /api/sessions | ✅ 返回列表 |
| GET /api/sessions/{id}/messages | ✅ 历史消息正确 |
| GET /api/sessions/{id}/export | ✅ 返回有效 Markdown |
| 流式 /think | ✅ SSE 正常 |
| SQLite 表结构 | ✅ sessions + messages 均创建 |

---

## 留存价值分析（Lenny 框架）

**Hook Cycle（Nir Eyal）:**
- Trigger: 遇到决策难题
- Action: 打开 Clarity
- Variable Reward: 每次 AI 问出一个让你"哦！"的问题
- Investment: **思考历史积累** — 这是 Round 1 建立的核心资产

没有历史，用完即抛。有历史，用户开始把 Clarity 当"思考日记"。
