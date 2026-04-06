# Round 14 — Voice Input

**Date:** 2026-03-18
**目标：** 用说话代替打字 — "把你的决定说出来，Clarity 来帮你想清楚"
**市场价值：** 直接反击 Rosebud 新推出的 Call Mode。Clarity 的声音输入更即时 — 说完就开始 Socratic 追问，不是录音后再回复。

---

## 竞品分析（Round 14 开始前）

**Rosebud 2026：**
- 新推出 **Call Mode** + 语音转录
- 用户通过语音"打电话"给 Rosebud → AI 之后回复
- 异步模式：说 → 等 → 收到文字回复

**Clarity 的反击：**
- 声音输入是**同步、实时的**
- 说完 → 文字出现在输入框 → 直接进入 Socratic 对话
- 更快、更自然：像对人说话一样对 Clarity 说话
- 用浏览器原生 Web Speech API — 零成本、零延迟

**Life Note 威胁：**
- 1000+ 历史名人作为"思维导师"（Jobs, Aristotle, etc.）
- 但 Clarity 的 4 Lenses 已经覆盖了多视角功能（Stoic/Entrepreneur/Analyst/Devil's Advocate）

---

## 做了什么

### 技术实现：Web Speech API

**零成本：** 使用浏览器原生 `SpeechRecognition` API，无需后端、无需 API key。
**支持：** Chrome/Edge（桌面+移动），Safari 15+（需 webkit 前缀）。

### 🎤 麦克风按钮

**位置：** 输入框 和 发送按钮 之间
**样式：**
- 默认：灰色边框圆角按钮（◉ 图标）
- Active（录音中）：红色 + 脉冲动画
- 不支持时：自动隐藏（`display:none`）

### 录音行为

```
用户点击 ◉ 按钮：
  → 浏览器请求麦克风权限
  → isRecording = true
  → recognition.start()
  → 按钮变红 + 脉冲动画
  → 输入提示: "🔴 Listening… click ◉ to stop"

用户说话：
  → onresult 事件 → transcript 追加到 textarea
  → autoResize 保持高度正确

用户再次点击 ◉ 或发送：
  → recognition.stop()
  → 按钮恢复默认
  → 提示恢复: "⌘↵ send · ◉ speak"
  → 可以编辑后发送，或直接发送
```

### 边界处理

- **Continuous mode** — 说话停顿不会自动停止（`continuous: true`）
- **Interim results** — 实时显示，不是等句子完成
- **voice-base 属性** — 追踪已确认文字 + 当前 interim 文字，防止覆盖
- **发送时自动停止录音** — `sendMessage()` 开头检查 `isRecording`
- **错误处理** — `no-speech` 不报错（正常静默），其他错误停止录音UI
- **优雅降级** — 不支持的浏览器：麦克风按钮隐藏，输入提示不变

---

## CSS 亮点

```css
.btn-mic.active {
  border-color:#ef4444;
  color:#ef4444;
  background:#fff1f2;
  animation:mic-pulse 1.2s ease-in-out infinite
}
@keyframes mic-pulse {
  0%,100% { box-shadow:0 0 0 0 rgba(239,68,68,.3) }
  50%      { box-shadow:0 0 0 6px rgba(239,68,68,0) }
}
```
录音时的红色脉冲圆圈 — 视觉反馈清晰，不会误操作。

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| 页面包含 toggleVoice, initVoice, btn-mic, SpeechRecognition | ✅ |
| Python 语法检查 | ✅ |
| 本地服务器验证 | ✅ |
| rsync 部署到生产 | ✅ |
| `systemctl restart clarity` → active | ✅ |
| 生产服务器验证：toggleVoice + SpeechRecognition 存在 | ✅ |

---

## 用户体验故事

```
用户在通勤路上用手机打开 Clarity：
  "我不想打字，说话更快"
  → 点击 ◉ 按钮（红色脉冲开始）
  → "I'm thinking about whether to take this new job offer..."
  → 文字实时出现在输入框
  → 停止录音
  → 可以补充/修改
  → 发送 → Clarity 开始 Socratic 追问

vs Rosebud Call Mode：
  说话 → 等待 → AI 之后回复
  Clarity：说话 → 立刻 Socratic 对话

这就是为什么 Clarity 是思考伙伴，不是录音机。
```

---

## Clarity v1.3 — 完整护城河图（14轮后）

| 层级 | 功能 | 唯一性 |
|------|------|--------|
| 入口层 | Onboarding Flow + Voice Input | 中（直接反击 Rosebud 声音模式）|
| 对话层 | Socratic 思考协议 | 低（ChatGPT 能做）|
| 分析层 | 4 Lenses 决策视角 | 中（Mindsera 类似）|
| 记忆层 | Thinking DNA + outcome_insights | 高（无竞品）|
| 时间层 | DNA Evolution Timeline | 极高（无竞品）|
| 检索层 | Session Search（决策历史）| 高（决策专属）|
| 结果层 | 30天 check-in → DNA 学习 | 极高（无竞品）|
| 回流层 | Weekly Digest（跨层综合）| 极高（需要所有数据层）|

---

## 下轮（Round 15）候选

1. **真实 Stripe 集成** — 接入真实支付（Revenue 里程碑）
2. **"Clarity Wrapped"** — 月度决策总结，类 Spotify Wrapped，病毒传播
3. **Mobile responsive** — 语音输入催化了移动端使用，需要优化手机 UI
4. **Related Sessions** — 推荐历史相关思维过程

**推荐下轮：真实 Stripe 集成** — 产品功能已非常完整（14 轮！），是时候验证付费意愿。接入真实 Stripe Checkout + Webhook，把 Pro 从"代码解锁"变成真实付费用户。这是产品从"工具"走向"生意"的关键一步。
