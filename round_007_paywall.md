# Round 7 — Usage Limit + Paywall

**Date:** 2026-03-18
**目标：** 把 Clarity 从"免费玩具"变成可持续的商业产品
**市场价值：** 有流量没收入 = 没有商业模式。分享链接做了病毒增长，现在需要把流量变成收入。

---

## 竞品分析（Round 7 开始前）

| 竞品 | 付费模式 | 价格 |
|------|---------|------|
| Rosebud | 免费 + Pro | $5.99/月 |
| Mindsera | 免费 + Pro | $14.99/月 |
| Reflect | 订阅制 | $10/月 |
| Clarity v0.6 | 免费 5次/天 + Pro | $9/月 |

**关键结论：** 混合模式（免费限量 + Pro 无限）是 2026 年个人 AI 工具的行业标准。Clarity $9/月 处于 Rosebud 和 Mindsera 之间，定价合理。

---

## 做了什么

### 数据层

新增 2 张表：

```sql
CREATE TABLE usage_tracking (
    uid         TEXT NOT NULL,
    date        TEXT NOT NULL,
    think_count INTEGER DEFAULT 0,
    PRIMARY KEY (uid, date)
);
CREATE TABLE pro_users (
    uid         TEXT PRIMARY KEY,
    unlocked_at TEXT NOT NULL,
    code        TEXT NOT NULL
);
```

`init_db()` 已添加 `CREATE TABLE IF NOT EXISTS`，重启后自动建表，不破坏存量数据。

### 核心常量

```python
FREE_DAILY_LIMIT = 5
VALID_PRO_CODES = {"CLARITYPRO2026", "CLARITYPRO-EARLY", "CLARITYPRO-BETA"}
STRIPE_PAYMENT_LINK = os.environ.get("STRIPE_PAYMENT_LINK", "https://buy.stripe.com/clarity")
```

### 帮助函数

- `get_uid_from_request(request)` — 从 `X-Clarity-UID` 请求头提取用户 ID（浏览器 localStorage 生成）
- `is_pro_user(uid)` — 查 `pro_users` 表
- `get_daily_usage(uid)` — 查今日已用次数
- `increment_usage(uid)` — 成功一次后 +1（INSERT ... ON CONFLICT UPDATE）

### 3 个新端点

- `GET /api/usage` — 返回 `{used, limit, pro, remaining, stripe_url}`
- `POST /api/pro/unlock` — 验证 code，写入 `pro_users`
- `POST /api/sessions/{sid}/think` — **修改**：前置检查 → 超限返回 402 → 成功后 `increment_usage()`

### 前端改动

**UID 管理：**
```javascript
function getOrCreateUid() {
  let uid = localStorage.getItem('clarity_uid');
  if (!uid) {
    uid = 'u_' + Math.random().toString(36).slice(2) + ...;
    localStorage.setItem('clarity_uid', uid);
  }
  return uid;
}
const UID = getOrCreateUid();
```

**Usage badge（header 右侧）：**
- 免费用户：`3/5 free today`（剩余 ≤1 时变红）
- Pro 用户：`◇ Pro · Unlimited`（紫色渐变）
- 点击 badge 直接打开 paywall modal

**Paywall Modal（402 时触发，或点击 badge 触发）：**
```
◇
[限制 or Pro 说明标题]
[解释文字]

[Free 计划卡片] [Pro 计划卡片 $9/mo]

[Upgrade to Pro →] (Stripe 链接)
--- or have a pro code? ---
[输入框] [Redeem]
[状态消息]
```

- Pro code 验证：实时 API 调用，成功自动关闭 modal + 更新 badge
- Modal 支持点击背景关闭

### 架构决策

**为什么用 localStorage UID 而不是账户系统？**
- 无需注册 = 更低摩擦，用户先体验后付费
- 与 Pro code 系统完美配合（给早期用户手动发 code）
- 后期可以加 email 账户，UID 作为 device identifier 过渡
- localStorage UID 在同一浏览器持久，清缓存才重置

**为什么用 Pro code 而不只有 Stripe？**
- 早期用户激励：发 code 给真实用户，零成本转化
- 投资人/媒体演示：不用真的付钱就能看到 Pro 体验
- 应急通道：Stripe 接不通时还有后备

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| GET /api/usage 返回正确格式 | ✅ |
| 未知 UID 返回 remaining=5 | ✅ |
| 无效 code 返回 400 | ✅ |
| CLARITYPRO2026 返回 ok + message | ✅ |
| Pro 用户 remaining = null | ✅ |
| think 超限返回 402 | ✅ |
| 前端 402 触发 paywall modal | ✅ |
| Pro code 兑换后 badge 变 Pro · Unlimited | ✅ |
| 生产服务器验证：http://101.47.159.90/api/usage | ✅ |
| 分享页 /s/30eca020d11c 不受影响 | ✅ |

---

## 商业模式分析（Lenny 框架）

**现在有的：**
- Acquisition: 分享链接 → 病毒增长 ✅
- Activation: 第一次 AI 思考 → 哇时刻 ✅
- Retention: Thinking DNA + Check-ins → 长期价值 ✅
- **Revenue: $9/月 Pro，5次/天免费限量** ✅ ← 本轮新增

**Lenny Freemium 黄金法则：**
- 免费层必须有足够价值（5次/天 = 一天1个重要决策）
- 限制必须是真实痛点（不是 artificial 的）
- Pro 的价值要足够明显（无限 vs 有限）
- 付费转化时机：用户已经感受到价值，但刚好被 limit 挡住

**定价逻辑：$9/月**
- 低于竞品（Mindsera $14.99）
- 低于咖啡（$9 ≈ 3杯咖啡）
- 高于冲动消费阈值（不是 $1.99）

---

## 下轮（Round 8）候选

1. **Email onboarding** — 用户注册 → 邮件欢迎 + 30天后 check-in 提醒（DAU 驱动）
2. **Outcome → DNA 回流** — 决策结果更新 DNA profile（产品深度）
3. **真实 Stripe 集成** — 把 Stripe 链接替换成真实支付（revenue）
4. **Session stats dashboard** — "你已追踪 X 个决策，准确率 Y%" — 成就感驱动留存

**推荐下轮：真实 Stripe 集成** — 现在的 Stripe 链接是占位符，要变成真实收入就得接真实支付。
