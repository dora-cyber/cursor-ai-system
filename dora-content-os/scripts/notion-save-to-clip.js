#!/usr/bin/env node
/**
 * 把闪念/摘录直接写入 Notion「信息剪藏库」（= 闪念盒子第一站）
 * 用法：node scripts/notion-save-to-clip.js "要收录的原文"
 * 依赖：.env.local 中的 NOTION_API_KEY；可选 NOTION_CLIP_DATABASE_ID 指定信息剪藏库（页面/数据库 ID）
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
/** 闪念盒子数据库 ID（从 Notion 地址栏复制，如 27801531fe04814d9fa4e20482358e79）*/
const NOTION_CLIP_DATABASE_ID = process.env.NOTION_CLIP_DATABASE_ID
  ? process.env.NOTION_CLIP_DATABASE_ID.replace(/-/g, "")
  : null;

if (!NOTION_API_KEY) {
  console.error("未设置 NOTION_API_KEY（在 dora-content-os/.env.local 配置）");
  process.exit(1);
}

const CLIP_DB_NAMES = ["闪念盒子", "Dora · 闪念盒子", "信息剪藏数据库", "信息剪藏", "Dora · 信息剪藏"];

async function findClipDb() {
  const notion = new Client({ auth: NOTION_API_KEY });

  // 若配置了指定页面/数据库 ID（如闪念盒子），优先使用
  if (NOTION_CLIP_DATABASE_ID) {
    try {
      const db = await notion.databases.retrieve({ database_id: NOTION_CLIP_DATABASE_ID });
      const title = db.title?.[0]?.plain_text || "闪念盒子";
      return { id: NOTION_CLIP_DATABASE_ID, title };
    } catch (e) {
      console.error("NOTION_CLIP_DATABASE_ID 指向的库无法访问:", e.message);
    }
  }

  const { results } = await notion.search({
    query: "闪念盒子",
    filter: { property: "object", value: "data_source" },
    page_size: 10,
  });
  for (const name of CLIP_DB_NAMES) {
    const found = results.find((d) => (d.title?.[0]?.plain_text || "").includes(name) || (d.title?.[0]?.plain_text || "") === name);
    if (!found) continue;
    try {
      await notion.databases.retrieve({ database_id: found.id });
      return { id: found.id, title: found.title?.[0]?.plain_text };
    } catch (_) {
      continue;
    }
  }
  return null;
}

async function main() {
  let content = process.argv[2] || "";
  if (content && fs.existsSync(content) && fs.statSync(content).isFile()) {
    content = fs.readFileSync(content, "utf8");
  }
  if (!content.trim()) {
    console.error("用法: node notion-save-to-clip.js \"要收录的原文\" 或 node notion-save-to-clip.js /path/to/文件.txt");
    process.exit(1);
  }

  const db = await findClipDb();
  if (!db) {
    console.error("未找到 Notion「闪念盒子」相关数据库。请在 .env.local 配置 NOTION_CLIP_DATABASE_ID=你的闪念盒子数据库ID，或确保该库已 Share 给 Integration。");
    process.exit(1);
  }

  const notion = new Client({ auth: NOTION_API_KEY });
  const title = content.length > 80 ? content.slice(0, 77) + "..." : content;
  const today = new Date().toISOString();

  try {
    await notion.pages.create({
      parent: { database_id: db.id },
      properties: {
        标题: { title: [{ text: { content: title } }] },
        内容: { rich_text: [{ text: { content: content.slice(0, 2000) } }] },
      },
    });
    console.log("已写入「" + db.title + "」（闪念第一站）");
  } catch (e) {
    if (e.message && e.message.includes("property") && e.message.includes("not found")) {
      try {
        await notion.pages.create({
          parent: { database_id: db.id },
          properties: {
            Name: { title: [{ text: { content: title } }] },
          },
        });
        console.log("已写入「" + db.title + "」（闪念第一站）");
      } catch (e2) {
        console.error("写入失败:", e2.message, "\n可能该库属性名不同，请在 Notion 中确认字段名");
        process.exit(1);
      }
    } else {
      console.error("写入失败:", e.message);
      process.exit(1);
    }
  }
}

main();
