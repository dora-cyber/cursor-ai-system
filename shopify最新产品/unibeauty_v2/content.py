"""
内容蓄水池 — 6条路由 × 每条3个角度 = 18个内容模块
=====================================================
想修改邮件内容，在这里改对应角度的描述就行。
改完重新跑 generate.py，会生成新版本的邮件。
"""

# ══════════════════════════════════════════════════════
# System Prompt — 写作规则（轻易不要改）
# ══════════════════════════════════════════════════════

SYSTEM_PROMPT = """You are Dora Liu, Product Development Manager at Unibeauty Supply Chain.
National invention patent holder: 0.1mm soft magnetic lash strip (flexible band, zero glue, zero liner).
Factory: Pingdu/Qingdao cluster. Dual-factory system (R&D + scale production).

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
7. Fixed signature (copy exactly):

Warm regards,

Dora | Product Development Manager
Unibeauty Supply Chain
Empowering global lash brands through innovation and craftsmanship. ✨

📞 WhatsApp: +86 176 6968 8977
📧 Email: doraliu@unibeautycosmetics.com / liudora677@gmail.com
🌐 Website: https://unibeautycosmetics.com/

---
**Unsubscribe:** If you no longer wish to receive these emails, please reply with "Unsubscribe" or click here to opt out: [Unsubscribe from this list](mailto:doraliu@unibeautycosmetics.com?subject=Unsubscribe%20from%20Unibeauty%20emails).

LENGTH: 200–260 words. Hard limit.
OUTPUT: Return ONLY the email. First line must be: Subject: [subject]"""


# ══════════════════════════════════════════════════════
# 路由表 — 每条路由对应 Day1 / Day4 / Day8 三个角度
# ══════════════════════════════════════════════════════

ROUTING = {

    "magnetic": {
        "day1": "magnetic_hard_vs_soft",
        "day4": "magnetic_qc_precision",
        "day8": "magnetic_patent",
    },

    "cluster": {
        "day1": "cluster_brand_vs_commodity",
        "day4": "cluster_parameters",
        "day8": "cluster_repurchase",
    },

    "strip": {
        "day1": "strip_premium_engineering",
        "day4": "strip_material_system",
        "day8": "supply_chain_competition",
    },

    "self_adhesive": {
        "day1": "selfad_formula",
        "day4": "selfad_skin_safety",
        "day8": "supply_chain_competition",
    },

    "distributor": {
        "day1": "factory_stable_supply",
        "day4": "factory_track_record",
        "day8": "factory_dual_system",
    },

    "national": {
        "day1": "factory_aql_system",
        "day4": "market_consolidation",
        "day8": "platform_sourcing_risk",
    },
}


# ══════════════════════════════════════════════════════
# 角度库 — 18个内容模块
# 想改写作方向：直接改对应模块的描述文字
# ══════════════════════════════════════════════════════

