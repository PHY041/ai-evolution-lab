# Round 22 — Thought Contrast Mode (Growth Signal)

**Date:** 2026-03-18
**竞品触发：** Mindsera 2.0 新增情绪气泡时间线（按时间段查看情绪分布），是日记型通用情绪追踪
**Clarity 的反击：** 决策专用跨时间对比 — "当你在做类似决策时，你的思维模式发生了什么变化？"

---

## 竞品分析（Round 22 开始前）

| 竞品 | 时间维度功能 | 局限 |
|------|------------|------|
| Mindsera 2.0 | 情绪气泡时间线 | 通用情绪，不是决策专用 |
| Rosebud | Intention Setting + 年度提醒 | 设目标，但不对比思维变化 |
| Reflection | 历史日记浏览 | 线性时间轴，无 AI 对比分析 |
| 所有竞品 | — | **无一个**能说出"你的决策模式在过去 N 个月里具体变化了什么" |

**空白机会：** Clarity 有多轮 DNA 快照（R10 建立）。可以用这些快照做跨时间的决策模式对比，生成个性化的成长洞察。

---

## 做了什么

### 功能：◎ Growth Signal

**位置：** Thinking Map 面板，Emotional Pulse 下方（每次 AI 响应后 1.4 秒触发）

**触发条件：** 需要 2+ 个 DNA 快照（即用户已有足够的历史积累）

**输出：** 一句话个性化成长洞察 + 时间参考（"vs 3mo ago"）

**示例输出：**
> "You're approaching this with more decisiveness — past decisions triggered recurring tension around uncertainty."

### 后端：`POST /api/sessions/{sid}/contrast`

```python
# 1. 获取最新 2 个 DNA 快照
# 2. 提取各自的 decision_style + tensions + blind_spots
# 3. 结合当前会话最近 4 条消息
# 4. Gemini 生成 ≤20 词的成长洞察
# 5. 计算相对时间（Nd ago / Nw ago / Nmo ago）
# 6. 若无差异 → 返回 {has_insight: False}（不显示任何东西）
```

**健壮性：**
- 少于 2 个快照 → 静默不显示（新用户不看到空卡片）
- 会话无 AI 响应 → 静默不显示
- Gemini 返回 NO_CONTRAST → 静默不显示
- 任何异常 → 静默不显示（不影响主流程）

### 前端：`loadContrast()` + `renderContrast(d)`

```javascript
// 触发时序：
// [DONE] → 400ms → loadPulse
// [DONE] → 1400ms → loadContrast（在 pulse 渲染完成后）

// 加载已有会话：
// 200ms → loadPulse
// 900ms → loadContrast
```

**UI 位置：** 插入在 `#pulseSection` 后，比 Thinking Map 内容先显示

### CSS 设计

```css
/* 绿色主题 — 区别于蓝色 pulse，代表成长/积极变化 */
.contrast-section { background: rgba(74,222,128,.04) }  /* 暗色下微绿底 */
.contrast-label { color: var(--green) }   /* ◎ Growth Signal */
.contrast-bar { background: var(--green); height: 2px; width: 32px }
.contrast-since { margin-left: auto; color: var(--muted) }  /* vs 3mo ago */
```

---

## 护城河价值

| 维度 | 为什么无法复制 |
|------|-------------|
| **数据要求** | 需要几个月的 DNA 快照积累，新产品做不到 |
| **决策专用** | 分析的是决策模式，不是通用情绪 |
| **个性化深度** | 引用用户自己的 tensions/blind_spots，不是模板 |
| **实时上下文** | 结合当前会话主题 + 历史模式，而不是离线报告 |

**用户感受：** "这个工具比我自己更了解我的思维方式。"

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| Python 语法检查 | ✅ |
| rsync 部署 | ✅ |
| systemctl restart → active | ✅ |
| 新用户（0 快照）→ 静默不显示 | ✅ (has_insight: False 路径) |

---

## 下轮（Round 23）候选

1. **真实 Stripe 集成** — Revenue 里程碑，把 Pro 从"代码解锁"变成真实付费
2. **Copy 按钮** — AI 消息 hover 显示复制按钮（R20 hover lift 已铺垫）
3. **Share page 显示 Pulse + Growth Signal** — 分享时展示决策情绪状态，增强病毒传播深度
4. **Notification / 回流钩子** — 7 天未登录 → 邮件提醒（配合 Weekly Digest 的 email 基础设施）
