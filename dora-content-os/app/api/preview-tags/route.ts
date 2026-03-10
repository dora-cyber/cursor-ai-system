import { NextRequest, NextResponse } from "next/server";
import Anthropic from "@anthropic-ai/sdk";
import { EXTRACT_PROMPT_V2 } from "@/lib/prompts";

const anthropic = new Anthropic();

export async function POST(req: NextRequest) {
  try {
    const { rawMaterial } = await req.json();
    if (!rawMaterial?.trim()) {
      return NextResponse.json({ error: "素材内容不能为空" }, { status: 400 });
    }

    const message = await anthropic.messages.create({
      model: "claude-sonnet-4-20250514",
      max_tokens: 1024,
      messages: [{ role: "user", content: EXTRACT_PROMPT_V2 + rawMaterial }],
    });

    const text = message.content[0].type === "text" ? message.content[0].text : "";
    const jsonMatch = text.match(/\{[\s\S]*\}/);
    const extracted = jsonMatch ? JSON.parse(jsonMatch[0]) : {};

    return NextResponse.json({
      title: extracted.title || rawMaterial.slice(0, 50) + "...",
      pillar: extracted.pillar || "商业思维",
      tags: Array.isArray(extracted.tags) ? extracted.tags : [],
      articleStructurePosition: extracted.articleStructurePosition || "逻辑推演",
      coreAssertion: extracted.coreAssertion || "",
      counterIntuitive: extracted.counterIntuitive || "无",
      infoDensity: ["高", "中", "低"].includes(extracted.infoDensity) ? extracted.infoDensity : "中",
      extensionTitles: Array.isArray(extracted.extensionTitles)
        ? extracted.extensionTitles
        : (typeof extracted.extensionTitles === "string" ? extracted.extensionTitles.split("\n").filter(Boolean) : []),
    });
  } catch (e) {
    console.error(e);
    return NextResponse.json(
      { error: e instanceof Error ? e.message : "识别失败" },
      { status: 500 }
    );
  }
}
