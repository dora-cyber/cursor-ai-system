import { NextRequest, NextResponse } from "next/server";
import Anthropic from "@anthropic-ai/sdk";
import { notion, MATERIAL_DB_ID } from "@/lib/notion";
import { EXTRACT_PROMPT_V2 } from "@/lib/prompts";

const anthropic = new Anthropic();
const hasAnthropicKey = !!process.env.ANTHROPIC_API_KEY;

export async function POST(req: NextRequest) {
  try {
    const body = await req.json();
    const {
      rawMaterial,
      sourceType,
      pillar,
      rawPillar,
      title,
      tags,
      structure,
      articleStructurePosition,
      coreAssertion,
      counterIntuitive,
      infoDensity,
      extensionTitles,
    } = body;

    if (!rawMaterial?.trim()) {
      return NextResponse.json({ error: "素材内容不能为空" }, { status: 400 });
    }

    const usePreExtracted = rawPillar !== undefined || title !== undefined || (pillar && String(pillar).trim());
    const useManualMode = !hasAnthropicKey || usePreExtracted;

    let finalTitle = title;
    let finalPillar = rawPillar || pillar;
    let finalTags = Array.isArray(tags) ? tags : [];
    let finalStructure = structure || "爆款型"; // 文章结构适配：爆款型/干货型等
    let finalArticleStructurePosition = articleStructurePosition; // 文章结构定位：痛点激发/概念引入等
    let finalCorePoint = coreAssertion;
    let finalCounterIntuitive = counterIntuitive;
    let finalInfoDensity = infoDensity;
    let finalExtensions = Array.isArray(extensionTitles)
      ? extensionTitles.join("\n")
      : typeof extensionTitles === "string"
        ? extensionTitles
        : "";
    let finalExtensionTitles = Array.isArray(extensionTitles)
      ? extensionTitles.join("\n")
      : typeof extensionTitles === "string"
        ? extensionTitles
        : "";

    if (!useManualMode) {
      const message = await anthropic.messages.create({
        model: "claude-sonnet-4-20250514",
        max_tokens: 1024,
        messages: [{ role: "user", content: EXTRACT_PROMPT_V2 + rawMaterial }],
      });
      const text = message.content[0].type === "text" ? message.content[0].text : "";
      const jsonMatch = text.match(/\{[\s\S]*\}/);
      const extracted = jsonMatch ? JSON.parse(jsonMatch[0]) : {};
      finalTitle = extracted.title || rawMaterial.slice(0, 50) + "...";
      finalPillar = extracted.pillar || pillar || "商业思维";
      finalTags = Array.isArray(extracted.tags) ? extracted.tags : [];
      finalStructure = extracted.structure || "爆款型";
      finalArticleStructurePosition = extracted.articleStructurePosition || null;
      finalCorePoint = extracted.core_point || extracted.coreAssertion || "";
      finalCounterIntuitive = extracted.counterIntuitive ?? finalCounterIntuitive;
      finalInfoDensity = extracted.infoDensity || finalInfoDensity;
      finalExtensions =
        typeof extracted.extensions === "string"
          ? extracted.extensions
          : Array.isArray(extracted.extensions)
            ? extracted.extensions.join("\n")
            : "";
      finalExtensionTitles = Array.isArray(extracted.extensionTitles)
        ? extracted.extensionTitles.join("\n")
        : typeof extracted.extensionTitles === "string"
          ? extracted.extensionTitles
          : "";
    } else {
      // 无 Claude API Key 或手动填写时：使用用户输入或默认值
      finalTitle = finalTitle || rawMaterial.slice(0, 50) + (rawMaterial.length > 50 ? "..." : "");
      finalPillar = finalPillar || "商业思维";
    }

    const sourceMap: Record<string, string> = {
      原创想法: "原创想法",
      语音整理: "语音整理",
      外部文章改写: "外部文章",
      对话记录: "对话记录",
      视频转写: "视频转写",
    };
    const sourceName = sourceMap[sourceType || "原创想法"] || sourceType || "原创想法";

    const props: Record<string, unknown> = {
      标题: { title: [{ text: { content: finalTitle || rawMaterial.slice(0, 50) + "..." } }] },
      内容柱: { select: { name: finalPillar || "商业思维" } },
      标签: { multi_select: finalTags.map((t: string) => ({ name: t })) },
      原始素材: { rich_text: [{ text: { content: rawMaterial } }] },
      核心断言: { rich_text: [{ text: { content: finalCorePoint || "" } }] },
      反常识点: { rich_text: [{ text: { content: String(finalCounterIntuitive || "无") } }] },
      可延伸标题: { rich_text: [{ text: { content: finalExtensionTitles || finalExtensions || "" } }] },
      来源: { select: { name: sourceName } },
      状态: { select: { name: "待用" } },
    };

    await notion.pages.create({
      parent: { database_id: MATERIAL_DB_ID },
      properties: props as Parameters<typeof notion.pages.create>[0]["properties"],
    });

    return NextResponse.json({ success: true, title: finalTitle || "已存档" });
  } catch (e) {
    console.error(e);
    return NextResponse.json(
      { error: e instanceof Error ? e.message : "存档失败" },
      { status: 500 }
    );
  }
}
