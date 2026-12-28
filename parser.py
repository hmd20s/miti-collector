# -*- coding: utf-8 -*-
"""
پارس کانفیگ‌ها: استخراج لینک‌های vmess/vless/trojan/ss/hysteria/tuic/socks
و پروکسی‌های MTProto (tg://proxy و t.me/proxy) از متن پیام‌ها + دکود کردن بلاک‌های base64
"""
import base64
import json
import re
from urllib.parse import parse_qs, unquote

# اسکیم‌های کانفیگ — نسخه‌های بلندتر اول تا تشخیص قاطی نشود
SCHEMES = r"vmess|vless|trojan|hysteria2|hysteria|tuic|socks5|socks4|socks|ss"
# \b جلوی تشخیص اشتباه «ss://» داخل کلمه‌هایی مثل wireless:// یا vmess:// را می‌گیرد
LINK_RE = re.compile(rf"\b(?:{SCHEMES})://[^\s<>\"'\u200c،,()]+", re.I)
# لینک پروکسی MTProto تلگرام: tg://proxy ، t.me/proxy ، telegram.me/proxy
PROXY_LINK_RE = re.compile(
    r"(?:tg://proxy\?|(?:https?://)?(?:www\.)?(?:t\.me|telegram\.me)/proxy\?)[^\s<>\"'\u200c،,()]+",
    re.I,
)
# تشخیص لینک MTProto از اول رشته (برای پارس دقیق)
_MTPROTO_HEAD_RE = re.compile(
    r"^(?:tg://(?:proxy|socks)|(?:https?://)?(?:www\.)?(?:t\.me|telegram\.me)/proxy)",
    re.I,
)
# خط‌های بلند base64 (محتوای سابسکریپشن که کانال‌ها به‌صورت متن می‌فرستند)
B64_BLOB_RE = re.compile(r"[A-Za-z0-9+/=_\-]{80,}")
# خط‌های کوتاه‌تر base64 که پشت سر هم می‌آیند (سابسکریپشن شکسته‌شده)
B64_LINE_RE = re.compile(r"^[A-Za-z0-9+/=_\-]{24,}$")

FOLLOWED_SCHEMES = {"vmess", "vless", "trojan", "ss", "hysteria2", "hysteria", "tuic", "socks", "socks5", "socks4"}


def b64decode(s):
    """دکود base64 با تحمل کاراکترهای URL-safe، فاصله/خط جدید و پدینگ ناقص"""
    s = re.sub(r"\s+", "", s or "")
    s = s.replace("-", "+").replace("_", "/")
    s += "=" * (-len(s) % 4)
    try:
        return base64.b64decode(s).decode("utf-8", "replace")
    except Exception:
        return None


def is_mtproto_link(link):
    """تشخیص لینک پروکسی MTProto در همه قالب‌ها: tg://proxy ، tg://socks ، t.me/proxy ، telegram.me/proxy"""
    return bool(_MTPROTO_HEAD_RE.match((link or "").strip()))


def _mtproto_query_params(link):
    """پارامترهای query لینک MTProto (server ، port ، secret)"""
    try:
        q = parse_qs(link.split("?", 1)[1], keep_blank_values=True)
        server = unquote(q.get("server", [""])[0]).strip()
        port = str(q.get("port", [""])[0]).strip()
        secret = str(q.get("secret", [""])[0]).strip()
        return server, port, secret
    except Exception:
        return "", "", ""


def _parse_hostport(hp):
    """پارس host:port — با پشتیبانی درست از IPv6 داخل براکت

    نکته: براکت‌ها را قبل از بررسی حذف نمی‌کنیم؛ اول حالت [IPv6]:port را
    می‌بینیم و بعد حالت‌های دامنه/IPv4/IPv6 بدون براکت.
    """
    hp = (hp or "").strip()
    hp = hp.split("?")[0].split("/")[0]  # حذف پارامترها و مسیر
    if not hp:
        return None, None

    # حالت ۱: [IPv6] یا [IPv6]:port — براکت‌ها هنوز سر جایشان هستند
    if hp.startswith("[") and "]" in hp:
        inner, _, rest = hp[1:].partition("]")
        inner = inner.strip().strip("[]")
        port_str = rest.lstrip(":").strip()
        if port_str.isdigit():
            return inner.lower(), int(port_str)
        return inner.lower(), None  # IPv6 بدون پورت

    # حالت ۲: دامنه یا IPv4 با پورت (مثل example.com:443 یا 1.2.3.4:443)
    # و حالت IPv6 بدون براکت که پورت دارد (مثل 2001:db8::1:443)
    host, _, port_str = hp.rpartition(":")
    if port_str.isdigit() and host and not host.endswith(":"):
        return host.strip("[]").lower(), int(port_str)

    # حالت ۳: IPv6 بدون براکت و بدون پورت (مثل 2001:db8::1)
    if hp.count(":") >= 2:
        return hp.lower(), None

    return None, None


