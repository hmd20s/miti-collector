# گزارش جمع‌آوری و تست کانفیگ‌ها

**زمان اجرا:** 2026-12-27 12:12:44

## خلاصه

- کل کانفیگ‌های یکتا: **764**
- زنده (پورت باز و پاسخگو): **487**
- مرده/غیرقابل‌دسترس: **277**

## بر اساس پروتکل (زنده‌ها)

- `vless` : 354
- `ss` : 76
- `vmess` : 47
- `trojan` : 10

## بر اساس منبع

- @Outline_Vpn : 412
- @VmessProtocol : 235
- @V2RayConfigs : 65
- @PrivateVPNs : 52

## ۱۰ کانفیگ سریع‌تر

| پینگ(ms) | پروتکل | نام | منبع |
|---|---|---|---|
| 5 | vless | YFZ 672 @Outline_Vpn | @Outline_Vpn |
| 5 | vless | YFZ 718 @Outline_Vpn | @Outline_Vpn |
| 5 | vmess | YFZ 758 @Outline_Vpn | @Outline_Vpn |
| 5 | vmess | YFZ 399 @Outline_Vpn | @Outline_Vpn |
| 5 | vless | YFZ 410 @Outline_Vpn | @Outline_Vpn |
| 5 | vless | YFZ 458 @Outline_Vpn | @Outline_Vpn |
| 5 | vmess | YFZ 610 @Outline_Vpn | @Outline_Vpn |
| 5 | ss | ✅@vmessprotocol | @VmessProtocol |
| 5 | vless | ✅@vmessprotocol | @VmessProtocol |
| 5 | trojan | ✅@vmessprotocol | @VmessProtocol |

## نکات استفاده

- `working_configs.txt` → لیست ساده لینک‌ها (قابل import در Hiddify/v2rayNG)
- `subscription_b64.txt` → فرمت اشتراک base64
- هشدار امنیتی: کانفیگ‌های رایگان ناشناس هستند؛ برای اکانت‌های حساس استفاده نکنید.
