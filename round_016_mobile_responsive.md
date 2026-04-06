# Round 16 — Mobile Responsive

**Date:** 2026-03-18
**目标：** 让 Clarity 在手机上感觉和桌面一样流畅——语音输入已经催化了移动使用
**市场价值：** 58% 的 SaaS 定价页流量来自移动端。手机上的 Clarity 必须是产品级体验，不能是"将就用"。

---

## 竞品分析（Round 16 开始前）

**2026 移动端 AI 工具趋势：**
- 底部导航栏（Bottom Nav）全面替代汉堡菜单 — iOS/Android 原生感
- `env(safe-area-inset-*)` 已是标配 — 刘海屏/动态岛安全区
- 触控目标 ≥ 48px — 手机误触率降低
- `viewport-fit=cover` — 全面屏充分利用

**Clarity R14 前的问题：**
- 手机打开 = 只有聊天栏，Sessions/DNA/Map 完全看不到
- 输入框没有 safe area 保护，部分手机被 home indicator 遮住
- 按钮太小（42px），手机上容易误触

---

## 做了什么

### 1. viewport-fit=cover

```html
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
```

允许页面内容延伸到刘海/动态岛区域，然后用 safe area insets 精准填充安全区。

### 2. Mobile Bottom Navigation Bar

**位置：** `position:fixed;bottom:0`，覆盖所有页面内容上方

**4 个标签：**
- ≡ Sessions — 聊天历史列表
- ◇ Chat — 主对话（默认）
- ◎ DNA — Thinking DNA profile
- ◈ Map — Thinking Map

**样式：**
```css
.mobile-nav{position:fixed;bottom:0;left:0;right:0;z-index:150;
  background:var(--surface);border-top:1px solid var(--border);
  padding-bottom:env(safe-area-inset-bottom,0px)}
.mnav-btn{flex:1;min-height:52px;color:var(--muted);transition:color .12s}
.mnav-btn.active{color:var(--accent)}
```

### 3. Mobile Panel Switching JS

```javascript
function switchMobilePanel(panel) {
  if (window.innerWidth > 680) return; // desktop not affected
  // Toggle mob-show / mob-hide classes
  // aside.mob-show → Sessions or DNA
  // .map-panel.mob-show → Map
  // .chat-panel.mob-hide → hidden when not on chat
}
```

Tapping DNA tab → `switchTab('profile')` automatically switches sidebar tab.

### 4. Safe Area + Touch Targets

```css
@media(max-width:680px) {
  .input-bar { padding-bottom: max(14px, env(safe-area-inset-bottom)) }
  .btn-send { height:48px }  /* 44px+ touch target */
  .btn-mic { width:48px; height:48px }
  .messages { padding:16px 14px }  /* tighter on small screens */
}
```

---

## 技术细节

- `display:none!important` + `display:flex!important` — 需要覆盖 `@media(max-width:900px)` 规则
- `.main{position:relative}` on mobile — allows absolute-positioned aside/map overlays
- `100dvh` — Dynamic Viewport Height，解决手机地址栏高度变化问题
- `-webkit-tap-highlight-color:transparent` — 消除 iOS tap 高亮蓝色

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| Python 语法检查 | ✅ |
| 本地服务器：mobile-nav + mnav-btn + switchMobilePanel | ✅ |
| viewport-fit=cover | ✅ |
| rsync 部署到生产服务器 | ✅ |
| `systemctl restart clarity` → active | ✅ |

---

## 用户体验故事

```
用户在地铁上用手机打开 Clarity：
  → 全屏聊天界面（干净，不挤）
  → 底部 4 个标签：≡ ◇ ◎ ◈
  → 点 ◉ 语音按钮 → 说出决策问题
  → Clarity 开始 Socratic 追问
  → 想看历史？点 ≡ → Sessions 弹出
  → 想看 DNA？点 ◎ → DNA profile 弹出
  → 没有任何内容被裁剪，safe area 完整

vs R15 之前：
  → 手机打开只有聊天栏
  → Sessions/DNA/Map 不可访问
  → 输入框被 home indicator 遮挡（部分手机）
```

---

## Clarity v1.5 — 完整护城河图（16轮后）

| 层级 | 功能 | 唯一性 |
|------|------|--------|
| 设备层 | Mobile Responsive + Bottom Nav + Safe Area | 中（基础设施，必须有）|
| 体验层 | Dark Mode + Command Palette + 流式光标 | 高（付费意愿信号）|
| 入口层 | Onboarding Flow + Voice Input | 中（直接反击 Rosebud）|
| 对话层 | Socratic 思考协议 | 低（ChatGPT 能做）|
| 分析层 | 4 Lenses 决策视角 | 中（Mindsera 类似）|
| 记忆层 | Thinking DNA + outcome_insights | 高（无竞品）|
| 时间层 | DNA Evolution Timeline | 极高（无竞品）|
| 检索层 | Session Search（决策历史） | 高（决策专属）|
| 结果层 | 30天 check-in → DNA 学习 | 极高（无竞品）|
| 回流层 | Weekly Digest（跨层综合） | 极高（需要所有数据层）|

---

## 下轮（Round 17）候选

1. **真实 Stripe 集成** — 接入真实支付（Revenue 里程碑）
2. **Pricing page 优化** — 独立定价页，而不是 modal
3. **Typography 升级** — 标题字体更有个性（Linear/Notion 风格）
4. **Skeleton loaders** — AI 响应前的加载骨架屏

**推荐下轮：真实 Stripe 集成** — UI 已 Pro 级 + 移动端已完整（16轮！）。下一步验证付费意愿是关键里程碑。
