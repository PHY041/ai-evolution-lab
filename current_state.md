# Clarity — AI Thinking Partner
## AI Evolution Lab · Current State

**Last updated:** 2026-03-19
**Version:** v3.2
**Round:** 33 — Mobile Swipe Panel Navigation
**Status:**
- ✅ **LIVE** App: http://101.47.159.90/
- ✅ **LIVE** Landing: http://101.47.159.90/landing
- ✅ **LIVE** Share example: http://101.47.159.90/s/30eca020d11c
- ✅ **LIVE** Usage API: http://101.47.159.90/api/usage
- ✅ Local: http://localhost:8765

---

## 产品是什么

**Clarity** — AI 思考伙伴。不帮你执行，帮你想清楚。

**一句话定位：** "Think before you decide."

**核心差异：**
- vs ChatGPT：Clarity 问你问题，不给你答案
- vs Notion：Clarity 主动 push back，不只是存储
- vs Coach：$20/月，随时可用，记得你所有决策历史
- vs Mindsera/Rosebud：Clarity 追踪决策结果 + 可分享思考过程（无竞品有此功能）

---

## 当前功能

| 功能 | 状态 |
|------|------|
| Socratic 思考协议 | ✅ |
| Gemini 2.5 Flash 流式响应 | ✅ R3 |
| 实时 Thinking Map | ✅ |
| SQLite 持久化 | ✅ R1 |
| 会话列表/切换/删除 | ✅ R1 |
| Markdown 导出 | ✅ R1 |
| Landing page | ✅ R2 |
| Thinking DNA（跨会话模式识别） | ✅ R3 |
| Decision Outcome Tracker | ✅ R4 |
| 公网部署（systemd + nginx） | ✅ R5 |
| Shareable Sessions（`/s/{id}`） | ✅ R6 |
| Usage Limit（5次/天免费） | ✅ R7 |
| Pro Paywall（code unlock + Stripe 链接） | ✅ R7 |
| 4 Lenses（多视角决策分析） | ✅ R8 |
| Outcome → DNA 回流（结果反哺记忆） | ✅ R9 |
| DNA Evolution Timeline（成长时间线） | ✅ R10 |
| Session Search（决策历史搜索） | ✅ R11 |
| Weekly Digest（跨层综合周报） | ✅ R12 |
| Onboarding Flow（决策启动器 + 渐进提示）| ✅ R13 |
| Voice Input（Web Speech API，实时转录）| ✅ R14 |
| Dark Mode（默认深色 + ☾/☀ 切换）| ✅ R15 |
| Command Palette（⌘K，5 quick actions + session search）| ✅ R15 |
| 流式光标（▊ blinking cursor during AI streaming）| ✅ R15 |
| 消息进入动画（fade + slide 16ms）| ✅ R15 |
| Mobile Responsive（底部导航 + safe area + 面板切换）| ✅ R16 |
| Premium Pricing Page（Pro 优先 + trust signals + 蓝色 CTA）| ✅ R17 |
| Typography Upgrade（antialiased + 26px headline + session 600 weight）| ✅ R18 |
| Emotional Pulse（实时决策认知分析：confidence / clarity / state）| ✅ R19 |
| Micro-interactions（focus glow + btn lift + session accent bar + pane fade）| ✅ R20 |
| Skeleton Loaders & Ghost Empty States（shimmer loading + map ghost preview）| ✅ R21 |
| Thought Contrast Mode（◎ Growth Signal — 跨时间决策模式对比）| ✅ R22 |
| Copy Button on AI Messages（hover 显示 Copy → ✓ Copied 绿色反馈）| ✅ R23 |
| AI Session Auto-Title（首次 AI 响应后自动生成 3-6 词决策标题）| ✅ R24 |
| Decision Stats Widget（侧边栏底部：Decisions / This Month / Tracked / Resolved）| ✅ R25 |
| Progressive Usage Indicator（5-dot depletion bar + escalating urgency text + pulse animation）| ✅ R26 |
| Related Past Decisions（map panel 自动关联历史相似决策，keyword overlap，点击直接跳转）| ✅ R27 |
| Keyboard Shortcut Hints Bar（input 聚焦时 ⌘↵/⌘K/⌥V 快捷键提示 + 实际绑定 ⌥V 语音）| ✅ R28 |
| Decision Activity Heatmap（DNA 面板 13 周 GitHub 风格热力图，4 级深度颜色，hover tooltip）| ✅ R29 |
| Paywall Conversion Upgrade（社会证明 + 结果导向文案 + 年付提示 + 情感化 limitHit 标题）| ✅ R30 |
| Markdown Rendering in Chat（AI 消息渲染 **bold** / *italic* / bullet lists + 段落间距）| ✅ R31 |
| Decision Streak Counter（header 🔥 N 天连续使用，≥7 天脉冲动画，对抗 Stoic/Mindsera）| ✅ R32 |
| Mobile Swipe Navigation（左右滑动切换面板 sessions/chat/map/dna，60px 阈值，斜滑容错）| ✅ R33 |

