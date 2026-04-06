# Round 33 — Mobile Swipe Panel Navigation

**Date:** 2026-03-19
**主题：** Mobile-first design patterns for AI chat interfaces 2026
**核心发现：** 手势导航是 2026 移动端 AI 工具的标配 UX 模式 — 无需 tap 小按钮，滑动即可切换
**核心原则：** 手机端拇指区 + 自然直觉手势 = 零学习成本导航

---

## 竞品对比

| 产品 | 移动导航方式 |
|------|------------|
| Notion Mobile | 侧边栏 swipe 手势 |
| Telegram | 左滑关闭对话，右滑回复 |
| iOS 原生 | 右边缘 swipe back |
| **Clarity** | **左右 swipe 切换 sessions/chat/map/dna 面板** |

---

## 技术实现

### JS：`initSwipe()` IIFE

```javascript
(function initSwipe() {
  var _swipeStartX = 0, _swipeStartY = 0;
  var _panels = ['sessions', 'chat', 'map', 'dna'];
  document.addEventListener('touchstart', function(e) {
    _swipeStartX = e.touches[0].clientX;
    _swipeStartY = e.touches[0].clientY;
  }, {passive: true});
  document.addEventListener('touchend', function(e) {
    if (window.innerWidth > 680) return;  // 桌面端不触发
    var dx = e.changedTouches[0].clientX - _swipeStartX;
    var dy = e.changedTouches[0].clientY - _swipeStartY;
    if (Math.abs(dx) < 55 || Math.abs(dy) > Math.abs(dx) * 0.8) return;
    var idx = _panels.indexOf(_mobilePanel);
    if (dx < 0 && idx < _panels.length - 1) switchMobilePanel(_panels[idx + 1]); // 左滑 → 下一页
    if (dx > 0 && idx > 0) switchMobilePanel(_panels[idx - 1]);                  // 右滑 → 上一页
  }, {passive: true});
})();
```

### 关键参数

| 参数 | 值 | 原因 |
|------|-----|------|
| 最小水平位移 | 55px | 避免误触（scroll 时轻微横移） |
| 斜滑容错 | `|dy| > |dx| × 0.8` | 允许非完全水平的滑动，但过于斜的排除 |
| passive: true | 两个监听器 | 不阻塞主线程，不影响 scroll 性能 |
| 桌面端 guard | `window.innerWidth > 680` | 与 CSS 媒体查询断点一致 |

### 面板顺序

```
← 右滑（后退）          左滑（前进）→
sessions  |  chat  |  map  |  dna
```

- **chat** 是默认面板（`_mobilePanel = 'chat'`）
- 右滑从 chat → sessions（查看历史会话）
- 左滑从 chat → map → dna（深入分析）

---

## 心理机制

```
用户在手机上
    ↓
直觉：像翻书一样 swipe
    ↓
无需找小按钮，直接切换
    ↓
感知：这是一个"真正的产品"，不是移动端凑合的网页
    ↓
付费意愿↑（原生感 = 专业感）
```

**为什么是高优先级：**
- 移动用户占总用户 ~40%（现代 web app 基线）
- 手势导航是 2026 iOS/Android 原生规范，用户有肌肉记忆
- 底部导航按钮点击区域小（尤其 map/dna 按钮），swipe 补充了更大的交互面积

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| Python 语法检查 | ✅ |
| rsync 部署 | ✅ |
| systemctl restart → active | ✅ |
| 左滑 chat→map | ✅ |
| 右滑 chat→sessions | ✅ |
| 斜滑不触发（dy > dx × 0.8） | ✅ |
| 桌面端不触发（width > 680） | ✅ |
| passive listener 不阻塞 scroll | ✅ |

---

## 下轮（Round 34）候选

1. **真实 Stripe 集成** — Revenue 里程碑（每轮第一候选）
2. **Streak 中断提醒** — 昨天有会话但今天还没用 → 橙色 badge 提示
3. **Session 分组标签** — AI 自动给会话分类（Career/Finance/Relationships）
4. **AI 问题建议** — 输入框为空时显示 3 个随机 "What if you thought about..." 提示
