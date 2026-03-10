#!/usr/bin/env node
/**
 * 发完公众号/朋友圈后，记一条到 Notion「Dora · 发布记录」
 * 用法：node scripts/notion-wechat-record.js "文章标题" [链接] [公众号|朋友圈]
 * 例：node scripts/notion-wechat-record.js "我的第一篇文章" https://mp.weixin.qq.com/xxx 公众号
 * 依赖：.env.local 中的 NOTION_API_KEY，且 Notion 中已有「Dora · 发布记录」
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
  const title = process.argv[2] || "";
  const link = process.argv[3] || "";
  const platformRaw = (process.argv[4] || "公众号").trim();
  const isGongzhonghao = platformRaw === "公众号";

  if (!title.trim()) {
    console.error("用法: node notion-wechat-record.js \"文章标题\" [链接] [公众号|朋友圈]");
    process.exit(1);
  }

  const dbId = await findPublishDb();
  if (!dbId) {
    console.error("未找到 Notion「Dora · 发布记录」");
    process.exit(1);
  }

  const notion = new Client({ auth: NOTION_API_KEY });
  const titleShort = title.length > 80 ? title.slice(0, 77) + "..." : title;
  const today = new Date().toISOString().slice(0, 10);
  const platformLabel = platformRaw === "朋友圈" ? "朋友圈" : "公众号";
  const remark = "平台：" + platformLabel + (link ? "\n链接：" + link : "");

  const props = {
    文章标题: { title: [{ text: { content: titleShort } }] },
    发布时间: { date: { start: today } },
    数据备注: { rich_text: [{ text: { content: remark } }] },
  };
  if (link.trim()) props.链接 = { url: link.trim() };
  if (isGongzhonghao) props.平台 = { select: { name: "公众号" } };

  try {
    await notion.pages.create({
      parent: { database_id: dbId },
      properties: props,
    });
    console.log("已同步到 Notion 发布记录（" + platformLabel + "）");
  } catch (e) {
    console.error("Notion 同步失败:", e.message);
    process.exit(1);
  }
}

main();
