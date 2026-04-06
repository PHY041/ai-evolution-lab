# Round 13 — Onboarding Flow

**Date:** 2026-03-18
**目标：** 新用户第一次打开 Clarity 就能在 60 秒内到达"哇时刻"
**市场价值：** 所有竞品（Mindsera/Rosebud/Reflection）都在争夺 <3 分钟的"aha moment"。Clarity 有 12 个强力功能，但新用户不知从哪里开始。

---

## 竞品分析（Round 13 开始前）

**Rosebud 2026：**
- "Wrapped" 年度总结（类 Spotify Wrapped）— 病毒传播
- 每年 intention-setting + year-round reminders

**Mindsera 2.0：**
- <3 分钟到达第一次 journal
- 情绪频率分析 + AI 艺术图（可分享）
- 自然语言搜索

**关键威胁：** 两者都在快速降低"首次使用"门槛。新用户留存窗口在缩短。
**Clarity 的问题：** 功能完整但入口体验是空白 — 用户不知道从哪里开始。

---

## 做了什么

### 1. Welcome Overlay（首次访问显示）

**触发条件：**
- `localStorage.getItem('onboarding_done')` 为 null
- 且 API `/api/sessions` 返回空数组

**内容：**
- Title: "Think before you decide."
- Subtitle: "Clarity doesn't give you answers. It asks the questions that actually matter."
- **4 个决策启动器 chip：**
  - Career change
  - Big move
  - New project
  - Relationship
- **Or type your own** — 自定义 input + "Start →" 按钮
- **Skip for now** — 跳过链接

**行为：**
- 点击 chip → `startWithPrompt(text)` → 自动填充 mainInput + 发送
- 自定义输入 Enter/按钮 → `startWithCustom()` → 同上
- Skip → `dismissOnboarding()` → 设置 `onboarding_done = 1`

### 2. Hint Bar（渐进式功能发现）

**位置：** `.chat-panel` 顶部，`.messages` 上方

**触发逻辑（在每次 `[DONE]` 后检查）：**
- 第一次 AI 响应：`hint_lenses_shown` 未设置 → 显示 Lenses 提示
- 之后：`hint_dna_shown` 未设置 + 4+ 条消息 → 显示 DNA 提示

**提示文案：**
- Lenses: "Try ◈ Lenses for 4 perspectives on this decision (Stoic, Devil's Advocate, Entrepreneur, Analyst)"
- DNA: "After a few sessions, check 'My DNA' to see the thinking patterns Clarity detects in you."

**可手动关闭**（× 按钮）

### 3. 空状态改进（Sessions 列表）

从 "No sessions yet. Start thinking below." 改为：
```
◇（accent 色）
Your decision history
每个 session 都永久保存在这里 — 可搜索。
```
— 强调持久性和可搜索性，而不是空白

---

## 技术细节

**纯前端实现（无新 API）：**
- `checkOnboarding()` — 在 `init()` 末尾调用，检查 localStorage + 会话数
- `dismissOnboarding()` + `startWithPrompt()` + `startWithCustom()` — 覆盖所有使用路径
- `showHintBar(text)` + `dismissHint()` — hint bar 控制
- `onboarding_done`、`hint_lenses_shown`、`hint_dna_shown` — localStorage 状态键

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| 页面包含 onboardingOverlay, onboarding-chip, hintBar | ✅ |
| checkOnboarding, startWithPrompt 函数存在 | ✅ |
| 本地服务器验证 | ✅ |
| rsync 部署到生产服务器 | ✅ |
| `systemctl restart clarity` → active | ✅ |
| 生产服务器验证：onboardingOverlay + startWithPrompt 存在 | ✅ |

---

## 用户体验故事

```
新用户从朋友的分享链接点进来：
  → 看到 "Start your own session →" CTA
  → 点击 → 进入 http://101.47.159.90/

  第一次访问：
  → 全屏覆盖：◇ "Think before you decide."
  → 看到 4 个 chip，点击 "Career change"
  → Overlay 消失，AI 立刻开始思考协议
  → 30 秒后：蓝色提示栏出现 "Try ◈ Lenses..."
  → 用户惊讶："这 AI 真的在帮我想清楚"
  → 设置 DNA → 订阅 Weekly Digest
  → 留下来了
```

这是 Mindsera 做不到的（Mindsera 是情绪日记，不是决策工具）。
这是 Rosebud 做不到的（Rosebud 没有决策启动器）。

**激活漏斗的关键节点：访问 → 第一次发送 → "哇时刻"，现在打通了。**

---

## Clarity v1.2 — 完整护城河图（13轮后）

| 层级 | 功能 | 唯一性 |
|------|------|--------|
| 入口层 | Onboarding Flow（决策启动器） | 中（有同类但不是决策专属）|
| 对话层 | Socratic 思考协议 | 低（ChatGPT 能做）|
| 分析层 | 4 Lenses 决策视角 | 中（Mindsera 类似）|
| 记忆层 | Thinking DNA + outcome_insights | 高（无竞品）|
| 时间层 | DNA Evolution Timeline | 极高（无竞品）|
| 检索层 | Session Search（决策历史） | 高（决策专属）|
| 结果层 | 30天 check-in → DNA 学习 | 极高（无竞品）|
| 回流层 | Weekly Digest（跨层综合）| 极高（需要所有数据层）|

---

## 下轮（Round 14）候选

1. **真实 Stripe 集成** — 接入真实支付（Revenue）
2. **Email 实际发送** — SendGrid/Resend，Weekly Digest 真正投递
3. **"Clarity Wrapped"** — 类 Rosebud/Spotify Wrapped，年度/月度决策总结（病毒传播）
4. **Related Sessions** — session 结束后推荐历史相关思维过程

**推荐下轮：真实 Stripe 集成** — 现在有完整产品 + 好的 onboarding，是时候接入真实支付，把 Pro 从"代码解锁"变成"真实付费"。Revenue validation 是下一个里程碑。
