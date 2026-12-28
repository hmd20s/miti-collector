# -*- coding: utf-8 -*-
"""
جمع‌آوری پیام‌های کانال‌های تلگرام
- حالت وب (بدون نیاز به هیچ کلیدی): https://t.me/s/<channel> — ~۲۰ پیام آخر هر بار، با پارامتر before صفحه‌بندی می‌شود
- حالت Telethon (اختیاری): با TELEGRAM_API_ID و TELEGRAM_API_HASH کل تاریخچه را می‌خواند
- محدودسازی نرخ درخواست به تلگرام (فاصله بین درخواست‌ها + مدیریت HTTP 429)
"""
import os
import time

import requests

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}
# فاصله پیش‌فرض بین درخواست‌های متوالی به تلگرام (ثانیه) — جلوگیری از درخواست بیش‌ازحد
DEFAULT_DELAY = 1.0


def _parse_tme_page(html_text):
    """استخراج متن پیام‌ها + href لینک‌ها + شناسه پست از صفحه t.me/s

    همه پیام‌ها (متن، کپشن مدیا، پیام فورواردی) و همه لینک‌های داخل پیام
    (لینک متنی، پیش‌نمایش لینک و href دکمه‌ها/انکرها) جمع می‌شوند.
    """
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html_text, "html.parser")
    msgs = []
    for msg_div in soup.select("div.tgme_widget_message"):
        post_id = (msg_div.get("data-post") or "").strip()
        # متن پیام یا کپشن مدیا — هر دو داخل tgme_widget_message_text هستند
        text_div = msg_div.select_one("div.tgme_widget_message_text")
        text = text_div.get_text("\n") if text_div else ""
        # همه لینک‌های داخل پیام: لینک متنی، پیش‌نمایش لینک و دکمه‌ها
        hrefs = []
        for a in msg_div.select("a[href]"):
            href = (a.get("href") or "").strip()
            if href.startswith("//"):
                href = "https:" + href
            elif href.startswith("/"):
                # لینک نسبی داخلی (مثل /proxy?server=...) — کامل کن
                href = "https://t.me" + href
            if href and ("://" in href or href.startswith("tg://")):
                hrefs.append(href)
        full_text = text + "\n" + "\n".join(hrefs)
        if full_text.strip():
            msgs.append({"post_id": post_id, "text": full_text})
    return msgs


def fetch_channel_web(channel, depth=1, session=None, delay=None):
    """گرفتن پیام‌های اخیر کانال از پیش‌نمایش وب تلگرام

    depth = تعداد صفحات (هر صفحه ~۲۰ پیام)
    delay = فاصله بین درخواست‌های متوالی به تلگرام به ثانیه (پیش‌فرض ۱ ثانیه)
    """
    s = session or requests.Session()
    s.headers.update(HEADERS)
    delay = DEFAULT_DELAY if delay is None else max(0.0, float(delay))
    all_msgs = []
    before = None
    seen_ids = set()
    for page in range(max(1, depth)):
        if page and delay:
            time.sleep(delay)  # جلوگیری از درخواست بیش‌ازحد به تلگرام
        url = f"https://t.me/s/{channel}"
        try:
            params = {"before": before} if before else {}
            r = s.get(url, params=params, timeout=25)
            if r.status_code == 429:
                # تلگرام درخواست‌ها را محدود کرده — طبق هدر Retry-After صبر کن و یک‌بار دیگر امتحان کن
                retry_after = 5.0
                try:
                    retry_after = max(retry_after, float(r.headers.get("Retry-After", "5")))
                except (TypeError, ValueError):
                    pass
                print(f"  [!] {channel}: HTTP 429 — {retry_after:.0f} ثانیه صبر و تلاش مجدد ...")
                time.sleep(retry_after)
                r = s.get(url, params=params, timeout=25)
            if r.status_code != 200:
                print(f"  [!] {channel}: HTTP {r.status_code} — دریافت متوقف شد")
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
    """حالت کامل با Telethon — نیاز به متغیرهای محیطی TELEGRAM_API_ID و TELEGRAM_API_HASH

    برخلاف حالت وب، اینجا دکمه‌های inline هم خوانده می‌شوند (KeyboardButtonUrl)
    و لینک‌های داخل entities (متن‌لینک‌ها) هم اضافه می‌شوند.
    """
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
            text = msg.message or ""
            # دکمه‌های inline — URL هر دکمه مثل یک لینک به متن اضافه می‌شود
            btns = []
            rm = msg.reply_markup
            if rm is not None:
                for row in getattr(rm, "rows", None) or []:
                    for btn in getattr(row, "buttons", None) or []:
                        url = getattr(btn, "url", None)
                        if url:
                            btns.append(url)
            # لینک‌های داخل entities (متن‌لینک‌هایی که URL مخفی دارند)
            for ent in (msg.entities or []):
                url = getattr(ent, "url", None)
                if url:
                    btns.append(url)
            if btns:
                text = text + "\n" + "\n".join(btns)
            if text.strip():
                msgs.append({"post_id": f"{channel}/{msg.id}", "text": text})
    return msgs


def fetch_all_channels(channels, depth=1, mode="web", delay=None):
    """خروجی: {channel: [ {post_id, text}, ... ]} — بین کانال‌ها هم فاصله می‌گذارد"""
    delay = DEFAULT_DELAY if delay is None else max(0.0, float(delay))
    out = {}
    session = requests.Session()
    for idx, ch in enumerate(channels):
        ch = ch.strip().lstrip("@")
        if not ch:
            continue
        if idx and delay:
            time.sleep(delay)  # فاصله بین کانال‌ها
        print(f"[*] دریافت کانال @{ch} (حالت {mode}) ...")
        try:
            if mode == "telethon":
                msgs = fetch_channel_telethon(ch, limit=depth * 100)
            else:
                msgs = fetch_channel_web(ch, depth=depth, session=session, delay=delay)
            print(f"    -> {len(msgs)} پیام متنی دریافت شد")
            out[ch] = msgs
        except Exception as e:
            print(f"    [!] ناموفق: {e}")
            out[ch] = []
    return out
