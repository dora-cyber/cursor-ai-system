import { NextRequest, NextResponse } from "next/server";
import { queryZone, ZONE_NAMES, createZoneRow } from "@/lib/notion-zones";

export async function POST(req: NextRequest) {
  try {
    const body = await req.json();
    const { zone, ...payload } = body;
    if (!zone || !ZONE_NAMES[zone]) {
      return NextResponse.json({ error: "zone 必填：hooks, frameworks, endings, arguments, records" }, { status: 400 });
    }
    const { id } = await createZoneRow(zone, payload);
    return NextResponse.json({ success: true, id });
  } catch (e) {
    console.error(e);
    return NextResponse.json({ error: e instanceof Error ? e.message : "写入失败" }, { status: 500 });
  }
}

export async function GET(req: NextRequest) {
  try {
    const { searchParams } = new URL(req.url);
    const zone = searchParams.get("zone") as keyof typeof ZONE_NAMES | null;
    const audience = searchParams.get("audience");
    const limit = Math.min(parseInt(searchParams.get("limit") || "10", 10), 50);

    if (!zone || !ZONE_NAMES[zone]) {
      return NextResponse.json({ error: "zone 必填，可选: hooks, frameworks, endings, arguments, records" }, { status: 400 });
    }

    const items = await queryZone(zone, { audience: audience || undefined, limit });
    return NextResponse.json({ items, zone });
  } catch (e) {
    console.error(e);
    return NextResponse.json(
      { error: e instanceof Error ? e.message : "查询失败" },
      { status: 500 }
    );
  }
}
