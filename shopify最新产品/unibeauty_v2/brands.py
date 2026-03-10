"""
品牌列表 — 你唯一需要编辑的文件
=====================================

每条记录填这几个字段：

  brand_name      品牌名（必填）
  country         AU 或 NZ（必填）
  route           路由类型，从下面6个里选一个（必填）：
                    magnetic      → 已有磁吸产品线
                    cluster       → Cluster/DIY品牌
                    strip         → 条装为主，无磁吸
                    self_adhesive → 免胶/自粘系列
                    distributor   → 分销商/进口商
                    national      → 国民品牌/零售连锁
  contacts        邮件地址列表，可以填多个（必填）
  note            一句话备注，帮你自己记住这个品牌（选填）

=====================================
"""

BRANDS = [

    # ── 第一批：已有联系人的7个品牌 ──────────────────

    {
        "brand_name": "Youthphoria",
        "country": "AU",
        "route": "magnetic",
        "contacts": ["hello@youthphoria.com.au"],
        "note": "面向化疗/脱发用户的磁吸品牌，有订阅模式，目前用硬磁条",
    },
    {
        "brand_name": "Lash Republic",
        "country": "AU",
        "route": "national",
        "contacts": ["info@lashrepublic.com.au"],
        "note": "澳洲老牌，10年以上历史，全品类，纯品牌商外包生产",
    },
    {
        "brand_name": "Esqido Lashes",
        "country": "AU",
        "route": "strip",
        "contacts": ["info@esqido.com"],
        "note": "高端条装DTC，主打premium定位，多次复购是核心诉求",
    },
    {
        "brand_name": "Lilly Lashes",
        "country": "AU",
        "route": "strip",
        "contacts": ["hello@lillylashes.com"],
        "note": "创始人驱动品牌，强Instagram社群，$20-35价位段",
    },
    {
        "brand_name": "Miss Mimz Lashes",
        "country": "AU",
        "route": "strip",
        "contacts": ["hello@missmimz.com"],
        "note": "纯条装，强品牌识别度，供应商可替换型",
    },
    {
        "brand_name": "Unicorn Cosmetics",
        "country": "AU",
        "route": "strip",
        "contacts": ["info@unicorncosmetics.com"],
        "note": "Amazon AU + Shopify双渠道，批次一致性直接影响listing",
    },
    {
        "brand_name": "Lemonade Vietnam",
        "country": "AU",
        "route": "strip",
        "contacts": ["hello@lemonadevn.com"],
        "note": "TikTok Shop起家，正在拓展AU/NZ市场",
    },

    # ── 后续新增品牌，在这里往下加 ──────────────────
    # {
    #     "brand_name": "品牌名",
    #     "country": "AU",
    #     "route": "cluster",
    #     "contacts": ["email@brand.com"],
    #     "note": "备注",
    # },

]
