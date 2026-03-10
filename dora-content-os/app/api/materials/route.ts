import { NextRequest, NextResponse } from "next/server";
import { notion, MATERIAL_DB_ID } from "@/lib/notion";

export async function GET(req: NextRequest) {
  try {
    const { searchParams } = new URL(req.url);
    const pillar = searchParams.get("pillar");
    const tag = searchParams.get("tag");
    const status = searchParams.get("status");

    const filter: Record<string, unknown>[] = [];
    if (pillar) filter.push({ property: "内容柱", select: { equals: pillar } });
    if (tag) filter.push({ property: "标签", multi_select: { contains: tag } });
    if (status) filter.push({ property: "状态", select: { equals: status } });

    const res = await notion.databases.query({
      database_id: MATERIAL_DB_ID,
      filter: filter.length ? { and: filter } : undefined,
    });

    const materials = res.results.map((page: { id: string; properties: Record<string, unknown> }) => {
      const p = page.properties as Record<string, { title?: { plain_text?: string }[]; rich_text?: { plain_text?: string }[]; select?: { name?: string }; multi_select?: { name?: string }[] }>;
      return {
        id: page.id,
        title: p.标题?.title?.[0]?.plain_text || "",
        pillar: p.内容柱?.select?.name || "",
        tags: (p.标签 || p.内容标签)?.multi_select?.map((t) => t.name) || [],
        corePoint: p.核心断言?.rich_text?.[0]?.plain_text || "",
        coreAssertion: p.核心断言?.rich_text?.[0]?.plain_text || "",
        counterIntuitive: p.反常识点?.rich_text?.[0]?.plain_text || "",
        rawMaterial: p.原始素材?.rich_text?.[0]?.plain_text || "",
        extensions: p.可延伸标题?.rich_text?.[0]?.plain_text || "",
        extensionTitles: p.可延伸标题?.rich_text?.[0]?.plain_text || "",
        status: p.状态?.select?.name || "",
      };
    });

    return NextResponse.json({ materials });
  } catch (e) {
    console.error(e);
    return NextResponse.json(
      { error: e instanceof Error ? e.message : "检索失败" },
      { status: 500 }
    );
  }
}
