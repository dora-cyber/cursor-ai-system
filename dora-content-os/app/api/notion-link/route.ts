import { NextResponse } from "next/server";

export async function GET() {
  const dbId = process.env.NOTION_DATABASE_ID;
  if (!dbId) {
    return NextResponse.json({ url: null, error: "NOTION_DATABASE_ID not configured" });
  }
  return NextResponse.json({
    url: `https://www.notion.so/${dbId.replace(/-/g, "")}`,
  });
}
