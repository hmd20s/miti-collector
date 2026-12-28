# -*- coding: utf-8 -*-
"""
اسکنر کانال — فقط استخراج کانفیگ (بدون تست اتصال)
برای اینکه بفهمی کدام کانال‌ها واقعاً کانفیگ خام می‌دهند و کدام‌ها فقط تبلیغ اپ خودشان هستند.

قابلیت‌ها:
  - استخراج از متن، کپشن، لینک‌های داخل پیام و بلاک‌های base64 (سابسکریپشن)
  - پشتیبانی از vmess/vless/trojan/ss/hysteria/tuic/socks + MTProto (tg://proxy و t.me/proxy)
  - حذف تکراری‌ها با کلید استاندارد (پروتکل + host + port + هویت) — مشترک با main.py
  - جدول خلاصه در ترمینال + گزارش CSV هر کانال (خلاصه + جزئیات تک‌تک کانفیگ‌ها)
  - جلوگیری از درخواست بیش‌ازحد به تلگرام (فاصله پیش‌فرض ۱ ثانیه بین درخواست‌ها)

نمونه اجرا:
    python scan_channels.py --channels V2RayConfigs,VmessProtocol,mitivpn --depth 2

توجه: تعداد کانفیگ‌ها به معنی فعال بودن یا قابل اتصال بودن آن‌ها نیست؛
این اسکنر صرفاً استخراج انجام می‌دهد.
"""
import argparse
import csv
import os
import time
from collections import Counter

from collector import fetch_channel_web
from parser import config_key, extract_from_text

SCHEME_LABELS = {
    "vmess": "VMess",
    "vless": "VLESS",
    "trojan": "Trojan",
    "ss": "SS",
    "hysteria2": "Hysteria2",
    "hysteria": "Hysteria",
    "tuic": "TUIC",
    "socks": "SOCKS",
    "socks5": "SOCKS",
    "socks4": "SOCKS",
    "mtproto": "MTProto",
}

SUMMARY_FIELDS = ["channel", "messages", "raw_configs", "unique_configs", "protocols"]
DETAIL_FIELDS = ["channel", "post_id", "protocol", "host", "port", "name", "link"]


def scan(channels, depth=1, out_dir="scan_output", delay=1.0):
    os.makedirs(out_dir, exist_ok=True)
    summary_rows, detail_rows = [], []

    header = f"{'Channel':<22}{'Messages':>10}{'Raw':>7}{'Unique':>8}  Protocols"
    print(header)
    print("-" * (len(header) + 24))

    for idx, ch in enumerate(channels):
        ch = ch.strip().lstrip("@")
        if not ch:
            continue
        if idx and delay:
            time.sleep(delay)  # فاصله بین کانال‌ها
        try:
            msgs = fetch_channel_web(ch, depth=depth, delay=delay)
        except Exception as e:
            print(f"@{ch:<21}{'-':>10}{'-':>7}{'-':>8}  error: {type(e).__name__}: {e}")
            summary_rows.append({
                "channel": f"@{ch}", "messages": "-", "raw_configs": "-",
                "unique_configs": "-", "protocols": f"error: {type(e).__name__}",
            })
            continue

        # استخراج خام از همه پیام‌ها (متن + کپشن + لینک‌ها + base64)
        raw = []
        for m in msgs:
            raw.extend(extract_from_text(m["text"], source=f"@{ch}", post_id=m["post_id"]))

        # حذف تکراری با کلید استاندارد (نه با خود رشته لینک)
        seen = {}
        for c in raw:
            k = config_key(c["link"])
            if k not in seen:
                seen[k] = c
        uniq = list(seen.values())

        cnt = Counter(SCHEME_LABELS.get(c["scheme"], c["scheme"]) for c in uniq)
        sch_str = " ".join(f"{k}:{v}" for k, v in cnt.most_common()) or "-"

        print(f"@{ch:<21}{len(msgs):>10}{len(raw):>7}{len(uniq):>8}  {sch_str}")

        summary_rows.append({
            "channel": f"@{ch}", "messages": len(msgs),
            "raw_configs": len(raw), "unique_configs": len(uniq),
            "protocols": sch_str,
        })
        for c in uniq:
            detail_rows.append({
                "channel": f"@{ch}",
                "post_id": c["post_id"],
                "protocol": SCHEME_LABELS.get(c["scheme"], c["scheme"]),
                "host": c["host"],
                "port": c["port"],
                "name": (c["name"] or "").strip(),
                "link": c["link"],
            })

    # --- ذخیره گزارش هر کانال در CSV ---
    summary_path = os.path.join(out_dir, "scan_report.csv")
    with open(summary_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=SUMMARY_FIELDS)
        w.writeheader()
        w.writerows(summary_rows)

    detail_path = os.path.join(out_dir, "scan_configs.csv")
    with open(detail_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=DETAIL_FIELDS)
        w.writeheader()
        w.writerows(detail_rows)

    total_unique = sum(int(r["unique_configs"]) for r in summary_rows
                       if str(r["unique_configs"]).isdigit())
    print("-" * (len(header) + 24))
    print(f"Total unique configs: {total_unique}")
    print(f"CSV reports: {summary_path} | {detail_path}")
    print("نکته: این اعداد فقط استخراج هستند و به معنی فعال/قابل اتصال بودن کانفیگ‌ها نیست.")
    return summary_rows, detail_rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="اسکنر استخراج کانفیگ از کانال‌های تلگرام")
    ap.add_argument("--channels", required=True, help="لیست کانال‌ها با کاما (بدون @)")
    ap.add_argument("--depth", type=int, default=1, help="تعداد صفحات هر کانال (هر صفحه ~۲۰ پیام)")
    ap.add_argument("--out", default="scan_output", help="پوشه خروجی CSV")
    ap.add_argument("--delay", type=float, default=1.0, help="فاصله بین درخواست‌ها به تلگرام (ثانیه)")
    a = ap.parse_args()
    scan([c for c in a.channels.split(",") if c.strip()], a.depth, a.out, a.delay)
