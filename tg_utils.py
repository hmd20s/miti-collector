# -*- coding: utf-8 -*-
"""
ابزارهای مشترک تلگرام: ساخت پیام گزارش و ارسال
- توسط bot.py (ربات تعاملی) و push_to_telegram.py (حالت GitHub Actions) استفاده می‌شود
- بدون وابستگی اضافه؛ فقط requests
"""
import html
import os
import re
import time
from collections import Counter

import requests

TG_API = "https://api.telegram.org/bot{token}/{method}"
MAX_MSG = 3800  # حد مجاز پیام تلگرام 4096 است؛ حاشیه امن می‌گذاریم


def tg_call(token, method, **data):
    r = requests.post(TG_API.format(token=token, method=method), json=data, timeout=60)
    j = r.json()
    if not j.get("ok"):
        raise RuntimeError(f"Telegram API {method}: {j.get('description')}")
    return j["result"]


def tg_send(token, chat_id, text, parse_mode="HTML"):
    return tg_call(token, "sendMessage", chat_id=chat_id, text=text,
                   parse_mode=parse_mode, disable_web_page_preview=True)


def tg_send_document(token, chat_id, path, caption=""):
    with open(path, "rb") as f:
        r = requests.post(
            TG_API.format(token=token, method="sendDocument"),
            data={"chat_id": chat_id, "caption": caption[:1000]},
            files={"document": f}, timeout=180)
    j = r.json()
    if not j.get("ok"):
        raise RuntimeError(f"Telegram API sendDocument: {j.get('description')}")
    return j["result"]


def _chunk_text(lines, max_chars=MAX_MSG):
    """شکستن خطوط به تکه‌های کمتر از max_chars"""
    chunks, cur = [], ""
    for ln in lines:
        if len(cur) + len(ln) + 1 > max_chars and cur:
            chunks.append(cur)
            cur = ""
        cur += ln + "\n"
    if cur.strip():
        chunks.append(cur)
    return chunks


def build_stats(configs_alive, total_count):
    """ساخت آمار از لیست کانفیگ‌های زنده"""
    return {
        "time": time.strftime("%Y-%m-%d %H:%M"),
        "total": total_count,
        "alive": len(configs_alive),
        "per_scheme": dict(Counter(c["scheme"] for c in configs_alive)),
        "sources": dict(Counter(c.get("source", "-") for c in configs_alive)),
    }


def build_stats_from_output(output_dir):
    """ساخت آمار فقط از روی فایل‌های خروجی (برای GitHub Actions بدون اجرای دوباره pipeline)"""
    import glob
    alive_links = []
    path = f"{output_dir.rstrip('/')}/working_configs.txt"
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            alive_links = [ln.strip() for ln in f if ln.strip()]
    per_scheme = {}
    for fp in glob.glob(f"{output_dir.rstrip('/')}/working_*.txt"):
        sch = os.path.basename(fp)[len("working_"):-len(".txt")]
        if sch == "configs":
            continue
        with open(fp, encoding="utf-8") as f:
            per_scheme[sch] = sum(1 for ln in f if ln.strip())
    total = None
    rep = f"{output_dir.rstrip('/')}/report.md"
    if os.path.exists(rep):
        with open(rep, encoding="utf-8") as f:
            m = re.search(r"کل کانفیگ‌های یکتا: \*\*(\d+)\*\*", f.read())
            if m:
                total = int(m.group(1))
    return {
        "time": time.strftime("%Y-%m-%d %H:%M"),
        "total": total or len(alive_links),
        "alive": len(alive_links),
        "per_scheme": per_scheme,
        "sources": {},
        "links": alive_links,
    }


def compose_message(stats, top_links=None, top_n=8):
    """
    پیام گزارش به فرمت HTML تلگرام؛ اگر طولانی شد، لیست تکه‌تکه برمی‌گردد.
    خروجی: (پیام خلاصه, [تکه‌های لینک‌ها])
    """
    sch = " | ".join(f"{k}: {v}" for k, v in stats.get("per_scheme", {}).items()) or "-"
    src = " | ".join(f"{k}: {v}" for k, v in stats.get("sources", {}).items())
    head = [
        "<b>گزارش جدید کانفیگ‌های رایگان</b>",
        f"زمان: {stats.get('time', '-')}",
        f"زنده: {stats.get('alive', 0)} از {stats.get('total', '?')}",
        f"پروتکل‌ها: {sch}",
    ]
    if src:
        head.append(f"منابع: {src}")
    head_text = "\n".join(head)

    links = top_links if top_links is not None else stats.get("links", [])[:top_n]
    link_lines = [f"<code>{html.escape(l)}</code>" for l in links[:top_n]]
    chunks = _chunk_text(link_lines)
    return head_text, chunks


HELP_TEXT = (
    "<b>Miti Collector Bot</b>\n"
    "جمع‌آوری و تست خودکار کانفیگ‌های رایگان از کانال‌های تلگرام\n\n"
    "/latest - دریافت تازه‌ترین کانفیگ‌های زنده (مرتب بر اساس پینگ)\n"
    "/stats - آمار آخرین اجرا\n"
    "/stop - لغو دریافت گزارش‌های دوره‌ای\n"
    "/start - فعال‌سازی دوباره گزارش‌های دوره‌ای\n\n"
    "هشدار: کانفیگ‌های رایگان ناشناس هستند؛ برای اکانت‌های حساس استفاده نکن."
)
