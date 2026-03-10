"""
Lusha 关键人查找脚本 — 东南亚18个目标品牌
======================================================
运行环境要求：
  pip install requests openpyxl

运行方式：
  python lusha_find_contacts.py

输出：
  lusha_关键人名单_东南亚18品牌.xlsx
"""

import requests
import time
import json
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

# ============================================================
# 配置
# ============================================================
API_KEY = "bc940134-367e-461d-8546-e869f0e4e6cc"
BASE_URL = "https://api.lusha.com"
HEADERS  = {"api_key": API_KEY, "Content-Type": "application/json"}

# 目标职位关键词（Lusha departments字段）
TARGET_DEPARTMENTS = [
    "Executive & C-Suite",
    "Marketing",
    "Operations",
    "Purchasing",
    "Product Management",
    "Business Development",
]

# 目标资历等级（Lusha seniority字段，数字越大越高）
TARGET_SENIORITY = ["1", "2", "3", "4", "5"]
# 1=Entry, 2=Manager, 3=Director, 4=VP, 5=C-Level/Owner/Founder

# 每个品牌最多取多少个联系人（Search阶段，不消耗积分）
MAX_PER_BRAND = 10

# ============================================================
# 18个东南亚目标品牌（P1优先级）
# ============================================================
BRANDS = [
    {"brand": "BOHKTOH",              "country": "泰国",   "domain": "bohktoh.com",              "priority": "★★★★★", "group": "C"},
    {"brand": "Rollover Reaction",    "country": "印尼",   "domain": "rollover-reaction.com",    "priority": "★★★★★", "group": "C"},
    {"brand": "BLK Cosmetics PH",     "country": "菲律宾", "domain": "blkcosmetics.com",         "priority": "★★★★★", "group": "C"},
    {"brand": "Miss Mimz Lashes",     "country": "马来西亚","domain": "missmimz.com",             "priority": "★★★★★", "group": "C"},
    {"brand": "Lasholic Indonesia",   "country": "印尼",   "domain": "lasholic.com",             "priority": "★★★★★", "group": "C"},
    {"brand": "Lashbox Thailand",     "country": "泰国",   "domain": "lashboxthailand.com",      "priority": "★★★★★", "group": "C"},
    {"brand": "Luxx Lash",            "country": "菲律宾", "domain": "heyluxxlash.com",          "priority": "★★★★★", "group": "A"},
    {"brand": "HanaDolly",            "country": "新加坡", "domain": "hanadolly.com",            "priority": "★★★★★", "group": "A"},
    {"brand": "Glam Doll Lashes PH",  "country": "菲律宾", "domain": "glamdolllashes.com",       "priority": "★★★★★", "group": "C"},
    {"brand": "Luxe Lash SG",         "country": "新加坡", "domain": "luxelashsg.com",           "priority": "★★★★★", "group": "C"},
    {"brand": "Blinks & Beams ID",    "country": "印尼",   "domain": "blinksandbeams.com",       "priority": "★★★★★", "group": "C"},
    {"brand": "Soremi Beauty",        "country": "新加坡", "domain": "soremibeauty.com",         "priority": "★★★★★", "group": "C"},
    {"brand": "MATA Secret Lash",     "country": "马来西亚","domain": "matasecretlash.com",       "priority": "★★★★★", "group": "A"},
    {"brand": "Focusexy MY",          "country": "马来西亚","domain": "focusexy.com",             "priority": "★★★★☆", "group": "C"},
    {"brand": "GlowUp Lashes VN",     "country": "越南",   "domain": "glowuplashes.vn",          "priority": "★★★★☆", "group": "C"},
    {"brand": "Lemonade Vietnam",     "country": "越南",   "domain": "lemonadevn.com",           "priority": "★★★★☆", "group": "C"},
    {"brand": "Faboulash",            "country": "菲律宾", "domain": "faboulash.com",            "priority": "★★★★☆", "group": "C"},
    {"brand": "Maris Joefren",        "country": "菲律宾", "domain": "marisjoefren.com",         "priority": "★★★★☆", "group": "C"},
]

# ============================================================
# Lusha API 调用函数
# ============================================================

def check_credits():
    """查看账户积分余额"""
    try:
        r = requests.get(f"{BASE_URL}/account/usage", headers=HEADERS, timeout=15)
        if r.status_code == 200:
            data = r.json()
            print(f"✅ 账户状态正常")
            print(f"   积分使用: {json.dumps(data, indent=2, ensure_ascii=False)}")
            return data
        else:
            print(f"⚠️  账户查询返回 {r.status_code}: {r.text}")
            return None
    except Exception as e:
        print(f"❌ 账户查询失败: {e}")
        return None


