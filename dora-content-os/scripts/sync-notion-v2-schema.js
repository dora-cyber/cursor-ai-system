#!/usr/bin/env node
/**
 * 创建 Dora 内容素材库 v2 架构（基于 Excel v2）
 * 5 个数据库：钩子区、框架区、结尾区、论证素材区、素材拆解记录
 * 均创建在「内容库」页面下（内容库在「内容创作管理」下，若无则自动创建）。
 *
 * 环境变量（.env.local）：
 *   NOTION_API_KEY - 必填
 *   NOTION_PARENT_PAGE_ID - 内容创作管理页面 ID（默认 27801531fe0480d6929ef19fcc66d789）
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

if (!NOTION_API_KEY) {
  console.error("错误：未设置 NOTION_API_KEY");
  process.exit(1);
}

const notion = new Client({ auth: NOTION_API_KEY });
const AUDIENCE_TAGS = ["A", "B", "C", "D", "E"];
const EMOTION_TAGS = ["共鸣", "震撼", "好奇", "野心", "内省", "认同", "焦虑", "解决", "开放", "稳定"];
const CONTENT_LIBRARY_TITLE = "内容库";

/** 获取或创建「内容库」页面（在内容创作管理下），返回 page_id（无横线） */
async function getOrCreateContentLibraryPageId() {
  const { results } = await notion.search({
    query: CONTENT_LIBRARY_TITLE,
    filter: { property: "object", value: "page" },
    page_size: 10,
  });
  const page = results.find((p) => (p.properties?.title?.title?.[0]?.plain_text || "") === CONTENT_LIBRARY_TITLE);
  if (page) {
    return page.id.replace(/-/g, "");
  }
  const created = await notion.pages.create({
    parent: { type: "page_id", page_id: PARENT_PAGE_ID },
    properties: {
      title: { title: [{ type: "text", text: { content: CONTENT_LIBRARY_TITLE } }] },
    },
  });
  console.log("  已创建页面「内容库」:", created.id);
  return created.id.replace(/-/g, "");
}

async function findDb(title) {
  try {
    const { results } = await notion.search({
      query: title,
      filter: { property: "object", value: "data_source" },
      page_size: 5,
    });
    const found = results.find((d) => d.title?.[0]?.plain_text === title);
    return found ? found.id : null;
  } catch {
    return null;
  }
}

async function createDb(name, properties, parentPageId) {
  const existing = await findDb(name);
  if (existing) {
    console.log(`  ${name} 已存在，跳过`);
    return existing;
  }
  const { id } = await notion.databases.create({
    parent: { type: "page_id", page_id: parentPageId },
    title: [{ type: "text", text: { content: name } }],
    properties,
  });
  console.log(`  ✓ 已创建 ${name}: ${id}`);
  return id;
}

async function main() {
  console.log("Dora 内容素材库 v2 · 创建 5 区架构（均在「内容库」下）");
  console.log("内容创作管理页面:", PARENT_PAGE_ID);

  try {
    console.log("\n=== 获取/创建「内容库」页面 ===");
    const contentLibPageId = await getOrCreateContentLibraryPageId();
    console.log("  内容库 page_id:", contentLibPageId);

    console.log("\n=== 1. 钩子区 ===");
    await createDb("Dora · 钩子区", {
      编号: { title: {} },
      钩子内容: { rich_text: {} },
      钩子类型: { select: { options: [{ name: "反常识断言" }, { name: "场景+断言" }, { name: "好奇+共鸣" }] } },
      情绪调性: { multi_select: { options: EMOTION_TAGS.map((n) => ({ name: n })) } },
      人群细分标签: { multi_select: { options: AUDIENCE_TAGS.map((n) => ({ name: n })) } },
      传播动机: { select: { options: [{ name: "身份认同" }, { name: "信息价值" }] } },
      使用次数: { number: {} },
      来源: { rich_text: {} },
    }, contentLibPageId);

    console.log("\n=== 2. 框架区 ===");
    await createDb("Dora · 框架区", {
      编号: { title: {} },
      框架名称: { rich_text: {} },
      框架结构: { rich_text: {} },
      适用内容类型: { multi_select: { options: [{ name: "权力观察" }, { name: "关系本质" }, { name: "商业认知" }, { name: "认知升级" }] } },
      情绪节奏: { rich_text: {} },
      人群细分标签: { multi_select: { options: AUDIENCE_TAGS.map((n) => ({ name: n })) } },
      使用次数: { number: {} },
    }, contentLibPageId);

    console.log("\n=== 3. 结尾区 ===");
    await createDb("Dora · 结尾区", {
      编号: { title: {} },
      结尾内容: { rich_text: {} },
      结尾类型: { select: { options: [{ name: "互动提问" }, { name: "立场强化" }, { name: "断言收口" }] } },
      互动目的: { select: { options: [{ name: "评论+内省" }, { name: "认同+转发" }, { name: "评论+共鸣" }] } },
      情绪收口: { multi_select: { options: EMOTION_TAGS.map((n) => ({ name: n })) } },
      人群细分标签: { multi_select: { options: AUDIENCE_TAGS.map((n) => ({ name: n })) } },
      使用次数: { number: {} },
    }, contentLibPageId);

    console.log("\n=== 4. 论证素材区 ===");
    await createDb("Dora · 论证素材区", {
      编号: { title: {} },
      素材内容: { rich_text: {} },
      论证类型: { select: { options: [{ name: "类比" }, { name: "数据+类比" }, { name: "场景观察" }, { name: "个人经历" }] } },
      适用主题: { multi_select: { options: [{ name: "拆解能力" }, { name: "认知深度" }, { name: "创作效率" }, { name: "权力识别" }] } },
      人群细分标签: { multi_select: { options: AUDIENCE_TAGS.map((n) => ({ name: n })) } },
      来源: { rich_text: {} },
    }, contentLibPageId);

    console.log("\n=== 5. 素材拆解记录 ===");
    await createDb("Dora · 素材拆解记录", {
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
    }, contentLibPageId);

    console.log("\n=== 完成 ===");
    console.log("请将 5 个数据库的 ID 填入 .env.local（后续 localhost:3000 会读取）");
  } catch (e) {
    console.error("执行失败:", e.message);
    if (e.code === "object_not_found") {
      console.error("请确认「内容创作管理」页面已 Share 给 Integration");
    }
    process.exit(1);
  }
}

main();
