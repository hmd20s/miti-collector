# گزارش جمع‌آوری و تست کانفیگ‌ها

**زمان اجرا:** 2026-12-27 03:53:13

## خلاصه

- کل کانفیگ‌های یکتا: **766**
- زنده (پورت باز و پاسخگو): **485**
- مرده/غیرقابل‌دسترس: **281**

## بر اساس پروتکل (زنده‌ها)

- `vless` : 351
- `ss` : 77
- `vmess` : 47
- `trojan` : 10

## بر اساس منبع

- @Outline_Vpn : 412
- @VmessProtocol : 235
- @V2RayConfigs : 65
- @PrivateVPNs : 54

## ۱۰ کانفیگ سریع‌تر

| پینگ(ms) | پروتکل | نام | منبع |
|---|---|---|---|
| 3 | vless | ✅@vmessprotocol | @VmessProtocol |
| 3 | vless | ✅@vmessprotocol | @VmessProtocol |
| 4 | trojan | ✅@vmessprotocol | @VmessProtocol |
| 4 | vless | @V2rayi_net | @V2RayConfigs |
| 4 | vless | @V2rayi_net | @V2RayConfigs |
| 4 | vless | @V2rayi_net | @V2RayConfigs |
| 4 | vless | @V2rayi_net | @V2RayConfigs |
| 4 | vless | @V2rayi_net | @V2RayConfigs |
| 4 | vless | @V2rayi_net | @V2RayConfigs |
| 4 | vless | @V2rayi_net | @V2RayConfigs |

## نکات استفاده

- `working_configs.txt` → لیست ساده لینک‌ها (قابل import در Hiddify/v2rayNG)
- `subscription_b64.txt` → فرمت اشتراک base64
- هشدار امنیتی: کانفیگ‌های رایگان ناشناس هستند؛ برای اکانت‌های حساس استفاده نکنید.
