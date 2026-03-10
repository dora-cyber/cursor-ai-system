# 2. 写作生成 — 独立模块

**作用**：按你的思路 + 内容蓄水池，生成完整邮件。

📖 **完整流程说明**：见 [内容写作系统_完整流程.md](内容写作系统_完整流程.md)

## 输入

- `输入/思路.txt`：写入你的写作思路

## 输出

- `输出/邮件_xxxxx.md`：Subject + 正文

## 使用

```bash
cd 2_写作生成

# 方式1：在 输入/思路.txt 写思路，一键生成
python run.py

# 方式2：命令行直接给思路
python custom_generate.py "我想强调软磁吸专利优势"
python custom_generate.py "..." -o 输出/我的邮件.md --route magnetic
```

## 与群发衔接

生成后运行项目根目录的桥接脚本，自动合并联系人+邮件：
```bash
cd cursor——ai系统构建
python 合并待发.py
```

## 配置

`.env`：`ANTHROPIC_API_KEY=sk-ant-xxx`

## 依赖

`pip install anthropic`
