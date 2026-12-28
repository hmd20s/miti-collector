# -*- coding: utf-8 -*-
"""
منابع اشتراک آماده در گیت‌هاب (مورد ۲)
علاوه بر کانال‌های تلگرام، فایل‌های سابسکریپشن عمومی پروژه‌های معروف گیت‌هاب هم
جمع‌آوری می‌شوند. هر URL که به فایل متنیِ لینک‌های کانفیگ (خام یا base64) اشاره
کند قابل افزودن است.

برای افزودن منبع جدید:
  1) موقت: python main.py --gh-sources "https://.../file1.txt,https://.../file2.txt"
  2) دائمی: آیتمی به DEFAULT_GH_SOURCES اضافه کن (اسم کوتاه + آدرس raw).
شرط منبع خوب: به‌روز بودن (چند روز آخر push شده) و حجم معقول (< چند مگابایت).
"""
import requests

from parser import b64decode, extract_from_text

DEFAULT_GH_SOURCES = [
    {
        "name": "gh:ALIILAPRO",
        "url": "https://raw.githubusercontent.com/ALIILAPRO/v2rayNG-Config/main/server.txt",
    },
    {
        "name": "gh:mahdibland",
        "url": "https://raw.githubusercontent.com/mahdibland/V2RayAggregator/master/sub/sub_merge.txt",
    },
    {
        "name": "gh:NoMoreWalls",
        "url": "https://raw.githubusercontent.com/peasoft/NoMoreWalls/master/list.txt",
    },
]

_B64_ALPHABET = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=-_")


def _whole_file_b64(text):
    """اگر کل فایل base64 خالص بود (مثل list.txt در NoMoreWalls) دکود کن"""
    stripped = "".join(text.split())
    if len(stripped) < 200 or not set(stripped) <= _B64_ALPHABET:
        return None
    dec = b64decode(stripped)
    return dec if dec and "://" in dec else None


def _parse_sources(spec):
    """spec رشته با کاما (فقط URL) یا لیست dict → لیست استاندارد"""
    if isinstance(spec, str):
        return [{"name": f"gh:{i + 1}", "url": u.strip()}
                for i, u in enumerate(spec.split(",")) if u.strip()]
    return spec


def fetch_gh_sources(sources=None, timeout=25, session=None):
    """دریافت همه منابع گیت‌هاب و استخراج کانفیگ‌ها (تکراری‌ها بعداً در merge حذف می‌شوند)"""
    srcs = _parse_sources(sources) if sources else DEFAULT_GH_SOURCES
    s = session or requests.Session()
    s.headers.setdefault("User-Agent", "miti-collector")
    configs = []
    for src in srcs:
        url, name = src["url"], src.get("name", "gh")
        try:
            r = s.get(url, timeout=timeout)
            if r.status_code != 200:
                print(f"    [gh] {name}: HTTP {r.status_code} — رد شد")
                continue
            text = r.text
            texts = [text]
            dec = _whole_file_b64(text)
            if dec:
                texts.insert(0, dec)
            added = 0
            for t in texts:
                for cfg in extract_from_text(t, source=name, post_id=0):
                    configs.append(cfg)
                    added += 1
            print(f"    [gh] {name}: {added} کانفیگ")
        except Exception as e:
            print(f"    [gh] {name}: خطا — {type(e).__name__}: {e}")
    return configs


if __name__ == "__main__":
    # تست سریع: python github_sources.py
    cfgs = fetch_gh_sources()
    from collections import Counter

    print(f"\nجمع: {len(cfgs)} | بر اساس منبع: {dict(Counter(c['source'] for c in cfgs))}")
    print("بر اساس پروتکل:", dict(Counter(c["scheme"] for c in cfgs)))
