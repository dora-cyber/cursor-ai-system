# 资料库上传到 Google Drive 说明

## 已创建的 Drive 文件夹结构

在 **My Drive** 根目录下会创建：

- **历史资料库**：存放与「历史」相关的所有本地资料
- **假睫毛资料库**
  - **产品图册**：您桌面上的「产品图册」完整内容（按现有子目录排布）
  - 其他假睫毛相关文件夹也可上传到此库

---

## 1. 先上传「产品图册」（优先，您说占内存最大）

已确认您的产品图册路径：**`/Users/dora/Desktop/产品图册`**（约 357 个文件）。

在终端执行（会打开浏览器做一次 Google 登录授权）：

```bash
/Users/dora/Desktop/cursor——ai系统构建/venv/bin/python3 \
  /Users/dora/Desktop/cursor——ai系统构建/更新版shopify查找脚本/谷歌图片下载minimax生图处理/upload_资料库到Drive.py \
  --product-catalog "/Users/dora/Desktop/产品图册"
```

上传完成后，在 Drive 里位置为：**My Drive / 假睫毛资料库 / 产品图册**，子文件夹结构与本地一致。

---

## 2. 上传「历史」相关到 历史资料库

请把与历史相关的**一个总文件夹**路径准备好，例如 `~/Documents/历史` 或 `~/Desktop/历史相关`，然后执行：

```bash
/Users/dora/Desktop/cursor——ai系统构建/venv/bin/python3 \
  /Users/dora/Desktop/cursor——ai系统构建/更新版shopify查找脚本/谷歌图片下载minimax生图处理/upload_资料库到Drive.py \
  --history "/你的/历史文件夹/路径"
```

---

## 3. 上传其他「假睫毛」相关到 假睫毛资料库

若有其他与假睫毛相关的文件夹（非产品图册），可上传到 假睫毛资料库 下，与「产品图册」并列：

```bash
/Users/dora/Desktop/cursor——ai系统构建/venv/bin/python3 \
  /Users/dora/Desktop/cursor——ai系统构建/更新版shopify查找脚本/谷歌图片下载minimax生图处理/upload_资料库到Drive.py \
  --eyelash "/你的/假睫毛相关/文件夹路径"
```

---

## 一次执行多个（可选）

例如同时上传产品图册 + 历史：

```bash
/Users/dora/Desktop/cursor——ai系统构建/venv/bin/python3 \
  /Users/dora/Desktop/cursor——ai系统构建/更新版shopify查找脚本/谷歌图片下载minimax生图处理/upload_资料库到Drive.py \
  --product-catalog "/Users/dora/Desktop/产品图册" \
  --history "/你的/历史文件夹路径"
```

---

## 仅预览、不上传（dry-run）

加上 `--dry-run` 会只列出将要上传的文件，不实际上传：

```bash
... upload_资料库到Drive.py --product-catalog "/Users/dora/Desktop/产品图册" --dry-run
```

---

## 关于「Cursor 语料库」与假睫毛产品类目

您提到还要做一个 **Cursor 的语料库**，重点是假睫毛产品类目。可以有两种做法：

1. **在 Drive 里建「Cursor语料库」文件夹**：在现有脚本里加一个 `--cursor-corpus`，把指定本地文件夹上传到 Drive 的「Cursor语料库」。
2. **在 Cursor 项目里建语料文件**：在项目目录下建 `语料库/` 或 `.cursor/` 下的说明/规则，只放假睫毛类目相关文案、结构说明等，供 AI 参考，不涉及大文件上传。

您更倾向哪一种？我可以按您的选择补脚本或目录结构。
