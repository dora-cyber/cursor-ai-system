import { NextRequest, NextResponse } from "next/server";
import Anthropic from "@anthropic-ai/sdk";
import { PERSONA } from "@/lib/prompts";
import { queryZone } from "@/lib/notion-zones";

const anthropic = new Anthropic();

export async function POST(req: NextRequest) {
  try {
    const { audience, topic, intent } = await req.json();
    const audienceStr = Array.isArray(audience) ? audience.join(",") : audience || "A,B,C";

    const [hooks, frameworks, endings, args] = await Promise.all([
      queryZone("hooks", { audience: audienceStr, limit: 5 }),
      queryZone("frameworks", { audience: audienceStr, limit: 5 }),
      queryZone("endings", { audience: audienceStr, limit: 5 }),
      queryZone("arguments", { audience: audienceStr, limit: 5 }),
    ]);

    const hook = hooks[0];
    const framework = frameworks[0];
    const ending = endings[0];
    const argumentsList = args.slice(0, 3);

    const parts = {
      钩子: hook?.content || "（无匹配钩子，请自由发挥）",
      框架: framework?.structure || framework?.name || "（无匹配框架，按六段结构）",
      结尾: ending?.content || "（无匹配结尾，请自由收尾）",
      论证素材: argumentsList.map((a) => a.content).filter(Boolean).join("\n\n") || "（无匹配论证素材）",
    };

    const prompt = `[人设锚点]
${PERSONA}

[从素材库 v2 调取的零件]
主题/方向：${topic || intent || "根据零件自定"}
人群标签：${audienceStr}

钩子（开篇用）：
${parts.钩子}

框架结构（按此组织正文）：
${parts.框架}

论证素材（可选用）：
${parts.论证素材}

结尾（收尾用）：
${parts.结尾}

[生成指令]
请用以上零件组装一篇完整的公众号文章。要求：
1. 钩子放在开头，抓住前 3 秒注意力
2. 正文按框架结构展开，可选用论证素材中的案例/类比
3. 结尾用提供的收尾句式，引发互动或转发
4. 900–1500 字，理性锋利，断言式，不说废话
5. 直接输出文章正文，不要输出说明`;

    const message = await anthropic.messages.create({
      model: "claude-sonnet-4-20250514",
      max_tokens: 8192,
      messages: [{ role: "user", content: prompt }],
    });

    const text = message.content[0].type === "text" ? message.content[0].text : "";
    return NextResponse.json({ article: text, parts });
  } catch (e) {
    console.error(e);
    return NextResponse.json(
      { error: e instanceof Error ? e.message : "生成失败" },
      { status: 500 }
    );
  }
}
