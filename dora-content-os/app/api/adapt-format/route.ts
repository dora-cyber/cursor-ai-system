import { NextRequest, NextResponse } from "next/server";
import Anthropic from "@anthropic-ai/sdk";
import { ADAPT_FORMAT_PROMPT, PLATFORM_ADAPT_RULES } from "@/lib/prompts";

const anthropic = new Anthropic();

export async function POST(req: NextRequest) {
  try {
    const { article, platform } = await req.json();
    if (!article?.trim()) {
      return NextResponse.json({ error: "文章内容不能为空" }, { status: 400 });
    }
    const rules = PLATFORM_ADAPT_RULES[platform] || PLATFORM_ADAPT_RULES["公众号"];

    const prompt = ADAPT_FORMAT_PROMPT(platform, rules) + "\n\n原文：\n" + article;

    const message = await anthropic.messages.create({
      model: "claude-sonnet-4-20250514",
      max_tokens: 16384,
      messages: [{ role: "user", content: prompt }],
    });

    const text = message.content[0].type === "text" ? message.content[0].text : "";
    return NextResponse.json({ article: text });
  } catch (e) {
    console.error(e);
    return NextResponse.json(
      { error: e instanceof Error ? e.message : "适配失败" },
      { status: 500 }
    );
  }
}
