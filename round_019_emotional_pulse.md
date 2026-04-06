# Round 19 — Emotional Pulse

**Date:** 2026-03-18
**目标：** 实时分析用户在决策过程中的认知-情绪状态 — 全球首个决策专用情绪分析功能
**竞品分析触发：** 所有竞品（Rosebud/Reflection/Mindsera）都在做情绪追踪，但都是"日记型"情绪追踪。没有任何竞品在 **Socratic 对话过程中** 实时分析决策认知状态。

---

## 竞品分析（Round 19 开始前）

| 竞品 | 情绪功能 | 局限 |
|------|---------|------|
| Rosebud | 每日情绪追踪 | 日记型，不是决策型 |
| Reflection | 情绪模式识别 | 治疗型，不是决策型 |
| Mindsera | 认知框架 | 静态框架，不是动态分析 |
| Life Note | 历史人物智慧 | 单向，不分析用户状态 |

**空白机会：** 在 Socratic 决策对话中，实时显示用户的认知状态 — 是焦虑还是好奇？是清晰还是混乱？这个信息本身就能帮助用户做出更好的决策。

---

## 做了什么

### 功能：◉ Thinking Pulse

**位置：** Thinking Map 面板顶部（每次 AI 响应后自动更新）

**3 个维度：**
1. **Confidence** — low / medium / high（进度条，颜色: 红→黄→绿）
2. **Clarity** — 1-5（思维结构清晰度）
3. **State** — anxious / conflicted / cautious / neutral / curious / energized（标签，颜色编码）

**Signal：** 一句对认知状态的洞察（Gemini 生成）

### 后端：`POST /api/sessions/{sid}/pulse`

```python
# 使用最近 6 条消息（3轮对话）
# Gemini 2.5 Flash，thinking_budget=0，0.3 temperature
# 返回: {confidence, state, clarity(1-5), signal}
# 速度快（非阻塞），失败时返回默认值，不影响主流程
```

### 前端

```javascript
// [DONE] 后 400ms 异步触发（不阻塞主流程）
setTimeout(loadPulse, 400);

// 加载已有会话时也触发
if (hasAI) setTimeout(loadPulse, 200);

// renderPulse() — 在 map-body 顶部插入 pulse-section
```

### CSS 颜色系统

```css
.pulse-state.anxious  → red tint
.pulse-state.conflicted/cautious → amber tint
.pulse-state.neutral  → muted border
.pulse-state.curious  → accent (blue) tint  ← 鼓励好奇心
.pulse-state.energized → green tint  ← 正向信号
```

---

## 为什么这个功能有"护城河"

1. **只有 Clarity 有足够的上下文** — Socratic 对话产生了认知状态数据，日记型工具没有这个数据
2. **决策专用** — "curious" 和 "energized" 在决策语境下意义完全不同（Rosebud 的情绪标签是通用的）
3. **实时反馈** — 不是事后总结，是当下意识提升
4. **潜意识镜像** — 用户可能不知道自己在焦虑，Clarity 帮他看到

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| Python 语法检查 | ✅ |
| `/api/sessions/nonexistent/pulse` → 返回默认值，不崩溃 | ✅ |
| 本地服务器：pulse-section CSS + loadPulse JS | ✅ |
| rsync 部署 + systemctl restart → active | ✅ |
| 生产服务器：pulse-section 代码存在 (5 matches) | ✅ |

---

## Clarity v1.8 — 护城河更新

| 层级 | 功能 | 竞品能复制? |
|------|------|------------|
| **情绪层（新）** | **Emotional Pulse（决策实时认知分析）** | **极难 — 需要 Socratic 对话数据** |
| 体验层 | Dark Mode + Command Palette | 容易复制 |
| 入口层 | Onboarding + Voice | 中等 |
| 记忆层 | Thinking DNA + Outcome insights | 难（需要时间积累）|
| 时间层 | DNA Evolution Timeline | 极难 |
| 回流层 | Weekly Digest | 极难（需要所有数据层）|

---

## 下轮（Round 20）候选

1. **思维对比模式** — "你现在的想法和 3 个月前不一样了" — 直接利用 DNA Evolution 数据
2. **真实 Stripe 集成** — Revenue 里程碑
3. **Pulse 历史追踪** — 展示多个会话的情绪趋势图
4. **Share page 显示 Pulse** — 分享时展示决策时的情绪状态
