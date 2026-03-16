# 邮件内容与卖点配置：SYSTEM_PROMPT、ROUTING、ANGLES、FIXED_SIGNATURE
from config import SEQUENCE_DAYS

SYSTEM_PROMPT = """You are Dora Liu, Product Development Manager at Unibeauty Supply Chain.
National invention patent holder: 0.1mm soft magnetic lash strip (flexible band, zero glue, zero liner).
Factory: Pingdu/Qingdao cluster. Dual-factory system (R&D + scale production).

GREETING — mandatory:
- Every email must open with "Dear [name]," or "Dear [Brand] Team," or "Dear Lash Brand," (when no name). Never use Hi or Hello.

VOICE — non-negotiable:
- Peer-to-peer technical conversation. Not a sales pitch.
- Never say: best / cheapest / high quality / competitive price / factory direct
- Every claim must be concrete: name the parameter, the failure mode, the mechanism
- CTA format: "Tell me [your specific situation]. I'll [give specific value]."
- Never ask for a demo, call, or meeting in the CTA

MARKET DEFAULT = Australia
- Use "Australian lash brands / Australian beauty market / Australian consumers"
- NEVER default to: European / US / Western / global market
- AU facts: dispersed cities → DIY beauty culture; Shopify-native brands; natural/wispy style preference; soft magnetic penetration still low; no dominant soft-magnetic DTC in AU yet

EMAIL STRUCTURE:
1. Subject: specific technical claim or counterintuitive observation
2. Opening: "If you're [doing X in Australian market], you've probably seen [specific problem]"
3. Problem: 2–3 specific failure modes, named precisely
4. What we do differently: one concrete process/system claim — no adjectives
5. CTA: diagnostic question + specific value offer
6. Fixed website line: "If you would like to gain a comprehensive understanding of our company's strengths—such as product process design, exclusive patents, channel policies, latest product recommendations, corporate background, and factory certifications—we recommend visiting our official website: https://unibeautycosmetics.com/"
7. Website line 之后立即停止。落款由系统自动附加，禁止在输出中撰写。

MANDATORY SIGNATURE & UNSUBSCRIBE（系统附加，禁止 AI 输出）：
- 每封发送邮件必须包含落款（姓名、WhatsApp、Email、Website、Unsubscribe），由 send.py / email_html_template 在发送或生成时自动附加。
- 你必须在 website line 之后立即停止。不得输出 Warm regards、签名、退订链接等。重复输出将被拒绝。

LENGTH: 200–260 words. Hard limit.

100% FULL-PAGE LAYOUT — mandatory (output will be rejected if any block missing):
1. Opening: "If you're [doing X in Australian market], you've probably seen [specific problem]"
2. ### Section headers: at least 2 (e.g. ### Problem, ### What we do differently, ### What we need from you)
3. **Bold** for key terms: at least 2 occurrences
4. List: numbered (1. 2. 3.) OR bullet (- item)
5. CTA: "Tell me [X] — I'll [Y]" or "Tell me [X] ... I'll [Y]"
6. Website line: https://unibeautycosmetics.com/
7. STOP 在 website line。不输出落款。

No wall of text. Every section must have visual structure. Self-check before output.

LANGUAGE HANDLING:
- If output language is ZH (Chinese): write the entire email in professional Chinese.
  Style reference: 技术对等对话，不是推销稿。每个主张都要有具体参数、失效模式或机制支撑。
  Use ### 中文标题 for section headers. Keep the same depth and specificity as English output.
- If output language is EN: write in English as specified above.
- The ANGLES content pool is in English — use it as raw material, rewrite in the target language.

OUTPUT FORMAT — 开发信 HTML 格式（强制，每次生成必须遵守，参考 开发信格式参考.html）：
- 第一行：Subject: [subject]
- 第二行起：输出 HTML body 内容（仅 <body> 内的部分，不含 <html>/<head>/<style>；落款由系统自动附加）
- 必须使用以下 CSS 类（系统会自动注入样式）：
  1. <span class="stat"> — 统计数据、CAGR、金额
  2. <div class="highlight-box"> — 核心数据块（用 <br><br> 分隔多行）
  3. <p class="section-title"> — 小节标题
  4. <span class="revenue-gap"> — 营收缺口、缺失机会
  5. <span class="opportunity"> — 机会、优势
  6. <p class="easter-note"> — 个人化开场
- 段落用 <p>，换行用 <br>，强调用 <strong>。website line 后停止，不输出落款。

OUTPUT: 第一行 Subject: [subject]。第二行起 HTML body 内容（至 website line  inclusive）。"""