ANGLES = {

    # ── 磁吸路由 ──────────────────────────────────────

    "magnetic_hard_vs_soft": """
TOPIC: Hard magnetic vs soft magnetic — a structural product choice, not a quality difference.

KEY ARGUMENTS:
- Hard magnetic strip: strong initial snap, but rigid, heavy, doesn't conform to eye contour
- This causes: "fell off on one side" complaints (geometry misalignment) + "too heavy" (weight) + high learning curve returns ("I can't figure it out")
- Soft magnetic 0.1mm flexible band: conforms to eye shape, lighter, application experience closer to strip lash but zero glue/liner
- In the Australian market: natural/lightweight preference means soft magnetic aligns with what AU consumers actually want
- Unibeauty holds national invention patent on the 0.1mm soft magnetic band construction

FRAME: "Your magnetic line is probably doing okay, but the structural choice is limiting your repurchase rate and generating a specific complaint pattern."
""",

    "magnetic_qc_precision": """
TOPIC: Magnetic lash QC — the hardest part is precision, not the magnet itself.

KEY ARGUMENTS:
- Left-right symmetry: 0.5mm placement offset is perceived by wearers even without measuring
- Attachment point alignment: hand-positioned production drifts without fixtures — shows up in 3,000-unit bulk, invisible in 10-unit sample
- Rework rate: where cost hides in magnetic production — high rework = process not in control
- We run: placement fixtures with defined tolerances, pair-level symmetry checks, rework rate reported per batch
- If your supplier can't tell you their rework rate — they aren't measuring it

FRAME: "The complaint pattern you're seeing on your magnetic line is a precision problem, not a magnet problem."
""",

    "magnetic_patent": """
TOPIC: Soft magnetic patent — what it means for your product and your market position in Australia.

KEY ARGUMENTS:
- Unibeauty national invention patent: 0.1mm flexible magnetic band manufacturing process (structural patent, not design)
- Solves the two core problems of hard magnetic: weight + conformity (edge lift)
- Patent risk cleared for Australia: WOSADO US patent abandoned, no AU filings; One Two Cosmetics patents US-only
- No dominant soft-magnetic DTC brand exists in AU market yet — entry window is open
- As OEM supplier: we can supply this patented system to your brand exclusively in your market

FRAME: "There's a category gap in the Australian market. Your brand is positioned to own it if the product is right."
""",

    # ── Cluster 路由 ──────────────────────────────────

    "cluster_brand_vs_commodity": """
TOPIC: Cluster lash market in Australia is splitting — brand vs commodity.

KEY ARGUMENTS:
- Commodity side: generic kits competing on price, no repurchase loyalty, high return risk
- Brand side: defined style architecture, consistent application experience, UGC generation, repeat customers
- The difference isn't the spec — it's whether the brand treats clusters as a system with a defined user ritual
- AU consumers: DIY beauty culture (dispersed cities + high salon costs), TikTok driving cluster adoption
- What makes a cluster line a brand asset: style coherence, application consistency batch-to-batch, bond performance that holds across reorders

FRAME: "You're already in the right category. The question is which side of the split you're on."
""",

    "cluster_parameters": """
TOPIC: Cluster parameter architecture — what actually makes a line look different from everything else.

KEY ARGUMENTS:
- Length: 8–10mm (inner corner/natural), 11–13mm (workhorse), 14–16mm (drama/content)
- Fiber count per cluster: determines density and application difficulty — maps to your target customer skill level
- Base width: narrow = flexible placement across eye shapes; wide = faster coverage, less forgiveness
- AU style preference: natural-wispy → parameter architecture should skew shorter, lower density, narrower base than North American kits
- Most AU cluster brands are using generic parameters that weren't designed for their customer — that's the gap

FRAME: "Your cluster line's differentiation lives in these three numbers. Most brands get them by default."
""",

    "cluster_repurchase": """
TOPIC: Cluster dropout and batch inconsistency — the two things that kill repurchase rate.

KEY ARGUMENTS:
- Dropout root causes: base thickness variation between clusters, bond inconsistency within tray, form instability under shipping heat/pressure
- Batch inconsistency for clusters: customer builds a ritual around specific number of clusters → next kit has subtle base width or curl variation → application breaks → trust erodes
- This is where subscription and refill models fail — not from one bad batch, but from enough subtle variation that the routine stops working
- We track: base thickness tolerance per SKU, dropout rate per batch, curl variance flagged before shipping if outside previous batch tolerance

FRAME: "Repurchase loyalty in cluster lashes is built on manufacturing consistency, not marketing."
""",

    # ── 条装 路由 ──────────────────────────────────────

    "strip_premium_engineering": """
TOPIC: Premium strip lash positioning in Australia — what actually drives reviews at $15–20+ retail.

KEY ARGUMENTS:
- At premium price points, AU customers are comparing to professional alternatives
- What drives reviews isn't first-impression photography — it's whether the lash still looks good on the 3rd, 5th, 10th wear
- Where most "premium" strip lashes fail at manufacturing level: band loses memory, curl shifts after a few uses, left/right eyes look different by reorder #3
- What premium strip actually requires: band engineering for shape retention (not just first impression), curl stability through AU humidity + shipping, batch consistency so reorder matches approval
- "Premium" is a manufacturing outcome, not a marketing category

FRAME: "The reviews at your price point are being written by the 5th wear, not the first."
""",

    "strip_material_system": """
TOPIC: PBT vs faux mink — the decision that shapes everything downstream.

KEY ARGUMENTS:
- PBT: higher volume stable at scale, holds curl reliably across batches, works for price-accessible to mid-tier, commoditized so differentiation comes from spec not material story
- Faux mink: matte lightweight premium tactile feel, the "soft focus" photography quality that AU premium DTC brands use, harder to hold density distribution — which means your supplier's QC system matters more
- Most AU brands don't need to choose one — they need to know which SKUs belong in which material
- Band type matters too: black cotton (beginner-friendly, dramatic) vs clear (seamless, natural, AU preference) vs single thread (premium comfort) vs double thread (structure for voluminous styles)

FRAME: "Your material decisions are product decisions — most brands make them by default and find out in reviews."
""",

    "supply_chain_competition": """
TOPIC: The AU lash market is shifting from price competition to supply chain competition.

KEY ARGUMENTS:
- Brands winning in AU right now aren't winning because they found a cheaper supplier — they're winning because their supply chain doesn't limit their growth
- Platform algorithms reward velocity and freshness; price differentiation eroded by market saturation
- Brands sourcing through intermediaries (trading companies, Alibaba): margin extracted at each layer, no capacity priority, cost increases passed directly, quality drift untraceable
- Direct factory relationship: stable cost input, capacity priority, batch traceability, honest lead times
- Manufacturing investment is cumulative (compounds); marketing spend is consumptive (stops when it stops)

FRAME: "The supply chain structure you're in right now will either enable or constrain your next growth phase."
""",

    # ── 免胶 路由 ──────────────────────────────────────

    "selfad_formula": """
TOPIC: Self-adhesive lash formula — the adhesive layer is the entire product.

KEY ARGUMENTS:
- Everything else is packaging — the adhesive performance determines whether you have a product or a return problem
- What it must do simultaneously: hold through humidity + body temperature + facial movement for a full day, then release cleanly with no residue, no irritation, no lash damage
- The viscosity curve problem: initial bond is easy to achieve; the curve at hour 4, 8, 12 — especially at outer corners where lashes lift first — requires engineering, not assumption
- Batch consistency: adhesive layer is highest batch-sensitivity component. If your supplier buys pre-made adhesive layers rather than owning the formulation, batch performance will vary
- For repeat wearers (your core customer): residue accumulation creates compounding irritation — brands lose their best customers first

FRAME: "If your adhesive isn't batch-stable, you're building a loyal customer base on a fragile foundation."
""",

    "selfad_skin_safety": """
TOPIC: Self-adhesive lashes and sensitive skin — managing the return risk before it hits AU listings.

KEY ARGUMENTS:
- AU self-adhesive customer profile: people who've had issues with traditional glue — sensitive eyes, contact lens wearers, frequent wearers
- Periorbital area: thinner dermis, less barrier function, closer to ocular surface — what passes standard patch test may still generate redness under repeated daily application
- The repeat wear problem: first application isn't the issue. 3rd, 5th, 10th application on repeatedly-exposed skin is where sensitization emerges. High day-30 returns in self-adhesive = delayed sensitization, not first-use failure
- What we address: ingredient selection for periorbital compatibility, residue minimization for repeated surfaces, wear-cycle testing (not single-application). Material safety documentation available for AU market claims

FRAME: "Your return pattern in the first 30 days will tell you if your formula is holding up under repeat wear."
""",

    # ── 分销商 路由 ──────────────────────────────────────

    "factory_stable_supply": """
TOPIC: Stable supply is becoming the threshold — not the baseline — for AU lash distributors.

KEY ARGUMENTS:
- Lash manufacturing is manual-intensive: curl, fiber placement, density distribution are worker-completed. Suppliers that frequently change subcontractors produce inevitable batch variation
- For distributors: a bad batch at the wrong moment hits multiple retail accounts simultaneously — not just one brand's listings
- What stable supply actually requires: long-term worker teams with SKU institutional memory, internal QC (not whoever's available that day), capacity planning that prioritizes ongoing accounts, honest lead times
- We operate internal production at Pingdu/Qingdao — not a coordinator model. Worker teams, QC processes, and capacity are the actual resources behind your orders

FRAME: "The question isn't whether your current supplier has quality control — it's whether they control their own production."
""",

    "factory_track_record": """
TOPIC: Manufacturing track record — what our production history means for your supply chain.

KEY ARGUMENTS:
- Among first manufacturers to industrialize 30P–40P segmented lash structures at scale, in partnership with leading Chinese beauty brands
- Designated supplier for well-known Chinese magnetic lash brands — including full system supply (lash + liner compatibility engineering)
- Core manufacturing supplier for high-volume fluffy lash programs where batch-to-batch density consistency is the primary challenge
- Half-lash source factory: integrated design and structural execution, not outsourced construction
- We don't define ourselves by one product category — we've built a manufacturing system that adapts to new formats without losing consistency

FRAME: "Our history isn't a credential — it's evidence that our production system works across category cycles."
""",

    "factory_dual_system": """
TOPIC: Dual factory system — why separating development and production matters for your accounts.

KEY ARGUMENTS:
- One factory dedicated to new product development and sampling; one dedicated to scale production
- Result: new style development doesn't compete with bulk production for capacity
- Your bestseller reorders aren't interrupted by someone else's sampling timeline
- Quality gate between sampling approval and production start — a spec that works in sampling gets locked before going to the production line
- For distributors managing multiple brand accounts: this means your timeline commitments to retail buyers have a production system behind them, not a best-effort estimate

FRAME: "Most suppliers run sampling and bulk on the same floor. That's where your delivery timeline risk lives."
""",

    # ── 国民品牌/零售 路由 ──────────────────────────────

    "factory_aql_system": """
TOPIC: Quality systems in lash manufacturing — what AQL actually means for your retail commitments.

KEY ARGUMENTS:
- Every supplier says they have quality control. The question is: designed to catch drift before shipping, or explain it after you complain?
- AQL (Acceptable Quality Limit): defines exactly how many units inspected per batch, what failure rate triggers rejection — without AQL, "inspection" means someone looked at some of them
- Batch traceability: every order traceable to production run, materials lot, process parameters — if a quality issue appears on shelf, you can identify scope and close it at source
- Pre-shipment thresholds don't move regardless of client relationship or delivery deadline
- For retail chain commitments: a quality drift on a bestselling SKU doesn't just affect listings — it affects buyer confidence at the next season review

FRAME: "Your retail buyers are asking about supply guarantees. That question has a manufacturing answer."
""",

    "market_consolidation": """
TOPIC: The AU lash market is consolidating — supply chain position determines which side you're on.

KEY ARGUMENTS:
- Brands with staying power aren't those with best marketing — they're those with most defensible supply chains
- Consumer expectations for consistency are higher than 3 years ago in Australia
- Review culture makes quality variation immediately public — a bad batch hits your retail ranking at peak visibility
- Platform competition means only brands with reliable bestsellers can sustain ad spend that supports growth
- Brands establishing direct manufacturing partnerships now are building structural advantage that gets harder to replicate — capacity priority, institutional product knowledge, co-development capability accumulate with time

FRAME: "The brands that will own the AU lash market in 3 years are making a different supply chain decision right now."
""",

    "platform_sourcing_risk": """
TOPIC: Platform sourcing models and margin erosion — what's actually happening to your cost structure.

KEY ARGUMENTS:
- Trading companies don't manufacture, they coordinate — margin extracted at every layer
- In raw material fluctuation or capacity pressure (regular in Qingdao/Pingdu cluster during peak seasons): trading companies pass cost increases directly, absorb none of the risk
- Your orders don't have production priority — you get whatever slot is available
- Unpredictable reorder pricing = can't cost products accurately; variable lead times = overstocked or out of stock; quality drift = customer service costs not in original margin calculation
- Direct factory relationship: stable cost input, capacity priority over trading company intermediaries, eliminates compounding margin layers

FRAME: "The cost structure you're in right now has a ceiling. The direct factory model removes it."
""",

}
