# 谷歌图片下载 → MiniMax 生图处理

用 Python 从 `products_for_minimax.csv` 读取图片 URL，按**品牌**在 Google Drive **My Drive 根目录**建文件夹，批量下载并上传图片，命名格式：**品牌_产品编码**（如 `Amor Lashes_AM-G-B-05-B-001.png`）。上传完成后生成日志和「产品编码 → Drive URL」映射表，供后续发给 MiniMax 或自用。

---

## 一、准备文件

在同一目录下放好：

| 文件 | 说明 |
|------|------|
| `upload_to_drive.py` | 本脚本（已在此文件夹） |
| `products_for_minimax.csv` | 产品表（可放在上一级目录，脚本会默认读） |
| `client_secret_*.json` 或 `credentials.json` | Google OAuth 客户端凭证（从 Cloud 控制台下载的 JSON） |

---

## 二、安装依赖（只需一次）

在终端进入本目录后执行：

```bash
pip install -r requirements.txt
```

或手动：

```bash
pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client requests
```

---

## 三、运行脚本

```bash
python upload_to_drive.py
```

- **第一次运行**：会自动打开浏览器，用你的 Google 账号登录并授权「访问 Google Drive」；授权成功后会在同目录生成 `token.json`，之后无需再开浏览器。
- 脚本会：
  - 在 **My Drive 根目录**下按「品牌」建文件夹（已存在则直接用）；
  - 逐行读 CSV 的「图片URL」，下载到内存；
  - 以「品牌_产品编码」命名上传到对应品牌文件夹；
  - 生成 `upload_log.csv`（每行成功/失败状态）和 `产品编码_处理后图片URL映射.csv`（产品编码 → Drive 链接）。

---

## 四、可选参数

```bash
# 指定输入 CSV（默认会读上一级目录的 products_for_minimax.csv）
python upload_to_drive.py --csv /path/to/products_for_minimax.csv

# 只预览将要上传的项，不上传
python upload_to_drive.py --dry-run

# 每张图间隔 0.5 秒（默认 0.3）
python upload_to_drive.py --delay 0.5
```

---

## 五、输出文件

| 文件 | 内容 |
|------|------|
| `upload_log.csv` | 行号、品牌、产品编码、状态（成功/失败/跳过）、说明、Drive链接 |
| `产品编码_处理后图片URL映射.csv` | 产品编码、品牌、文件名、处理后图片URL（供 MiniMax 或下游使用） |
| `token.json` | 首次授权后生成，用于之后免登录；请勿分享或提交到 Git。 |

---

## 六、预计耗时

约 2217 张图时，下载 + 上传合计约 **2～4 小时**（视网络而定）。脚本会按间隔逐张处理并定期打印进度。

中途可按 `Ctrl+C` 停止；已上传的不会重复，下次重新运行会从头开始（如需断点续传可后续再改脚本）。

---

## 七、凭证说明

- 使用 **OAuth 2.0 桌面应用**，不是服务账号。
- 凭证文件：`client_secret_457557413680-xxx.apps.googleusercontent.com.json` 或改名为 `credentials.json` 放在同目录即可。
- **Google Drive API 免费**，无需付费；仅首次需在浏览器中登录 Google 账号授权。
