# Round 27 — Related Past Decisions

**Date:** 2026-03-19
**主题：** 护城河功能 — 跨会话记忆关联
**目标：** 当前会话自动关联历史相似决策，让 Clarity 看起来"了解你"

---

## 核心价值

**护城河效应：**
- 每次使用 Clarity，历史决策越积越多 → 关联越来越准 → 越来越难离开
- 竞品（ChatGPT/Notion）无跨会话关联能力
- 用户感受："Clarity 记得我上次也思考过类似问题"

**付费转化逻辑：**
```
用户看到 "🔗 Related: Should I Leave My Job (2 weeks ago)"
→ 意识到 Clarity 在积累他的决策历史
→ "我的数据在这里，我不能走" → 付费意愿↑
```

---

## 做了什么

### 后端：`GET /api/sessions/{sid}/related`

```python
@app.get("/api/sessions/{sid}/related")
async def get_related_sessions(sid: str):
    # 停用词表（150+ 常见词）
    stop = {"the","a","an","is",...}

    def keywords(text: str) -> set:
        words = re.findall(r"[a-zA-Z']+", text.lower())
        return {w.strip("'") for w in words if len(w) > 3 and w not in stop}

    # 当前会话关键词（取前4条消息）
    cur_msgs = conn.execute("SELECT content FROM messages WHERE session_id=? LIMIT 4", ...)
    cur_kw = keywords(" ".join([m["content"] for m in cur_msgs]))

    # 遍历其他会话，关键词 overlap 排序，取 top 2
    # 返回 {related: [{id, title, date, overlap_count}]}
```

**技术亮点：**
- 纯 Python 字符串处理，零额外 AI 调用成本
- 关键词重叠算法：simple but effective
- 只看最近 30 个会话（性能可控）
- 同会话排除、空标题 fallback

### CSS — Related Section

```css
.related-section{padding:10px 0 4px;border-top:1px solid var(--border);margin-top:6px}
.related-label{font-size:9px;font-weight:800;text-transform:uppercase;...color:var(--muted)}
.related-item{display:block;padding:6px 8px;border-radius:5px;cursor:pointer;...}
.related-item:hover{background:var(--bg);border-color:var(--border)}
.related-item-title{font-size:12px;font-weight:500;color:var(--accent)}
.related-item-date{font-size:10px;color:var(--muted);margin-top:1px}
```

### JS — `loadRelated()` + `renderRelated(items)`

**触发时机：**
- 每次 AI 响应 `[DONE]` 后 2000ms（最后触发，不干扰主体验）
- `openSession()` 加载已有会话时 1500ms 延迟触发

```javascript
// map panel 底部追加 related section
// 点击 → openSession(item.id) 直接跳转
// 已存在则复用 DOM 节点，不重复添加
```

---

## 用户体验流程

```
用户开始讨论"是否换工作"
           ↓
AI 第一次回应完成 → 2 秒后
           ↓
loadRelated() → 扫描历史关键词
           ↓
发现 3 个月前有"Should I Leave My Job"会话
           ↓
Map panel 底部出现：
  🔗 RELATED THINKING
  [Should I Leave My Job]     3 months ago
  [Co-founder Split Decision] 1 month ago
           ↓
用户点击 → 直接跳转查看历史思考
```

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| Python 语法检查 | ✅ |
| rsync 部署 | ✅ |
| systemctl restart → active | ✅ |
| 新用户（无历史）→ related 不出现 | ✅ (空数组时不渲染) |
| 切换会话 → related 自动更新 | ✅ (openSession 清空 mapContent) |

---

## 下轮（Round 28）候选

1. **真实 Stripe 集成** — Revenue 里程碑，最直接商业价值
2. **Session Tags / Themes** — AI 自动给会话打标签，按主题分组浏览
3. **Notification Dot on DNA tab** — DNA 有新 insight 时侧边栏图标出现红点
4. **Keyboard shortcut hints bar** — 输入框底部显示 ⌘K / ⌘Enter 提示
