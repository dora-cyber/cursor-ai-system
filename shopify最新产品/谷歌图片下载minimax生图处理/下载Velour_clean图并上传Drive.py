#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从 MiniMax 平台 clean 图 URL 直接拉取到内存并上传到 Google Drive，
不保存到本地。目标：My Drive / MiniMax可用图_日期 / Velour Lashes / 产品编码.jpg

用法:
  python3 下载Velour_clean图并上传Drive.py
"""

import io
import re
import urllib.request
from pathlib import Path

# 图片URL字典 (产品编码: URL)，部分带品牌前缀的会统一转为 VL-G-B-05-B-xxx
IMAGES = {
    "VL-G-B-05-B-035": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/121829_f7e0/workspace/processed_images/VL-G-B-05-B-035_clean.jpg",
    "VL-G-B-05-B-036": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/121827_e4aa/workspace/processed_images/VL-G-B-05-B-036_clean.jpg",
    "VL-G-B-05-B-037": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/121826_babf/workspace/processed_images/VL-G-B-05-B-037_clean.jpg",
    "VL-G-B-05-B-038": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/121827_f67f/workspace/processed_images/VL-G-B-05-B-038_clean.jpg",
    "VL-G-B-05-B-039": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/121832_b71b/workspace/processed_images/VL-G-B-05-B-039_clean.jpg",
    "VL-G-B-05-B-040": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/121825_7194/workspace/processed_images/VL-G-B-05-B-040_clean.jpg",
    "VL-G-B-05-B-041": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/121826_0892/workspace/processed_images/VL-G-B-05-B-041_clean.jpg",
    "VL-G-B-05-B-042": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/121826_24ea/workspace/processed_images/VL-G-B-05-B-042_clean.jpg",
    "VL-G-B-05-B-043": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/121826_e807/workspace/processed_images/VL-G-B-05-B-043_clean.jpg",
    "VL-G-B-05-B-044": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/121827_146d/workspace/processed_images/VL-G-B-05-B-044_clean.jpg",
    "VL-G-B-05-B-045": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124031_e9c8/workspace/processed_images/VL-G-B-05-B-045_clean.jpg",
    "VL-G-B-05-B-046": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124027_f047/workspace/processed_images/VL-G-B-05-B-046_clean.jpg",
    "VL-G-B-05-B-047": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124035_728a/workspace/processed_images/VL-G-B-05-B-047_clean.jpg",
    "VL-G-B-05-B-048": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124027_7174/workspace/processed_images/VL-G-B-05-B-048_clean.jpg",
    "VL-G-B-05-B-049": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124031_45b1/workspace/processed_images/VL-G-B-05-B-049_clean.jpg",
    "VL-G-B-05-B-050": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124026_9a84/workspace/processed_images/VL-G-B-05-B-050_clean.jpg",
    "VL-G-B-05-B-051": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124037_f8e1/workspace/processed_images/VL-G-B-05-B-051_clean.jpg",
    "VL-G-B-05-B-052": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124026_23c3/workspace/processed_images/VL-G-B-05-B-052_clean.jpg",
    "VL-G-B-05-B-053": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124033_7dab/workspace/processed_images/VL-G-B-05-B-053_clean.jpg",
    "VL-G-B-05-B-054": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124034_4170/workspace/processed_images/VL-G-B-05-B-054_clean.jpg",
    "VL-G-B-05-B-055": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122054_f732/workspace/processed_images/VL-G-B-05-B-055_clean.jpg",
    "VL-G-B-05-B-056": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122100_d4b5/workspace/processed_images/VL-G-B-05-B-056_clean.jpg",
    "VL-G-B-05-B-057": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122056_1334/workspace/processed_images/VL-G-B-05-B-057_clean.jpg",
    "VL-G-B-05-B-058": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122055_8e0f/workspace/processed_images/VL-G-B-05-B-058_clean.jpg",
    "VL-G-B-05-B-059": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122056_8d5f/workspace/processed_images/VL-G-B-05-B-059_clean.jpg",
    "VL-G-B-05-B-060": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122058_fb76/workspace/processed_images/VL-G-B-05-B-060_clean.jpg",
    "VL-G-B-05-B-061": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122054_2f3f/workspace/processed_images/VL-G-B-05-B-061_clean.jpg",
    "VL-G-B-05-B-062": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122104_3e3b/workspace/processed_images/VL-G-B-05-B-062_clean.jpg",
    "VL-G-B-05-B-063": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122058_dd5f/workspace/processed_images/VL-G-B-05-B-063_clean.jpg",
    "VL-G-B-05-B-064": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122056_4f0a/workspace/processed_images/VL-G-B-05-B-064_clean.jpg",
    "VL-G-B-05-B-065": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122156_3e2e/workspace/processed_images/VL-G-B-05-B-065_clean.jpg",
    "VL-G-B-05-B-066": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122201_e0a3/workspace/processed_images/VL-G-B-05-B-066_clean.jpg",
    "VL-G-B-05-B-067": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122151_4753/workspace/processed_images/VL-G-B-05-B-067_clean.jpg",
    "VL-G-B-05-B-068": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122150_a047/workspace/processed_images/VL-G-B-05-B-068_clean.jpg",
    "VL-G-B-05-B-069": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122151_8796/workspace/processed_images/VL-G-B-05-B-069_clean.jpg",
    "VL-G-B-05-B-070": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122209_fa0b/workspace/processed_images/VL-G-B-05-B-070_clean.jpg",
    "VL-G-B-05-B-071": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122151_d67a/workspace/processed_images/VL-G-B-05-B-071_clean.jpg",
    "VL-G-B-05-B-072": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122205_fa9b/workspace/processed_images/VL-G-B-05-B-072_clean.jpg",
    "VL-G-B-05-B-073": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122159_a98f/workspace/processed_images/VL-G-B-05-B-073_clean.jpg",
    "VL-G-B-05-B-074": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122200_6e3b/workspace/processed_images/VL-G-B-05-B-074_clean.jpg",
    "VL-G-B-05-B-075": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122258_da11/workspace/processed_images/VL-G-B-05-B-075_clean.jpg",
    "VL-G-B-05-B-076": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122257_0cfa/workspace/processed_images/VL-G-B-05-B-076_clean.jpg",
    "VL-G-B-05-B-077": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122256_5fc5/workspace/processed_images/VL-G-B-05-B-077_clean.jpg",
    "VL-G-B-05-B-078": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122255_f2e9/workspace/processed_images/VL-G-B-05-B-078_clean.jpg",
    "VL-G-B-05-B-079": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122254_ef4d/workspace/processed_images/VL-G-B-05-B-079_clean.jpg",
    "VL-G-B-05-B-080": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122300_386c/workspace/processed_images/VL-G-B-05-B-080_clean.jpg",
    "VL-G-B-05-B-081": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122256_3b4a/workspace/processed_images/VL-G-B-05-B-081_clean.jpg",
    "VL-G-B-05-B-082": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122254_e17e/workspace/processed_images/VL-G-B-05-B-082_clean.jpg",
    "VL-G-B-05-B-083": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122257_4e06/workspace/processed_images/VL-G-B-05-B-083_clean.jpg",
    "VL-G-B-05-B-084": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122256_31d0/workspace/processed_images/VL-G-B-05-B-084_clean.jpg",
    "VL-G-B-05-B-085": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122343_1e67/workspace/processed_images/VL-G-B-05-B-085_clean.jpg",
    "VL-G-B-05-B-086": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122337_913a/workspace/processed_images/VL-G-B-05-B-086_clean.jpg",
    "VL-G-B-05-B-087": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122339_a88e/workspace/processed_images/VL-G-B-05-B-087_clean.jpg",
    "VL-G-B-05-B-088": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122346_2bdc/workspace/processed_images/VL-G-B-05-B-088_clean.jpg",
    "VL-G-B-05-B-089": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/122345_8959/workspace/processed_images/VL-G-B-05-B-089_clean.jpg",
    "VL-G-B-05-B-095": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123504_8036/workspace/processed_images/VL-G-B-05-B-095_clean.jpg",
    "VL-G-B-05-B-096": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123503_d391/workspace/processed_images/VL-G-B-05-B-096_clean.jpg",
    "VL-G-B-05-B-097": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123508_621f/workspace/processed_images/VL-G-B-05-B-097_clean.jpg",
    "VL-G-B-05-B-098": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123507_f258/workspace/processed_images/VL-G-B-05-B-098_clean.jpg",
    "VL-G-B-05-B-099": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123503_c0ca/workspace/processed_images/VL-G-B-05-B-099_clean.jpg",
    "VL-G-B-05-B-100": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123506_4695/workspace/processed_images/VL-G-B-05-B-100_clean.jpg",
    "VL-G-B-05-B-101": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123505_caba/workspace/processed_images/VL-G-B-05-B-101_clean.jpg",
    "VL-G-B-05-B-102": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123505_7d52/workspace/processed_images/VL-G-B-05-B-102_clean.jpg",
    "VL-G-B-05-B-103": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123504_786f/workspace/processed_images/VL-G-B-05-B-103_clean.jpg",
    "VL-G-B-05-B-104": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123502_e077/workspace/processed_images/VL-G-B-05-B-104_clean.jpg",
    "VL-G-B-05-B-105": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123557_19d5/workspace/processed_images/VL-G-B-05-B-105_clean.jpg",
    "VL-G-B-05-B-106": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123557_cc98/workspace/processed_images/VL-G-B-05-B-106_clean.jpg",
    "VL-G-B-05-B-107": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123601_2667/workspace/processed_images/VL-G-B-05-B-107_clean.jpg",
    "VL-G-B-05-B-108": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123603_284d/workspace/processed_images/VL-G-B-05-B-108_clean.jpg",
    "VL-G-B-05-B-109": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123604_d578/workspace/processed_images/VL-G-B-05-B-109_clean.jpg",
    "VL-G-B-05-B-110": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123605_dd7e/workspace/processed_images/VL-G-B-05-B-110_clean.jpg",
    "VL-G-B-05-B-111": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123558_a4c6/workspace/processed_images/VL-G-B-05-B-111_clean.jpg",
    "VL-G-B-05-B-112": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123552_0f0d/workspace/processed_images/VL-G-B-05-B-112_clean.jpg",
    "VL-G-B-05-B-113": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123555_b8ac/workspace/processed_images/VL-G-B-05-B-113_clean.jpg",
    "VL-G-B-05-B-114": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123558_871d/workspace/processed_images/VL-G-B-05-B-114_clean.jpg",
    "VL-G-B-05-B-115": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123652_9c7b/workspace/processed_images/VL-G-B-05-B-115_clean.jpg",
    "VL-G-B-05-B-116": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123652_343f/workspace/processed_images/VL-G-B-05-B-116_clean.jpg",
    "VL-G-B-05-B-117": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123703_934e/workspace/processed_images/VL-G-B-05-B-117_clean.jpg",
    "VL-G-B-05-B-118": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123652_add4/workspace/processed_images/VL-G-B-05-B-118_clean.jpg",
    "VL-G-B-05-B-119": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123658_d334/workspace/processed_images/VL-G-B-05-B-119_clean.jpg",
    "VL-G-B-05-B-120": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123655_2b07/workspace/processed_images/VL-G-B-05-B-120_clean.jpg",
    "VL-G-B-05-B-121": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123650_97b2/workspace/processed_images/VL-G-B-05-B-121_clean.jpg",
    "VL-G-B-05-B-122": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123653_9acb/workspace/processed_images/VL-G-B-05-B-122_clean.jpg",
    "VL-G-B-05-B-123": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123704_41c2/workspace/processed_images/VL-G-B-05-B-123_clean.jpg",
    "VL-G-B-05-B-124": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123653_2437/workspace/processed_images/VL-G-B-05-B-124_clean.jpg",
    "VL-G-B-05-B-125": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123750_a5e3/workspace/processed_images/VL-G-B-05-B-125_clean.jpg",
    "VL-G-B-05-B-126": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123753_db64/workspace/processed_images/VL-G-B-05-B-126_clean.jpg",
    "VL-G-B-05-B-127": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123750_70fd/workspace/processed_images/VL-G-B-05-B-127_clean.jpg",
    "VL-G-B-05-B-128": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123754_43c1/workspace/processed_images/VL-G-B-05-B-128_clean.jpg",
    "VL-G-B-05-B-129": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123759_899a/workspace/processed_images/VL-G-B-05-B-129_clean.jpg",
    "VL-G-B-05-B-130": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123806_17a2/workspace/processed_images/VL-G-B-05-B-130_clean.jpg",
    "VL-G-B-05-B-131": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123750_c26e/workspace/processed_images/VL-G-B-05-B-131_clean.jpg",
    "VL-G-B-05-B-132": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123757_9d9c/workspace/processed_images/VL-G-B-05-B-132_clean.jpg",
    "VL-G-B-05-B-133": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123749_b730/workspace/processed_images/VL-G-B-05-B-133_clean.jpg",
    "VL-G-B-05-B-134": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/123755_4f6c/workspace/processed_images/VL-G-B-05-B-134_clean.jpg",
    "VL-G-B-05-B-001": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124129_8fa0/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-001_clean.jpg",
    "VL-G-B-05-B-002": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124127_4de5/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-002_clean.jpg",
    "VL-G-B-05-B-003": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124132_6a9a/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-003_clean.jpg",
    "VL-G-B-05-B-004": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124134_7425/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-004_clean.jpg",
    "VL-G-B-05-B-005": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124127_5b4a/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-005_clean.jpg",
    "VL-G-B-05-B-006": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124127_20a9/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-006_clean.jpg",
    "VL-G-B-05-B-007": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124128_28ff/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-007_clean.jpg",
    "VL-G-B-05-B-008": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124128_0ec5/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-008_clean.jpg",
    "VL-G-B-05-B-009": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124135_0280/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-009_clean.jpg",
    "VL-G-B-05-B-010": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124133_a8ce/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-010_clean.jpg",
    "VL-G-B-05-B-011": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124227_d5c5/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-011_clean.jpg",
    "VL-G-B-05-B-012": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124227_8657/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-012_clean.jpg",
    "VL-G-B-05-B-013": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124234_634c/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-013_clean.jpg",
    "VL-G-B-05-B-014": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124228_b587/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-014_clean.jpg",
    "VL-G-B-05-B-015": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124224_4b91/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-015_clean.jpg",
    "VL-G-B-05-B-016": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124224_3422/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-016_clean.jpg",
    "VL-G-B-05-B-017": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124227_f3d1/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-017_clean.jpg",
    "VL-G-B-05-B-018": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124230_78d7/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-018_clean.jpg",
    "VL-G-B-05-B-019": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124227_c628/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-019_clean.jpg",
    "VL-G-B-05-B-020": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124232_9e8d/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-020_clean.jpg",
    "VL-G-B-05-B-021": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124323_8e59/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-021_clean.jpg",
    "VL-G-B-05-B-022": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124324_0190/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-022_clean.jpg",
    "VL-G-B-05-B-023": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124326_7979/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-023_clean.jpg",
    "VL-G-B-05-B-024": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124322_6264/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-024_clean.jpg",
    "VL-G-B-05-B-025": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124323_b1ba/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-025_clean.jpg",
    "VL-G-B-05-B-026": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124322_f52d/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-026_clean.jpg",
    "VL-G-B-05-B-027": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124322_8e51/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-027_clean.jpg",
    "VL-G-B-05-B-028": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124322_f4a3/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-028_clean.jpg",
    "VL-G-B-05-B-029": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124325_55cf/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-029_clean.jpg",
    "VL-G-B-05-B-030": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124332_3868/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-030_clean.jpg",
    "VL-G-B-05-B-031": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124418_6244/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-031_clean.jpg",
    "VL-G-B-05-B-032": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124423_2f1e/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-032_clean.jpg",
    "VL-G-B-05-B-033": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124419_921c/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-033_clean.jpg",
    "VL-G-B-05-B-034": "https://cdn.hailuoai.com/matrix_agent/20260204/image_tool/output/124419_954f/workspace/processed_images/Velour_Lashes_VL-G-B-05-B-034_clean.jpg",
}


def norm_code(key: str) -> str:
    """Velour Lashes_VL-G-B-05-B-001 -> VL-G-B-05-B-001"""
    m = re.search(r"VL-G-B-05-B-\d+", key)
    return m.group(0) if m else key


def fetch_url_to_memory(url: str) -> bytes | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read()
    except Exception:
        return None


def main():
    import argparse
    from datetime import datetime

    parser = argparse.ArgumentParser(description="从 URL 直接上传到 Google Drive，不落本地")
    parser.add_argument("--batch", default="", help="Drive 总文件夹名，默认 MiniMax可用图_YYYYMMDD")
    args = parser.parse_args()

    script_dir = Path(__file__).resolve().parent
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaIoBaseUpload
    except ImportError:
        print("❌ 需安装: pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client")
        return

    def find_creds(d):
        for f in d.iterdir():
            if f.suffix.lower() != ".json" or f.name == "token.json":
                continue
            if f.name == "credentials.json" or (f.name.startswith("client_secret_") and "googleusercontent" in f.name):
                return f
        return None

    def get_drive():
        token_p = script_dir / "token.json"
        cred_p = find_creds(script_dir)
        if not cred_p or not cred_p.exists():
            raise FileNotFoundError("未找到 credentials.json")
        creds = None
        if token_p.exists():
            creds = Credentials.from_authorized_user_file(str(token_p), ["https://www.googleapis.com/auth/drive.file"])
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(str(cred_p), ["https://www.googleapis.com/auth/drive.file"])
                creds = flow.run_local_server(port=0)
            with open(token_p, "w") as f:
                f.write(creds.to_json())
        return build("drive", "v3", credentials=creds)

    def get_or_create_folder(drive, parent, name):
        safe = name.replace("'", "\\'")
        q = f"'{parent}' in parents and name = '{safe}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
        r = drive.files().list(q=q, fields="files(id)").execute()
        fs = r.get("files", [])
        if fs:
            return fs[0]["id"]
        m = {"name": name, "mimeType": "application/vnd.google-apps.folder", "parents": [parent]}
        return drive.files().create(body=m, fields="id").execute().get("id")

    drive = get_drive()
    batch_name = args.batch or f"MiniMax可用图_{datetime.now():%Y%m%d}"
    batch_id = get_or_create_folder(drive, "root", batch_name)
    brand_id = get_or_create_folder(drive, batch_id, "Velour Lashes")
    print(f"📁 目标: My Drive / {batch_name} / Velour Lashes")
    print("从 URL 拉取 → 直接上传 Drive，不保存到本地\n")

    ok, fail = 0, 0
    for key, url in IMAGES.items():
        code = norm_code(key)
        content = fetch_url_to_memory(url)
        if not content:
            print(f"✗ 拉取失败 {code}")
            fail += 1
            continue
        try:
            meta = {"name": f"{code}.jpg", "parents": [brand_id]}
            media = MediaIoBaseUpload(io.BytesIO(content), mimetype="image/jpeg", resumable=False)
            drive.files().create(body=meta, media_body=media).execute()
            ok += 1
            if ok % 20 == 0:
                print(f"  已上传 {ok}...")
        except Exception as e:
            print(f"✗ 上传失败 {code}: {e}")
            fail += 1

    print(f"\n✅ 完成: 成功 {ok}, 失败 {fail}")


if __name__ == "__main__":
    main()
