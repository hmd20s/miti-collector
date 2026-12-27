# Miti Collector — مرحله ۱ و ۲

جمع‌آوری خودکار کانفیگ‌های رایگان (vmess / vless / trojan / ss / hysteria / MTProto) از کانال‌های تلگرام، حذف تکراری‌ها، تست زنده‌بودن، تولید خروجی اشتراک و پوش تلگرام.

## نحوه کار

1. پیام‌های اخیر کانال‌ها را از پیش‌نمایش وب تلگرام (`t.me/s/<channel>`) می‌خواند — **بدون نیاز به هیچ API key**.
2. از متن + لینک‌های دکمه‌ها + بلاک‌های base64، همه لینک‌های کانفیگ را استخراج و dedupe می‌کند.
3. برای هر نقطه اتصال تست TCP می‌زند (پورت باز و پاسخگو؟) و بر اساس پینگ مرتب می‌کند.
4. خروجی‌ها:
   - `output/working_configs.txt` — لینک‌های زنده مرتب‌شده بر اساس پینگ (قابل import مستقیم)
   - `output/subscription_b64.txt` — فرمت اشتراک base64 (برای لینک سابسکریپشن)
   - `output/working_<protocol>.txt` — جداگانه برای هر پروتکل
   - `output/report.md` — گزارش کامل

## اجرا

```bash
pip install -r requirements.txt
python main.py --depth 2
```

کانال‌های پیش‌فرض (تست‌شده و تأییدشده):

| کانال | وضعیت |
|---|---|
| `@Outline_Vpn` | عالی — کانفیگ خام زیاد (vless/vmess/ss) |
| `@VmessProtocol` | عالی — عمدتاً vless |
| `@V2RayConfigs` | خوب — vless/ss |
| `@PrivateVPNs` | خوب — کانفیگ خام |
| `@mitivpn` | نامناسب برای اسکرپ — کانفیگ خام نمی‌دهد، همه‌چیز داخل اپ «نپستر» خودش است |

برای پیدا کردن کانال‌های جدید قبل از افزودن، اول با اسکنر چک کن:

```bash
python scan_channels.py --channels "<کاملا با کاما>" --depth 1
```

پارامترها:

| پارامتر | پیش‌فرض | توضیح |
|---|---|---|
| `--channels` | سه کانال | لیست کانال‌ها با کاما |
| `--depth` | 2 | چند صفحه قدیمی‌تر از هر کانال خوانده شود (هر صفحه ~۲۰ پیام) |
| `--workers` | 60 | اتصال هم‌زمان برای تست |
| `--timeout` | 4 | تایم‌اوت تست TCP |
| `--mode` | web | `web` بدون کلید / `telethon` با API key برای تاریخچه کامل |
| `--xray` | — | مسیر باینری xray برای تست کامل پروتکلی (نه فقط TCP) |
| `--output` | output | پوشه خروجی |

## حالت Telethon (تاریخچه عمیق‌تر)

از [my.telegram.org](https://my.telegram.org) یک API ID و API HASH بگیر و:

```bash
export TELEGRAM_API_ID=12345
export TELEGRAM_API_HASH=xxxxxxxx
python main.py --mode telethon --depth 5
```

## تست کامل با هسته Xray (اختیاری، دقیق‌تر)

تست TCP فقط می‌گوید پورت باز است؛ برای مطمئن شدن از اینکه کانفیگ «واقعاً» اینترنت باز می‌کند:

```bash
# دانلود xray-core از github.com/XTLS/Xray-core/releases
./xray -version
python main.py --xray /path/to/xray
```

## انتشار به‌صورت لینک اشتراک (مثل پروژه‌های معروف)

1. این پوشه را در یک ریپوی GitHub عمومی بگذار.
2. وارکفلو `.github/workflows/update.yml` هر ۲ ساعت خودش اجرا می‌شود، کانفیگ‌ها را جمع و تست و commit می‌کند.
3. لینک اشتراک تو این می‌شود:

```
https://raw.githubusercontent.com/<USER>/<REPO>/main/output/working_configs.txt
```

4. همین لینک را در Hiddify → Add Subscription وارد کن. تمام — از این به بعد خودکار به‌روز می‌شود.

## مرحله ۲: پوش تلگرام

دو راه داری — هر دو با یک توکن ربات که از [@BotFather](https://t.me/BotFather) می‌گیری:

### راه اول: بدون هیچ سروری (پیشنهادی) — فقط GitHub Actions

1. توکن ربات را بگیر: `/newbot` در @BotFather → توکنی مثل `123456:ABC-DEF...`
2. شناسه چت مقصد را بگیر: به [@userinfobot](https://t.me/userinfobot) پیام بده (برای کانال، عدد `-100...` آن را لازم داری و ربات باید ادمین کانال باشد).
3. در ریپو: Settings > Secrets and variables > Actions و دو Secret اضافه کن:
   - `TELEGRAM_BOT_TOKEN` = توکن ربات
   - `TELEGRAM_CHAT_ID` = شناسه چت یا کانال
4. تمام — وارکفلو `notify.yml` هر ۶ ساعت کانفیگ‌ها را جمع و تست می‌کند و خلاصه + ۸ کانفیگ برتر + فایل کامل را به تلگرامت می‌فرستد.

تست محلی این مسیر بدون ارسال واقعی:

```bash
python push_to_telegram.py --selftest
```

### راه دوم: ربات تعاملی روی سیستم خودت یا VPS

```bash
export BOT_TOKEN=123456:ABC...
python bot.py
```

ربات این دستورات را دارد:

| دستور | کار |
|---|---|
| `/start` | فعال‌سازی گزارش دوره‌ای برای تو |
| `/latest` | دریافت فوری کانفیگ‌های زنده (مرتب بر اساس پینگ) |
| `/stats` | آمار آخرین اجرا |
| `/stop` | لغو گزارش دوره‌ای |

پوش همزمان در کانال خودت:

```bash
export TELEGRAM_CHANNEL_ID=-1001234567890   # ربات باید ادمین کانال باشد
export INTERVAL_HOURS=6
python bot.py
```

نکته: `bot.py` باید روی سیستمی که روشن می‌ماند اجرا شود (VPS یا سیستم خانگی)؛ اگر سرور نداری، راه اول کافی است.

## هشدارها

- **امنیت:** سرورهای رایگان ناشناس‌اند؛ ممکن است ترافیک را لاگ کنند. برای اکانت‌های حساس استفاده نکن.
- **عمر کانفیگ‌ها کوتاه است**؛ اجرای دوره‌ای (GitHub Actions) ضروری است.
- گوگل‌پلی اپ‌های فیلترشکن را حذف می‌کند؛ انتشار از طریق GitHub انجام شود.
