# -*- coding: utf-8 -*-
"""
جمع‌آوری پیام‌های کانال‌های تلگرام
- حالت وب (بدون نیاز به هیچ کلیدی): https://t.me/s/<channel> — ~۲۰ پیام آخر هر بار، با پارامتر before صفحه‌بندی می‌شود
- حالت Telethon (اختیاری): با TELEGRAM_API_ID و TELEGRAM_API_HASH کل تاریخچه را می‌خواند
"""
import os
import requests

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}


def _parse_tme_page(html_text):
    """استخراج متن پیام‌ها + href لینک‌ها + شناسه پست از صفحه t.me/s"""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html_text, "html.parser")
    msgs = []
    for msg_div in soup.select("div.tgme_widget_message"):
        post_id = (msg_div.get("data-post") or "").strip()
        text_div = msg_div.select_one("div.tgme_widget_message_text")
        if not text_div:
            continue
        text = text_div.get_text("\n")
        # لینک‌های دکمه/انکر (مثلاً دکمه Connect که خود URL در متنش نیست)
        hrefs = []
        for a in msg_div.select("a[href]"):
            href = a.get("href") or ""
            if href.startswith("//"):
                href = "https:" + href
            if href and ("://" in href or href.startswith("tg://")):
                hrefs.append(href)
        full_text = text + "\n" + "\n".join(hrefs)
        msgs.append({"post_id": post_id, "text": full_text})
    return msgs


def fetch_channel_web(channel, depth=1, session=None):
    """گرفتن پیام‌های اخیر کانال از پیش‌نمایش وب تلگرام — depth = تعداد صفحات"""
    s = session or requests.Session()
    s.headers.update(HEADERS)
    all_msgs = []
    before = None
    seen_ids = set()
    for page in range(max(1, depth)):
        try:
            params = {"before": before} if before else {}
            r = s.get(f"https://t.me/s/{channel}", params=params, timeout=25)
            if r.status_code != 200:
                break
            msgs = _parse_tme_page(r.text)
        except Exception as e:
            print(f"  [!] خطا در دریافت {channel}: {e}")
            break
        new = [m for m in msgs if m["post_id"] and m["post_id"] not in seen_ids]
        if not new:
            break
        for m in new:
            seen_ids.add(m["post_id"])
            all_msgs.append(m)
        # صفحه بعدی: قدیمی‌ترین شناسه این صفحه
        nums = []
        for m in new:
            try:
                nums.append(int(m["post_id"].split("/")[-1]))
            except ValueError:
                pass
        if not nums:
            break
        before = min(nums)
    return all_msgs


def fetch_channel_telethon(channel, limit=500):
    """حالت کامل با Telethon — نیاز به متغیرهای محیطی TELEGRAM_API_ID و TELEGRAM_API_HASH"""
    api_id = os.environ.get("TELEGRAM_API_ID")
    api_hash = os.environ.get("TELEGRAM_API_HASH")
    if not api_id or not api_hash:
        raise RuntimeError(
            "برای حالت Telethon باید متغیرهای محیطی TELEGRAM_API_ID و TELEGRAM_API_HASH ست شوند "
            "(از my.telegram.org بگیر). یا بدون کلید ادامه بده — حالت وب خودکار کار می‌کند."
        )
    from telethon.sync import TelegramClient

    msgs = []
    with TelegramClient("collector_session", int(api_id), api_hash) as client:
        for msg in client.iter_messages(channel, limit=limit):
            if not msg.message:
                continue
            text = msg.message
            for ent_link in (msg.reply_markup and [] or []):
                pass  # دکمه‌های inline در حالت Telethon لازم نیست؛ متن کافی است
            msgs.append({"post_id": f"{channel}/{msg.id}", "text": text})
    return msgs


def fetch_all_channels(channels, depth=1, mode="web"):
    """خروجی: {channel: [ {post_id, text}, ... ]}"""
    out = {}
    session = requests.Session()
    for ch in channels:
        ch = ch.strip().lstrip("@")
        if not ch:
            continue
        print(f"[*] دریافت کانال @{ch} (حالت {mode}) ...")
        try:
            if mode == "telethon":
                msgs = fetch_channel_telethon(ch, limit=depth * 100)
            else:
                msgs = fetch_channel_web(ch, depth=depth, session=session)
            print(f"    -> {len(msgs)} پیام متنی دریافت شد")
            out[ch] = msgs
        except Exception as e:
            print(f"    [!] ناموفق: {e}")
            out[ch] = []
    return out
