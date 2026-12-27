# -*- coding: utf-8 -*-
"""
اسکنر کانال: از یک لیست کانال، فقط استخراج کانفیگ (بدون تست) را امتحان می‌کند
تا بفهمی کدام کانال‌ها واقعاً کانفیگ خام می‌دهند و کدام‌ها فقط تبلیغ اپ خودشان هستند.

نمونه:
    python scan_channels.py --channels V2RayConfigs,VmessProtocol,mitivpn --depth 1
"""
import argparse
from collections import Counter

from collector import fetch_channel_web
from parser import extract_from_text


def scan(channels, depth):
    print(f"{'کانال':<30}{'پیام':>6}{'کانفیگ':>9}{'پروتکل‌ها':>40}")
    print("-" * 85)
    for ch in channels:
        ch = ch.strip().lstrip("@")
        try:
            msgs = fetch_channel_web(ch, depth=depth)
        except Exception as e:
            print(f"@{ch:<29}{'-':>6}{'-':>9}  خطا: {e}")
            continue
        configs = []
        for m in msgs:
            configs.extend(extract_from_text(m["text"], source=f"@{ch}", post_id=m["post_id"]))
        # dedupe
        seen = set()
        uniq = []
        for c in configs:
            if c["link"] not in seen:
                seen.add(c["link"])
                uniq.append(c)
        sch = Counter(c["scheme"] for c in uniq)
        sch_str = ", ".join(f"{k}:{v}" for k, v in sch.most_common()) or "-"
        print(f"@{ch:<29}{len(msgs):>6}{len(uniq):>9}   {sch_str}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--channels", required=True, help="لیست کانال‌ها با کاما")
    ap.add_argument("--depth", type=int, default=1, help="تعداد صفحات هر کانال")
    a = ap.parse_args()
    scan([c for c in a.channels.split(",") if c.strip()], a.depth)
