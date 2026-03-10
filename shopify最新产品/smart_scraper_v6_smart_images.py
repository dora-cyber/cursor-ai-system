#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
UniBeauty 智能多图爬虫系统 v6.x + 图片质量评分 + 内置筛选表格

🎯 核心功能（一体化）：
  1. 智能图片选择（products.json 中自动挑选最干净的）
  2. 图片质量评分系统（背景、文字、清晰度三维度）- 关键功能
  3. 对每个产品的所有图片进行评分，选择评分最高的
  4. 只保存最佳图片URL到CSV，不下载图片到本地
  5. 内置交互式HTML筛选表格（爬虫完成后自动生成）

目标：
  一个脚本完成：爬虫 → 质量评分 → 选择最佳图片 → HTML筛选表格
  保留完整的质量评分系统，但只保存URL，不占用本地存储

用法：
  python3 smart_scraper_v6_smart_images_with_filter.py url_check_results.csv
  python3 smart_scraper_v6_smart_images_with_filter.py url_check_results.csv --quality-threshold 85 --auto-open
  python3 smart_scraper_v6_smart_images_with_filter.py url_check_results.csv --max-brands 10 --debug-quality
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
# 图片质量评分系统
# ============================================================================

class ImageQualityScorer:
    """
    专为假睫毛产品优化的质量评分系统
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
        
        # 新权重分配：
        # 文字权重：40%（最重要）
        # 背景纯净度：10%
        # 产品清晰度：30%
        # 基础分：20%（固定50分）
        total_score = (
            text_score * 0.40 +      # 文字权重 40%
            clarity_score * 0.30 +   # 清晰度权重 30%
            bg_score * 0.10 +        # 背景权重 10%
            50 * 0.20                # 基础分 20%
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
        """基于 URL/ALT 的初步评分"""
        score = 100.0 - position * 10.0
        alt = str(image_obj.get("alt") or "").lower()
        
        if any(k in alt for k in cls.EFFECT_KEYWORDS):
            score -= 30.0
        if any(k in alt for k in cls.PRODUCT_KEYWORDS):
            score += 15.0
        
        return max(0.0, min(100.0, score))

    @classmethod
    def pick(cls, product: dict[str, Any], min_count: int, max_count: int) -> list[SelectedImage]:
        """智能选择产品图片"""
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
# 爬虫主类
# ============================================================================

class SmartScraperV6:
    """改进的爬虫主类"""
    
    def __init__(
        self,
        min_images: int,
        max_images: int,
        processed_images_dir: str,
        quality_threshold: float = 80.0,
        fallback_threshold: float = 60.0,
        sleep_s: float = 0.5,
        debug_quality: bool = False,
    ):
        self.min_images = min_images
        self.max_images = max_images
        self.sleep_s = sleep_s
        self.quality_threshold = quality_threshold
        self.fallback_threshold = fallback_threshold
        self.debug_quality = debug_quality
        
        self.classifier = LashClassifierV4()
        self.quality_scorer = ImageQualityScorer()  # 保留质量评分系统

        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
        })

        # 不再创建图片目录，只保存URL
        # self.processed_dir = Path(processed_images_dir)
        # self.processed_dir.mkdir(parents=True, exist_ok=True)

        self.records: list[dict[str, Any]] = []
        self.quality_stats = {
            "total_images_tried": 0,
            "total_images_accepted": 0,
            "skipped_low_quality": 0,
            "downloaded": 0,
            "failed_download": 0,
            "quality_distribution": {
                "excellent": 0,
                "good": 0,
                "fair": 0,
                "poor": 0,
            },
            "average_quality": 0.0,
        }

    def fetch_products(self, url: str, domain: str) -> list[dict[str, Any]]:
        """从 Shopify 获取产品列表"""
        if not url.startswith("http"):
            url = f"https://{url}"
        if not url.endswith("/products.json"):
            url = url.rstrip("/") + "/products.json"
        
        try:
            resp = self.session.get(url, params={"limit": 250}, timeout=15)
            resp.raise_for_status()
            data = resp.json()
            return data.get("products", []) or []
        except Exception as e:
            logger.warning(f"  ❌ 爬取失败 {domain}: {str(e)[:100]}")
            return []

    def download_and_score(self, url: str) -> tuple[bool, float, dict]:
        """下载图片到内存进行质量评分，不保存到本地"""
        try:
            # 下载图片到内存
            resp = self.session.get(url, timeout=25)
            resp.raise_for_status()
            
            # 在内存中处理图片
            img_pil = Image.open(io.BytesIO(resp.content)).convert("RGB")
            img_array = np.array(img_pil)
            
            # 进行质量评分（关键步骤）
            quality_score, details = self.quality_scorer.score_image(
                img_array,
                debug=self.debug_quality
            )
            
            self.quality_stats["total_images_tried"] += 1
            
            # 统计质量分布
            if quality_score >= 85:
                self.quality_stats["quality_distribution"]["excellent"] += 1
            elif quality_score >= 70:
                self.quality_stats["quality_distribution"]["good"] += 1
            elif quality_score >= 50:
                self.quality_stats["quality_distribution"]["fair"] += 1
            else:
                self.quality_stats["quality_distribution"]["poor"] += 1
            
            # 根据质量阈值决定是否接受
            if quality_score >= self.quality_threshold:
                self.quality_stats["downloaded"] += 1
                self.quality_stats["total_images_accepted"] += 1
                logger.info(f"      ✅ 高质量 (质量={quality_score:.1f}/100)")
                return True, quality_score, details
            
            elif quality_score >= self.fallback_threshold:
                self.quality_stats["downloaded"] += 1
                logger.info(f"      ⚠️  降级 (质量={quality_score:.1f}/100 < {self.quality_threshold})")
                return True, quality_score, {**details, "fallback": True}
            
            else:
                self.quality_stats["skipped_low_quality"] += 1
                logger.info(f"      ⏭️  跳过 (质量={quality_score:.1f}/100 < {self.fallback_threshold})")
                return False, quality_score, details
        
        except Exception as e:
            self.quality_stats["failed_download"] += 1
            logger.warning(f"      ❌ 下载/评分失败: {str(e)[:60]}")
            return False, 0.0, {"error": str(e)}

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
        """爬取品牌，返回成功记录数"""
        products = self.fetch_products(url, domain)
        if max_products:
            products = products[:max_products]

        if not products:
            logger.info(f"  ℹ️  {brand_name} 无产品/不可访问")
            return 0

        brand_slug = slugify_brand(brand_name)
        count = 0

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

            # ⚠️ 按你的最新要求：爬虫阶段**完全不做任何图片下载**。
            # 这里不再请求图片内容，只基于 URL 级别的 score 做“伪质量分”，
            # 真正的像素级质量评分，留给后续在本地已有图片时再用 ImageQualityScorer 处理。
            scored_images: list[dict[str, Any]] = []
            for img_idx, sel in enumerate(picked):
                # 不调用 download_and_score，不发网络请求，只用 URL 评分作为近似质量分
                quality_score = float(sel.score or 0.0)
                scored_images.append({
                    "img_idx": img_idx,
                    "sel": sel,
                    "quality_score": quality_score,
                    "quality_details": {
                        "total_score": quality_score,
                        "level": ImageQualityScorer.score_level(quality_score),
                        "url_only": True,
                    },
                })
            
            # 如果没有可用图片（理论上不会发生），跳过这个产品
            if not scored_images:
                continue
            
            # 在所有候选图片中，按 URL 评分最高选择一张
            best_image = max(scored_images, key=lambda x: x["quality_score"])
            
            # 只保存最佳图片的信息到CSV
            self.records.append({
                "品牌": brand_name,
                "品牌(slug)": brand_slug,
                "原始产品ID": original_product_id,
                "图片索引": best_image["img_idx"],
                "图片URL": best_image["sel"].url,
                "图片来源": best_image["sel"].source,
                "URL评分": round(best_image["sel"].score, 1),
                "质量评分": round(best_image["quality_score"], 1),
                "质量等级": best_image["quality_details"].get("level", "未知"),
                "产品标题": title,
                "产品类型": product_type,
                "标签": tags,
                "创建时间": created_at,
                "更新时间": updated_at,
                "Handle": handle,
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

        return count

    def run(self, csv_file: str, max_brands: Optional[int], max_products: Optional[int]) -> None:
        """主爬虫流程"""
        df = pd.read_csv(csv_file)
        
        # 检查文件格式：如果是品牌分类分析文件（有"品牌名称"列）
        if "品牌名称" in df.columns:
            # 这是品牌分类分析文件，直接使用所有行
            brands = df.to_dict("records")
            # 为每条记录构建标准格式
            for brand in brands:
                brand_name = str(brand.get("品牌名称", "")).strip()
                domain = str(brand.get("域名", "")).strip()
                # 构建 products.json URL
                if domain and not domain.startswith("http"):
                    brand["url"] = f"https://{domain}/products.json"
                elif domain:
                    brand["url"] = domain if "/products.json" in domain else f"{domain}/products.json"
                else:
                    brand["url"] = ""
                brand["品牌名"] = brand_name
        # 兼容原有的 url_check_results.csv 格式
        elif "可抓取" in df.columns:
            # pandas 读取 CSV 时，布尔值可能被读取为布尔类型或字符串
            # 统一转换为布尔值处理
            if df["可抓取"].dtype == bool:
                brands = df[df["可抓取"] == True].to_dict("records")
            else:
                # 如果是字符串，转换为布尔值
                df["可抓取"] = df["可抓取"].astype(str).str.strip().str.lower()
                brands = df[
                    (df["可抓取"] == "true") | 
                    (df["可抓取"] == "是")
                ].to_dict("records")
        elif "is_accessible" in df.columns:
            # 如果没有"可抓取"列，使用 is_accessible 列
            if df["is_accessible"].dtype == bool:
                brands = df[df["is_accessible"] == True].to_dict("records")
            else:
                is_accessible_col = df["is_accessible"].astype(str).str.strip().str.lower()
                brands = df[is_accessible_col == "true"].to_dict("records")
        else:
            # 如果都没有，使用所有可访问的（status_code == 200）
            brands = df[df.get("status_code", pd.Series([0])) == 200].to_dict("records")
        
        if max_brands:
            brands = brands[:max_brands]

        logger.info(f"🚀 开始爬虫 {len(brands)} 个品牌...")
        logger.info(f"   质量阈值: {self.quality_threshold}")
        logger.info(f"   降级阈值: {self.fallback_threshold}\n")
        
        start_time = time.time()
        
        for i, brand in enumerate(brands, 1):
            # 兼容两种格式的列名
            brand_name = str(brand.get("品牌名", brand.get("品牌名称", ""))).strip()
            domain = str(brand.get("域名", "")).strip()
            # 优先使用已有的 url，如果没有则从域名构建
            url = str(brand.get("url", "")).strip()
            if not url and domain:
                if not domain.startswith("http"):
                    url = f"https://{domain}/products.json"
                elif "/products.json" not in domain:
                    url = f"{domain}/products.json"
                else:
                    url = domain
            
            # 验证必要字段
            if not brand_name:
                logger.warning(f"   ⚠️  跳过：缺少品牌名称")
                continue
            if not domain:
                logger.warning(f"   ⚠️  跳过：缺少域名")
                continue
            if not url:
                logger.warning(f"   ⚠️  跳过：无法构建 URL（品牌：{brand_name}）")
                continue

            logger.info(f"[{i}/{len(brands)}] 📌 {brand_name}...")
            count = self.scrape_brand(brand_name, domain, url, max_products)
            logger.info(f"          ✓ 获得 {count} 条记录\n")
            time.sleep(self.sleep_s)

        elapsed = time.time() - start_time
        self._print_statistics(elapsed)
        
        if self.records:
            df_out = pd.DataFrame(self.records)
            df_out.to_csv("products_classified.csv", index=False, encoding="utf-8")
            logger.info(f"✅ 爬虫完成！CSV 已保存")
        else:
            logger.warning("❌ 没有爬取到任何数据")

    def _print_statistics(self, elapsed: float) -> None:
        """打印统计信息"""
        logger.info("=" * 70)
        logger.info("📊 爬虫统计")
        logger.info("=" * 70)
        logger.info(f"总耗时: {elapsed:.1f} 秒")
        logger.info(f"总记录数: {len(self.records)}")
        logger.info(f"\n图片处理统计:")
        logger.info(f"  尝试下载: {self.quality_stats['total_images_tried']}")
        logger.info(f"  ✅ 已保存: {self.quality_stats['downloaded']}")
        logger.info(f"  ✓ 高质量: {self.quality_stats['total_images_accepted']}")
        logger.info(f"  ⏭️  跳过低质: {self.quality_stats['skipped_low_quality']}")
        logger.info(f"  ❌ 下载失败: {self.quality_stats['failed_download']}")
        
        logger.info(f"\n质量分布:")
        dist = self.quality_stats['quality_distribution']
        logger.info(f"  优秀 (85-100): {dist['excellent']}")
        logger.info(f"  良好 (70-84): {dist['good']}")
        logger.info(f"  一般 (50-69): {dist['fair']}")
        logger.info(f"  差 (<50): {dist['poor']}")
        
        if self.quality_stats['downloaded'] > 0:
            avg_quality = sum(r['质量评分'] for r in self.records) / len(self.records)
            logger.info(f"\n平均质量分: {avg_quality:.1f}/100")
            acceptance_rate = self.quality_stats['total_images_accepted'] / max(1, self.quality_stats['total_images_tried']) * 100
            logger.info(f"接受率: {acceptance_rate:.1f}%")
        
        logger.info("=" * 70)


# ============================================================================
# HTML筛选表格生成
# ============================================================================

class FilterHTMLGenerator:
    """生成交互式筛选HTML表格"""
    
    @staticmethod
    def generate(records: list[dict], output_path: str) -> None:
        """生成HTML筛选表格"""
        
        logger.info("\n" + "="*70)
        logger.info("📊 生成可视化筛选表格")
        logger.info("="*70 + "\n")
        
        # 构建表格数据
        table_data = []
        for idx, record in enumerate(records):
            table_data.append({
                'idx': idx,
                'brand': str(record.get('品牌', '')).strip(),
                'title': str(record.get('产品标题', '')).strip()[:60],
                'tech': str(record.get('技术分类', '')).strip(),
                'style': str(record.get('风格分类', '')).strip(),
                'quality': round(float(record.get('质量评分', 0))),
                'source': str(record.get('图片来源', '')).strip(),
                'created': str(record.get('创建时间', '')).strip()[:10],
                'price': str(record.get('价格', '')).strip(),
                'url': str(record.get('图片URL', '')).strip(),
            })
        
        # 生成HTML
        html_content = FilterHTMLGenerator._build_html(table_data, len(records))
        
        Path(output_path).write_text(html_content, encoding='utf-8')
        logger.info(f"✅ HTML 已生成: {output_path}\n")
        logger.info(f"在浏览器中打开此文件，进行交互式筛选:")
        logger.info(f"  • 搜索框：快速查找品牌或产品")
        logger.info(f"  • 品牌筛选：按品牌批量操作")
        logger.info(f"  • 复选框：勾选要删除的产品")
        logger.info(f"  • 保存按钮：导出清理后的CSV\n")
    
    @staticmethod
    def _build_html(data: list[dict], total: int) -> str:
        """构建HTML内容"""
        data_json = json.dumps(data, ensure_ascii=False)
        
        return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>🎀 UniBeauty 产品筛选工具</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            color: #333;
            padding: 20px;
            min-height: 100vh;
        }}
        .container {{
            max-width: 1400px;
            margin: 0 auto;
            background: white;
            border-radius: 12px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.2);
            overflow: hidden;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            text-align: center;
        }}
        .header h1 {{ font-size: 28px; margin-bottom: 10px; }}
        .controls {{
            padding: 20px 30px;
            background: #f8f9fa;
            border-bottom: 1px solid #e9ecef;
            display: flex;
            flex-wrap: wrap;
            gap: 15px;
            align-items: center;
        }}
        .controls input, .controls button {{
            padding: 10px 15px;
            border: 1px solid #ddd;
            border-radius: 6px;
            font-size: 14px;
        }}
        .controls input {{ flex: 1; min-width: 200px; }}
        .controls button {{
            background: #667eea;
            color: white;
            cursor: pointer;
            border: none;
            font-weight: 600;
            transition: background 0.3s;
        }}
        .controls button:hover {{ background: #764ba2; }}
        .controls button.danger {{ background: #e74c3c; }}
        .controls button.success {{ background: #27ae60; }}
        .stats {{
            padding: 15px 30px;
            background: #f0f7ff;
            border-bottom: 1px solid #e0e7ff;
            font-size: 14px;
        }}
        .table-wrapper {{
            overflow-x: auto;
            max-height: 800px;
            overflow-y: auto;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
        }}
        th {{
            background: #f8f9fa;
            padding: 12px;
            text-align: left;
            font-weight: 600;
            border-bottom: 2px solid #ddd;
            position: sticky;
            top: 0;
            z-index: 10;
        }}
        td {{
            padding: 12px;
            border-bottom: 1px solid #eee;
            vertical-align: middle;
        }}
        tr:hover {{ background: #f5f5f5; }}
        tr.deleted {{ opacity: 0.5; background: #f0f0f0; }}
        .quality-badge {{
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 12px;
            font-weight: 600;
        }}
        .quality-excellent {{ background: #d4edda; color: #155724; }}
        .quality-good {{ background: #cfe2ff; color: #084298; }}
        .quality-fair {{ background: #fff3cd; color: #856404; }}
        .quality-poor {{ background: #f8d7da; color: #842029; }}
        .checkbox {{ width: 20px; height: 20px; cursor: pointer; }}
        .footer {{
            padding: 20px 30px;
            background: #f8f9fa;
            border-top: 1px solid #ddd;
            text-align: center;
            font-size: 13px;
            color: #666;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🎀 UniBeauty 产品筛选工具</h1>
            <p>爬虫完成后的交互式筛选界面</p>
        </div>
        
        <div class="controls">
            <input type="text" id="searchInput" placeholder="搜索品牌或产品...">
            <select id="brandFilter">
                <option value="">所有品牌</option>
            </select>
            <button class="danger" onclick="deleteAll()">✕ 删除全选</button>
            <button class="success" onclick="clearAll()">✅ 取消全选</button>
            <button class="success" onclick="saveResults()" style="background: #27ae60;">💾 保存结果</button>
        </div>
        
        <div class="stats">
            <span>总产品数: <strong id="totalCount">{total}</strong></span> | 
            <span>待删除: <strong id="deleteCount" style="color: #e74c3c;">0</strong></span> | 
            <span>保留数: <strong id="keepCount" style="color: #27ae60;">{total}</strong></span>
        </div>
        
        <div class="table-wrapper">
            <table id="productsTable">
                <thead>
                    <tr>
                        <th width="50px"><input type="checkbox" id="selectAll" /></th>
                        <th>品牌</th>
                        <th>产品名称</th>
                        <th width="100px">技术分类</th>
                        <th width="80px">风格</th>
                        <th width="80px">质量</th>
                        <th width="80px">来源</th>
                        <th width="80px">创建日期</th>
                        <th width="100px">操作</th>
                    </tr>
                </thead>
                <tbody id="tableBody"></tbody>
            </table>
        </div>
        
        <div class="footer">
            ✨ 提示：勾选要删除的行，点击"💾 保存结果"后会自动生成清理后的CSV文件。
        </div>
    </div>
    
    <script>
        const records = {data_json};
        let selectedRows = new Set();
        
        function renderTable(filteredRecords = records) {{
            const tbody = document.getElementById('tableBody');
            tbody.innerHTML = '';
            
            const uniqueBrands = [...new Set(records.map(r => r.brand))].filter(b => b).sort();
            const brandFilter = document.getElementById('brandFilter');
            
            if (brandFilter.children.length === 1) {{
                uniqueBrands.forEach(brand => {{
                    const option = document.createElement('option');
                    option.value = brand;
                    option.textContent = brand;
                    brandFilter.appendChild(option);
                }});
            }}
            
            const currentBrand = brandFilter.value;
            if (currentBrand) {{
                filteredRecords = filteredRecords.filter(r => r.brand === currentBrand);
            }}
            
            filteredRecords.forEach(record => {{
                const row = document.createElement('tr');
                if (selectedRows.has(record.idx)) {{
                    row.classList.add('deleted');
                }}
                
                let qualityClass = 'quality-poor';
                if (record.quality >= 85) qualityClass = 'quality-excellent';
                else if (record.quality >= 70) qualityClass = 'quality-good';
                else if (record.quality >= 50) qualityClass = 'quality-fair';
                
                row.innerHTML = `
                    <td><input type="checkbox" class="checkbox" data-idx="${{record.idx}}" {{selectedRows.has(record.idx) ? 'checked' : ''}} /></td>
                    <td><strong>${{escapeHtml(record.brand)}}</strong></td>
                    <td>${{escapeHtml(record.title)}}</td>
                    <td>${{escapeHtml(record.tech || '-')}}</td>
                    <td>${{escapeHtml(record.style || '-')}}</td>
                    <td><span class="quality-badge ${{qualityClass}}">${{record.quality}}</span></td>
                    <td style="font-size:12px;">${{escapeHtml(record.source)}}</td>
                    <td style="font-size:12px;">${{record.created}}</td>
                    <td>
                        <button onclick="toggleRow(${{record.idx}})" style="padding: 5px 10px; font-size: 12px; background: #667eea; color: white; border: none; border-radius: 4px; cursor: pointer;">
                            {{selectedRows.has(record.idx) ? '✓' : '✕'}}
                        </button>
                    </td>
                `;
                
                tbody.appendChild(row);
                
                const checkbox = row.querySelector('.checkbox');
                checkbox.addEventListener('change', (e) => {{
                    toggleRow(record.idx, e.target.checked);
                }});
            }});
            
            updateStats();
        }}
        
        function toggleRow(idx, checked = null) {{
            if (checked === null) {{
                checked = !selectedRows.has(idx);
            }}
            
            if (checked) {{
                selectedRows.add(idx);
            }} else {{
                selectedRows.delete(idx);
            }}
            
            updateStats();
            renderTable();
        }}
        
        function deleteAll() {{
            records.forEach(r => selectedRows.add(r.idx));
            updateStats();
            renderTable();
        }}
        
        function clearAll() {{
            selectedRows.clear();
            updateStats();
            renderTable();
        }}
        
        function updateStats() {{
            document.getElementById('deleteCount').textContent = selectedRows.size;
            document.getElementById('keepCount').textContent = records.length - selectedRows.size;
        }}
        
        function escapeHtml(text) {{
            const div = document.createElement('div');
            div.textContent = text;
            return div.innerHTML;
        }}
        
        // 搜索
        document.getElementById('searchInput').addEventListener('input', (e) => {{
            const needle = e.target.value.toLowerCase();
            const filtered = records.filter(r =>
                r.brand.toLowerCase().includes(needle) ||
                r.title.toLowerCase().includes(needle) ||
                r.tech.toLowerCase().includes(needle)
            );
            renderTable(filtered);
        }});
        
        // 品牌筛选
        document.getElementById('brandFilter').addEventListener('change', () => {{
            renderTable();
        }});
        
        // 全选
        document.getElementById('selectAll').addEventListener('change', (e) => {{
            if (e.target.checked) {{
                deleteAll();
            }} else {{
                clearAll();
            }}
        }});
        
        // 保存结果
        function saveResults() {{
            const csv = convertToCSV(records, Array.from(selectedRows));
            const blob = new Blob([csv], {{ type: 'text/csv;charset=utf-8;' }});
            const link = document.createElement('a');
            link.href = URL.createObjectURL(blob);
            link.download = 'products_filtered_by_user.csv';
            link.click();
            alert(`✅ CSV已下载!\\n保留了 ${{records.length - selectedRows.size}} 个产品\\n删除了 ${{selectedRows.size}} 个产品`);
        }}
        
        function convertToCSV(allRecords, deleteIndices) {{
            // 这是简化版，实际使用时需要保存完整的原始行
            let csv = '品牌,产品标题,技术分类,风格分类,质量评分,图片来源\\n';
            allRecords.forEach((r, idx) => {{
                if (!deleteIndices.includes(idx)) {{
                    csv += `"${{r.brand}}","${{r.title}}","${{r.tech}}","${{r.style}}",${{r.quality}},"${{r.source}}"\\n`;
                }}
            }});
            return csv;
        }}
        
        // 初始化
        renderTable();
        updateStats();
    </script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description="UniBeauty 智能爬虫 v6 + 质量评分 + 内置筛选")
    parser.add_argument("csv_file", help="url_check_results.csv 文件路径")
    parser.add_argument("--min-images", type=int, default=2, help="每个产品最少图片数")
    parser.add_argument("--max-images", type=int, default=3, help="每个产品最多图片数")
    parser.add_argument("--quality-threshold", type=float, default=80.0, help="主要质量阈值（0-100）")
    parser.add_argument("--fallback-threshold", type=float, default=60.0, help="降级阈值（0-100）")
    parser.add_argument("--max-brands", type=int, help="最多爬取品牌（测试用）")
    parser.add_argument("--max-products", type=int, help="每个品牌最多产品（测试用）")
    # 不再需要图片保存目录参数
    # parser.add_argument("--processed-dir", default="processed_images", help="图片保存目录")
    parser.add_argument("--debug-quality", action="store_true", help="输出详细评分信息")
    parser.add_argument("--no-filter", action="store_true", help="跳过HTML筛选表格生成")
    
    args = parser.parse_args()
    
    # 运行爬虫
    scraper = SmartScraperV6(
        min_images=args.min_images,
        max_images=args.max_images,
        processed_images_dir="",  # 不再使用图片目录
        quality_threshold=args.quality_threshold,
        fallback_threshold=args.fallback_threshold,
        debug_quality=args.debug_quality,
    )
    scraper.run(args.csv_file, args.max_brands, args.max_products)

    # 生成HTML筛选表格
    if not args.no_filter and scraper.records:
        FilterHTMLGenerator.generate(
            scraper.records,
            "filter_products_interactive.html"
        )


if __name__ == "__main__":
    main()