def search_contacts(brand_info):
    """
    Step 2: Search — 按域名搜索联系人（不消耗积分）
    返回: (requestId, contacts_list) 或 (None, [])
    """
    domain = brand_info["domain"]
    brand  = brand_info["brand"]

    payload = {
        "pages": {"page": 0, "size": MAX_PER_BRAND},
        "filters": {
            "contacts": {
                "include": {
                    "departments": TARGET_DEPARTMENTS,
                    "seniority": TARGET_SENIORITY,
                    "existing_data_points": ["work_email"],
                }
            },
            "companies": {
                "include": {
                    "domains": [domain]
                }
            }
        }
    }

    try:
        r = requests.post(
            f"{BASE_URL}/prospecting/contact/search",
            headers=HEADERS,
            json=payload,
            timeout=20
        )
        if r.status_code == 200:
            data = r.json()
            total = data.get("totalResults", 0)
            contacts = data.get("contacts", [])
            req_id  = data.get("requestId", "")
            print(f"  🔍 [{brand}] 搜索到 {total} 个联系人，返回 {len(contacts)} 个")
            return req_id, contacts
        elif r.status_code == 404 or r.status_code == 204:
            print(f"  ⚪ [{brand}] 无结果（{r.status_code}）")
            return None, []
        else:
            print(f"  ❌ [{brand}] 搜索失败 {r.status_code}: {r.text[:200]}")
            return None, []
    except Exception as e:
        print(f"  ❌ [{brand}] 请求异常: {e}")
        return None, []


def enrich_contacts(request_id, contact_ids):
    """
    Step 3: Enrich — 获取完整联系人信息（消耗积分！）
    每次最多100个ID
    """
    if not request_id or not contact_ids:
        return []

    payload = {
        "requestId": request_id,
        "contactIds": contact_ids[:100]
    }

    try:
        r = requests.post(
            f"{BASE_URL}/prospecting/contact/enrich",
            headers=HEADERS,
            json=payload,
            timeout=20
        )
        if r.status_code == 200:
            data = r.json()
            contacts = data.get("contacts", [])
            print(f"  ✅ Enrich成功，获取 {len(contacts)} 个详情")
            return contacts
        else:
            print(f"  ❌ Enrich失败 {r.status_code}: {r.text[:200]}")
            return []
    except Exception as e:
        print(f"  ❌ Enrich异常: {e}")
        return []


def score_contact(contact):
    """
    关键人评分（0-10分）
    优先级：Founder/Owner/CEO > Purchasing/Buyer > Marketing/BD > 其他
    """
    score = 0
    title = (contact.get("jobTitle") or "").lower()
    dept  = (contact.get("department") or "").lower()
    seniority = contact.get("seniority", 0)
    if isinstance(seniority, str):
        try:
            seniority = int(seniority)
        except:
            seniority = 0

    # 职位关键词评分
    founder_kw  = ["founder", "owner", "co-founder", "ceo", "chief executive", "president", "director general"]
    purchase_kw = ["purchas", "procurement", "buyer", "sourcing", "supply chain", "vendor"]
    mkt_kw      = ["marketing", "brand", "social media", "content", "ecommerce", "e-commerce", "digital"]
    ops_kw      = ["operations", "product manager", "merchandise", "logistics"]

    if any(k in title for k in founder_kw):
        score += 5
    elif any(k in title for k in purchase_kw):
        score += 4
    elif any(k in title for k in mkt_kw):
        score += 3
    elif any(k in title for k in ops_kw):
        score += 2
    else:
        score += 1

    # 资历评分
    score += min(seniority, 3)

    # 有手机号加分
    phones = contact.get("phones", []) or []
    if phones:
        score += 1

    return min(score, 10)


def extract_contact_row(contact, brand_info):
    """从Lusha返回数据提取需要的字段"""
    # 邮箱
    emails = contact.get("emails", []) or []
    email_str = ""
    for e in emails:
        if isinstance(e, dict):
            val = e.get("email", "") or e.get("value", "")
            if val:
                email_str = val
                break
        elif isinstance(e, str):
            email_str = e
            break

    # 电话
    phones = contact.get("phones", []) or []
    phone_str = ""
    for p in phones:
        if isinstance(p, dict):
            val = p.get("localizedNumber", "") or p.get("number", "") or p.get("value", "")
            if val:
                phone_str = val
                break
        elif isinstance(p, str):
            phone_str = p
            break

    # LinkedIn
    linkedin = ""
    social = contact.get("socialProfiles", []) or []
    for s in social:
        if isinstance(s, dict) and "linkedin" in str(s.get("type", "")).lower():
            linkedin = s.get("url", "") or s.get("profileUrl", "")
            break

    full_name = f"{contact.get('firstName', '')} {contact.get('lastName', '')}".strip()

    return {
        "品牌名称":   brand_info["brand"],
        "国家/市场":  brand_info["country"],
        "优先级":     brand_info["priority"],
        "姓名":       full_name,
        "职位":       contact.get("jobTitle") or contact.get("title") or "",
        "部门":       contact.get("department") or "",
        "邮箱":       email_str,
        "电话":       phone_str,
        "LinkedIn":   linkedin,
        "公司名称":   contact.get("companyName") or contact.get("company", {}).get("name", "") if isinstance(contact.get("company"), dict) else "",
        "公司域名":   brand_info["domain"],
        "关键人评分": score_contact(contact),
        "数据来源":   "Lusha Prospecting API",
        "查询时间":   datetime.now().strftime("%Y-%m-%d %H:%M"),
    }


