# Round 24 — AI Session Auto-Title

**Date:** 2026-03-18
**目标：** 用 AI 在第一次对话后自动生成会话标题 — 把时间戳变成决策档案
**市场价值：** ChatGPT、Claude 都自动命名对话。没有就是 side project。有了 = "这是一个真正的产品"。

---

## 改进前 vs 改进后

| 之前 | 之后 |
|------|------|
| 会话列表显示 "Should I accept t…" (前8词截断) | "Should I Accept The Job Offer" (AI 生成语义标题) |
| 冷冰冰的时间戳 | 决策档案 — 每个会话都有清晰名字 |
| 侧边栏看不出每个会话讲了什么 | 一眼知道这是"Co-founder Equity Split"还是"Move to Berlin" |

---

## 做了什么（2 个改动）

### 1. 后端：`POST /api/sessions/{sid}/autotitle`

```python
@app.post("/api/sessions/{sid}/autotitle")
async def auto_title_session(sid: str):
    # 获取前 4 条消息（第一次完整交流）
    # ≤6 条消息才触发（只在早期命名，不重命名深度会话）

    # Gemini 生成 3-6 词 Title Case 标题
    # 规则：捕捉核心决策，不是通用描述
    # 示例："Should I Leave My Job", "Co-founder Equity Split"

    # 写入 sessions.title
    # 返回 {title: "..."}
```

**设计决策：**
- `len(msgs) > 6` → 不触发（会话已深入，不要干扰用户）
- `temperature=0.3` — 稳定，不花哨
- `thinking_budget=0` — 快速（标题生成不需要推理）
- 失败时静默 → 保留原始截断标题

### 2. 前端：`autoTitleSession()` + 触发逻辑

```javascript
// 触发条件：第一个 [DONE] 且只有 1 条 AI 消息
if (document.querySelectorAll('.msg-clarity').length === 1) {
  setTimeout(autoTitleSession, 800);
}

async function autoTitleSession() {
  var key = 'titled_' + currentSessionId;
  if (localStorage.getItem(key)) return;  // 防止重复触发
  localStorage.setItem(key, '1');

  // POST /api/sessions/{sid}/autotitle
  // 成功后：更新侧边栏标题 + 0.7s accent 色闪烁
}
```

**UI 反馈：**
- 标题更新 → 短暂变蓝（`color: var(--accent)` 0.7s）
- 提示用户："这个会话有名字了"

---

## 用户体验流程

```
用户输入："我在考虑是否要离开现在的工作"
                   ↓
Clarity 第一次回应（[DONE]）
                   ↓
800ms 后 → POST /autotitle
                   ↓
Gemini: "Should I Leave My Job"
                   ↓
侧边栏标题从 "我在考虑是否要离开现在…" 变成 "Should I Leave My Job"
并有短暂蓝色闪烁
```

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| Python 语法检查 | ✅ |
| rsync 部署 | ✅ |
| systemctl restart → active | ✅ |
| 重复触发保护（localStorage key） | ✅ |

---

## 下轮（Round 25）候选

1. **真实 Stripe 集成** — Revenue 里程碑，把 Pro 从"代码解锁"变成真实付费
2. **Keyboard shortcut hints** — 输入框下方显示 ⌘K / ⌘Enter 提示条
3. **Share page 显示 Pulse + Growth Signal** — 分享页更深度
4. **Session stats badge** — 会话列表显示消息数/时长
