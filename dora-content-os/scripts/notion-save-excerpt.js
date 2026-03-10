#!/usr/bin/env node
/**
 * 把一段摘录/观点保存到 Notion「发布记录数据库」（来源标为摘录）
 * 用法：node scripts/notion-save-excerpt.js "要保存的原文"
 */

const fs = require("fs");
const path = require("path");
const { Client } = require("@notionhq/client");

const envPath = path.join(__dirname, "..", ".env.local");
if (fs.existsSync(envPath)) {
  fs.readFileSync(envPath, "utf8")
    .split("\n")
    .forEach((line) => {
      const m = line.match(/^([^#=]+)=(.*)$/);
      if (m) process.env[m[1].trim()] = m[2].trim().replace(/^["']|["']$/g, "");
    });
}

const NOTION_API_KEY = process.env.NOTION_API_KEY;
if (!NOTION_API_KEY) {
  console.error("未设置 NOTION_API_KEY（在 dora-content-os/.env.local 配置）");
  process.exit(1);
}

const PUBLISH_DB_NAMES = ["Dora · 发布记录", "发布记录数据库"];

async function findPublishDb() {
  const notion = new Client({ auth: NOTION_API_KEY });
  const { results } = await notion.search({
    query: "发布记录",
    filter: { property: "object", value: "data_source" },
    page_size: 10,
  });
  for (const name of PUBLISH_DB_NAMES) {
    const found = results.find((d) => d.title?.[0]?.plain_text === name);
    if (found) return found.id;
  }
  return null;
}

async function main() {
  const content = process.argv[2] || "";
  if (!content.trim()) {
    console.error("用法: node notion-save-excerpt.js \"要保存的原文\"");
    process.exit(1);
  }

  const dbId = await findPublishDb();
  if (!dbId) {
    console.error("未找到 Notion 发布记录数据库");
    process.exit(1);
  }

  const notion = new Client({ auth: NOTION_API_KEY });
  const title = content.length > 80 ? content.slice(0, 77) + "..." : content;
  const today = new Date().toISOString().slice(0, 10);

  try {
    await notion.pages.create({
      parent: { database_id: dbId },
      properties: {
        文章标题: { title: [{ text: { content: title } }] },
        发布时间: { date: { start: today } },
        数据备注: {
          rich_text: [{ text: { content: "来源：摘录\n" + content } }],
        },
      },
    });
    console.log("已保存到 Notion 发布记录数据库（来源：摘录）");
  } catch (e) {
    console.error("保存失败:", e.message);
    process.exit(1);
  }
}

main();
