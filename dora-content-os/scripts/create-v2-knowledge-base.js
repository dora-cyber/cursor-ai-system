/**
 * 在 Notion 中创建 v2 知识库（选题规划库 + 素材库 + 发布记录库）
 *
 * 运行前在 .env.local 中配置：
 *   NOTION_API_KEY=你的 Integration 密钥
 *   NOTION_PARENT_PAGE_ID=要放置数据库的页面 ID（在 Notion 打开该页面，URL 最后 32 位字符）
 *
 * 执行：node scripts/create-v2-knowledge-base.js
 */

const fs = require("fs");
const path = require("path");

const envPath = path.join(__dirname, "..", ".env.local");
if (!fs.existsSync(envPath)) {
  console.error("错误：未找到 .env.local");
  process.exit(1);
}
const env = {};
fs.readFileSync(envPath, "utf-8")
  .split("\n")
  .forEach((line) => {
    const m = line.match(/^([^#=]+)=(.*)$/);
    if (m) env[m[1].trim()] = m[2].trim().replace(/^["']|["']$/g, "");
  });

const NOTION_API_KEY = env.NOTION_API_KEY;
const NOTION_PARENT_PAGE_ID = (env.NOTION_PARENT_PAGE_ID || "").replace(/-/g, "");

if (!NOTION_API_KEY) {
  console.error("错误：.env.local 中缺少 NOTION_API_KEY");
  process.exit(1);
}
if (!NOTION_PARENT_PAGE_ID) {
  console.error("错误：.env.local 中缺少 NOTION_PARENT_PAGE_ID");
  console.error("获取方式：在 Notion 打开要放置数据库的页面，URL 中最后 32 位字符即为 page_id");
  process.exit(1);
}

const headers = {
  Authorization: `Bearer ${NOTION_API_KEY}`,
  "Content-Type": "application/json",
  "Notion-Version": "2022-06-28",
};

async function createDb(name, properties) {
  const res = await fetch("https://api.notion.com/v1/databases", {
    method: "POST",
    headers,
    body: JSON.stringify({
      parent: { type: "page_id", page_id: NOTION_PARENT_PAGE_ID },
      title: [{ type: "text", text: { content: name } }],
      properties,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(`创建 ${name} 失败: ${JSON.stringify(err)}`);
  }
  return res.json();
}

async function main() {
  // 1. 创建素材库（先创建，因为选题库要关联它）
  const materialProps = {
    标题: { title: {} },
    内容柱: {
      select: {
        options: [
          { name: "向上社交" },
          { name: "关系博弈" },
          { name: "商业思维" },
          { name: "实操攻略" },
          { name: "个人成长" },
          { name: "智性女性" },
        ],
      },
    },
    标签: { multi_select: {} },
    原始素材: { rich_text: {} },
    核心断言: { rich_text: {} },
    反常识点: { rich_text: {} },
    可延伸标题: { rich_text: {} },
    来源: {
      select: {
        options: [
          { name: "原创想法" },
          { name: "语音整理" },
          { name: "外部文章" },
          { name: "对话记录" },
          { name: "视频转写" },
        ],
      },
    },
    状态: {
      select: {
        options: [
          { name: "待用" },
          { name: "已关联选题" },
          { name: "已消耗" },
        ],
      },
    },
  };

  const materialDb = await createDb("Dora · 素材库", materialProps);
  console.log("✓ 已创建：Dora · 素材库");
  console.log("  数据库 ID:", materialDb.id);

  // 2. 创建选题规划库（关联素材库）
  const topicProps = {
    选题标题: { title: {} },
    内容柱: {
      select: {
        options: [
          { name: "向上社交" },
          { name: "关系博弈" },
          { name: "商业思维" },
          { name: "实操攻略" },
          { name: "个人成长" },
          { name: "智性女性" },
        ],
      },
    },
    计划发布时间: { date: {} },
    目标平台: {
      multi_select: {
        options: [
          { name: "公众号" },
          { name: "小红书" },
          { name: "知识星球" },
          { name: "小宇宙播客" },
          { name: "视频号" },
        ],
      },
    },
    状态: {
      select: {
        options: [
          { name: "选题中" },
          { name: "写作中" },
          { name: "待发布" },
          { name: "已发布" },
        ],
      },
    },
    优先级: {
      select: {
        options: [{ name: "高" }, { name: "中" }, { name: "低" }],
      },
    },
    文章结构: {
      select: {
        options: [
          { name: "爆款型" },
          { name: "干货型" },
          { name: "故事型" },
          { name: "博弈型" },
          { name: "商业型" },
        ],
      },
    },
    核心论点: { rich_text: {} },
    备注: { rich_text: {} },
    关联素材: {
      relation: {
        database_id: materialDb.id,
      },
    },
  };

  const topicDb = await createDb("Dora · 选题规划库", topicProps);
  console.log("✓ 已创建：Dora · 选题规划库");
  console.log("  数据库 ID:", topicDb.id);

  // 3. 创建发布记录库（关联选题规划库）
  const publishProps = {
    文章标题: { title: {} },
    平台: {
      select: {
        options: [
          { name: "公众号" },
          { name: "小红书" },
          { name: "知识星球" },
          { name: "小宇宙播客" },
          { name: "视频号" },
        ],
      },
    },
    发布时间: { date: {} },
    链接: { url: {} },
    数据备注: { rich_text: {} },
    关联选题: {
      relation: {
        database_id: topicDb.id,
      },
    },
  };

  const publishDb = await createDb("Dora · 发布记录", publishProps);
  console.log("✓ 已创建：Dora · 发布记录");
  console.log("  数据库 ID:", publishDb.id);

  console.log("\n========== 完成 ==========");
  console.log("三个数据库已创建，请刷新 Notion 页面查看。");
  console.log("\n数据库 ID（如需配置 dora-content-os）：");
  console.log("NOTION_MATERIAL_DB_ID=" + materialDb.id);
  console.log("NOTION_TOPIC_DB_ID=" + topicDb.id);
  console.log("NOTION_PUBLISH_DB_ID=" + publishDb.id);
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