---

## Shareable Sessions 功能（R6）

**病毒循环：**
1. 用户完成一次思考会话
2. 点击"↗ Share"按钮 → 获得公开链接
3. 分享给朋友 → 朋友看到精美的只读页面（带 Thinking Map + 对话全文）
4. 页面底部大 CTA："Start your own session →"
5. 朋友点击 → 成为新用户

**技术：**
- `sessions` 表新增 `share_id TEXT` + `is_public INTEGER`
- `migrate_db()` 安全地为存量数据加列
- `POST /api/sessions/{sid}/share` → 生成/返回 share URL
- `GET /s/{share_id}` → 服务端渲染只读分享页（含 OG tags）
- UI：map panel 新增 "↗ Share" 按钮 + modal（copy link）

---

## 竞品动态（2026-03，Round 25 更新）

- **Life Note** 新出现：1000+ 历史人物 "Board of Directors" 功能 — 但视角是静态的，Clarity 的 4 Lenses 是从实际对话动态生成，更个性化
- **Storyflow** 主打"空间思维" — 视觉地图型工具，Clarity 的 Thinking Map 是文字型（不同受众）
- **空白机会** — 竞品均无"决策量化统计"（用户自己的数据可视化），这是 Clarity 的独特护城河

## 竞品动态（2026-03）

- **Mindsera** 2.0：用 AI 生成艺术图 做病毒传播（分享图片）→ Clarity 的回应：分享思考过程（更有深度，更有传播价值）；新增情绪气泡时间线 → Clarity 反击：Thought Contrast（更深度，基于实际决策历史）
- **Rosebud**：加了 intention setting + 每日提醒 + Call Mode 改进 → 习惯建立，但不追踪结果，不做跨时间对比
- **Reflection.app**：Nvidia 背书，继续在情绪型日记赛道，无决策专用功能
- **分享链接** 在决策工具领域无竞品，蓝海
- **Thought Contrast** — 跨时间决策模式对比，所有竞品均无此功能（需要月级数据积累）

---

## Paywall 功能（R7）

**商业模式：**
- 免费：5 次思考/天
- Pro：$9/月，无限次
- Pro codes（早期激励）：`CLARITYPRO2026`, `CLARITYPRO-EARLY`, `CLARITYPRO-BETA`

**技术：**
- `usage_tracking(uid, date, think_count)` + `pro_users(uid, unlocked_at, code)` 两张新表
- `X-Clarity-UID` header：浏览器 localStorage UID，无需注册
- `GET /api/usage` → 返回 `{used, limit, pro, remaining, stripe_url}`
- `POST /api/pro/unlock` → code 验证 + 写 DB
- `think` endpoint 前置检查 → 超限返回 402
- 前端：usage badge（header）+ paywall modal（402 触发或 badge 点击）

---

## 4 Lenses 功能（R8）

**直接反击 Mindsera 2.0 AI Minds：**
- Mindsera：通用历史人物视角（"Marcus Aurelius would say…"）
- Clarity：从你的具体对话生成 4 个决策视角，每次都不同

**4 个视角：**
- ⚖ The Stoic：什么可控？什么需要接受？
- ☠ Devil's Advocate：反对当前思路的最强论点/隐藏风险
- 🚀 The Entrepreneur：最快低成本验证实验
- 📊 The Analyst：最关键的缺失数据/证据

**技术：**
- `POST /api/sessions/{sid}/perspectives` → 一次 Gemini 调用，返回 4 个视角 JSON
- `thinking_budget=0`，健壮 JSON 提取（regex）
- 前端："◈ Lenses" 按钮 + 2×2 card grid in map panel

---

## Outcome → DNA 功能（R9）

**完整决策学习闭环：**
1. 用户用 Clarity 思考一个决策
2. 30天后 check-in："结果怎么样？"
3. Gemini 从结果中提取 1-2 条决策模式洞察
4. 洞察写入 `outcome_insights[]` — Clarity 的长期记忆
5. 下次对话时，Clarity 带着这些知识与用户交谈

**实际提取效果（relocate to Singapore）：**
- `"Overestimates difficulty of adapting to new environments"`
- `"Underestimates own resilience when making big decisions"`

