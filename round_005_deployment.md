# Round 5 — Public Deployment

**Date:** 2026-03-18
**目标：** 把 Clarity 从 localhost 变成任何人都能访问的真实产品
**市场价值：** 没有公网访问 = 产品不存在。这是最高优先级的跳跃。

---

## 竞品分析结论

本轮开始前研究了竞品动态：
- **Mindsera** 拿到 VC，在做 NLP goal tracking — 可能很快加 outcome tracking（威胁 R4 的护城河）
- **Reflection.app** 有 Nvidia 背书 + Shinsegae $6.7B 生态 — 资金雄厚
- **Claude Extended Thinking** — 用户信任度高，是最大的间接竞品

**关键结论：窗口期不长。必须先有真实用户，才能知道哪个功能真正有价值。**

---

## 做了什么

### 基础设施
- **服务器**: 101.47.159.90 (Volcengine ECS 4C16G, Jakarta)
- **OS**: Ubuntu 24.04, Python 3.12.3
- **依赖**: `pip3 install --break-system-packages fastapi uvicorn google-genai`

### 部署架构
```
用户 → :80 → nginx → :8765 → FastAPI → SQLite
```

### 文件
- `/root/clarity-app/app.py` — FastAPI 主应用
- `/root/clarity-landing/index.html` — landing page HTML
- `/etc/systemd/system/clarity.service` — 自动重启服务
- `/etc/nginx/sites-available/clarity` — 反向代理配置

### systemd 服务
```ini
[Service]
Type=simple
WorkingDirectory=/root/clarity-app
Environment=GOOGLE_GENAI_API_KEY=...
ExecStart=/usr/bin/python3 /root/clarity-app/app.py
Restart=always
RestartSec=5
```

### nginx 配置
```nginx
server {
    listen 80;
    location / {
        proxy_pass http://127.0.0.1:8765;
        proxy_buffering off;         # 必须：SSE 流式响应
        proxy_read_timeout 300s;     # 必须：长连接
        chunked_transfer_encoding on;
    }
}
```

### FastAPI 改动
- 新增 `/landing` 路由 — 直接从文件系统读取 `clarity-landing/index.html` 返回 HTML

---

## 访问地址

| URL | 内容 |
|-----|------|
| http://101.47.159.90/ | Clarity 应用（完整功能） |
| http://101.47.159.90/landing | Marketing landing page |
| http://101.47.159.90/api/sessions | REST API |

---

## Debug 记录

1. **pip3 安装报 PEP 668 错误**
   - 原因：Ubuntu 24.04 禁止在系统 Python 安装包
   - Fix: `pip3 install --break-system-packages ...`

2. **nginx `/landing` 返回 403**
   - 原因：`alias /root/clarity-landing/index.html` 在 nginx 中对文件路径无效，只对目录
   - Fix: 把 landing page 路由移进 FastAPI（`@app.get("/landing")`），nginx 统一反代

3. **nginx SSE 流截断**
   - 必须设置 `proxy_buffering off` + `chunked_transfer_encoding on`
   - 否则 Gemini streaming 响应会被 nginx buffer 导致前端卡顿

---

## 测试覆盖

| 测试 | 结果 |
|------|------|
| `http://101.47.159.90/` 返回 v0.4 UI | ✅ |
| `http://101.47.159.90/landing` 返回 landing HTML | ✅ |
| POST /api/sessions 创建会话 | ✅ |
| 流式 SSE `/think` 响应 | ✅ |
| 会话数据持久化（重启后数据在） | ✅（SQLite at /root/clarity-app/clarity.db）|
| systemd auto-restart | ✅（enabled）|

---

## 下轮（Round 6）

**推荐：分享链接** (Shareable Sessions)

技术：只读 `/share/{sid}` 路由 → 生成公开可分享 URL
市场价值：用户分享好的思考会话 → 朋友访问 → 转化为注册用户
这是最低成本的病毒增长机制。

---

## 部署命令参考（未来更新时用）

```bash
# 本地改完后，一键部署到服务器
rsync -az -e "ssh -i ~/Downloads/canart-server.pem" \
  /Desktop/ai-evolution-lab/clarity-app/app.py \
  root@101.47.159.90:/root/clarity-app/

ssh -i ~/Downloads/canart-server.pem root@101.47.159.90 "systemctl restart clarity"
```
