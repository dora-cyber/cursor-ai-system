#!/usr/bin/env node
/**
 * 通过 Notion API 整改现有知识库结构
 * 依据：完成清单、Notion知识库_结构说明、创建知识库_执行指令
 *
 * 功能：
 * 1. 更新「素材库」：补全缺失属性，确保与文档一致
 * 2. 可选：在父页面下创建「选题规划库」「发布记录库」（若不存在）
 *
 * 环境变量（.env.local）：
 *   NOTION_API_KEY - 必填
 *   NOTION_DATABASE_ID - 素材库 ID，必填
 *   NOTION_PARENT_PAGE_ID - 父页面 ID，用于创建新库（可选）
 */

const fs = require("fs");
const path = require("path");
const { Client } = require("@notionhq/client");

// 加载 .env.local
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
const NOTION_DATABASE_ID = process.env.NOTION_DATABASE_ID;
const NOTION_PARENT_PAGE_ID = process.env.NOTION_PARENT_PAGE_ID || "27801531fe0480d6929ef19fcc66d789";

if (!NOTION_API_KEY) {
  console.error("错误：未设置 NOTION_API_KEY，请在 .env.local 中配置");
  process.exit(1);
}
if (!NOTION_DATABASE_ID) {
  console.error("错误：未设置 NOTION_DATABASE_ID，请在 .env.local 中配置");
  process.exit(1);
}

const notion = new Client({ auth: NOTION_API_KEY });

const PILLARS = ["向上社交", "关系博弈", "商业思维", "实操攻略", "个人成长", "智性女性"];
const SOURCES = ["原创想法", "语音整理", "外部文章", "对话记录", "视频转写"];
const STATUS_MATERIAL = ["待用", "已关联选题", "已消耗"];
const PLATFORMS = ["公众号", "小红书", "知识星球", "小宇宙播客", "视频号"];
const STATUS_TOPIC = ["选题中", "写作中", "待发布", "已发布"];
const PRIORITY = ["高", "中", "低"];
const STRUCTURES = ["爆款型", "干货型", "故事型", "博弈型", "商业型"];

// 素材库目标属性（依据 完成清单 + Notion知识库_结构说明）
const MATERIALS_TARGET = {
  标题: { title: {} },
  内容柱: { select: { options: PILLARS.map((n) => ({ name: n })) } },
  标签: { multi_select: { options: [] } },
  原始素材: { rich_text: {} },
  核心断言: { rich_text: {} },
  反常识点: { rich_text: {} },
  可延伸标题: { rich_text: {} },
  来源: { select: { options: SOURCES.map((n) => ({ name: n })) } },
  状态: { select: { options: STATUS_MATERIAL.map((n) => ({ name: n })) } },
};

async function updateMaterialsDatabase() {
  console.log("\n=== 1. 更新「素材库」===");
  const db = await notion.databases.retrieve({ database_id: NOTION_DATABASE_ID });
  const existing = Object.keys(db.properties || {});

  const toAdd = {};
  for (const [name, schema] of Object.entries(MATERIALS_TARGET)) {
    if (!existing.includes(name)) {
      toAdd[name] = schema;
      console.log(`  + 添加属性: ${name}`);
    }
  }

  if (Object.keys(toAdd).length === 0) {
    console.log("  素材库属性已完整，无需更新");
    return;
  }

  await notion.databases.update({
    database_id: NOTION_DATABASE_ID,
    properties: toAdd,
  });
  console.log(`  已添加 ${Object.keys(toAdd).length} 个属性`);
}

async function findDatabaseByTitle(title) {
  const { results } = await notion.search({
    query: title,
    filter: { property: "object", value: "data_source" },
    page_size: 10,
  });
  const found = results.find((d) => d.title?.[0]?.plain_text === title);
  return found ? found.id : null;
}

async function createTopicDatabase(materialsDbId) {
  console.log("\n=== 2. 创建/检查「选题规划库」===");
  const existing = await findDatabaseByTitle("Dora · 选题规划库");
  if (existing) {
    console.log("  选题规划库已存在，跳过");
    return existing;
  }

  const { id } = await notion.databases.create({
    parent: { type: "page_id", page_id: NOTION_PARENT_PAGE_ID },
    title: [{ type: "text", text: { content: "Dora · 选题规划库" } }],
    properties: {
      选题标题: { title: {} },
      内容柱: { select: { options: PILLARS.map((n) => ({ name: n })) } },
      计划发布时间: { date: {} },
      目标平台: { multi_select: { options: PLATFORMS.map((n) => ({ name: n })) } },
      状态: { select: { options: STATUS_TOPIC.map((n) => ({ name: n })) } },
      优先级: { select: { options: PRIORITY.map((n) => ({ name: n })) } },
      文章结构: { select: { options: STRUCTURES.map((n) => ({ name: n })) } },
      核心论点: { rich_text: {} },
      关联素材: { relation: { database_id: materialsDbId } },
      备注: { rich_text: {} },
    },
  });
  console.log(`  已创建选题规划库: ${id}`);
  return id;
}

async function createPublishDatabase(topicDbId) {
  console.log("\n=== 3. 创建/检查「发布记录库」===");
  const existing = await findDatabaseByTitle("Dora · 发布记录");
  if (existing) {
    console.log("  发布记录库已存在，跳过");
    return;
  }

  await notion.databases.create({
    parent: { type: "page_id", page_id: NOTION_PARENT_PAGE_ID },
    title: [{ type: "text", text: { content: "Dora · 发布记录" } }],
    properties: {
      文章标题: { title: {} },
      平台: { select: { options: PLATFORMS.map((n) => ({ name: n })) } },
      发布时间: { date: {} },
      链接: { url: {} },
      数据备注: { rich_text: {} },
      关联选题: { relation: { database_id: topicDbId } },
    },
  });
  console.log("  已创建发布记录库");
}

async function main() {
  console.log("Dora 内容知识库 · API 整改");
  console.log("依据：完成清单、Notion知识库_结构说明、创建知识库_执行指令");
  console.log("素材库 ID:", NOTION_DATABASE_ID);
  console.log("父页面 ID:", NOTION_PARENT_PAGE_ID);

  try {
    await updateMaterialsDatabase();

    if (NOTION_PARENT_PAGE_ID) {
      const topicId = await createTopicDatabase(NOTION_DATABASE_ID);
      await createPublishDatabase(topicId);
    } else {
      console.log("\n未设置 NOTION_PARENT_PAGE_ID，跳过创建选题规划库、发布记录库");
    }

    console.log("\n=== 整改完成 ===");
  } catch (e) {
    console.error("\n执行失败:", e.message);
    if (e.code === "object_not_found") {
      console.error("请确认：1) 数据库/页面已 Share 给 Integration  2) ID 正确");
    }
    process.exit(1);
  }
}

main();
