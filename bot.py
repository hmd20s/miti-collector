# -*- coding: utf-8 -*-
"""
Miti Collector Bot — مرحله ۲
ربات تلگرام که به‌صورت دوره‌ای کانفیگ‌ها را جمع، تست و برترین‌ها را برای اعضا پوش می‌کند.

اجرا روی سیستم خودت یا VPS:
    export BOT_TOKEN=123:ABC...        (از @BotFather)
    python bot.py

اختیاری:
    export TELEGRAM_CHANNEL_ID=-1001234567890   (پوش همزمان در کانال؛ ربات باید ادمین کانال باشد)
    export INTERVAL_HOURS=6
    export CHANNELS=PrivateVPNs,Outline_Vpn,VmessProtocol,V2RayConfigs

دستورات ربات:
    /start  فعال‌سازی گزارش دوره‌ای
    /stop   لغو گزارش دوره‌ای
    /latest دریافت فوری تازه‌ترین کانفیگ‌های زنده
    /stats  آمار آخرین اجرا
"""
import json
import os
import time
import traceback

import requests

from main import collect_configs, write_outputs
from tester import test_endpoints
from tg_utils import HELP_TEXT, compose_message, tg_call, tg_send, tg_send_document

DATA_DIR = "bot_data"
SUBS_FILE = os.path.join(DATA_DIR, "subscribers.json")
TG_API = "https://api.telegram.org/bot{token}/{method}"

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
CHANNEL_ID = os.environ.get("TELEGRAM_CHANNEL_ID", "")
INTERVAL_HOURS = float(os.environ.get("INTERVAL_HOURS", "6"))
CHANNELS = os.environ.get("CHANNELS", "PrivateVPNs,Outline_Vpn,VmessProtocol,V2RayConfigs").split(",")
DEPTH = int(os.environ.get("DEPTH", "3"))
MIN_GAP_FOR_LATEST = 600  # بین دو اجرای دستی /latest حداقل ۱۰ دقیقه فاصله


# ---------------- ذخیره اعضا ----------------

def load_subscribers():
    try:
        with open(SUBS_FILE, encoding="utf-8") as f:
            return set(json.load(f))
    except Exception:
        return set()


def save_subscribers(subs):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(SUBS_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(subs), f)


# ---------------- اجرای pipeline ----------------

def run_pipeline(channels, depth=3, workers=80):
    """کل چرخه: جمع‌آوری، تست، نوشتن خروجی‌ها. خروجی: (stats, alive_sorted, output_dir)"""
    configs = collect_configs(channels, depth=depth, mode="web")
    print(f"[pipeline] {len(configs)} کانفیگ یکتا")
    latencies = test_endpoints(configs, workers=workers, timeout=4.0)
    out_dir = "output"
    total, alive_n, dead_n = write_outputs(configs, latencies, {}, out_dir)

    alive = []
    for c in configs:
        ms = latencies.get((c["host"], int(c["port"])))
        if ms is not None:
            alive.append(dict(c, tcp_ms=ms))
    alive.sort(key=lambda c: c["tcp_ms"])

    from tg_utils import build_stats
    stats = build_stats(alive, total)
    stats["sources"] = {}
    from collections import Counter
    stats["sources"] = dict(Counter(c.get("source", "-") for c in configs))
    print(f"[pipeline] زنده: {alive_n} از {total}")
    return stats, alive, out_dir


def send_report(token, chat_id, stats, alive, out_dir, with_file=True):
    head, chunks = compose_message(stats, top_n=8)
    tg_send(token, chat_id, head)
    for ch in chunks:
        tg_send(token, chat_id, ch)
    if with_file:
        fp = os.path.join(out_dir, "working_configs.txt")
        if os.path.isfile(fp):
            tg_send_document(token, chat_id, fp,
                             caption="همه کانفیگ‌های زنده — قابل import در Hiddify / v2rayNG")


# ---------------- ربات ----------------