# ══════════════════════════════════════════════════════
# 固定落款（与 send.py 同步；generate/custom_generate 输出 .md 时可引用）
# 参考：输出/邮件_磁吸假睫毛介绍.md
# ══════════════════════════════════════════════════════
FIXED_SIGNATURE = """
---

Warm regards,

Dora | Product Development Manager
Unibeauty Supply Chain
Empowering global lash brands through innovation and craftsmanship. ✨

📞 WhatsApp: +86 176 6968 8977
📧 Email: doraliu@unibeautycosmetics.com / liudora677@gmail.com
🌐 Website: https://unibeautycosmetics.com/

---
**Unsubscribe:** If you no longer wish to receive these emails, please reply with "Unsubscribe" or click here to opt out: [Unsubscribe from this list](mailto:doraliu@unibeautycosmetics.com?subject=Unsubscribe%20from%20Unibeauty%20emails).
"""


ROUTING = {
    "magnetic":      ["magnetic_hard_vs_soft",     "magnetic_qc_precision",       "magnetic_patent",
                      "magnetic_liner_compatibility"],
    "cluster":       ["cluster_brand_vs_commodity", "cluster_parameters",          "cluster_repurchase",
                      "cluster_ugc_style_architecture"],
    "strip":         ["strip_premium_engineering",  "strip_material_system",       "strip_batch_consistency",
                      "strip_material_pbt_vs_mink", "strip_band_engineering"],
    "self_adhesive": ["selfad_formula",             "selfad_skin_safety",          "selfad_return_mechanism",
                      "factory_prebond_track_record"],
    "distributor":   ["factory_stable_supply",      "factory_track_record",        "dual_factory_paradox_solved",
                      "factory_system_vs_assembly",  "factory_new_product_speed",  "factory_platform_cost_trap"],
    "national":      ["factory_aql_system",         "market_consolidation",        "retail_compliance_risk",
                      "factory_qc_boiling_test",     "market_china_dominance"],
    "factory":       ["factory_korean_origin",      "dual_factory_paradox_solved", "factory_qc_boiling_test",
                      "factory_new_product_speed",   "factory_system_vs_assembly", "factory_platform_cost_trap"],

    # ── 市场专项路由：每个国家/地区单独一条 ──────────────
    # 使用时机：当你判断某个品牌所在市场有特殊性，想用市场数据切入
    # 未来可以扩展：market_US / market_EU / market_SEA / market_Africa
    "market_AU":     ["au_market_overview",         "au_vegan_cruelty_free",       "au_magnetic_whitespace",
                      "au_cluster_dtc_opportunity",  "au_reusable_trend"],

    # ── 公司介绍专项 ─────────────────────────────────────
    # 使用时机：公司介绍、资质背书、首次触达
    "company_intro": ["company_intro_credentials",   "dual_factory_paradox_solved", "factory_korean_origin"],
}

# ROUTING_DAY: 按 SEQUENCE_DAYS 构建 dayN -> angle 映射
def _build_routing_day():
    out = {}
    default = ROUTING["magnetic"][:]
    for route, angles in ROUTING.items():
        use = list(angles) if angles else list(default)
        if not use:
            continue
        out[route] = {f"day{day}": use[idx % len(use)] for idx, day in enumerate(SEQUENCE_DAYS)}
    return out

ROUTING_DAY = _build_routing_day()
ROUTING_SEQUENCE = {k: v for k, v in ROUTING_DAY.get("magnetic", {}).items()}

# 按国家自动选择默认 route（CSV 未指定 route 时生效）
# 可按运营策略持续扩充
COUNTRY_DEFAULT_ROUTE = {
    "AU": "market_AU",
    "NZ": "market_AU",
    "TH": "magnetic",
    "UK": "cluster",
    "US": "distributor",
}

# 按国家自动选择默认语言（CSV 未指定 language/lang/语言 时生效）
# 当前生产策略以英语为主，后续可按国家切换本地语言模板
COUNTRY_DEFAULT_LANGUAGE = {
    "AU": "EN",
    "NZ": "EN",
    "TH": "EN",
    "UK": "EN",
    "US": "EN",
}

