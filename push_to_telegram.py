# -*- coding: utf-8 -*-
"""
ارسال یک‌باره گزارش و کانفیگ‌های زنده به تلگرام — مخصوص GitHub Actions (notify.yml)
محیط لازم:
    TELEGRAM_BOT_TOKEN - توکن ربات از @BotFather
    TELEGRAM_CHAT_ID   - شناسه چت/کانال مقصد (کانال: -100...)

تست محلی بدون ارسال:
    python push_to_telegram.py --selftest
"""
import argparse
import os

from tg_utils import build_stats_from_output, compose_message, tg_send, tg_send_document


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", default="output", help="پوشه خروجی pipeline")
    ap.add_argument("--top", type=int, default=8, help="تعداد کانفیگ برتر در پیام")
    ap.add_argument("--selftest", action="store_true", help="فقط پیام را بساز و چاپ کن (بدون ارسال)")
    a = ap.parse_args()

    stats = build_stats_from_output(a.output)
    links = stats.pop("links", [])
    head, chunks = compose_message(stats, top_links=links, top_n=a.top)

    if a.selftest:
        print("--- پیام خلاصه ---")
        print(head)
        print("--- تکه‌های لینک ---")
        for ch in chunks:
            print(ch[:400])
        return

    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not token or not chat:
        raise SystemExit("TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID ست نشده است")

    tg_send(token, chat, head)
    for ch in chunks:
        tg_send(token, chat, ch)
    fp = os.path.join(a.output, "working_configs.txt")
    if os.path.isfile(fp):
        tg_send_document(token, chat, fp,
                         caption="همه کانفیگ‌های زنده — قابل import در Hiddify / v2rayNG")
    print("[push] ارسال شد به", chat)


if __name__ == "__main__":
    main()
