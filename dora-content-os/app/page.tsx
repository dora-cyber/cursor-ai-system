"use client";

import { useState, useEffect } from "react";

const PILLARS = ["向上社交", "关系博弈", "商业思维", "实操攻略", "个人成长", "智性女性"];
const SOURCES = ["原创想法", "语音整理", "外部文章改写", "对话记录", "视频转写"];
const STRUCTURES = ["爆款型", "干货型", "故事型", "博弈型", "商业型"];
const PLATFORMS = ["公众号", "小红书", "知识星球", "小宇宙播客", "视频号"];
const AUDIENCE_V2 = ["A", "B", "C", "D", "E"];
const ZONES = [
  { value: "hooks", label: "钩子区" },
  { value: "frameworks", label: "框架区" },
  { value: "endings", label: "结尾区" },
  { value: "arguments", label: "论证素材区" },
  { value: "records", label: "素材拆解记录" },
];

export default function Home() {
  const [rawMaterial, setRawMaterial] = useState("");
  const [zoneWrite, setZoneWrite] = useState("hooks");
  const [zoneNumber, setZoneNumber] = useState("");
  const [zoneContent, setZoneContent] = useState("");
  const [zoneAudience, setZoneAudience] = useState("A,B");
  const [zoneWriteMsg, setZoneWriteMsg] = useState("");
  const [sourceType, setSourceType] = useState("原创想法");
  const [archiveMsg, setArchiveMsg] = useState("");
  const [pillar, setPillar] = useState("");
  const [tag, setTag] = useState("");
  const [structure, setStructure] = useState("爆款型");
  const [platform, setPlatform] = useState("公众号");
  const [intent, setIntent] = useState("");
  const [materials, setMaterials] = useState<Record<string, unknown>[]>([]);
  const [article, setArticle] = useState("");
  const [loading, setLoading] = useState(false);
  const [notionDbUrl, setNotionDbUrl] = useState<string | null>(null);
  const [videoUrl, setVideoUrl] = useState("");
  const [transcriptMsg, setTranscriptMsg] = useState("");
  const [audienceV2, setAudienceV2] = useState("A,B,C");
  const [topicV2, setTopicV2] = useState("");
  const [articleV2, setArticleV2] = useState("");
  const [zoneStatus, setZoneStatus] = useState<Record<string, number> | null>(null);

  useEffect(() => {
    fetch("/api/notion-link")
      .then((r) => r.json())
      .then((d) => d.url && setNotionDbUrl(d.url))
      .catch(() => {});
  }, []);

  const archive = async () => {
    if (!rawMaterial.trim()) {
      setArchiveMsg("请先粘贴素材内容");
      return;
    }
    setLoading(true);
    setArchiveMsg("");
    try {
      const res = await fetch("/api/archive", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ rawMaterial, sourceType, pillar: pillar || undefined }),
      });
      const data = await res.json();
      if (data.error) throw new Error(data.error);
      setArchiveMsg(`已存档：${data.title}`);
      setRawMaterial("");
    } catch (e) {
      setArchiveMsg("存档失败：" + (e instanceof Error ? e.message : "未知错误"));
    } finally {
      setLoading(false);
    }
  };

  const fetchMaterials = async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (pillar) params.set("pillar", pillar);
      if (tag) params.set("tag", tag);
      const res = await fetch(`/api/materials?${params}`);
      const data = await res.json();
      if (data.error) throw new Error(data.error);
      setMaterials(data.materials || []);
    } catch (e) {
      setMaterials([]);
      alert("检索失败：" + (e instanceof Error ? e.message : "未知错误"));
    } finally {
      setLoading(false);
    }
  };

  const fetchTranscript = async () => {
    if (!videoUrl.trim()) {
      setTranscriptMsg("请先粘贴视频链接");
      return;
    }
    setLoading(true);
    setTranscriptMsg("");
    try {
      const res = await fetch("/api/fetch-transcript", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: videoUrl.trim() }),
      });
      const data = await res.json();
      if (data.error) throw new Error(data.error);
      setRawMaterial((prev) => (prev ? `${prev}\n\n${data.transcript}` : data.transcript));
      setSourceType("视频转写");
      setTranscriptMsg("已填入素材框，可编辑后点击「存档到 Notion」");
    } catch (e) {
      setTranscriptMsg("获取失败：" + (e instanceof Error ? e.message : "未知错误"));
    } finally {
      setLoading(false);
    }
  };

  const writeToZone = async () => {
    setZoneWriteMsg("");
    const num = zoneNumber.trim() || (zoneWrite === "hooks" ? "H001" : zoneWrite === "frameworks" ? "F001" : zoneWrite === "endings" ? "E001" : zoneWrite === "arguments" ? "L001" : "S001");
    const payload: Record<string, unknown> = { 编号: num, 人群细分标签: zoneAudience };
    if (zoneWrite === "hooks") payload.钩子内容 = zoneContent || "（待填）";
    else if (zoneWrite === "frameworks") payload.框架名称 = zoneContent || "（待填）";
    else if (zoneWrite === "endings") payload.结尾内容 = zoneContent || "（待填）";
    else if (zoneWrite === "arguments") payload.素材内容 = zoneContent || "（待填）";
    else if (zoneWrite === "records") payload.来源描述 = zoneContent || "（待填）";
    setLoading(true);
    try {
      const res = await fetch("/api/zones", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ zone: zoneWrite, ...payload }) });
      const data = await res.json();
      if (data.error) throw new Error(data.error);
      setZoneWriteMsg("已写入 Notion 指定位置");
      setZoneContent("");
    } catch (e) {
      setZoneWriteMsg("写入失败：" + (e instanceof Error ? e.message : "未知错误"));
    } finally {
      setLoading(false);
    }
  };

  const checkZones = async () => {
    setLoading(true);
    setZoneStatus(null);
    try {
      const [h, f, e, a] = await Promise.all([
        fetch(`/api/zones?zone=hooks&audience=${audienceV2}&limit=5`).then((r) => r.json()),
        fetch(`/api/zones?zone=frameworks&audience=${audienceV2}&limit=5`).then((r) => r.json()),
        fetch(`/api/zones?zone=endings&audience=${audienceV2}&limit=5`).then((r) => r.json()),
        fetch(`/api/zones?zone=arguments&audience=${audienceV2}&limit=5`).then((r) => r.json()),
      ]);
      setZoneStatus({
        钩子区: (h.items || []).length,
        框架区: (f.items || []).length,
        结尾区: (e.items || []).length,
        论证素材区: (a.items || []).length,
      });
    } catch {
      setZoneStatus({ 钩子区: 0, 框架区: 0, 结尾区: 0, 论证素材区: 0 });
    } finally {
      setLoading(false);
    }
  };

  const generateV2 = async () => {
    setLoading(true);
    setArticleV2("");
    try {
      const res = await fetch("/api/generate-v2", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          audience: audienceV2,
          topic: topicV2 || intent,
          intent: topicV2 || intent,
        }),
      });
      const data = await res.json();
      if (data.error) throw new Error(data.error);
      setArticleV2(data.article || "");
    } catch (e) {
      alert("生成失败：" + (e instanceof Error ? e.message : "未知错误"));
    } finally {
      setLoading(false);
    }
  };

  const generate = async () => {
    const toUse = materials.length ? materials : [];
    if (!toUse.length) {
      alert("请先点击「调用素材库」拉取素材");
      return;
    }
    setLoading(true);
    setArticle("");
    try {
      const res = await fetch("/api/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          materials: toUse,
          intent,
          pillar: pillar || "商业思维",
          structure,
        }),
      });
      const data = await res.json();
      if (data.error) throw new Error(data.error);
      setArticle(data.article || "");
    } catch (e) {
      alert("生成失败：" + (e instanceof Error ? e.message : "未知错误"));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-stone-100 p-6">
      <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-bold text-stone-800">Dora 内容创作管理</h1>
        <a
          href="https://www.notion.so/27801531fe0480d6929ef19fcc66d789"
          target="_blank"
          rel="noopener noreferrer"
          className="rounded border border-stone-400 bg-white px-4 py-2 text-sm text-stone-700 hover:bg-stone-50"
        >
          在 Notion 中打开
        </a>
      </div>

      <div className="mb-6 rounded-lg border border-stone-300 bg-stone-50 p-4 text-sm text-stone-600">
        <p className="font-medium text-stone-700">主流程</p>
        <p className="mt-1">
          选人群标签（A/B/C/D/E）+ 主题 → Claude 从钩子区/框架区/结尾区/论证素材区调取零件 → 组装成完整公众号文章。
        </p>
      </div>

      {/* 写入 5 区（信息收集） */}
      <section className="mb-8 rounded-lg border-2 border-green-200 bg-white p-6 shadow">
        <h2 className="mb-2 text-lg font-semibold">写入 Notion 5 区</h2>
        <p className="mb-4 text-sm text-stone-500">选择要写入的区，填编号和内容，点「写入 Notion」即可保存到后端指定位置。</p>
        <div className="mb-4 flex flex-wrap gap-4">
          <div>
            <label className="mb-1 block text-xs text-stone-600">选择区</label>
            <select className="rounded border border-stone-300 px-3 py-2 text-sm" value={zoneWrite} onChange={(e) => setZoneWrite(e.target.value)}>
              {ZONES.map((z) => (
                <option key={z.value} value={z.value}>{z.label}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs text-stone-600">编号（可选）</label>
            <input className="w-24 rounded border border-stone-300 px-3 py-2 text-sm" placeholder="H001" value={zoneNumber} onChange={(e) => setZoneNumber(e.target.value)} />
          </div>
          <div className="flex-1 min-w-[200px]">
            <label className="mb-1 block text-xs text-stone-600">内容</label>
            <input className="w-full rounded border border-stone-300 px-3 py-2 text-sm" placeholder="钩子/框架/结尾/论证/来源描述" value={zoneContent} onChange={(e) => setZoneContent(e.target.value)} />
          </div>
          <div>
            <label className="mb-1 block text-xs text-stone-600">人群标签</label>
            <input className="w-24 rounded border border-stone-300 px-3 py-2 text-sm" placeholder="A,B" value={zoneAudience} onChange={(e) => setZoneAudience(e.target.value)} />
          </div>
        </div>
        <button onClick={writeToZone} disabled={loading} className="rounded bg-green-700 px-6 py-2 text-white hover:bg-green-600 disabled:opacity-50">写入 Notion</button>
        {zoneWriteMsg && <p className={`mt-2 text-sm ${zoneWriteMsg.startsWith("已") ? "text-green-600" : "text-red-600"}`}>{zoneWriteMsg}</p>}
      </section>

      {/* 主流程：五区生成 */}
      <section className="mb-8 rounded-lg border-2 border-stone-400 bg-white p-6 shadow">
        <h2 className="mb-2 text-lg font-semibold">五区生成</h2>
        <p className="mb-4 text-sm text-stone-500">
          选人群标签（A/B/C/D/E）→ Claude 从 Notion 钩子区/框架区/结尾区/论证素材区调取零件 → 组装成完整公众号文章
        </p>
        {zoneStatus && (
          <div className="mb-4 flex gap-4 rounded bg-stone-100 px-4 py-2 text-sm">
            {Object.entries(zoneStatus).map(([k, v]) => (
              <span key={k}>{k}: {v} 条</span>
            ))}
          </div>
        )}
        <div className="mb-4 flex flex-wrap gap-4">
          <div>
            <label className="mb-1 block text-xs text-stone-600">人群细分标签（逗号分隔）</label>
            <input
              className="w-48 rounded border border-stone-300 px-3 py-2 text-sm"
              placeholder="A,B,C"
              value={audienceV2}
              onChange={(e) => setAudienceV2(e.target.value)}
            />
            <span className="ml-2 text-xs text-stone-500">A/B/C/D/E</span>
          </div>
          <div className="flex-1">
            <label className="mb-1 block text-xs text-stone-600">主题/方向</label>
            <input
              className="w-full rounded border border-stone-300 px-3 py-2 text-sm"
              placeholder="如：权力观察、认知升级、创作效率"
              value={topicV2}
              onChange={(e) => setTopicV2(e.target.value)}
            />
          </div>
        </div>
        <div className="flex gap-3">
          <button
            onClick={checkZones}
            disabled={loading}
            className="rounded border border-stone-400 px-4 py-2 text-sm text-stone-700 hover:bg-stone-100 disabled:opacity-50"
          >
            检查 5 区连接
          </button>
          <button
            onClick={generateV2}
            disabled={loading}
            className="rounded bg-stone-800 px-6 py-2 text-white hover:bg-stone-700 disabled:opacity-50"
          >
            从 5 区调取并生成
          </button>
        </div>
        {articleV2 && (
          <div className="mt-6 rounded border border-stone-200 bg-stone-50 p-4">
            <div className="mb-2 flex justify-between">
              <span className="font-medium">生成结果</span>
              <button
                onClick={() => navigator.clipboard.writeText(articleV2)}
                className="text-sm text-stone-600 hover:underline"
              >
                复制
              </button>
            </div>
            <pre className="whitespace-pre-wrap text-sm leading-relaxed">{articleV2}</pre>
          </div>
        )}
      </section>

      {/* 辅助：素材快录 */}
      <section className="mb-8 rounded-lg bg-white p-6 shadow">
        <h2 className="mb-4 text-lg font-semibold text-stone-500">辅助 · 素材快录</h2>
        <div className="mb-4">
          <p className="mb-2 text-sm text-stone-600">视频链接导入（B 站等）：粘贴链接后获取字幕，自动填入下方素材框</p>
          <div className="flex gap-2">
            <input
              className="flex-1 rounded border border-stone-300 px-3 py-2 text-sm"
              placeholder="https://www.bilibili.com/video/BVxxxxx"
              value={videoUrl}
              onChange={(e) => setVideoUrl(e.target.value)}
            />
            <button
              onClick={fetchTranscript}
              disabled={loading}
              className="rounded bg-stone-600 px-4 py-2 text-sm text-white hover:bg-stone-500 disabled:opacity-50"
            >
              获取字幕
            </button>
          </div>
          {transcriptMsg && (
            <p className={`mt-2 text-sm ${transcriptMsg.startsWith("获取失败") ? "text-red-600" : "text-green-600"}`}>
              {transcriptMsg}
            </p>
          )}
        </div>
        <textarea
          className="mb-4 w-full rounded border border-stone-300 p-3 text-sm"
          rows={6}
          placeholder="粘贴原始素材（语音转文字、想法、对话记录等）"
          value={rawMaterial}
          onChange={(e) => setRawMaterial(e.target.value)}
        />
        <div className="mb-4 flex gap-4">
          <select
            className="rounded border border-stone-300 px-3 py-2"
            value={sourceType}
            onChange={(e) => setSourceType(e.target.value)}
          >
            {SOURCES.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
          <select
            className="rounded border border-stone-300 px-3 py-2"
            value={pillar}
            onChange={(e) => setPillar(e.target.value)}
          >
            <option value="">内容柱（可选）</option>
            {PILLARS.map((p) => (
              <option key={p} value={p}>{p}</option>
            ))}
          </select>
        </div>
        <button
          onClick={archive}
          disabled={loading}
          className="rounded bg-stone-800 px-6 py-2 text-white hover:bg-stone-700 disabled:opacity-50"
        >
          存档到 Notion
        </button>
        {archiveMsg && <p className="mt-2 text-sm text-green-600">{archiveMsg}</p>}
      </section>

      {/* 辅助：调度工作台（旧素材库） */}
      <section className="mb-8 rounded-lg bg-white p-6 shadow">
        <h2 className="mb-4 text-lg font-semibold text-stone-500">辅助 · 调度工作台</h2>
        <div className="mb-4 grid grid-cols-2 gap-4 md:grid-cols-4">
          <select
            className="rounded border border-stone-300 px-3 py-2"
            value={pillar}
            onChange={(e) => setPillar(e.target.value)}
          >
            <option value="">内容柱</option>
            {PILLARS.map((p) => (
              <option key={p} value={p}>{p}</option>
            ))}
          </select>
          <input
            className="rounded border border-stone-300 px-3 py-2"
            placeholder="内容标签"
            value={tag}
            onChange={(e) => setTag(e.target.value)}
          />
          <select
            className="rounded border border-stone-300 px-3 py-2"
            value={structure}
            onChange={(e) => setStructure(e.target.value)}
          >
            {STRUCTURES.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
          <select
            className="rounded border border-stone-300 px-3 py-2"
            value={platform}
            onChange={(e) => setPlatform(e.target.value)}
            title="生成的文章将发布到哪个平台，用于调整风格和字数"
          >
            {PLATFORMS.map((p) => (
              <option key={p} value={p}>{p}</option>
            ))}
          </select>
        </div>
        <p className="mb-4 text-xs text-stone-500">
          目标平台：选择你要发布到的平台，用于控制文章风格和字数（如公众号约 900 字，小宇宙播客约 8000–15000 字）
        </p>
        <button
          onClick={fetchMaterials}
          disabled={loading}
          className="mb-4 rounded bg-stone-600 px-6 py-2 text-white hover:bg-stone-500"
        >
          调用素材库
        </button>
        <textarea
          className="mb-4 w-full rounded border border-stone-300 p-3 text-sm"
          rows={2}
          placeholder="核心意图（选填）"
          value={intent}
          onChange={(e) => setIntent(e.target.value)}
        />
        <button
          onClick={generate}
          disabled={loading || !materials.length}
          className="rounded bg-stone-800 px-6 py-2 text-white hover:bg-stone-700 disabled:opacity-50"
        >
          直接生成文章
        </button>
        {article && (
          <div className="mt-6 rounded border border-stone-200 bg-stone-50 p-4">
            <div className="mb-2 flex justify-between">
              <span className="font-medium">生成结果</span>
              <button
                onClick={() => navigator.clipboard.writeText(article)}
                className="text-sm text-stone-600 hover:underline"
              >
                复制
              </button>
            </div>
            <pre className="whitespace-pre-wrap text-sm leading-relaxed">{article}</pre>
          </div>
        )}
      </section>

      {/* 辅助：素材库浏览器（旧） */}
      <section className="rounded-lg bg-white p-6 shadow">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-semibold text-stone-500">辅助 · 素材库（旧）</h2>
          {notionDbUrl && (
            <a
              href={notionDbUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="text-sm text-stone-500 hover:text-stone-700 hover:underline"
            >
              在 Notion 中查看
            </a>
          )}
        </div>
        <p className="mb-4 text-sm text-stone-500">
          旧素材库，按内容柱、标签筛选。主流程请用上方「五区生成」。
        </p>
        {materials.length === 0 ? (
          <p className="text-stone-500">点击上方「调用素材库」拉取 Notion 中的素材</p>
        ) : (
          <div className="space-y-3">
            {materials.map((m: Record<string, unknown>) => (
              <div
                key={String(m.id)}
                className="cursor-pointer rounded border border-stone-200 p-4 hover:bg-stone-50"
                onClick={() => {
                  setPillar(String(m.pillar || ""));
                  setTag((m.tags as string[])?.[0] || "");
                }}
              >
                <div className="font-medium">{m.title}</div>
                <div className="mt-1 text-sm text-stone-500">
                  {m.pillar} · {(m.tags as string[])?.join("、")} · {m.status}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