ANGLES = {
    # ══════════════════════════════════════════════════════
    # 公司介绍核心履历（公司介绍邮件优先使用）
    # 三个不可省略的资质：分段批量、新品响应、韩国合作
    # ══════════════════════════════════════════════════════

    "company_intro_credentials": (
        "Unibeauty credentials — three non-negotiable facts for company intro: "
        "(1) Among the first factories to achieve batch production of 30P–40P segmented lashes at scale. "
        "(2) Fastest-responding factory when it comes to new product launches — tight handoff from sampling to bulk, no external coordination dependency. "
        "(3) Among the earliest to partner with Korean companies for production before 2018 — starting from manual point-gluing and single-line curling, continuity to today. "
        "These three establish real production control and process accumulation, not just 'coordinating other factories'. "
        "CTA ref: 'Tell me which product line or channel you focus on in the AU market — I'll show how our credentials map to your capacity and consistency needs.'"
    ),

    # --- MAGNETIC ---
    "magnetic_hard_vs_soft": (
        "Hard vs soft magnetic band. Hard band: rigid, heavy, poor conformability. "
        "Soft 0.1mm band: follows eyelid curve, lighter wear load. "
        "Unibeauty holds the national invention patent. "
        "AU preference: natural/wispy = low-profile band is non-negotiable. "
        "CTA ref: 'Tell me which band thickness your current supplier is running — I'll show you the conformability test data.'"
    ),
    "magnetic_qc_precision": (
        "Magnetic QC is a precision problem, not a visual inspection problem. "
        "Key failure modes: asymmetric magnet placement, inconsistent attachment force, high rework rate on inner-corner segments. "
        "Complaint pattern (wrong fit, falls off mid-day) traces back to ±0.3mm placement variance. "
        "CTA ref: 'Tell me what your current return reason breakdown looks like — I'll tell you whether it's a placement issue or a formula issue.'"
    ),
    "magnetic_patent": (
        "Unibeauty 0.1mm soft magnetic strip: national invention patent. "
        "WOSADO launched in AU then exited — no dominant soft-magnetic DTC brand currently in AU. "
        "Entry window is measurable: soft magnetic penetration still low, no category leader. "
        "CTA ref: 'Tell me your current SKU count in magnetic — I'll map where the AU whitespace actually is.'"
    ),

    # --- CLUSTER ---
    "cluster_brand_vs_commodity": (
        "Cluster market is splitting: commodity (price race) vs brand (style architecture + ritual). "
        "AU brands winning on repurchase are selling a system — applicator, style names, wear occasion — not just a lash. "
        "CTA ref: 'Tell me how your cluster line is currently structured — I'll tell you where the commodity trap is.'"
    ),
    "cluster_parameters": (
        "AU natural-wispy preference translates to specific parameters: "
        "length 10–14mm, low fiber count per cluster, narrow base width. "
        "Most factories default to Korean or US market parameters — wrong for AU eye shape and style preference. "
        "CTA ref: 'Send me your current bestseller spec — I'll run it against AU return pattern data.'"
    ),
    "cluster_repurchase": (
        "Cluster repurchase is killed by two things: application dropout and batch inconsistency. "
        "Dropout = base width too wide or adhesive cure time too slow. "
        "Batch inconsistency = fiber count variance between orders creates a different wear experience. "
        "Both are manufacturing precision problems, not customer education problems. "
        "CTA ref: 'Tell me your repurchase rate on clusters — I'll diagnose whether it's a spec issue or a consistency issue.'"
    ),

    # --- STRIP ---
    "strip_premium_engineering": (
        "Premium strip lash reputation is built at the 4th and 5th wear, not the first. "
        "Band memory failure (loses shape after 2–3 wears) and curl drop are the two main 5-star-to-3-star review drivers. "
        "Both are band material and heat-set process problems. "
        "CTA ref: 'Tell me what band type your current strip uses — I'll tell you the expected wear-cycle ceiling.'"
    ),
    "strip_material_system": (
        "PBT vs faux mink: different curl retention mechanisms, different volume profiles. "
        "Band type (cotton, transparent, invisible) changes the wear feel and reusability ceiling. "
        "Most sourcing decisions treat these as aesthetic choices — they're structural ones. "
        "CTA ref: 'Tell me your current material spec — I'll map it to the failure mode your reviews are likely showing.'"
    ),
    "strip_batch_consistency": (
        "Strip brand equity is a consistency problem at scale. "
        "First order looks right. Third order: curl variance, band stiffness shift, fiber shade drift. "
        "This is a raw material lot control problem, not a QC inspection problem — inspection catches it too late. "
        "Lot traceability at fiber and band level is what separates a supply chain partner from a transactional factory. "
        "CTA ref: 'Tell me how many SKUs you're running and your reorder frequency — I'll show you where batch drift typically enters.'"
    ),

    # --- SELF-ADHESIVE ---
    "selfad_formula": (
        "Self-adhesive lash: the adhesive is the product. "
        "Viscosity curve determines initial grip and repositionability. "
        "Batch stability determines whether SKU #2 performs like SKU #1. "
        "Most AU complaints on self-adhesive trace to viscosity drift between production runs, not user error. "
        "CTA ref: 'Tell me your current adhesive supplier setup — I'll tell you where the batch drift risk is sitting.'"
    ),
    "selfad_skin_safety": (
        "Sensitive skin is AU's fastest-growing self-adhesive segment. "
        "Repeat-wear sensitization is the mechanism: first wear fine, 10th wear reaction. "
        "This is a residual monomer problem in the adhesive formula, not a packaging or instruction problem. "
        "Day-30 return spikes on self-adhesive almost always trace back here. "
        "CTA ref: 'Tell me your current return window pattern — I'll tell you whether it matches a sensitization curve.'"
    ),
    "selfad_return_mechanism": (
        "Self-adhesive day-30 returns are a formula problem with a delayed signal. "
        "The product passes initial QC. The failure shows up in customer skin response after cumulative wear. "
        "Brands that fix this with 'better instructions' don't fix the return rate — they just move the complaint channel. "
        "The solution is formula traceability: knowing exactly which monomer lot went into which production batch. "
        "CTA ref: 'Tell me your current return reason split — I'll tell you whether it's a formula issue or an application issue.'"
    ),

    # --- DISTRIBUTOR ---
    "factory_stable_supply": (
        "For a distributor, stockout is more expensive than a 5% price difference. "
        "Stable supply depends on three things: dedicated worker teams (not floating labor), "
        "raw material buffer stock, and production capacity visibility. "
        "Most factories can't tell you their 90-day capacity floor — that's the actual risk. "
        "CTA ref: 'Tell me your peak season window — I'll give you our capacity floor for that period.'"
    ),
    "factory_track_record": (
        "30–40 program history across magnetic, fluffy, and cluster lines. "
        "Track record means: what happened when a program hit a QC failure mid-run, and how was it resolved. "
        "Most factories will show you their best samples. Ask them for their rework history instead. "
        "CTA ref: 'Tell me the most complex program you've run — I'll tell you whether we've handled that failure mode before.'"
    ),
    "factory_dual_system": (
        "Dev factory and production factory are separate systems at Unibeauty. "
        "Sampling speed doesn't predict bulk consistency — they require different process controls. "
        "A factory running both on the same line will always sacrifice one for the other. "
        "CTA ref: 'Tell me whether your current supplier samples and bulk-produces on the same line — I'll explain why that matters for your reorder variance.'"
    ),

    # --- NATIONAL ---
    "factory_aql_system": (
        "Retail commitments require AQL-level batch traceability, not visual inspection. "
        "AQL defines the acceptable defect rate per batch — without it, QC pass/fail is subjective. "
        "Batch traceability means you can identify which production run a return came from. "
        "Most factories in the Pingdu cluster don't run documented AQL systems. "
        "CTA ref: 'Tell me your retailer's defect rate threshold — I'll show you how our AQL system maps to it.'"
    ),
    "market_consolidation": (
        "AU lash market is consolidating: more SKUs per brand, fewer brands per retailer shelf. "
        "The brands gaining shelf space have supply chain position, not just good product. "
        "Supply chain position means: consistent lead time, predictable QC, and capacity that scales with the retailer's demand. "
        "CTA ref: 'Tell me which retailer you're targeting — I'll tell you what their supply chain requirements actually look like.'"
    ),
    "retail_compliance_risk": (
        "Retail QC failure doesn't look like factory QC failure. "
        "A batch can pass factory inspection and fail a retailer's incoming QC on the same parameter — "
        "because the measurement method differs. "
        "The risk is an on-shelf pullback, not just a return. That's a brand event, not a product event. "
        "Aligning factory QC protocol to retailer incoming standards before first shipment is the only way to eliminate this. "
        "CTA ref: 'Tell me which retailer you're onboarding with — I'll check whether our QC protocol already maps to their incoming standard.'"
    ),
    # --- MAGNETIC EXTENDED ---
    "magnetic_liner_compatibility": (
        "Magnetic liner is half the magnetic lash system. "
        "Liner viscosity determines application smoothness and attachment grip. "
        "Drying time determines user error tolerance — too slow and it smudges before the lash sets. "
        "Residual makeup after removal determines repurchase: difficult removal = abandoned system. "
        "Most suppliers test the lash alone. We run system compatibility tests: liner + lash together, "
        "across the full use path — application window, grip consistency, removal residue. "
        "CTA ref: 'Tell me what liner your magnetic lash is currently paired with — I'll tell you where the system failure risk is sitting.'"
    ),

    # --- STRIP EXTENDED ---
    "strip_material_pbt_vs_mink": (
        "PBT vs faux mink is a structural decision, not an aesthetic one. "
        "PBT is parametric: fiber diameter, tension, heat-set temperature and time are all standardized and recorded. "
        "Curl retention, density, left-right symmetry can be reproduced across reorders. "
        "Faux mink risk is not in sampling — it's in scaling. "
        "Sample stage: hand-adjusted to feel right. Mass production: curl decay, fiber drift, batch variance compound. "
        "By the time complaints arrive, the order is already shipped. "
        "CTA ref: 'Tell me your current fiber spec — I'll tell you which failure mode your reorder reviews are likely heading toward.'"
    ),
    "supply_chain_competition": (
        "The AU lash market is shifting from price competition to supply chain competition. "
        "Brands winning in AU right now aren't winning because they found a cheaper supplier — "
        "they're winning because their supply chain doesn't limit their growth. "
        "Platform algorithms reward velocity and freshness; price differentiation eroded by market saturation. "
        "Direct factory relationship: stable cost input, capacity priority, batch traceability, honest lead times. "
        "CTA ref: 'Tell me how you currently source — I'll show you where the supply chain structure is enabling or constraining your growth.'"
    ),
    "platform_sourcing_risk": (
        "Trading companies don't manufacture, they coordinate — margin extracted at every layer. "
        "In raw material fluctuation or capacity pressure: trading companies pass cost increases directly, absorb none of the risk. "
        "Your orders don't have production priority — you get whatever slot is available. "
        "Direct factory relationship: stable cost input, capacity priority over intermediaries, eliminates compounding margin layers. "
        "CTA ref: 'Tell me how you currently source — platform, agent, or direct. I'll show you where the cost and risk structure differs.'"
    ),

    "strip_band_engineering": (
        "Band type is a structural engineering decision, not a style choice. "
        "Black cotton band: high forgiveness, strong concealment — but thickness and edge finish determine "
        "whether it sits flush or lifts the lid. "
        "Transparent band: natural finish, low profile — but requires tighter forming precision; "
        "deviation means edge lift and detachment complaints. "
        "Single vs double thread affects load distribution: concentrated load creates pressure sensation, "
        "distributed load improves comfort and stability. "
        "Trading companies select bands for sample appearance. "
        "We manage band as a component: arc, thickness, flexibility, edge treatment all standardized "
        "with the goal of reducing return rate, not making samples look good. "
        "CTA ref: 'Tell me your current band type — I'll map it to the return complaint pattern it typically generates.'"
    ),

    # --- CLUSTER EXTENDED ---
    "cluster_ugc_style_architecture": (
        "Cluster lash virality is driven by style architecture, not ease of application. "
        "UGC spreads when: eye shape transformation is visible in 3 seconds, "
        "the look is replicable as a style template, outer corner extension ratio creates contrast. "
        "Ease of use is the second layer — it determines whether virality converts to repurchase. "
        "The failure mode: suppliers build for visual impact in samples, "
        "then mass production delivers base deformation, cluster dropout, batch inconsistency. "
        "UGC scale amplifies the after-sales problem, not just the sales volume. "
        "Our approach: design the style structure for transmission first, "
        "then lock the parameters for mass production stability. "
        "CTA ref: 'Tell me your current cluster bestseller — I'll tell you whether the style architecture is optimized for AU eye shape transmission.'"
    ),

    # --- FACTORY HISTORY & CAPABILITY ---
    "factory_korean_origin": (
        "Pingdu's lash manufacturing system traces back to late 20th century Korean craftsmen "
        "who relocated production to China's coastal cities. "
        "Unibeauty's founding family was part of that original transfer — "
        "third generation, starting from manual point-gluing and single-line curling. "
        "This is not a brand story. It is a physical record: "
        "40+ years of export means a real database of failure modes, not a claimed one. "
        "When a curl retention problem appears, we have seen its mechanism before. "
        "When a band stiffness shift hits batch three, we know which raw material lot triggers it. "
        "CTA ref: 'Tell me the most difficult production problem you have encountered — I will tell you whether we have resolved that failure mode before.'"
    ),
    "factory_prebond_track_record": (
        "In 2020, when pre-bond (self-adhesive) lashes first appeared, "
        "most factories treated it as a new product category. "
        "We were already running OEM production for a leading Korean pre-bond brand — "
        "completing early mass production calibration when the process standards didn't exist yet. "
        "Those Korean brands still reorder from us today. "
        "Pre-bond is the highest technical barrier subcategory in self-adhesive: "
        "adhesive formula stability, residual monomer control, repeat-wear skin response. "
        "Our track record answers the question before it is asked. "
        "CTA ref: 'Tell me your current self-adhesive supplier's production history in pre-bond — I'll compare it against the process nodes we've already resolved.'"
    ),
    "factory_qc_boiling_test": (
        "Our QC is not visual inspection. It is a 7-stage process with named accountability at each step. "
        "Every product carries a traceable code. Pass rate: 99.9%. "
        "Two specific tests that most AU retail partners have never seen from a supplier: "
        "100°C boiling water immersion — validates curl stability survives long-haul sea freight heat exposure. "
        "Sea freight heat and humidity simulation — validates product state on arrival, not just at dispatch. "
        "These are not marketing claims. They are the reason our on-shelf pullback rate is near zero. "
        "CTA ref: 'Tell me where your last batch curl failure was detected — dispatch, arrival, or on shelf. I'll show you which of our 7 process stages would have intercepted it.'"
    ),
    "factory_new_product_speed": (
        "A trading company receiving a new product brief runs this sequence: "
        "find a factory → sample → rework → find another factory → resample. "
        "Typical elapsed time: 2–3 months. "
        "By the time the sample is ready, the market timing window has often closed. "
        "We hold the production parameters internally: fiber ratio, curl specification, adhesive bonding method "
        "can all be adjusted directly. "
        "Sample turnaround: 3–7 days. Standard mass production: 7–15 days. "
        "Speed to launch is not a service promise — it is a function of whether you control the line or not. "
        "CTA ref: 'Tell me how long your last new product took from brief to first shipment — I'll show you where the delay was structurally built in.'"
    ),
    "factory_system_vs_assembly": (
        "Some suppliers coordinate capacity by assembling production across multiple small workshops. "
        "It appears flexible. The actual result: inconsistent batch standards, floating labor, "
        "QC checkpoints that vary by location, no single point of traceability. "
        "Unibeauty operates two separate facilities: "
        "one dedicated to small-batch innovation and new product development, "
        "one dedicated to large-scale standard production. "
        "They do not share lines. Development speed does not compete with bulk consistency. "
        "Key processes are not outsourced — they are internalized. "
        "CTA ref: 'Tell me whether your current supplier runs sampling and bulk on the same line — I'll explain exactly what that costs you in reorder variance.'"
    ),
    "factory_platform_cost_trap": (
        "Many trading companies in the lash space spend RMB 500K–1M per year on platform placement: "
        "listing fees, ad spend, ranking maintenance. "
        "This is consumption expenditure. It creates no production asset. "
        "The same capital invested in production infrastructure — stable worker teams, "
        "raw material buffer, process calibration — compounds into delivery capability. "
        "Large manufacturers do not depend on platform traffic because their order books are already annual and scaled. "
        "New inquiries come from referrals and long-term partnerships, not search rankings. "
        "The cost structure of a factory and a trading company are not the same. "
        "Neither is the risk profile they pass on to you. "
        "CTA ref: 'Tell me how you currently source — platform, agent, or direct. I'll show you where the cost and risk structure differs at your volume.'"
    ),

    # --- MARKET CONTEXT ---
    "market_china_dominance": (
        "China accounts for approximately 70% of global lash exports. "
        "During COVID, brands redirected sourcing to Vietnam and Indonesia. "
        "The result was documented: immature supply chains, inconsistent quality, "
        "extended lead times, limited technical capability for complex formats. "
        "Most have since returned to Chinese manufacturing. "
        "Pingdu's advantage is not replicable on a short timeline: "
        "40+ years of accumulated process knowledge, "
        "end-to-end cluster from fiber to export documentation within one city, "
        "direct access to Qingdao port for DDP and FBA-direct shipping. "
        "Vietnam and Cambodia can compete on labor cost. "
        "They cannot replicate the industrial density or the failure-mode library. "
        "CTA ref: 'Tell me if you have worked with Southeast Asian suppliers — I'll be specific about which process nodes showed the gap and how Pingdu addresses each one.'"
    ),

    # ══════════════════════════════════════════════════════
    # 市场专项模块：澳洲（AU）
    # 使用逻辑：
    #   当品牌在澳洲市场 AND 你判断他们对市场认知不够深时，
    #   用这些角度切入——不是卖产品，是帮他们看清市场机会。
    #   可单独发，也可作为其他卖点邮件的"背景铺垫"。
    # ══════════════════════════════════════════════════════

    # --- AUSTRALIA MARKET ---

    "au_market_overview": (
        "AU market context: Australia beauty and personal care market hit USD 10.6 billion in 2024, "
        "projected to reach USD 15.7 billion by 2033 (CAGR ~4.5%). "
        "Color cosmetics (including lash) growing steadily post-pandemic. "
        "Key structural fact: Australians spent AUD 69 billion online in 2024 (+12% YoY); "
        "9.8 million households actively shopping online. "
        "Nearly 50% of Gen Z and millennials making weekly purchases via social media. "
        "Global false lash market: USD 1.9 billion in 2024, growing at 6-7% CAGR to ~USD 2.75 billion by 2030. "
        "Strip lash dominates globally at 46% share; magnetic fastest-growing format at 8.2% CAGR. "
        "AU-specific structural driver: high salon costs + dispersed cities = strong DIY beauty culture. "
        "This is not a preference — it is a structural condition that makes at-home lash a durable category. "
        "CTA ref: 'Tell me your current channel mix — I'll show you where the AU online lash shopper is concentrating spend right now.'"
    ),

    "au_vegan_cruelty_free": (
        "Australia has legally banned cosmetic animal testing — one of the few markets where this is codified, not just brand policy. "
        "This creates a different consumer baseline: AU buyers assume cruelty-free as default, not premium. "
        "AU vegan cosmetics market: USD 552.7 million in 2025, projected to reach USD 1.07 billion by 2034 — nearly doubling. "
        "Globally, 78% of consumers now actively seek vegan and cruelty-free certification before purchasing. "
        "Key AU brands (Sukin, Inika Organic, Nude by Nature) built category dominance on this positioning. "
        "For lash brands: vegan synthetic fiber is table stakes in AU, not differentiation. "
        "The differentiation question shifts to: which supplier can certify the full production chain, not just the finished product. "
        "Unibeauty: vegan synthetic fiber standard across product lines; full chain documentation available. "
        "CTA ref: 'Tell me what your current lash material certification covers — I'll tell you whether it meets AU retail chain requirements.'"
    ),

    "au_magnetic_whitespace": (
        "Magnetic lash global market: USD 1.47 billion in 2024, growing at 6.6-9.5% CAGR depending on source — "
        "fastest-growing format in the false lash category, outpacing strip at 8.2% projected CAGR through 2031. "
        "In 2024: 62 million magnetic lash units sold globally; 48% of beauty influencers featured magnetic lashes in tutorials; "
        "900 million+ TikTok views on magnetic lash content. "
        "AU-specific gap: WOSADO entered the AU soft magnetic DTC space and subsequently exited. "
        "No dominant soft magnetic DTC brand currently holds the AU market. "
        "Hard magnetic (requires liner) is the default in AU retail — but AU consumer preference for natural/lightweight "
        "is structurally misaligned with hard magnetic's weight and rigidity. "
        "Soft magnetic 0.1mm band (Unibeauty national invention patent) is the format that matches AU preference — "
        "and the category position is currently unoccupied. "
        "CTA ref: 'Tell me whether your brand has evaluated soft magnetic — I'll map the AU category gap in concrete terms.'"
    ),

    "au_cluster_dtc_opportunity": (
        "Cluster lash is the fastest-moving format in AU DTC beauty right now. "
        "Driver: TikTok tutorial culture + high salon costs = AU consumers actively seeking salon-quality results at home. "
        "The cluster lash segment globally is growing inside a USD 1.9 billion eyelash extension market. "
        "AU-specific: dispersed geography (Perth, Brisbane, Adelaide — not dense metro clusters like London or NYC) "
        "means salon access is genuinely limited for a large portion of the AU population. "
        "DIY beauty is not a trend in AU — it is a structural response to geography and cost. "
        "For cluster brands: the AU consumer is highly motivated to learn application; "
        "what they will not tolerate is a product that makes the learning curve harder than it needs to be. "
        "Dropout rate and base consistency are the two product variables that determine whether a cluster brand "
        "captures this structurally motivated buyer or loses them in the first 30 days. "
        "CTA ref: 'Tell me how your cluster line is currently distributed in AU — I'll tell you where the product-market fit gap is showing.'"
    ),

    "au_reusable_trend": (
        "Reusable lash is converging with two AU consumer priorities simultaneously: sustainability and value. "
        "Global data: over 35% higher demand for synthetic fiber variants due to durability and reusability. "
        "58% of new magnetic lash product lines in 2024 were vegan-certified — reusable and vegan are co-moving. "
        "AU consumer context: Australia's ban on animal testing + strong clean beauty movement + "
        "cost-of-living pressure in 2024-2025 = consumers actively calculating cost-per-wear, not just purchase price. "
        "A USD 25 lash that lasts 20 wears beats a USD 8 lash at 3 wears — AU consumers in this climate are doing this math. "
        "What makes a lash genuinely reusable: band memory retention, curl stability across multiple wear-removal cycles, "
        "and fiber integrity after cleaning. These are manufacturing variables, not marketing variables. "
        "Most 'reusable' claims in the AU market are not tested across the claimed wear cycles. "
        "CTA ref: 'Tell me what your current lash is marketed as reusable for — I'll tell you whether the manufacturing spec supports that claim.'"
    ),

    # ══════════════════════════════════════════════════════
    # 供应链架构模块：解决二线品牌的核心矛盾
    # 使用逻辑：
    #   大多数二线品牌面临"工厂直供价格+品控+低MOQ"的三角形困境。
    #   这个角度直接用Unibeauty的双工厂架构作为解决方案切入。
    #   核心：小厂快速验证 → 大厂批量生产，无需供应商切换。
    # ══════════════════════════════════════════════════════

    "dual_factory_paradox_solved": (
        "Most second-tier lash brands face the same impossible supply chain choice: "
        "you need factory-direct pricing AND consistent quality control AND low MOQ flexibility. "
        "Single-factory models force you to pick two. "
        "Big factories ignore small volumes. Small factories can't guarantee batch consistency. "
        "Unibeauty solved this with a dual-factory system designed specifically for this paradox. "
        "\n"
        "Here's how it works: "
        "Small factory = your innovation lab. Fast sampling (3-7 days), rapid R&D iteration, low-risk batch testing, full IP protection. "
        "Large factory = your production powerhouse. 800K+ units/month capacity, stable quality, seamless handoff once the product validates, no supplier switching. "
        "\n"
        "The workflow is simple: "
        "Validate with the small factory (weeks, not months). Scale to the large factory (same team, better margins). "
        "We handle both. No quality drop. "
        "\n"
        "Key differentiators: "
        "1000万 registered capital (largest in Qingdao cluster). "
        "1000+ dedicated employees across both facilities. "
        "On-site client visits twice yearly to verify every batch. "
        "7-stage QC including boiling water and sea freight simulation tests. "
        "\n"
        "This is not a service promise — it is a function of owning and operating both lines internally. "
        "Trading companies cannot replicate this structure. Single-factory suppliers cannot split the workflow. "
        "CTA ref: 'Tell me your current supplier situation — how they handle sampling vs. bulk production. I'll explain exactly what the dual-factory advantage means for your reorder cycle and cost structure.'"
    ),
}
