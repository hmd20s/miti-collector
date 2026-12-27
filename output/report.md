# گزارش جمع‌آوری و تست کانفیگ‌ها

**زمان اجرا:** 2026-12-27 21:37:50

## خلاصه

- کل کانفیگ‌های یکتا: **778**
- زنده (پورت باز و پاسخگو): **488**
- مرده/غیرقابل‌دسترس: **290**

## بر اساس پروتکل (زنده‌ها)

- `vless` : 350
- `ss` : 81
- `vmess` : 47
- `trojan` : 10

## بر اساس منبع

- @Outline_Vpn : 419
- @VmessProtocol : 240
- @V2RayConfigs : 65
- @PrivateVPNs : 54

## ۱۰ کانفیگ سریع‌تر

| پینگ(ms) | پروتکل | نام | منبع |
|---|---|---|---|
| 17 | vless | ✅@vmessprotocol | @VmessProtocol |
| 17 | vless | ✅@vmessprotocol | @VmessProtocol |
| 17 | vless | - | @V2RayConfigs |
| 17 | vless | @V2rayi_net | @V2RayConfigs |
| 17 | vless | - | @V2RayConfigs |
| 17 | vless | @V2rayi_net | @V2RayConfigs |
| 17 | vless | @V2rayi_net | @V2RayConfigs |
| 17 | vless | - | @V2RayConfigs |
| 17 | vless | @V2rayi_net | @V2RayConfigs |
| 18 | vless | YFZ 672 @Outline_Vpn | @Outline_Vpn |

## نکات استفاده

- `working_configs.txt` → لیست ساده لینک‌ها (قابل import در Hiddify/v2rayNG)
- `subscription_b64.txt` → فرمت اشتراک base64
- هشدار امنیتی: کانفیگ‌های رایگان ناشناس هستند؛ برای اکانت‌های حساس استفاده نکنید.
