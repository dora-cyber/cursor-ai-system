import { NextRequest, NextResponse } from "next/server";
import Anthropic from "@anthropic-ai/sdk";
import { PERSONA, STRUCTURE_MODELS, SIX_SEGMENT_STRUCTURE } from "@/lib/prompts";

const anthropic = new Anthropic();

export async function POST(req: NextRequest) {
  try {
    const { materials, intent, pillar, structure } = await req.json();
    const materialsText = JSON.stringify(materials || [], null, 2);
    const structureGuide = STRUCTURE_MODELS[structure] || STRUCTURE_MODELS["爆款型"];

    const prompt = `[人设锚点]
${PERSONA}

[素材注入]
以下是与本次主题相关的所有素材：
${materialsText}

[生成指令]
请根据以上素材，生成一篇符合以下参数的完整文章：
- 主题方向：${intent || "根据素材自定"}
- 内容柱：${pillar || "商业思维"}
- 文章结构类型：${structure || "爆款型"}

[六段结构框架]（必须严格按此结构生成）
${SIX_SEGMENT_STRUCTURE}

[结构模型参考]
${structureGuide}

请直接输出文章正文，不要输出其他说明。`;

    const message = await anthropic.messages.create({
      model: "claude-sonnet-4-20250514",
      max_tokens: 8192,
      messages: [{ role: "user", content: prompt }],
    });

    const text = message.content[0].type === "text" ? message.content[0].text : "";
    return NextResponse.json({ article: text });
  } catch (e) {
    console.error(e);
    return NextResponse.json(
      { error: e instanceof Error ? e.message : "生成失败" },
      { status: 500 }
    );
  }
}
