import { NextRequest, NextResponse } from "next/server";

function parseBilibiliBvid(url: string): string | null {
  const match = url.match(/bilibili\.com\/video\/(BV[\w]+)/i);
  return match ? match[1] : null;
}

export async function POST(req: NextRequest) {
  try {
    const { url } = await req.json();
    if (!url?.trim()) {
      return NextResponse.json({ error: "请提供视频链接" }, { status: 400 });
    }

    const bvid = parseBilibiliBvid(url);
    if (!bvid) {
      return NextResponse.json({
        error: "暂仅支持 B 站链接，格式如 https://www.bilibili.com/video/BVxxxxx",
      }, { status: 400 });
    }

    const viewRes = await fetch(
      `https://api.bilibili.com/x/web-interface/view?bvid=${bvid}`,
      { headers: { "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36" } }
    );
    const viewData = await viewRes.json();
    if (viewData.code !== 0) {
      return NextResponse.json({ error: "无法获取视频信息" }, { status: 400 });
    }

    const subtitles = viewData?.data?.subtitle?.list;
    if (!subtitles?.length) {
      return NextResponse.json({
        error: "该视频暂无字幕，请使用剪映、讯飞等工具手动转写后粘贴到素材框",
      }, { status: 400 });
    }

    const sub = subtitles.find((s: { lan: string }) => s.lan === "zh-CN" || s.lan === "zh-Hans")
      || subtitles.find((s: { lan: string }) => s.lan === "zh")
      || subtitles[0];
    const subUrl = sub.subtitle_url;
    if (!subUrl) {
      return NextResponse.json({ error: "无法解析字幕地址" }, { status: 400 });
    }

    const fullUrl = subUrl.startsWith("http") ? subUrl : `https:${subUrl}`;
    const subRes = await fetch(fullUrl, {
      headers: { "User-Agent": "Mozilla/5.0" },
    });
    const subJson = await subRes.json();
    const body = subJson?.body;
    if (!Array.isArray(body)) {
      return NextResponse.json({ error: "字幕格式异常" }, { status: 400 });
    }

    const text = body.map((b: { content?: string }) => b.content || "").join("\n");
    return NextResponse.json({ transcript: text });
  } catch (e) {
    console.error(e);
    return NextResponse.json(
      { error: e instanceof Error ? e.message : "获取字幕失败" },
      { status: 500 }
    );
  }
}
