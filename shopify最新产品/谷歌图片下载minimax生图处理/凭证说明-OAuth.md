# 本脚本用的凭证（OAuth 桌面应用）

本脚本使用 **OAuth 2.0 桌面应用** 授权，直接写入**你的 Google Drive 根目录（My Drive）**，无需服务账号，也**不需要**事先建文件夹或共享给任何人。

---

## 你已有凭证时

把你从 Google Cloud 控制台下载的 JSON 放到**本文件夹**即可：

- 文件名类似：`client_secret_457557413680-xxx.apps.googleusercontent.com.json`
- 或改名为：`credentials.json`

脚本会自动查找本目录下的 `credentials.json` 或 `client_secret_*.json`。

---

## 若还没创建过 OAuth 凭证

1. 打开 https://console.cloud.google.com/
2. 选择或新建项目 → 在「库」里搜索并启用 **Google Drive API**
3. 「API 和服务」→「凭据」→「创建凭据」→ **OAuth 2.0 客户端 ID**
4. 应用类型选 **「桌面应用」**，名称可填如 `cursor` 或 `UniBeauty Images`
5. 创建后点击 **「下载 JSON」**，把下载的文件放到本文件夹（或改名为 `credentials.json`）

**第一次运行脚本时**会打开浏览器，用你的 Google 账号登录并授权，之后会生成 `token.json`，以后无需再授权。

---

## 费用

Google Drive API 对本用途**免费**；配额对约 2000+ 张图的上传完全够用。
