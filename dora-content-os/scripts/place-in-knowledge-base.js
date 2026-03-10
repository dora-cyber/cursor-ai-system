#!/usr/bin/env node
/**
 * 按知识库结构，把内容放到对应位置：
 * - 发布记录数据库：作为「摘录」一条
 * - 论证素材区（若存在）：作为「论证素材」一条
 * 用法：node scripts/place-in-knowledge-base.js "要保存的原文"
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

const notion = new Client({ auth: NOTION_API_KEY });

async function findDb(names) {
  const namesList = Array.isArray(names) ? names : [names];
  for (const name of namesList) {
    const { results } = await notion.search({
      query: name.length > 4 ? name.slice(0, 20) : name,
      filter: { property: "object", value: "data_source" },
      page_size: 15,
    });
    const found = results.find((d) => {
      const t = d.title?.[0]?.plain_text || "";
      return namesList.some((n) => t === n || t.includes(n));
    });
    if (found) return { id: found.id, title: found.title?.[0]?.plain_text };
  }
  return null;
}

async function main() {
  const content = process.argv[2] || "";
  if (!content.trim()) {
    console.error("用法: node place-in-knowledge-base.js \"要保存的原文\"");
    process.exit(1);
  }

  const title = content.length > 80 ? content.slice(0, 77) + "..." : content;
  const today = new Date().toISOString().slice(0, 10);

  // 1. 写入「发布记录数据库」- 来源：摘录
  const publishDb = await findDb(["发布记录数据库", "Dora · 发布记录"]);
  if (publishDb) {
    try {
      await notion.pages.create({
        parent: { database_id: publishDb.id },
        properties: {
          文章标题: { title: [{ text: { content: title } }] },
          发布时间: { date: { start: today } },
          数据备注: {
            rich_text: [{ text: { content: "来源：摘录\n" + content } }],
          },
        },
      });
      console.log("已写入「" + publishDb.title + "」：摘录");
    } catch (e) {
      console.error("发布记录写入失败:", e.message);
    }
  } else {
    console.log("未找到发布记录数据库，跳过");
  }

  // 2. 若存在「论证素材区」，写入一条论证素材
  const argDb = await findDb(["Dora · 论证素材区", "论证素材区"]);
  if (argDb) {
    try {
      await notion.pages.create({
        parent: { database_id: argDb.id },
        properties: {
          编号: { title: [{ text: { content: "L" + Date.now().toString(36).slice(-6) } }] },
          素材内容: { rich_text: [{ text: { content: content.slice(0, 2000) } }] },
          论证类型: { select: { name: "场景观察" } },
          人群细分标签: { multi_select: [{ name: "A" }] },
        },
      });
      console.log("已写入「" + argDb.title + "」：论证素材");
    } catch (e) {
      console.error("论证素材区写入失败:", e.message);
    }
  } else {
    console.log("未找到论证素材区，跳过");
  }
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
