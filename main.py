# -*- coding: utf-8 -*-
"""
Miti Collector — مرحله ۱ پروژه‌ی «یک‌کلیکی»
جمع‌آوری خودکار کانفیگ‌ها از کانال‌های تلگرام، حذف تکراری‌ها، تست زنده بودن و تولید خروجی اشتراک

نمونه اجرا:
    python main.py --channels mitivpn,PrivateVPNs,Outline_Vpn --depth 2
"""
import argparse
import base64
import os
import time
from collections import Counter, defaultdict

from collector import fetch_all_channels
from parser import extract_from_text
from tester import test_endpoints, full_test_with_xray


def collect_configs(channels, depth, mode):
    """دریافت پیام‌ها و استخراج کانفیگ‌های یکتا"""
    messages = fetch_all_channels(channels, depth=depth, mode=mode)
    configs = {}
    for ch, msgs in messages.items():
        for m in msgs:
            for cfg in extract_from_text(m["text"], source=f"@{ch}", post_id=m["post_id"]):
                # اولین دیده‌شدن کانفیگ نگه داشته می‌شود
                if cfg["link"] not in {c["link"] for c in configs.values()}:
                    key = (cfg["scheme"], cfg["host"], cfg["port"], cfg["link"].split("#")[0])
                    if key not in configs:
                        configs[key] = cfg
    return list(configs.values())


