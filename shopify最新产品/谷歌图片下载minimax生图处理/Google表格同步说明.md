# 同步到 Google 表格（含前 30 天新品标记）

## 脚本做什么

- 读取 **products_for_minimax.csv**（或你指定的 CSV）
- 按「创建时间」**动态**计算并增加列 **「前30天新品」**（是/否）
- 可选：用本目录的 **产品编码_处理后图片URL映射.csv** 把 Drive 链接合并进表（填「处理后图片URL」）
- 用本目录的 **credentials.json + token.json** 在 Google 账号下**新建一个 Google 表格**，并把上述数据写入

## 用法

```bash
cd "/Users/dora/Desktop/cursor——ai系统构建/更新版shopify查找脚本/谷歌图片下载minimax生图处理"
"/Users/dora/Desktop/cursor——ai系统构建/venv/bin/python3" 同步到Google表格_含前30天新品.py
```

- **只生成本地 CSV，不同步到 Sheets**：加 `--no-sheets`
- **自定义表格标题**：`--title "我的产品表"`
- **自定义输入 CSV**：`--csv /path/to/表.csv`

## 输出

1. 本地会生成 **products_for_minimax_前30天新品标记.csv**（带「前30天新品」列，且若存在映射表会补全「处理后图片URL」）
2. 若不加 `--no-sheets`，会在你的 Google 账号下新建一个表格，终端会打印表格链接，打开即可查看/编辑

## 权限说明

- 脚本会请求 **Google Sheets** 和 **Google Drive 文件** 权限；若之前只授权过 Drive，**首次运行本脚本**可能会要求重新在浏览器里授权（或提示无权限）。
- 若出现「无权限 / 403」：删除本目录下的 **token.json**，再运行一次脚本，在浏览器中重新登录并勾选权限即可。
