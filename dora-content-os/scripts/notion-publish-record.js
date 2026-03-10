#!/usr/bin/env node
/**
 * 发即刻后同步一条到 Notion「Dora · 发布记录」
 * 用法：node scripts/notion-publish-record.js "发出去的内容"
 * 依赖：.env.local 中的 NOTION_API_KEY，且 Notion 中已有「Dora · 发布记录」数据库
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
  console.error("未设置 NOTION_API_KEY，跳过 Notion 同步（在 dora-content-os/.env.local 配置）");
  process.exit(0);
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
  let content = process.argv[2] || "";
  if (content && fs.existsSync(content) && fs.statSync(content).isFile()) {
    content = fs.readFileSync(content, "utf8");
  }
  if (!content.trim()) {
    process.exit(0);
    return;
  }

  const dbId = await findPublishDb();
  if (!dbId) {
    console.error("未找到 Notion「Dora · 发布记录」，跳过同步");
    process.exit(0);
    return;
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
          rich_text: [{ text: { content: "平台：即刻\n" + content } }],
        },
      },
    });
    console.log("已同步到 Notion 发布记录");
  } catch (e) {
    console.error("Notion 同步失败:", e.message);
    process.exit(0);
  }
}

main();
