# گزارش جمع‌آوری و تست کانفیگ‌ها

**زمان اجرا:** 2026-12-27 23:25:49

## خلاصه

- کل کانفیگ‌های یکتا: **1260**
- زنده (پورت باز و پاسخگو): **716**
- مرده/غیرقابل‌دسترس: **544**

## بر اساس پروتکل (زنده‌ها)

- `vless` : 530
- `ss` : 111
- `vmess` : 57
- `trojan` : 18

## بر اساس منبع

- @Outline_Vpn : 740
- @VmessProtocol : 362
- @PrivateVPNs : 93
- @V2RayConfigs : 65

## ۱۰ کانفیگ سریع‌تر

| پینگ(ms) | پروتکل | نام | منبع |
|---|---|---|---|
| 8 | vless | ✅@vmessprotocol | @VmessProtocol |
| 8 | vless | ✅@vmessprotocol | @VmessProtocol |
| 9 | vless | YFZ 219 @Outline_Vpn | @Outline_Vpn |
| 9 | vless | YFZ 313 @Outline_Vpn | @Outline_Vpn |
| 9 | vless | YFZ 149 @Outline_Vpn | @Outline_Vpn |
| 9 | vless | @V2rayi_net | @V2RayConfigs |
| 10 | vless | YFZ 672 @Outline_Vpn | @Outline_Vpn |
| 10 | vless | YFZ 304 @Outline_Vpn | @Outline_Vpn |
| 10 | vless | YFZ 72 @Outline_Vpn | @Outline_Vpn |
| 10 | vless | YFZ 137 @Outline_Vpn | @Outline_Vpn |

## نکات استفاده

- `working_configs.txt` → لیست ساده لینک‌ها (قابل import در Hiddify/v2rayNG)
- `subscription_b64.txt` → فرمت اشتراک base64
- هشدار امنیتی: کانفیگ‌های رایگان ناشناس هستند؛ برای اکانت‌های حساس استفاده نکنید.