# ============================================================
# Excel 导出
# ============================================================

def build_excel(all_rows, output_path):
    wb = Workbook()
    ws = wb.active
    ws.title = "🎯 关键人名单"

    TEAL      = "17375E"
    LT_BLUE   = "DCE6F1"
    GREEN_BG  = "E2EFDA"
    ORANGE_BG = "FCE4D6"
    RED_BG    = "F4CCCC"
    GRAY      = "F2F2F2"
    WHITE     = "FFFFFF"

    def hdr(cell, bg=TEAL, fg=WHITE, bold=True, size=10, center=True):
        cell.font = Font(name="Arial", bold=bold, color=fg, size=size)
        cell.fill = PatternFill("solid", start_color=bg)
        cell.alignment = Alignment(horizontal="center" if center else "left",
                                   vertical="center", wrap_text=True)

    def dat(cell, bg=WHITE, bold=False, center=False, color="000000", size=10):
        cell.font = Font(name="Arial", bold=bold, color=color, size=size)
        cell.fill = PatternFill("solid", start_color=bg)
        cell.alignment = Alignment(horizontal="center" if center else "left",
                                   vertical="center", wrap_text=True)

    def border(cell):
        s = Side(style="thin", color="BFBFBF")
        cell.border = Border(left=s, right=s, top=s, bottom=s)

    # 标题行
    ws.merge_cells("A1:N1")
    ws["A1"] = f"东南亚假睫毛品牌关键人名单 — Lusha导出 | 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}"
    hdr(ws["A1"], size=13)
    ws.row_dimensions[1].height = 34

    ws.merge_cells("A2:N2")
    ws["A2"] = "关键人评分说明：8-10分=Founder/Owner/CEO（直接决策人）｜5-7分=Purchasing/Marketing（执行联系人）｜1-4分=其他"
    hdr(ws["A2"], bg=LT_BLUE, fg=TEAL, bold=False, size=9)
    ws.row_dimensions[2].height = 18

    # 表头
    cols = ["#", "品牌名称", "国家/市场", "优先级", "姓名", "职位", "部门",
            "邮箱", "电话", "LinkedIn", "公司名称", "公司域名", "关键人评分", "查询时间"]
    for ci, h in enumerate(cols, 1):
        c = ws.cell(row=3, column=ci, value=h)
        hdr(c, bg="1F4E79", size=10)
        border(c)
    ws.row_dimensions[3].height = 22

    # 按品牌分组 + 按评分降序排列
    from itertools import groupby
    sorted_rows = sorted(all_rows, key=lambda x: (x["品牌名称"], -x["关键人评分"]))

    brand_colors = {}
    color_pool = [GREEN_BG, "DDEBF7", "FFF2CC", ORANGE_BG, "EAD1DC", "F4CCCC",
                  "E8F4FD", "FEF3C7", "F0FFF4", "FFF0F5"]
    color_idx = 0
    current_brand = None

    row_num = 4
    for i, rd in enumerate(sorted_rows, 1):
        brand = rd["品牌名称"]
        if brand not in brand_colors:
            brand_colors[brand] = color_pool[color_idx % len(color_pool)]
            color_idx += 1
        bg = brand_colors[brand]

        score = rd["关键人评分"]
        score_color = "375623" if score >= 8 else ("E36C09" if score >= 5 else "7F7F7F")

        row_data = [
            i, rd["品牌名称"], rd["国家/市场"], rd["优先级"],
            rd["姓名"], rd["职位"], rd["部门"],
            rd["邮箱"], rd["电话"], rd["LinkedIn"],
            rd["公司名称"], rd["公司域名"], rd["关键人评分"], rd["查询时间"]
        ]

        for ci, val in enumerate(row_data, 1):
            c = ws.cell(row=row_num, column=ci, value=val)
            if ci == 13:  # 评分列
                dat(c, bg=bg, bold=True, center=True, color=score_color)
            elif ci in (1, 3, 4):
                dat(c, bg=bg, center=True)
            elif ci == 8 and val:  # 邮箱列高亮
                dat(c, bg=bg, color="1F4E79", bold=True)
            else:
                dat(c, bg=bg)
            border(c)
        ws.row_dimensions[row_num].height = 20
        row_num += 1

    # 列宽
    widths = [4, 22, 11, 8, 18, 26, 18, 30, 16, 36, 20, 24, 10, 16]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A4"

    # Sheet 2: 品牌汇总
    ws2 = wb.create_sheet("📊 品牌汇总")
    ws2.merge_cells("A1:F1")
    ws2["A1"] = "各品牌关键人汇总"
    hdr(ws2["A1"], size=12)
    ws2.row_dimensions[1].height = 30

    h2 = ["品牌名称", "国家/市场", "优先级", "找到联系人数", "最高评分联系人", "邮箱"]
    for ci, h in enumerate(h2, 1):
        c = ws2.cell(row=2, column=ci, value=h)
        hdr(c, bg="1F4E79", size=10)
        border(c)

    brand_summary = {}
    for rd in all_rows:
        b = rd["品牌名称"]
        if b not in brand_summary:
            brand_summary[b] = {"country": rd["国家/市场"], "priority": rd["优先级"],
                                  "contacts": [], "best": None}
        brand_summary[b]["contacts"].append(rd)
        if brand_summary[b]["best"] is None or rd["关键人评分"] > brand_summary[b]["best"]["关键人评分"]:
            brand_summary[b]["best"] = rd

    r = 3
    for brand_obj in BRANDS:
        b = brand_obj["brand"]
        info = brand_summary.get(b)
        if info:
            count = len(info["contacts"])
            best = info["best"]
            bg = GREEN_BG if count >= 3 else (ORANGE_BG if count >= 1 else RED_BG)
            row_vals = [b, info["country"], info["priority"], count,
                        best["姓名"] + " | " + best["职位"] if best else "-",
                        best["邮箱"] if best else "-"]
        else:
            bg = RED_BG
            row_vals = [b, brand_obj["country"], brand_obj["priority"], 0, "未找到联系人", ""]

        for ci, val in enumerate(row_vals, 1):
            c = ws2.cell(row=r, column=ci, value=val)
            bold = (ci == 4)
            color = "375623" if (ci == 4 and isinstance(val, int) and val >= 3) else (
                    "C00000" if (ci == 4 and isinstance(val, int) and val == 0) else "000000")
            dat(c, bg=bg, bold=bold, color=color, center=(ci in [4]))
            border(c)
        ws2.row_dimensions[r].height = 22
        r += 1

    for i, w in enumerate([24, 12, 8, 12, 40, 30], 1):
        ws2.column_dimensions[get_column_letter(i)].width = w
    ws2.freeze_panes = "A3"

    wb.save(output_path)
    print(f"\n✅ Excel已保存：{output_path}")
    print(f"   总联系人：{len(all_rows)} 个")


