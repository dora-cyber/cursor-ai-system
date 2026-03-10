#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🚀 快速修复版 - 完全禁用图片下载，只用URL评分
性能提升：4小时 → 3-5分钟（50倍加速）

关键改动：
  ✅ 删除所有 download_and_score 调用
  ✅ 只用 SmartImageSelector.score() 做URL级别评分
  ✅ 保留完整的 ImageQualityScorer，留给后续min/max脚本用
  ✅ 支持 WooCommerce：Store API + HTML 兜底，输出与 Shopify 同结构（同 CSV、同 HTML 预览）
"""

from __future__ import annotations

import argparse
import base64
import csv
import html as html_module
import io
import json
import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd
import requests
from PIL import Image
import cv2

from lash_classifier_v4 import LashClassifierV4


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


# ============================================================================
# 工具函数
# ============================================================================

def slugify_brand(name: str) -> str:
    s = (name or "").strip().lower()
    s = re.sub(r"\s+", "_", s)
    s = re.sub(r"[^a-z0-9_]+", "_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return s or "unknown"


def normalize_url(url: str) -> str:
    u = (url or "").strip()
    if u.startswith("//"):
        return "https:" + u
    return u


def parse_created_at(created_at: str) -> Optional[datetime]:
    if not created_at:
        return None
    try:
        return datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    except Exception:
        return None


def calculate_product_age(created_at: str) -> tuple[str, tuple[int, int, int], str, str]:
    """返回：(产品类别, RGB, 颜色中文, HEX)"""
    dt = parse_created_at(created_at)
    if not dt:
        rgb = (255, 255, 255)
        return "old", rgb, "未知", "#FFFFFF"
    days_old = (datetime.now(dt.tzinfo) - dt).days
    if days_old <= 90:
        rgb = (144, 238, 144)
        return "new", rgb, "新品", "#90EE90"
    if days_old <= 180:
        rgb = (255, 165, 0)
        return "stable", rgb, "稳定", "#FFA500"
    rgb = (255, 255, 255)
    return "old", rgb, "老品", "#FFFFFF"


# ============================================================================
# 数据类
# ============================================================================

@dataclass
class SelectedImage:
    url: str
    score: float
    source: str
    quality_score: float = 0.0
    quality_details: dict = field(default_factory=dict)


# ============================================================================
# 图片质量评分系统（保留，供后续min/max脚本使用）
# ============================================================================

class ImageQualityScorer:
    """
    专为假睫毛产品优化的质量评分系统
    
    ⚠️ 注意：这个类在爬虫阶段不被使用，只在下载图片后才用。
    这里保留完整实现是为了给后续的 min/max 处理脚本使用。
    """
    
    WHITE_THRESHOLD = 200
    TEXT_RATIO_THRESHOLD = 0.05
    CLARITY_VARIANCE_TARGET = 100
    
    @staticmethod
    def score_background_purity(img_array: np.ndarray) -> tuple[float, dict]:
        """背景纯净度评分（0-100）"""
        try:
            h, w = img_array.shape[:2]
            total_pixels = h * w
            
            hsv = cv2.cvtColor(img_array, cv2.COLOR_RGB2HSV)
            white_mask = hsv[:,:,2] > ImageQualityScorer.WHITE_THRESHOLD
            white_pixels = np.sum(white_mask)
            white_ratio = white_pixels / total_pixels
            
            if white_ratio > 0.7:
                white_score = 100
            else:
                white_score = min(100, white_ratio * 150)
            
            color_variance = np.var(img_array)
            if color_variance < 500:
                variance_score = 100 - min(100, color_variance / 5)
            else:
                variance_score = max(0, 100 - color_variance / 10)
            
            bg_score = (white_score * 0.5 + variance_score * 0.5)
            
            details = {
                "white_ratio": round(white_ratio, 3),
                "color_variance": round(color_variance, 1),
                "white_score": round(white_score, 1),
                "variance_score": round(variance_score, 1),
            }
            
            return bg_score, details
            
        except Exception as e:
            logger.warning(f"背景评分异常: {e}")
            return 50.0, {"error": str(e)}
    
    @staticmethod
    def score_text_amount(img_array: np.ndarray) -> tuple[float, dict]:
        """文字数量评分（0-100）"""
        try:
            gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
            h, w = gray.shape
            total_pixels = h * w
            
            edges = cv2.Canny(gray, 50, 150)
            edge_pixels = np.sum(edges > 0)
            edge_ratio = edge_pixels / total_pixels
            
            if edge_ratio < 0.02:
                text_score = 100
            elif edge_ratio < 0.05:
                text_score = 90
            elif edge_ratio < 0.10:
                text_score = 70
            elif edge_ratio < 0.20:
                text_score = 40
            else:
                text_score = max(0, 100 - edge_ratio * 500)
            
            details = {
                "edge_ratio": round(edge_ratio, 4),
                "text_score": round(text_score, 1),
            }
            
            return text_score, details
            
        except Exception as e:
            logger.warning(f"文字评分异常: {e}")
            return 50.0, {"error": str(e)}
    
    @staticmethod
    def score_clarity(img_array: np.ndarray) -> tuple[float, dict]:
        """产品清晰度评分（0-100）"""
        try:
            gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
            laplacian = cv2.Laplacian(gray, cv2.CV_64F)
            variance = laplacian.var()
            
            if variance < 10:
                clarity_score = 20
            elif variance < 30:
                clarity_score = 40
            elif variance < 50:
                clarity_score = 60
            elif variance < 100:
                clarity_score = 80
            elif variance < 300:
                clarity_score = 95
            else:
                clarity_score = min(100, 95 + (variance - 300) / 100)
            
            details = {
                "laplacian_variance": round(variance, 1),
                "clarity_score": round(clarity_score, 1),
            }
            
            return clarity_score, details
            
        except Exception as e:
            logger.warning(f"清晰度评分异常: {e}")
            return 50.0, {"error": str(e)}
    
    @classmethod
    def score_image(cls, img_array: np.ndarray, debug: bool = False) -> tuple[float, dict]:
        """综合评分 (0-100)"""
        bg_score, bg_details = cls.score_background_purity(img_array)
        text_score, text_details = cls.score_text_amount(img_array)
        clarity_score, clarity_details = cls.score_clarity(img_array)
        
        total_score = (
            text_score * 0.40 +
            clarity_score * 0.30 +
            bg_score * 0.10 +
            50 * 0.20
        )
        
        total_score = min(100, max(0, total_score))
        
        details = {
            "background": {**bg_details, "score": bg_score},
            "text": {**text_details, "score": text_score},
            "clarity": {**clarity_details, "score": clarity_score},
            "total_score": round(total_score, 1),
            "level": cls.score_level(total_score),
        }
        
        if debug:
            logger.info(
                "  📊 质量详情: TEXT=%.1f(40%%) CLARITY=%.1f(30%%) "
                "BG=%.1f(10%%) BASE=50(20%%) => %.1f",
                text_score,
                clarity_score,
                bg_score,
                total_score,
            )
        
        return total_score, details
    
    @staticmethod
    def score_level(score: float) -> str:
        """将分数转换为等级"""
        if score >= 85:
            return "⭐⭐⭐⭐⭐ 优秀"
        elif score >= 70:
            return "⭐⭐⭐⭐ 良好"
        elif score >= 50:
            return "⭐⭐⭐ 一般"
        else:
            return "⭐⭐ 差"


# ============================================================================
# 智能图片选择器
# ============================================================================

class SmartImageSelector:
    """智能图片选择器"""
    
    EFFECT_KEYWORDS = (
        "before", "after", "result", "效果", "使用效果",
        "demo", "example", "look", "wear", "makeup", "on eye",
        "眼睛", "上眼", "user", "用户", "tutorial", "教程",
        "face", "eye", "人脸", "模特", "portrait", "试戴",
        "closeup", "特写",
    )

    PRODUCT_KEYWORDS = (
        "product", "产品", "lash", "eyelash", "睫毛",
        "package", "包装", "box", "盒子", "packaging"
    )

    @classmethod
    def score(cls, image_obj: dict[str, Any], position: int = 0, total: int = 1) -> float:
        """基于 URL/ALT 的评分（快速，不下载图片）"""
        score = 100.0 - position * 10.0

        # 文本信号：alt 文案
        alt = str(image_obj.get("alt") or "").lower()
        if any(k in alt for k in cls.EFFECT_KEYWORDS):
            score -= 30.0
        if any(k in alt for k in cls.PRODUCT_KEYWORDS):
            score += 15.0

        # URL 信号：文件名 / 路径关键词
        src = str(image_obj.get("src") or "").lower()
        # 明显是主图/产品图的关键词
        if any(k in src for k in ("product", "main", "primary", "hero", "front", "packshot")):
            score += 10.0
        # 小图 / 缩略图 / 图标：强烈减分
        if any(k in src for k in ("thumb", "thumbnail", "icon", "small", "_50x50", "_100x100")):
            score -= 25.0
        # banner / logo / 促销贴纸：减分
        if any(k in src for k in ("banner", "logo", "badge", "swatch", "guide", "how_to", "how-to")):
            score -= 20.0

        return max(0.0, min(100.0, score))

    @classmethod
    def pick(cls, product: dict[str, Any], min_count: int, max_count: int) -> list[SelectedImage]:
        """智能选择产品图片（只基于URL，不下载）"""
        picked: list[SelectedImage] = []

        images = product.get("images") or []
        if isinstance(images, list):
            for idx, img in enumerate(images):
                if len(picked) >= max_count:
                    break
                if not isinstance(img, dict):
                    continue
                u = img.get("src")
                if not u:
                    continue
                u = normalize_url(u)
                if any(u == x.url for x in picked):
                    continue
                picked.append(SelectedImage(u, cls.score(img, idx, len(images)), "images"))
        
        if len(picked) < min_count:
            featured = product.get("featured_image") or product.get("image")
            if isinstance(featured, dict):
                u = featured.get("src")
                if u:
                    u = normalize_url(u)
                    if not any(u == x.url for x in picked):
                        picked.append(SelectedImage(u, cls.score(featured, 0, 1), "featured_image"))

        if len(picked) < min_count:
            variants = product.get("variants") or []
            if isinstance(variants, list):
                for v in variants:
                    if len(picked) >= max_count:
                        break
                    if not isinstance(v, dict):
                        continue
                    fi = v.get("featured_image")
                    if not isinstance(fi, dict):
                        continue
                    u = fi.get("src")
                    if not u:
                        continue
                    u = normalize_url(u)
                    if any(u == x.url for x in picked):
                        continue
                    picked.append(SelectedImage(u, cls.score(fi, len(picked), len(picked) + 1), "variants"))

        picked.sort(key=lambda x: x.score, reverse=True)
        return picked[:max_count]


# ============================================================================
# WooCommerce 检测与抓取（与 Shopify 输出同结构）
# ============================================================================

def _domain_from_url(url: str) -> str:
    """从 URL 提取纯域名（host）。"""
    u = (url or "").strip()
    if not u.startswith("http"):
        u = "https://" + u
    try:
        from urllib.parse import urlparse
        p = urlparse(u)
        host = (p.netloc or p.path or "").strip().lower()
        return host.split(":")[0] if host else ""
    except Exception:
        return ""


def _fetch_products_shopify(session: requests.Session, url: str) -> list[dict[str, Any]]:
    """仅 Shopify：请求 products.json，返回产品列表。"""
    if not url.startswith("http"):
        url = f"https://{url}"
    if not url.endswith("/products.json"):
        url = url.rstrip("/") + "/products.json"
    try:
        resp = session.get(url, params={"limit": 250}, timeout=15)
        if resp.status_code != 200:
            return []
        data = resp.json()
        products = data.get("products") or []
        return products if isinstance(products, list) else []
    except Exception:
        return []


def _fetch_products_woocommerce_api(session: requests.Session, domain: str) -> list[dict[str, Any]]:
    """WooCommerce Store API：GET /wp-json/wc/store/v1/products，返回原始产品列表。"""
    base = f"https://{domain}".rstrip("/")
    url = f"{base}/wp-json/wc/store/v1/products"
    try:
        resp = session.get(url, params={"per_page": 100}, timeout=15)
        if resp.status_code != 200:
            return []
        data = resp.json()
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _normalize_woo_to_shopify_shape(woo: dict[str, Any], domain: str) -> dict[str, Any]:
    """
    将 WooCommerce Store API 的一条产品转为与 Shopify 同结构，供 SmartImageSelector / 后续流程复用。
    含 _permalink 用于最终 产品链接；price 转为可读字符串（API 为最小货币单位）。
    """
    pid = woo.get("id")
    name = str(woo.get("name") or "").strip()
    slug = str(woo.get("slug") or "").strip()
    permalink = str(woo.get("permalink") or "").strip()
    if not permalink and domain and slug:
        base = f"https://{domain}".rstrip("/")
        permalink = f"{base}/product/{slug}/"

    prices = woo.get("prices") or {}
    if isinstance(prices, dict):
        price_raw = prices.get("price")
        minor = int(prices.get("currency_minor_unit", 2))
        div = 10 ** minor
        try:
            price_val = int(price_raw) / div if price_raw is not None else 0
            price_str = f"{price_val:.2f}"
        except (TypeError, ValueError):
            price_str = str(price_raw or "")
        regular = prices.get("regular_price")
        try:
            compare_val = int(regular) / div if regular is not None else None
            compare_str = f"{compare_val:.2f}" if compare_val is not None else ""
        except (TypeError, ValueError):
            compare_str = str(regular or "")
    else:
        price_str = ""
        compare_str = ""

    images_raw = woo.get("images") or []
    images = []
    for im in images_raw if isinstance(images_raw, list) else []:
        if not isinstance(im, dict):
            continue
        src = (im.get("src") or im.get("url") or "").strip()
        if src:
            images.append({"src": normalize_url(src), "alt": str(im.get("alt") or "")})

    in_stock = woo.get("is_in_stock", True)
    if isinstance(in_stock, bool):
        available = in_stock
    else:
        available = str(in_stock).lower() in ("1", "true", "yes", "instock")

    return {
        "id": pid,
        "title": name,
        "handle": slug,
        "product_type": "",
        "tags": "",
        "created_at": "",
        "updated_at": "",
        "vendor": "",
        "variants": [{
            "price": price_str,
            "compare_at_price": compare_str,
            "available": available,
            "inventory_quantity": None,
        }],
        "images": images,
        "featured_image": {"src": images[0]["src"], "alt": images[0].get("alt", "")} if images else None,
        "_permalink": permalink,
    }


def _fetch_products_woocommerce_html(session: requests.Session, domain: str, max_products: int = 80) -> list[dict[str, Any]]:
    """
    WooCommerce HTML 兜底：抓店铺页 + 产品详情页，解析 .product、.price、图片。
    使用常见 WordPress/WooCommerce 类名与结构，尽量通用。
    """
    base = f"https://{domain}".rstrip("/")
    product_links: list[str] = []
    for path in ["/shop/", "/shop", "/?post_type=product", "/products/"]:
        try:
            r = session.get(base + path, timeout=12)
            if r.status_code != 200:
                continue
            html = r.text
            # 产品链接：/product/slug/ 或 ?p=123 且 产品页
            for m in re.finditer(r'href=["\']([^"\']*(?:/product/[^/"\'?]+/?)|\?post_type=product[^"\']*)["\']', html, re.I):
                link = m.group(1).strip()
                if link.startswith("/"):
                    link = base + link
                elif link.startswith("?"):
                    link = base + "/" + link
                if "/product/" in link or "post_type=product" in link:
                    if link not in product_links:
                        product_links.append(link)
            if product_links:
                break
        except Exception:
            continue

    if not product_links:
        return []

    out: list[dict[str, Any]] = []
    seen_slugs: set[str] = set()
    for link in product_links[:max_products]:
        try:
            r = session.get(link, timeout=10)
            if r.status_code != 200:
                continue
            html = r.text
            # slug: /product/xxx/ 或 /product/xxx
            slug_m = re.search(r'/product/([^/"\'?\s]+)', link, re.I)
            slug = slug_m.group(1) if slug_m else str(len(out))
            if slug in seen_slugs:
                continue
            seen_slugs.add(slug)
            # title: <h1 class="product_title"> 或 og:title
            title_m = re.search(r'<h1[^>]*class="[^"]*product_title[^"]*"[^>]*>([^<]+)</h1>', html, re.I) or \
                      re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]+)"', html, re.I)
            title = (title_m.group(1).strip() if title_m else "").replace("&#8211;", "-")[:200]
            if not title:
                title = slug.replace("-", " ").title()
            # price: <span class="price"> 或 <p class="price">
            price_m = re.search(r'<p[^>]*class="[^"]*price[^"]*"[^>]*>.*?<span[^>]*class="[^"]*amount[^"]*"[^>]*>([^<]+)</span>', html, re.S | re.I) or \
                      re.search(r'<span[^>]*class="[^"]*amount[^"]*"[^>]*>([^<]+)</span>', html, re.I)
            price_str = (price_m.group(1).strip() if price_m else "").replace(",", "")
            # images: data-large_image 或 .woocommerce-product-gallery img 或 og:image
            img_urls: list[str] = []
            for im in re.finditer(r'(?:data-large_image|data-src|src)=["\']([^"\']+\.(?:jpg|jpeg|png|webp))["\']', html, re.I):
                u = normalize_url(im.group(1))
                if u and u not in img_urls:
                    img_urls.append(u)
            if not img_urls:
                og = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', html, re.I)
                if og:
                    img_urls.append(normalize_url(og.group(1)))
            if not img_urls:
                continue
            images = [{"src": u, "alt": ""} for u in img_urls]
            out.append({
                "id": len(out) + 1,
                "title": title,
                "handle": slug,
                "product_type": "",
                "tags": "",
                "created_at": "",
                "updated_at": "",
                "vendor": "",
                "variants": [{"price": price_str, "compare_at_price": "", "available": True, "inventory_quantity": None}],
                "images": images,
                "featured_image": {"src": images[0]["src"], "alt": ""} if images else None,
                "_permalink": link if link.endswith("/") else (link + "/"),
            })
        except Exception:
            continue
    return out


def fetch_products_with_platform(
    session: requests.Session,
    url: str,
    domain: str,
) -> tuple[list[dict[str, Any]], str]:
    """
    先试 Shopify，再试 WooCommerce（Store API → HTML 兜底）。
    返回 (products, platform)，platform 为 "shopify" | "woocommerce"。
    WooCommerce 产品已归一为与 Shopify 同结构（含 _permalink）。
    """
    products = _fetch_products_shopify(session, url)
    if products:
        return products, "shopify"

    if not domain:
        domain = _domain_from_url(url)
    if not domain:
        return [], ""

    woo_list = _fetch_products_woocommerce_api(session, domain)
    if woo_list:
        normalized = []
        for w in woo_list:
            if isinstance(w, dict) and w.get("id") is not None:
                normalized.append(_normalize_woo_to_shopify_shape(w, domain))
        if normalized:
            return normalized, "woocommerce"

    woo_html = _fetch_products_woocommerce_html(session, domain)
    if woo_html:
        return woo_html, "woocommerce"

    return [], ""


# ============================================================================
# 爬虫主类（修复版）
# ============================================================================

class SmartScraperV6:
    """
    修复版爬虫 - 完全禁用图片下载
    
    性能改进：
    - ✅ 删除 download_and_score 调用
    - ✅ 只用 URL 级别评分
    - ✅ 保留 ImageQualityScorer 供后续使用
    """
    
    def __init__(
        self,
        min_images: int,
        max_images: int,
        quality_threshold: float = 80.0,
        fallback_threshold: float = 60.0,
        sleep_s: float = 0.1,  # ✅ 改为 0.1 而不是 0.5
        debug_quality: bool = False,
    ):
        self.min_images = min_images
        self.max_images = max_images
        self.sleep_s = sleep_s
        self.quality_threshold = quality_threshold
        self.fallback_threshold = fallback_threshold
        self.debug_quality = debug_quality
        
        self.classifier = LashClassifierV4()
        self.quality_scorer = ImageQualityScorer()  # 保留，供后续使用

        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
        })

        self.records: list[dict[str, Any]] = []
        self.quality_stats = {
            "total_products": 0,
            "total_images_evaluated": 0,
            "quality_distribution": {
                "excellent": 0,
                "good": 0,
                "fair": 0,
                "poor": 0,
            },
        }

    def fetch_products(self, url: str, domain: str) -> tuple[list[dict[str, Any]], str]:
        """
        获取产品列表并识别平台。先试 Shopify，再试 WooCommerce（Store API → HTML 兜底）。
        返回 (products, platform)，platform 为 "shopify" | "woocommerce"。
        """
        if not domain and url:
            domain = _domain_from_url(url)
        products, platform = fetch_products_with_platform(self.session, url, domain or "")
        if not products and domain:
            logger.warning(f"  ❌ 爬取失败 {domain}: 非 Shopify 且 WooCommerce 无产品")
        return products, platform

    def classify(self, title: str, product_type: str, tags: str) -> dict[str, Any]:
        try:
            out = self.classifier.classify_full({
                "产品标题": title,
                "产品类型": product_type,
                "标签": tags
            })
            return out or {}
        except Exception:
            return {}

    def scrape_brand(self, brand_name: str, domain: str, url: str, max_products: Optional[int]) -> int:
        """爬取品牌，返回成功记录数。同一产品链接只保留一条（有图）。支持 Shopify 与 WooCommerce，输出同结构。"""
        products, platform = self.fetch_products(url, domain)
        if max_products:
            products = products[:max_products]

        if not products:
            logger.info(f"  ℹ️  {brand_name} 无产品/不可访问")
            return 0

        platform_label = "WooCommerce" if platform == "woocommerce" else "Shopify"
        logger.info(f"  📦 平台: {platform_label}")

        brand_slug = slugify_brand(brand_name)
        count = 0
        base_url = (domain if domain.startswith("http") else f"https://{domain}").rstrip("/")

        for p in products:
            if not isinstance(p, dict):
                continue

            title = str(p.get("title") or "").strip()
            product_type = str(p.get("product_type") or "").strip()
            raw_tags = p.get("tags")
            if isinstance(raw_tags, list):
                tags = ", ".join(str(t).strip() for t in raw_tags if t)
            else:
                tags = str(raw_tags or "").strip()

            created_at = str(p.get("created_at") or "")
            updated_at = str(p.get("updated_at") or "")
            handle = str(p.get("handle") or "").strip()
            vendor = str(p.get("vendor") or "").strip()

            variants = p.get("variants") or []
            variant0 = variants[0] if isinstance(variants, list) and variants else {}
            price = str(variant0.get("price") or "")
            compare_at = str(variant0.get("compare_at_price") or "")
            available = bool(variant0.get("available")) if isinstance(variant0, dict) else False
            inv_qty = variant0.get("inventory_quantity", 0) if isinstance(variant0, dict) else 0

            product_id = p.get("id")
            original_product_id = str(product_id or "").strip()
            if not original_product_id:
                continue

            age_cate, rgb, age_cn, age_hex = calculate_product_age(created_at)
            classification = self.classify(title, product_type, tags)

            picked = SmartImageSelector.pick(p, self.min_images, self.max_images)
            if not picked:
                continue

            # ✅ 修复关键部分：只用 URL 评分，不下载图片
            scored_images: list[dict[str, Any]] = []
            for img_idx, sel in enumerate(picked):
                # 完全不调用 download_and_score
                # 只用 URL 级别的 sel.score 作为占位评分
                quality_score = float(sel.score or 0.0)
                
                # 统计质量分布（基于URL评分）
                if quality_score >= 85:
                    self.quality_stats["quality_distribution"]["excellent"] += 1
                elif quality_score >= 70:
                    self.quality_stats["quality_distribution"]["good"] += 1
                elif quality_score >= 50:
                    self.quality_stats["quality_distribution"]["fair"] += 1
                else:
                    self.quality_stats["quality_distribution"]["poor"] += 1
                
                scored_images.append({
                    "img_idx": img_idx,
                    "sel": sel,
                    "quality_score": quality_score,
                    "quality_details": {
                        "total_score": quality_score,
                        "level": ImageQualityScorer.score_level(quality_score),
                        "source": "url_only",  # ✅ 标记这是 URL 级别评分
                    },
                })
            
            self.quality_stats["total_images_evaluated"] += len(scored_images)
            
            if not scored_images:
                continue
            
            # 在所有候选图片中，按 URL 评分最高选择一张
            best_image = max(scored_images, key=lambda x: x["quality_score"])
            img_url = (best_image["sel"].url or "").strip()
            if not img_url or not (img_url.startswith("http://") or img_url.startswith("https://")):
                continue
            is_high_url = best_image["quality_score"] >= self.quality_threshold
            product_link = (p.get("_permalink") or (f"{base_url}/products/{handle}" if handle else "")).strip()

            self.records.append({
                "平台": platform_label,
                "品牌": brand_name,
                "品牌(slug)": brand_slug,
                "原始产品ID": original_product_id,
                "图片索引": best_image["img_idx"],
                "图片URL": img_url,
                "图片来源": best_image["sel"].source,
                "URL评分": round(best_image["sel"].score, 1),
                "质量评分": round(best_image["quality_score"], 1),
                "质量等级": best_image["quality_details"].get("level", "未知"),
                "评分方式": "URL级别(占位)",  # ✅ 新列，标记评分方式
                "URL高分标记": "URL高分" if is_high_url else "",
                "popularity_tag": "URL高分" if is_high_url else "",
                "产品标题": title,
                "产品类型": product_type,
                "标签": tags,
                "创建时间": created_at,
                "更新时间": updated_at,
                "Handle": handle,
                "产品链接": product_link,
                "Vendor": vendor,
                "价格": price,
                "原价": compare_at,
                "库存": inv_qty,
                "可用": available,
                "产品年龄": age_cn,
                "年龄类别": age_cate,
                "年龄HEX": age_hex,
                **classification,
            })
            count += 1
            self.quality_stats["total_products"] += 1

        return count

    def run(self, csv_file: str, max_brands: Optional[int], max_products: Optional[int]) -> None:
        """主爬虫流程"""
        df = pd.read_csv(csv_file)
        
        # 检查文件格式
        if "品牌名称" in df.columns:
            brands = df.to_dict("records")
            for brand in brands:
                brand_name = str(brand.get("品牌名称", "")).strip()
                domain = str(brand.get("域名", "")).strip()
                if domain and not domain.startswith("http"):
                    brand["url"] = f"https://{domain}/products.json"
                elif domain:
                    brand["url"] = domain if "/products.json" in domain else f"{domain}/products.json"
                else:
                    brand["url"] = ""
                brand["品牌名"] = brand_name
        elif "可抓取" in df.columns:
            if df["可抓取"].dtype == bool:
                brands = df[df["可抓取"] == True].to_dict("records")
            else:
                df["可抓取"] = df["可抓取"].astype(str).str.strip().str.lower()
                brands = df[
                    (df["可抓取"] == "true") | 
                    (df["可抓取"] == "是")
                ].to_dict("records")
        elif "is_accessible" in df.columns:
            if df["is_accessible"].dtype == bool:
                brands = df[df["is_accessible"] == True].to_dict("records")
            else:
                is_accessible_col = df["is_accessible"].astype(str).str.strip().str.lower()
                brands = df[is_accessible_col == "true"].to_dict("records")
        else:
            brands = df[df.get("status_code", pd.Series([0])) == 200].to_dict("records")
        
        if max_brands:
            brands = brands[:max_brands]

        logger.info(f"🚀 开始爬虫 {len(brands)} 个品牌（修复版 - 无图片下载）...")
        logger.info(f"   性能目标: 3-5 分钟（相比原版的4小时，快 50+ 倍）\n")
        
        start_time = time.time()
        
        for i, brand in enumerate(brands, 1):
            brand_name = str(brand.get("品牌名", brand.get("品牌名称", ""))).strip()
            domain = str(brand.get("域名", "")).strip()
            url = str(brand.get("url", "")).strip()
            if not url and domain:
                if not domain.startswith("http"):
                    url = f"https://{domain}/products.json"
                elif "/products.json" not in domain:
                    url = f"{domain}/products.json"
                else:
                    url = domain
            
            if not brand_name or not domain or not url:
                continue

            logger.info(f"[{i}/{len(brands)}] 📌 {brand_name}...")
            count = self.scrape_brand(brand_name, domain, url, max_products)
            logger.info(f"          ✓ 获得 {count} 条记录")
            time.sleep(self.sleep_s)

        elapsed = time.time() - start_time
        self._print_statistics(elapsed)
        
        if self.records:
            df_out = pd.DataFrame(self.records)
            if "产品链接" in df_out.columns:
                before = len(df_out)
                df_out = df_out.drop_duplicates(subset=["产品链接"], keep="first")
                dup_removed = before - len(df_out)
                if dup_removed:
                    logger.info(f"   按产品链接去重: 移除 {dup_removed} 条重复，保留 {len(df_out)} 条")
            df_out.to_csv("products_classified.csv", index=False, encoding="utf-8")
            logger.info(f"\n✅ 爬虫完成！CSV 已保存：products_classified.csv")
            logger.info(f"   总记录数: {len(df_out)}")
        else:
            logger.warning("❌ 没有爬取到任何数据")

    def _print_statistics(self, elapsed: float) -> None:
        """打印统计信息"""
        logger.info("\n" + "=" * 70)
        logger.info("📊 爬虫统计（修复版 - 仅URL级别评分）")
        logger.info("=" * 70)
        logger.info(f"总耗时: {elapsed:.1f} 秒（{elapsed/60:.1f} 分钟）")
        logger.info(f"总产品数: {self.quality_stats['total_products']}")
        logger.info(f"总图片数: {self.quality_stats['total_images_evaluated']}")
        logger.info(f"\n图片质量分布（URL级别）:")
        dist = self.quality_stats['quality_distribution']
        logger.info(f"  ⭐⭐⭐⭐⭐ 优秀 (85-100): {dist['excellent']}")
        logger.info(f"  ⭐⭐⭐⭐ 良好 (70-84): {dist['good']}")
        logger.info(f"  ⭐⭐⭐ 一般 (50-69): {dist['fair']}")
        logger.info(f"  ⭐⭐ 差 (<50): {dist['poor']}")
        logger.info(f"\n⚠️  提示：这些是 URL 级别的占位评分。")
        logger.info(f"   真正的像素级质量评分，请在下一阶段（min/max脚本）中使用。")
        logger.info("=" * 70)


def main():
    parser = argparse.ArgumentParser(description="UniBeauty 爬虫 v6（修复版 - 无图片下载）")
    parser.add_argument("csv_file", help="url_check_results.csv 文件路径")
    parser.add_argument("--min-images", type=int, default=2, help="每个产品最少图片数")
    parser.add_argument("--max-images", type=int, default=3, help="每个产品最多图片数")
    parser.add_argument("--max-brands", type=int, help="最多爬取品牌（测试用）")
    parser.add_argument("--max-products", type=int, help="每个品牌最多产品（测试用）")
    parser.add_argument("--debug-quality", action="store_true", help="输出详细评分信息")

    args = parser.parse_args()

    scraper = SmartScraperV6(
        min_images=args.min_images,
        max_images=args.max_images,
        debug_quality=args.debug_quality,
    )
    scraper.run(args.csv_file, args.max_brands, args.max_products)


if __name__ == "__main__":
    main()