def extract_host_port(link):
    """استخراج host و port از هر نوع لینک کانفیگ"""
    # MTProto — قبل از split چون ممکن است بدون scheme باشد (t.me/proxy?...)
    if is_mtproto_link(link):
        server, port, _ = _mtproto_query_params(link)
        if server and port.isdigit():
            return server, int(port)
        return None, None

    try:
        scheme, rest = link.split("://", 1)
    except ValueError:
        return None, None
    scheme = scheme.lower()

    if scheme == "vmess":
        data = b64decode(rest.split("#")[0])
        if not data:
            return None, None
        try:
            j = json.loads(data)
            port = int(j.get("port", 0) or 0)
            add = str(j.get("add") or "").strip()
            if add and port:
                return add, port
            return None, None
        except Exception:
            return None, None

    if scheme not in FOLLOWED_SCHEMES:
        return None, None

    main = rest.split("#")[0]
    if "@" in main:
        hostport = main.rsplit("@", 1)[1]
        return _parse_hostport(hostport)
    if scheme == "ss":
        # حالت کاملاً base64-شده: ss://BASE64(method:pass@host:port)
        dec = b64decode(main)
        if dec and "@" in dec:
            hp = dec.rsplit("@", 1)[1]
            return _parse_hostport(hp)
    # فرمت‌های بدون @ مثل hysteria://host:port?auth=... یا socks://host:port
    return _parse_hostport(main)


def _get_name(link):
    """استخراج نام/تگ کانفیگ از بخش fragment یا فیلد ps"""
    if "#" in link:
        return unquote(link.split("#", 1)[1]).strip()
    try:
        scheme, rest = link.split("://", 1)
    except ValueError:
        return ""
    if scheme.lower() == "vmess":
        data = b64decode(rest.split("#")[0])
        if data:
            try:
                return str(json.loads(data).get("ps") or "")
            except Exception:
                pass
    return ""


def config_key(link):
    """کلید استاندارد یکتایی کانفیگ — مستقل از نام/تگ و قالب نوشتن

    قالب‌های مختلفِ یک کانفیگ باید به یک کلید برسند:
    - vmess با ترتیب متفاوت فیلدهای JSON
    - ss به‌صورت base64 کامل یا base64 روی بخش auth یا متنی
    - MTProto در قالب tg://proxy یا t.me/proxy با همان server/port/secret
    """
    link = (link or "").strip()

    if is_mtproto_link(link):
        server, port, secret = _mtproto_query_params(link)
        if server and port.isdigit():
            return ("mtproto", server.lower(), port, secret.lower())
        return ("mtproto-raw", link.lower())

    try:
        scheme, rest = link.split("://", 1)
    except ValueError:
        return ("?", link.lower())
    scheme = scheme.lower()
    core = rest.split("#", 1)[0].rstrip("/")

    if scheme == "vmess":
        data = b64decode(core.split("?")[0])
        if data:
            try:
                j = json.loads(data)
                add = str(j.get("add") or "").strip().lower()
                port = int(j.get("port") or 0)
                uid = str(j.get("id") or "").strip().lower()
                if add and port:
                    return ("vmess", add, str(port), uid)
            except Exception:
                pass
        return ("vmess-raw", core)

    if "@" in core:
        auth, hostport = core.rsplit("@", 1)
        if scheme == "ss":
            # ss://BASE64(method:pass)@host:port → auth را دکود کن تا با فرمت متنی یکی شود
            dec = b64decode(auth.split("?")[0])
            if dec and ":" in dec:
                auth = dec
    elif scheme == "ss":
        dec = b64decode(core)
        if dec and "@" in dec:
            auth, hostport = dec.rsplit("@", 1)
        else:
            auth, hostport = "", core
    else:
        auth, hostport = "", core

    host, port = _parse_hostport(hostport)
    if not host or port is None:
        return (scheme + "-raw", core)
    return (scheme, host, port, auth.split("?")[0])


def _iter_b64_blobs(text):
    """بلاک‌های base64 احتمالی: خط‌های بلند پیوسته + چند خط کوتاه‌تر پشت سر هم"""
    for m in B64_BLOB_RE.finditer(text):
        yield m.group(0)
    run = []
    for line in text.splitlines():
        ls = line.strip()
        if ls and B64_LINE_RE.match(ls):
            run.append(ls)
            continue
        if len(run) >= 2:
            yield "".join(run)
        run = []
    if len(run) >= 2:
        yield "".join(run)


def extract_from_text(text, source="", post_id=""):
    """استخراج همه کانفیگ‌ها از یک متن (لینک‌ها + href ها + بلاک‌های base64)"""
    found = {}

    def add(link):
        link = (link or "").strip().strip("\"'").rstrip(".,؛،;)")
        if not link or len(link) > 2000:
            return
        mtp = is_mtproto_link(link)
        if not mtp:
            try:
                sch = link.split("://", 1)[0].lower()
            except ValueError:
                return
            if sch not in FOLLOWED_SCHEMES:
                return
        key = config_key(link)
        if key[0] == "?" or key in found:
            return
        host, port = extract_host_port(link)
        if not host or not port:
            return
        scheme = "mtproto" if mtp else link.split("://", 1)[0].lower()
        found[key] = {
            "link": link,
            "scheme": scheme,
            "host": host,
            "port": port,
            "name": _get_name(link),
            "source": source,
            "post_id": post_id,
        }

    # ۱) لینک‌های مستقیم داخل متن (متن پیام، کپشن یا href دکمه‌ها)
    for m in LINK_RE.finditer(text):
        add(m.group(0))
    # ۲) لینک‌های پروکسی MTProto در همه قالب‌ها
    for m in PROXY_LINK_RE.finditer(text):
        add(m.group(0))
    # ۳) بلاک‌های base64 (محتوای اشتراک کامل — حتی اگر چند خط شکسته شده باشد)
    for blob in _iter_b64_blobs(text):
        dec = b64decode(blob)
        if dec and "://" in dec:
            for inner in LINK_RE.finditer(dec):
                add(inner.group(0))
            for inner in PROXY_LINK_RE.finditer(dec):
                add(inner.group(0))

    return list(found.values())
