#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""检测 澳新_100家目标客户 中各品牌的 Shopify/非Shopify 建站情况"""

import re
import time
import requests
from pathlib import Path

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Accept": "application/json, */*",
}

# 从 澳新_100家目标客户_分段免胶磁吸.md 提取的品牌+官网（手动整理，排除 待核实/待查/Etsy/mecca/revolve 等非独立站）
BRANDS = [
    ("AddictaLash", "addictalash.com.au"),
    ("WitchyLashes", "witchylashes.com.au"),
    ("Youthphoria", "youthphoria.com.au"),
    ("Lash Republic", "lashrepublic.com.au"),
    ("Lash x Lavish", "lashxlavish.com"),
    ("Baybella", "baybellabeauty.com.au"),
    ("Amaia Lashes", "amaialashes.com.au"),
    ("Slayer Lashes", "slayerlashes.com.au"),
    ("Luviri Cosmetics", "luviri.com.au"),
    ("Lash Armour", "lasharmour.com"),
    ("Magnx Lashes", "magnxlashes.com.au"),
    ("LashNova", "lashnovabeauty.com"),
    ("Klinqe Lashes", "klinqe.com.au"),
    ("Modern Products Australia", "modernproductsaustralia.com"),
    ("Modern Aussies", "modernaussies.com.au"),
    ("Silly George", "sillygeorge.com.au"),
    ("Lash Ease", "lashease.com.au"),
    ("Lash Addict Lashes", "lashaddictlashes.com.au"),
    ("That Lash Co", "thatlashco.com"),
    ("Lashy", "heylashy.com"),
    ("Lulu Luxe Lashes", "lululashes.net"),
    ("Angelique Lashes", "angeliquelashes.com.au"),
    ("Glamour by D", "glamourbyd.com.au"),
    ("Vivid Lash Boutique", "vividlashboutique.com.au"),
    ("Lashbox LA Australia", "lashboxla.com.au"),
    ("illashbyilly", "illashbyilly.com.au"),
    ("Beautique Lashes", "beautiquelashes.com.au"),
    ("Bulk Lashes", "bulklashes.com.au"),
    ("Exotique Lashes", "exotiquelashes.com.au"),
    ("MODELROCK", "modelrocklashes.com"),
    ("Veyesbeauty", "au.veyesbeauty.com"),
    ("Ozerty", "ozerty.co.nz"),
    ("Thin Lizzy", "thinlizzy.com.au"),
    ("Moxie Lash AU", "au.moxielash.com"),
    ("OZ Lash Supplies", "ozlashsupplies.com.au"),
    ("Strip Boutique", "stripboutique.com.au"),
    ("Tita Guapa", "titaguapa.com.au"),
    ("Lily Beauty Lash", "lash-lounge-by-lily.myshopify.com"),
    ("Luminous Beauty Supply", "luminousbeautysupply.com.au"),
    ("DreamFlower Lashes", "dreamflowerlashes.com"),
    ("Lumi Lash & Co", "lumi-lash.co"),
    ("The Lash Shop Australia", "thelashshopaustralia.com"),
    ("AddictaLash NZ", "addictalash.com"),
    ("Lush Lash", "lushlash.co.nz"),
    ("Unicqn Cosmetics", "unicqn.com"),
    ("Bella Nation", "bellanation.co.nz"),
    ("xoBeauty", "xobeautyshop.com"),
    ("Lash Ease NZ", "lashease.co.nz"),
    ("BodyFX", "bodyfx.co.nz"),
    ("Lash Vibes", "lashvibes.nz"),
    ("Australis", "australiscosmetics.com.au"),
    ("1000 Hour", "1000hour.com.au"),
    ("Blend Bunny", "blendbunnycosmetics.com"),
    ("Doll Beauty", "dollbeauty.com"),
    ("Peaches and Cream", "peachesandcreambrushes.com"),
    ("BPerfect", "bperfectcosmetics.com"),
    ("Beauty Direct Wholesalers", "beautydirectwholesalers.com.au"),
    ("Cosmetologists NZ", "cosmetologists.co.nz"),
    ("Scandal Lash", "scandallash.com.au"),
    ("Tatti Lashes NZ", "tattilashes.com"),
    ("Velour Beauty NZ", "velourbeauty.com"),
    ("Esqido Lashes", "esqido.com"),
    ("Doe Lashes", "doelashes.com"),
    ("FlutterHabit", "flutterhabit.com"),
    ("Lash Affair", "lashaffair.co.nz"),
    ("Beauty Creations", "beautycreations.com"),
    ("Pinky Goat", "pinkygoat.com"),
    ("Trixie Cosmetics", "trixiecosmetics.com"),
    ("Posh Lash Pro", "poshlashpro.com"),
    ("Flutter Lash Extensions", "flutterlashextensions.co.nz"),
    # 以下为 Etsy/非独立站，明确标为非Shopify
    # LashedByLauren - Etsy
    # ShopYatziCreates - Etsy
    # VON TEASE - Etsy
    # Ambition Lashes - Etsy AU
    # Lilly Lashes - mecca.com.au
    # Glamnetic - revolve.com.au
]

def check_shopify(domain: str) -> str:
    """返回: shopify | woo | non_shopify"""
    try:
        url = f"https://{domain}/products.json"
        r = requests.get(url, params={"limit": 1}, headers=DEFAULT_HEADERS, timeout=10)
        if r.status_code == 200:
            data = r.json()
            if isinstance(data.get("products"), list):
                return "shopify"
    except Exception:
        pass
    try:
        url = f"https://{domain}/wp-json/wc/store/v1/products"
        r = requests.get(url, params={"per_page": 1}, headers=DEFAULT_HEADERS, timeout=10)
        if r.status_code == 200:
            data = r.json()
            if isinstance(data, list):
                return "woo"
    except Exception:
        pass
    return "non_shopify"

def main():
    print("检测 澳新100家目标客户 中独立站建站类型（Shopify / WooCommerce / 非两者）\n")
    shopify = []
    woo = []
    non = []
    for i, (brand, domain) in enumerate(BRANDS):
        status = check_shopify(domain)
        if status == "shopify":
            shopify.append((brand, domain))
        elif status == "woo":
            woo.append((brand, domain))
        else:
            non.append((brand, domain))
        print(f"  [{i+1}/{len(BRANDS)}] {brand} ({domain}) → {status}")
        time.sleep(0.3)
    print("\n" + "=" * 60)
    print(f"✅ Shopify:     {len(shopify)} 个")
    print(f"✅ WooCommerce: {len(woo)} 个")
    print(f"❌ 非Shopify（Etsy/Wix/自建等）: {len(non)} 个")
    print("=" * 60)
    if non:
        print("\n非Shopify 建站品牌：")
        for b, d in non:
            print(f"  - {b} ({d})")

if __name__ == "__main__":
    main()
