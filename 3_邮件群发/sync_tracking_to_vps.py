#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
发信后同步追踪数据到 VPS
========================
本机 send.py 发信时写入 ids/clicks 到本地 .tracking_store.json；
VPS 上的 tracking_server 需要这些 ids 才能识别 /track/<tid> 请求。

用法：
  python sync_tracking_to_vps.py
  python sync_tracking_to_vps.py --vps user@1.2.3.4 --store /opt/tracking/.tracking_store.json

需在 .env 或环境变量设置：
  TRACKING_VPS        - SSH 连接，如 root@your-vultr-ip
  VPS_TRACKING_STORE  - VPS 上 .tracking_store.json 路径（默认 /opt/tracking/.tracking_store.json）
"""
import os
import json
import argparse
import subprocess
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_LOCAL = SCRIPT_DIR / ".tracking_store.json"
DEFAULT_VPS_STORE = "/opt/tracking/.tracking_store.json"


def load_dotenv():
    p = SCRIPT_DIR / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                k, v = k.strip(), v.strip().strip("'\"")
                if k and v and k not in os.environ:
                    os.environ[k] = v


def merge_data(local_data, vps_data):
    """合并：ids 和 clicks 取并集（本机发信写入），opens 和 link_clicks 保留 VPS 的"""
    out = {
        "ids": {**vps_data.get("ids", {}), **local_data.get("ids", {})},
        "clicks": {**vps_data.get("clicks", {}), **local_data.get("clicks", {})},
        "opens": vps_data.get("opens", {}),
        "link_clicks": vps_data.get("link_clicks", {}),
    }
    return out


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="同步追踪数据到 VPS")
    parser.add_argument("--vps", "-v", default=os.environ.get("TRACKING_VPS", ""),
                        help="SSH 连接，如 root@1.2.3.4")
    parser.add_argument("--store", "-s", default=os.environ.get("VPS_TRACKING_STORE", DEFAULT_VPS_STORE),
                        help="VPS 上 .tracking_store.json 路径")
    parser.add_argument("--local", "-l", default=None, help="本机 store 路径")
    parser.add_argument("--dry-run", action="store_true", help="仅预览，不实际同步")
    args = parser.parse_args()

    if not args.vps:
        print("❌ 请设置 TRACKING_VPS（如 root@1.2.3.4）")
        print("   方式一：3_邮件群发/.env 添加 TRACKING_VPS=root@你的Vultr IP")
        print("   方式二：python sync_tracking_to_vps.py --vps root@1.2.3.4")
        return 1

    local_path = Path(args.local) if args.local else DEFAULT_LOCAL
    if not local_path.exists():
        print(f"⚠ 本机无追踪数据: {local_path}")
        print("  （发信时设置 TRACKING_BASE_URL 后会有）")
        return 0

    with open(local_path, "r", encoding="utf-8") as f:
        local_data = json.load(f)

    # 拉取 VPS 上的数据
    vps_data = {"ids": {}, "opens": {}, "clicks": {}, "link_clicks": {}}
    try:
        result = subprocess.run(
            ["ssh", args.vps, f"cat {args.store}"],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0 and result.stdout.strip():
            vps_data = json.loads(result.stdout)
            vps_data.setdefault("ids", {})
            vps_data.setdefault("opens", {})
            vps_data.setdefault("clicks", {})
            vps_data.setdefault("link_clicks", {})
    except subprocess.TimeoutExpired:
        print("❌ SSH 超时，请检查网络和 VPS 地址")
        return 1
    except Exception as e:
        print(f"   （VPS 上尚无数据或路径不存在，将创建）")

    merged = merge_data(local_data, vps_data)
    new_ids = len(merged["ids"]) - len(vps_data.get("ids", {}))
    new_clicks = len(merged["clicks"]) - len(vps_data.get("clicks", {}))

    if new_ids == 0 and new_clicks == 0:
        print("✅ 无新数据需要同步")
        return 0

    print(f"   待同步: +{new_ids} ids, +{new_clicks} clicks")
    if args.dry_run:
        print("   [DRY RUN] 未实际推送")
        return 0

    # 推送到 VPS：先确保目录存在，再 scp
    import tempfile
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as tf:
        json.dump(merged, tf, ensure_ascii=False, indent=2)
        tf.flush()
        tf_path = tf.name
    try:
        store_dir = str(Path(args.store).parent)
        subprocess.run(["ssh", args.vps, f"mkdir -p {store_dir}"], check=True, capture_output=True)
        subprocess.run(["scp", tf_path, f"{args.vps}:{args.store}"], check=True, timeout=15)
    except subprocess.CalledProcessError as e:
        print(f"❌ 同步失败: {e}")
        return 1
    finally:
        Path(tf_path).unlink(missing_ok=True)

    print("✅ 已同步到 VPS")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