**技术：**
- `thinking_profile.outcome_insights TEXT DEFAULT '[]'` (新列，migrate_db 添加)
- `update_dna_from_outcome()` 背景 async 函数，`create_task` 不阻塞响应
- `profile_context_snippet()` 注入 outcome insights 到系统 prompt
- 前端 DNA 标签页新增 "◎ Learned from Outcomes" 区块（绿色左边框）
- DNA Banner 新增 "Past outcomes show:" 行

---

## 还缺什么

- [x] **DNA Evolution Timeline** — 展示 DNA 随时间的变化对比（R10 完成）
- [x] **Session Search** — 跨会话搜索历史决策（R11 完成）
- [x] **Weekly Digest** — 跨层综合周报（R12 完成）
- [x] **Onboarding Flow** — 决策启动器 + 渐进式功能提示（R13 完成）
- [x] **Voice Input** — Web Speech API 实时转录（R14 完成，直接反击 Rosebud Call Mode）
- [x] **Dark Mode + Command Palette** — 产品级 UI，付费意愿信号（R15 完成）
- [x] **Mobile Responsive** — 底部导航 + safe area + 面板切换（R16 完成）
- [ ] **真实 Stripe 集成** — 接入真实支付
- [ ] **Email 实际发送** — SendGrid/Resend 接入，Weekly Digest 真正投递邮箱

---

## Onboarding Flow 功能（R13）

**激活漏斗的关键环节：**
- 首次访问 0 sessions → 全屏 Welcome Overlay
- 4 个决策启动器 chip（Career / Big move / New project / Relationship）
- 自定义输入 → 直接进入思考流
- 第一次 AI 响应后：蓝色 Hint Bar 提示 ◈ Lenses 功能
- 4+ 消息后：提示 DNA 标签页
- 渐进式 → 用户不被功能轰炸，自然发现

**技术：**
- 纯前端 localStorage（`onboarding_done`, `hint_lenses_shown`, `hint_dna_shown`）
- `checkOnboarding()` 在 `init()` 后调用
- Sessions 空状态改为激励性文案 + accent 图标

---

## Weekly Digest 功能（R12）

**回流层 — 无竞品的跨层综合能力：**
- Gemini 综合分析：最近 14 天会话 + 未完成 check-ins + DNA profile
- 4 个固定板块：This Week's Thinking / Still Open / What Clarity Sees / One Question to Sit With
- 邮件订阅：`user_emails` 表存储 UID→email 映射

**技术：**
- `user_emails(uid, email, subscribed_at)` 新表
- `POST /api/subscribe` → 保存邮箱（INSERT OR REPLACE）
- `POST /api/weekly-digest` → Gemini 生成 + 返回订阅状态
- 前端：Header "◈ Weekly Review" 按钮 + digest modal（stats + 正文 + 邮件表单）

---

## Voice Input 功能（R14）

**直接反击 Rosebud Call Mode：**
- Rosebud：说话 → 录音 → AI 之后回复（异步）
- Clarity：说话 → 实时转录 → 立刻进入 Socratic 对话（同步）

**技术：**
- Web Speech API（原生浏览器，零成本零延迟）
- `continuous: true` + `interimResults: true` — 边说边显示
- 红色脉冲 ◉ 按钮（active 状态），不支持时自动隐藏
- 发送时自动停止录音，voice-base 属性防止文字覆盖

---

## Dark Mode + Command Palette 功能（R15）

**把"side project"升级为"值 $20/月的产品"：**
- 深色默认（`#111110` 背景，`#1c1c1a` surface）— 零闪烁主题切换
- ⌘K Command Palette — 5 quick actions + 实时 session 搜索
- 流式光标 ▊ — AI 打字感知，等待变期待
- 消息进入动画 — fade + slide 16ms，感知响应更快

---

## 下轮（Round 16）候选

1. **真实 Stripe 集成** — 接入真实支付（Revenue 里程碑）
2. **Mobile responsive 优化** — 手机端布局优化（语音输入催化了移动使用）
3. **"Clarity Wrapped"** — 月度决策总结，类 Spotify Wrapped，病毒传播
4. **Pricing page 优化** — 把 paywall modal 升级为真正的定价页

**推荐下轮（R17）：真实 Stripe 集成** — UI 已 Pro 级 + 移动端已完整（16轮！）。是时候验证付费意愿：接入真实 Stripe Checkout + Webhook，把 Pro 从"代码解锁"变成真实付费。这是从"工具"走向"生意"的关键一步。