def write_outputs(configs, latencies, full_results, out_dir):
    """تولید فایل‌های خروجی"""
    os.makedirs(out_dir, exist_ok=True)

    # کانفیگ‌هایی که endpoint شان زنده است
    alive, dead = [], []
    for c in configs:
        ms = latencies.get((c["host"], int(c["port"])))
        c = dict(c, tcp_ms=ms)
        (alive if ms is not None else dead).append(c)

    # اگر تست کامل فعال باشد، فقط کانفیگ‌های واقعاً پاس‌شده می‌مانند
    fully_alive = []
    if full_results:
        for c in alive:
            r = full_results.get(c["link"])
            if r is not None:
                fully_alive.append(dict(c, real_ms=r))
        alive = fully_alive
    # مرتب‌سازی بر اساس پینگ
    key = lambda c: (c.get("real_ms") or c.get("tcp_ms") or 99999)
    alive.sort(key=key)

    # --- فایل‌های متنی ---
    all_path = os.path.join(out_dir, "all_configs.txt")
    with open(all_path, "w", encoding="utf-8") as f:
        f.write("\n".join(c["link"] for c in configs) + "\n")

    alive_path = os.path.join(out_dir, "working_configs.txt")
    with open(alive_path, "w", encoding="utf-8") as f:
        f.write("\n".join(c["link"] for c in alive) + "\n")

    # سابسکریپشن base64 (فرمت استاندارد که v2rayNG/Hiddify می‌فهمند)
    b64_path = os.path.join(out_dir, "subscription_b64.txt")
    with open(b64_path, "w", encoding="utf-8") as f:
        body = "\n".join(c["link"] for c in alive)
        f.write(base64.b64encode(body.encode()).decode() + "\n")

    # فایل جدا برای هر پروتکل
    by_scheme = defaultdict(list)
    for c in alive:
        by_scheme[c["scheme"]].append(c["link"])
    for sch, links in sorted(by_scheme.items()):
        with open(os.path.join(out_dir, f"working_{sch}.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(links) + "\n")

    # --- گزارش ---
    rep = []
    rep.append("# گزارش جمع‌آوری و تست کانفیگ‌ها\n")
    rep.append(f"**زمان اجرا:** {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
    rep.append("## خلاصه\n")
    rep.append(f"- کل کانفیگ‌های یکتا: **{len(configs)}**")
    rep.append(f"- زنده (پورت باز و پاسخگو): **{len(alive)}**")
    rep.append(f"- مرده/غیرقابل‌دسترس: **{len(dead)}**")
    if full_results:
        rep.append(f"- تایید شده با تست کامل Xray: **{len(fully_alive)}**")
    rep.append("")
    rep.append("## بر اساس پروتکل (زنده‌ها)\n")
    for sch, n in Counter(c["scheme"] for c in alive).most_common():
        rep.append(f"- `{sch}` : {n}")
    rep.append("")
    rep.append("## بر اساس منبع\n")
    for src, n in Counter(c["source"] for c in configs).most_common():
        rep.append(f"- {src} : {n}")
    rep.append("")
    rep.append("## ۱۰ کانفیگ سریع‌تر\n")
    rep.append("| پینگ(ms) | پروتکل | نام | من source |")
    rep.append("|---|---|---|---|")
    for c in alive[:10]:
        nm = (c["name"] or "-")[:40].replace("|", "/")
        rep.append(f"| {key(c)} | {c['scheme']} | {nm} | {c['source']} |")
    rep.append("")
    rep.append("## نکات استفاده\n")
    rep.append("- `working_configs.txt` → لیست ساده لینک‌ها (قابل import در Hiddify/v2rayNG)")
    rep.append("- `subscription_b64.txt` → فرمت اشتراک base64")
    rep.append("- هشدار امنیتی: کانفیگ‌های رایگان ناشناس هستند؛ برای اکانت‌های حساس استفاده نکنید.\n")
    with open(os.path.join(out_dir, "report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(rep))

    return len(configs), len(alive), len(dead)


def main():
    ap = argparse.ArgumentParser(description="Miti Collector - مرحله ۱")
    ap.add_argument("--channels", default="PrivateVPNs,Outline_Vpn,VmessProtocol,V2RayConfigs",
                    help="لیست کانال‌ها با کاما جدا شده")
    ap.add_argument("--depth", type=int, default=2, help="تعداد صفحات قدیمی‌تر برای هر کانال (حالت وب)")
    ap.add_argument("--workers", type=int, default=60, help="تعداد اتصال هم‌زمان برای تست")
    ap.add_argument("--timeout", type=float, default=4.0, help="تایم‌اوت تست TCP به ثانیه")
    ap.add_argument("--output", default="output", help="پوشه خروجی")
    ap.add_argument("--mode", choices=["web", "telethon"], default="web",
                    help="web = بدون کلید (پیش‌فرض) | telethon = با API keys")
    ap.add_argument("--xray", default="", help="مسیر باینری xray برای تست کامل (اختیاری)")
    args = ap.parse_args()

    channels = [c for c in args.channels.split(",") if c.strip()]
    print(f"[*] کانال‌ها: {', '.join('@' + c for c in channels)}")
    print(f"[*] حالت: {args.mode} | عمق: {args.depth} صفحه")

    t0 = time.time()
    configs = collect_configs(channels, args.depth, args.mode)
    print(f"[*] {len(configs)} کانفیگ یکتا استخراج شد")

    if not configs:
        print("[!] هیچ کانفیگی پیدا نشد — چک کن کانال‌ها عمومی باشند (t.me/s/<name> باز شود)")
        return

    print(f"[*] شروع تست TCP با {args.workers} اتصال هم‌زمان (timeout={args.timeout}s) ...")
    latencies = test_endpoints(configs, workers=args.workers, timeout=args.timeout)
    alive_n = sum(1 for v in latencies.values() if v is not None)
    print(f"[*] {alive_n}/{len(latencies)} نقطه اتصال زنده است")

    full_results = {}
    if args.xray:
        if os.path.isfile(args.xray):
            print(f"[*] تست کامل با هسته xray: {args.xray}")
            full_results = full_test_with_xray(configs, args.xray)
        else:
            print(f"[!] فایل xray پیدا نشد: {args.xray} — فقط تست TCP انجام می‌شود")

    total, alive, dead = write_outputs(configs, latencies, full_results, args.output)
    dt = time.time() - t0
    print(f"\n=== تمام شد در {dt:.1f} ثانیه ===")
    print(f"    کل: {total} | زنده: {alive} | مرده: {dead}")
    print(f"    خروجی‌ها در پوشه: {args.output}/")
    print(f"    برای import: {args.output}/working_configs.txt را در Hiddify یا v2rayNG بده")


if __name__ == "__main__":
    main()