class MitiBot:
    def __init__(self, token):
        self.token = token
        self.offset = 0
        self.subs = load_subscribers()
        self.last_stats = None
        self.last_alive = []
        self.last_out_dir = "output"
        self.last_run_ts = 0
        self.next_run = time.time() + 60  # اولین پوش خودکار: یک دقیقه بعد از استارت

    # --- ارسال به همه ---
    def broadcast(self, stats, alive, out_dir):
        targets = set(self.subs)
        if CHANNEL_ID:
            targets.add(CHANNEL_ID)
        for chat in targets:
            try:
                send_report(self.token, chat, stats, alive, out_dir)
            except Exception as e:
                print(f"[broadcast] خطا برای {chat}: {e}")

    # --- pipeline با کش ---
    def ensure_fresh(self, force=False):
        if force or self.last_stats is None or time.time() - self.last_run_ts > MIN_GAP_FOR_LATEST:
            stats, alive, out_dir = run_pipeline(CHANNELS, depth=DEPTH)
            self.last_stats, self.last_alive, self.last_out_dir = stats, alive, out_dir
            self.last_run_ts = time.time()
        return self.last_stats, self.last_alive, self.last_out_dir

    # --- دستورات ---
    def cmd(self, chat_id, text):
        t = text.strip()
        low = t.lower().split("@")[0]
        if low == "/start":
            self.subs.add(chat_id)
            save_subscribers(self.subs)
            tg_send(self.token, chat_id, HELP_TEXT)
        elif low == "/stop":
            self.subs.discard(chat_id)
            save_subscribers(self.subs)
            tg_send(self.token, chat_id, "گزارش‌های دوره‌ای برای شما لغو شد. با /start دوباره فعال کن.")
        elif low == "/latest":
            tg_send(self.token, chat_id, "در حال جمع‌آوری و تست کانفیگ‌ها ... (حدود ۳۰ تا ۶۰ ثانیه)")
            try:
                stats, alive, out_dir = self.ensure_fresh()
                send_report(self.token, chat_id, stats, alive, out_dir)
            except Exception as e:
                tg_send(self.token, chat_id, f"خطا در اجرا: {e}")
        elif low == "/stats":
            if self.last_stats:
                head, _ = compose_message(self.last_stats, top_n=0)
                tg_send(self.token, chat_id, head)
            else:
                tg_send(self.token, chat_id, "هنوز اجرایی ثبت نشده. با /latest درخواست کن.")
        elif low in ("/help", "help"):
            tg_send(self.token, chat_id, HELP_TEXT)

    # --- حلقه اصلی ---
    def loop(self):
        print("[bot] استارت شد. اعضا:", len(self.subs))
        while True:
            # پوش دوره‌ای
            if time.time() >= self.next_run:
                try:
                    stats, alive, out_dir = self.ensure_fresh(force=(self.last_stats is None))
                    print("[bot] پوش دوره‌ای ...")
                    self.broadcast(stats, alive, out_dir)
                except Exception:
                    traceback.print_exc()
                self.next_run = time.time() + INTERVAL_HOURS * 3600

            # خواندن آپدیت‌ها
            try:
                res = tg_call(self.token, "getUpdates", offset=self.offset, timeout=25)
                for u in res:
                    self.offset = u["update_id"] + 1
                    msg = u.get("message") or u.get("edited_message") or {}
                    chat_id = msg.get("chat", {}).get("id")
                    text = msg.get("text", "")
                    if chat_id and text:
                        self.cmd(chat_id, text)
            except requests.exceptions.Timeout:
                pass
            except Exception as e:
                print("[bot] خطا در polling:", e)
                time.sleep(5)


if __name__ == "__main__":
    if not BOT_TOKEN:
        raise SystemExit("BOT_TOKEN ست نشده. از @BotFather توکن بگیر و: export BOT_TOKEN=... && python bot.py")
    MitiBot(BOT_TOKEN).loop()