# ============================================================
# 主流程
# ============================================================

def main():
    print("=" * 60)
    print("Lusha 关键人查找 — 东南亚18个目标品牌")
    print("=" * 60)

    # Step 0: 检查账户
    print("\n[0/3] 检查账户状态...")
    check_credits()

    # Step 1 & 2: 逐个品牌 Search + Enrich
    all_contacts = []

    print(f"\n[1/3] 开始搜索（共{len(BRANDS)}个品牌）...")
    print("      ⚠️  Search阶段不消耗积分，Enrich阶段消耗积分\n")

    search_results = []
    for brand_info in BRANDS:
        print(f"▶ {brand_info['brand']} ({brand_info['domain']})")
        req_id, contacts = search_contacts(brand_info)
        if req_id and contacts:
            search_results.append({
                "brand_info": brand_info,
                "request_id": req_id,
                "contact_ids": [c.get("id") or c.get("contactId") for c in contacts if c.get("id") or c.get("contactId")]
            })
        time.sleep(0.5)  # 避免限速

    print(f"\n[2/3] 开始Enrich（消耗积分）— 共 {len(search_results)} 个品牌有结果...")
    for sr in search_results:
        brand_info  = sr["brand_info"]
        request_id  = sr["request_id"]
        contact_ids = sr["contact_ids"]

        if not contact_ids:
            print(f"  ⚪ [{brand_info['brand']}] 无有效contactId，跳过")
            continue

        print(f"▶ Enrich [{brand_info['brand']}] {len(contact_ids)} 个联系人...")
        enriched = enrich_contacts(request_id, contact_ids)
        for c in enriched:
            row = extract_contact_row(c, brand_info)
            all_contacts.append(row)
        time.sleep(0.8)

    print(f"\n[3/3] 导出Excel...")
    if all_contacts:
        output = f"lusha_关键人名单_东南亚18品牌_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
        build_excel(all_contacts, output)
    else:
        print("❌ 未找到任何联系人，请检查API Key或品牌域名")

    print("\n完成！")


if __name__ == "__main__":
    main()
