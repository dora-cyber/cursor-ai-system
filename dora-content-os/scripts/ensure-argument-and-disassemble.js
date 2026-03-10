#!/usr/bin/env node
/**
 * 在「内容库」页面下确保存在「论证素材区」「素材拆解记录」两个库；
 * 内容库在「内容创作管理」下，若无则自动创建。若已有库但 Integration 无法访问，则在本「内容库」下新建。
 * 用法：node scripts/ensure-argument-and-disassemble.js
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
const PARENT_PAGE_ID = (process.env.NOTION_PARENT_PAGE_ID || "27801531fe0480d6929ef19fcc66d789").replace(/-/g, "");
const CONTENT_LIBRARY_TITLE = "内容库";

if (!NOTION_API_KEY) {
  console.error("未设置 NOTION_API_KEY");
  process.exit(1);
}

const notion = new Client({ auth: NOTION_API_KEY });
const AUDIENCE_TAGS = ["A", "B", "C", "D", "E"];

/** 获取或创建「内容库」页面（在内容创作管理下） */
async function getOrCreateContentLibraryPageId() {
  const { results } = await notion.search({
    query: CONTENT_LIBRARY_TITLE,
    filter: { property: "object", value: "page" },
    page_size: 10,
  });
  const page = results.find((p) => (p.properties?.title?.title?.[0]?.plain_text || "") === CONTENT_LIBRARY_TITLE);
  if (page) return page.id.replace(/-/g, "");
  const created = await notion.pages.create({
    parent: { type: "page_id", page_id: PARENT_PAGE_ID },
    properties: {
      title: { title: [{ type: "text", text: { content: CONTENT_LIBRARY_TITLE } }] },
    },
  });
  console.log("  已创建页面「内容库」:", created.id);
  return created.id.replace(/-/g, "");
}

async function searchDb(name) {
  const { results } = await notion.search({
    query: name.slice(0, 20),
    filter: { property: "object", value: "data_source" },
    page_size: 10,
  });
  const t = name.replace("Dora · ", "").trim();
  const found = results.find((d) => {
    const title = d.title?.[0]?.plain_text || "";
    return title === name || title === t || title.includes("论证素材区") || title.includes("素材拆解记录");
  });
  return found ? { id: found.id, title: found.title?.[0]?.plain_text } : null;
}

async function canAccess(dbId) {
  try {
    await notion.databases.retrieve({ database_id: dbId });
    return true;
  } catch (e) {
    if (e.code === "object_not_found" || (e.message && e.message.includes("share"))) return false;
    throw e;
  }
}

async function createArgumentDb(contentLibPageId) {
  return notion.databases.create({
    parent: { type: "page_id", page_id: contentLibPageId },
    title: [{ type: "text", text: { content: "论证素材区" } }],
    properties: {
      编号: { title: {} },
      素材内容: { rich_text: {} },
      论证类型: {
        select: {
          options: [
            { name: "类比" },
            { name: "数据+类比" },
            { name: "场景观察" },
            { name: "个人经历" },
          ],
        },
      },
      适用主题: {
        multi_select: {
          options: [
            { name: "拆解能力" },
            { name: "认知深度" },
            { name: "创作效率" },
            { name: "权力识别" },
          ],
        },
      },
      人群细分标签: { multi_select: { options: AUDIENCE_TAGS.map((n) => ({ name: n })) } },
      来源: { rich_text: {} },
    },
  });
}

async function createDisassembleDb(contentLibPageId) {
  return notion.databases.create({
    parent: { type: "page_id", page_id: contentLibPageId },
    title: [{ type: "text", text: { content: "素材拆解记录" } }],
    properties: {
      编号: { title: {} },
      来源描述: { rich_text: {} },
      拆解日期: { date: {} },
      核心观点: { rich_text: {} },
      钩子提取: { rich_text: {} },
      框架结构: { rich_text: {} },
      论证方式: { rich_text: {} },
      情绪触发点: { rich_text: {} },
      传播机制: { rich_text: {} },
      价值主张: { rich_text: {} },
      结尾方式: { rich_text: {} },
      已归档至: { rich_text: {} },
    },
  });
}

async function main() {
  console.log("在「内容库」下确保存在：论证素材区、素材拆解记录");
  console.log("内容创作管理页面 ID:", PARENT_PAGE_ID);

  console.log("\n=== 获取/创建「内容库」页面 ===");
  const contentLibPageId = await getOrCreateContentLibraryPageId();

  // 1. 论证素材区
  const argName = "论证素材区";
  let argDb = await searchDb("论证素材区");
  if (argDb && (await canAccess(argDb.id))) {
    console.log("  [已有且可访问] " + (argDb.title || argName));
  } else {
    try {
      const created = await createArgumentDb(contentLibPageId);
      console.log("  [已创建] 论证素材区:", created.id);
    } catch (e) {
      console.error("  论证素材区 创建失败:", e.message);
    }
  }

  // 2. 素材拆解记录
  const disName = "素材拆解记录";
  let disDb = await searchDb("素材拆解记录");
  if (disDb && (await canAccess(disDb.id))) {
    console.log("  [已有且可访问] " + (disDb.title || disName));
  } else {
    try {
      const created = await createDisassembleDb(contentLibPageId);
      console.log("  [已创建] 素材拆解记录:", created.id);
    } catch (e) {
      console.error("  素材拆解记录 创建失败:", e.message);
    }
  }

  console.log("\n完成。请在 Notion 中打开「内容创作管理」→「内容库」查看五区。");
  console.log("  https://www.notion.so/" + PARENT_PAGE_ID);
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
