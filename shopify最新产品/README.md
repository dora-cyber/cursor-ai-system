# Shopify 产品抓取目录说明

这个目录是 Shopify 假睫毛产品抓取主链路的实际源码和资料目录。

为了方便 GitHub 外部阅读，仓库根目录新增了一个入口页：

- [`../Shopify/README.md`](../Shopify/README.md)
- [`../Shopify/10分钟看懂Shopify产品抓取链路.md`](../Shopify/10分钟看懂Shopify产品抓取链路.md)

建议直接从上面的入口页开始看，里面已经按以下维度整理好了文件用途：

- 一键工作流脚本
- 抓取与筛查核心脚本
- HTML 面板与可视化脚本
- Google Drive 上传脚本
- 工作流与策略文档
- 输入模板与中间结果
- MiniMax 交接文件
- 归档模块

如果需要直接从源码目录开始理解，推荐阅读顺序如下：

1. [`完整工作流说明.md`](./完整工作流说明.md)
2. [`WORKFLOW_PHASE0.md`](./WORKFLOW_PHASE0.md)
3. [`workflow_run.sh`](./workflow_run.sh)
4. [`workflow_phase1.sh`](./workflow_phase1.sh)
5. [`workflow_phase3.sh`](./workflow_phase3.sh)

注意：

- 本目录包含本地运行相关配置和历史文件，不建议直接把全部内容无筛选地对外分享。
- 对外展示时，优先使用 [`../Shopify/README.md`](../Shopify/README.md) 作为说明入口。
