# Round 0 — Baseline · Clarity v0.1

**Date:** 2026-03-18
**Duration:** ~45 min
**Skills used:** research-deep, lenny-mentor

---

## 研究结论

### 最强信号（a16z Big Ideas 2026）
> "All our tools are for making, not for thinking. Tools for exploration — we don't really have any modern products outside of how the LLMs themselves have emerged as thinking partners."

这是 2026 年最大的产品空白之一。

### 支撑数据
- 80%+ 企业用 AI 无生产力提升（BCG 2025）
- 77% 员工说 AI 增加了他们的工作量（AI burnout paradox）
- YC S25: 最热门方向是"agentic AI that actually does your work" — 但没人做"帮你想清楚该做什么"

### Lenny Mentor 核心洞察

**JTBD（Teresa Torres）：**
> "当我面对一个模糊的决定，我需要一个结构化的方式帮我想清楚，这样才能有信心地行动。"

**April Dunford 竞争定位：**
- 竞争对手不是 ChatGPT，而是 status quo：在 Notes 里乱写、朋友圈求助、辗转反侧睡不着
- 40% 的用户选择"不做决定"——Clarity 要对抗的是决策瘫痪

**Shreyas Doshi LNO：**
- 思考是最高 Leverage 的任务（L task）
- 对 L tasks 要让内心的完美主义者发光
- Clarity 服务的正是这类任务

---

## 构建日志

### 技术决策
- 选择 FastAPI + 内嵌 HTML：零依赖，一文件启动，降低 Round 0 的摩擦
- 选择 gpt-5.2：用户 CLAUDE.md 指定，性能最强
- 流式输出：让思考过程可见，增加"AI 在认真想"的感知

### Debug 记录
1. **Bug**: `max_tokens` 参数在 gpt-5.2 中不支持
   - **Fix**: 改为 `max_completion_tokens`
   - **Root cause**: gpt-5.2 是新一代模型，API 参数更新了

### 核心 Prompt 设计
Socratic 思考协议，5 个结构化输出块：
```
🎯 CORE TENSION      — 两件事的冲突
🔍 HIDDEN ASSUMPTION — 隐藏的假设
❓ THE KEY QUESTION  — 最重要的一个问题
🗺️ UNEXPLORED ANGLES — 未考虑的角度
💡 NEXT MOVE         — 24 小时内的行动
```

---

## 产出文件

- `clarity-app/app.py` — 完整应用（459 行）
- `current_state.md` — 当前状态快照
- 服务运行于 http://localhost:8765

---

## 下轮预告

Round 1 目标：会话持久化（SQLite）+ Thinking Map 导出（Markdown）

预计工时：~30 min
预计价值：⭐⭐⭐⭐ (从"用一次就丢"变成"真正的思考记录")
