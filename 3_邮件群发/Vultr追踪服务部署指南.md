# 追踪服务部署到 Vultr（新加坡节点）

> 部署后，即使你 Mac 关机，收件人打开邮件时仍会被正常记录。

---

## 一、Vultr 上操作

### 1. 登录 VPS

```bash
ssh root@你的Vultr新加坡IP
```

### 2. 安装 Python3 和 pip

```bash
# Ubuntu/Debian
apt update && apt install -y python3 python3-pip

# 或 CentOS
yum install -y python3 python3-pip
```

### 3. 创建目录并上传文件

在 **你本机 Mac** 上执行：

```bash
# 在 VPS 上创建目录
ssh root@你的VultrIP "mkdir -p /opt/tracking"

# 上传独立版追踪服务（不依赖整个项目）
scp "/Users/dora/Desktop/cursor——ai系统构建/3_邮件群发/tracking_server_standalone.py" root@你的VultrIP:/opt/tracking/
```

### 4. 安装 Flask

```bash
ssh root@你的VultrIP "pip3 install flask"
```

### 5. 开放端口

```bash
# 若用 ufw
ssh root@你的VultrIP "ufw allow 8765 && ufw reload"

# 或 iptables（视系统而定）
# 确保 Vultr 控制台防火墙也放行 8765
```

**重要**：在 Vultr 网页控制台 → 你的实例 → Settings → Firewall，添加规则允许 TCP 8765。

### 6. 用 systemd 常驻运行

在 VPS 上执行：

```bash
cat > /etc/systemd/system/tracking.service << 'EOF'
[Unit]
Description=Email Tracking Server
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/tracking
Environment="TRACKING_STORE=/opt/tracking/.tracking_store.json"
Environment="PORT=8765"
ExecStart=/usr/bin/python3 /opt/tracking/tracking_server_standalone.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable tracking
systemctl start tracking
systemctl status tracking
```

看到 `active (running)` 即表示正常。

### 7. 验证

在浏览器访问：`http://你的Vultr新加坡IP:8765/report`

若能看到「邮件追踪统计」页面，说明部署成功。

---

## 二、本机 Mac 配置

### 1. 在 `.env` 中设置 TRACKING_BASE_URL

编辑 `3_邮件群发/.env`，添加：

```ini
# 追踪服务公网地址（换成你的 Vultr IP）
TRACKING_BASE_URL=http://你的Vultr新加坡IP:8765
```

**注意**：若希望用 HTTPS，需要配置 Nginx 反向代理 + 域名 + SSL，此处先用 HTTP。

### 2. 配置发信后同步

发信时 `send.py` 会把追踪 ID 写入本机 `.tracking_store.json`，但 VPS 需要这份数据才能识别打开请求。所以**每次发信后**要同步一次。

在 `3_邮件群发/.env` 中再添加：

```ini
TRACKING_VPS=root@你的Vultr新加坡IP
VPS_TRACKING_STORE=/opt/tracking/.tracking_store.json
```

### 3. 发信后执行同步

```bash
cd "/Users/dora/Desktop/cursor——ai系统构建/3_邮件群发"
python sync_tracking_to_vps.py
```

**建议**：在 `python send.py` 完成后立刻执行一次。

---

## 三、完整发信流程（带 VPS 追踪）

```
1. python import_emails.py
2. python review.py
3. python send.py
4. python sync_tracking_to_vps.py   ← 发信后立即同步
5. 打开 http://你的VultrIP:8765/report 查看统计，或 /export_opened 下载 CSV
```

---

## 四、常用命令

| 操作       | 命令 |
|------------|------|
| 查看状态   | `ssh root@IP "systemctl status tracking"` |
| 重启服务   | `ssh root@IP "systemctl restart tracking"` |
| 查看日志   | `ssh root@IP "journalctl -u tracking -f"` |
| 同步数据   | `cd 3_邮件群发 && python sync_tracking_to_vps.py` |

---

## 五、可选：配置 HTTPS（推荐）

若你有域名（如 `track.unibeautycosmetics.com`），可指向 Vultr IP，然后：

1. 安装 Nginx + certbot
2. 配置反向代理：80/443 → localhost:8765
3. 申请 SSL 证书
4. 将 `TRACKING_BASE_URL` 改为 `https://track.unibeautycosmetics.com`

HTTPS 可减少部分邮件客户端对追踪图片的拦截。
