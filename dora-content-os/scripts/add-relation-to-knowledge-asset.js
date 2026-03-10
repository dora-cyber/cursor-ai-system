#!/usr/bin/env node
/**
 * 给素材相关数据库加「关联知识资产」字段，指向知识资产数据库
 * 用法：node scripts/add-relation-to-knowledge-asset.js
 * 依赖：NOTION_API_KEY，且 知识资产数据库 与 目标库 都已 Share 给 Integration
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
  console.error("未设置 NOTION_API_KEY");
  process.exit(1);
}

const notion = new Client({ auth: NOTION_API_KEY });

async function findDb(names) {
  const list = Array.isArray(names) ? names : [names];
  for (const name of list) {
    const { results } = await notion.search({
      query: name.length > 4 ? name.slice(0, 20) : name,
      filter: { property: "object", value: "data_source" },
      page_size: 15,
    });
    const found = results.find((d) => {
      const t = d.title?.[0]?.plain_text || "";
      return list.some((n) => t === n || t.includes(n));
    });
    if (found) return { id: found.id, title: found.title?.[0]?.plain_text };
  }
  return null;
}

async function main() {
  console.log("1. 查找「知识资产数据库」…");
  const knowledgeDb = await findDb(["知识资产数据库", "知识资产"]);
  if (!knowledgeDb) {
    console.error("未找到知识资产数据库，请确认已 Share 给 Integration");
    process.exit(1);
  }
  console.log("   找到:", knowledgeDb.title, knowledgeDb.id);

  const targetNames = [
    "内容创作数据库",
    "内容创作",
    "Dora · 论证素材区",
    "论证素材区",
    "素材拆解记录",
    "Dora · 素材拆解记录",
    "自媒体平台数据库",
  ];

  console.log("\n2. 查找素材相关库并添加「关联知识资产」字段…");
  const seen = new Set();
  for (const name of targetNames) {
    const db = await findDb([name]);
    if (!db || seen.has(db.id)) continue;
    seen.add(db.id);

    try {
      const existing = await notion.databases.retrieve({ database_id: db.id });
      const props = existing.properties || {};
      if (props["关联知识资产"]) {
        console.log("   [跳过]", db.title, "已有「关联知识资产」");
        continue;
      }

      await notion.databases.update({
        database_id: db.id,
        properties: {
          关联知识资产: {
            relation: {
              database_id: knowledgeDb.id,
            },
          },
        },
      });
    } catch (e) {
      const msg = e.message || e.code || String(e);
      if (msg.includes("object_not_found") || msg.includes("share")) {
        console.log("   [失败]", db.title, "→ 请将该库 Share 给 Integration 后重试");
      } else {
        console.log("   [失败]", db.title, msg);
      }
      continue;
    }
    console.log("   [OK]", db.title, "已添加「关联知识资产」");
  }
  console.log("\n完成");
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
