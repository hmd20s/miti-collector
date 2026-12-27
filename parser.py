# -*- coding: utf-8 -*-
"""
پارس کانفیگ‌ها: استخراج لینک‌های vmess/vless/trojan/ss/hysteria/tuic/socks
و پروکسی‌های MTProto (tg://proxy و t.me/proxy) از متن پیام‌ها + دکود کردن بلاک‌های base64
"""
import base64
import json
import re
from urllib.parse import urlsplit, parse_qs, unquote

# اسکیم‌های کانفیگ که پشتیبانی می‌شوند
SCHEMES = r"vmess|vless|trojan|ss|hysteria2|hysteria|tuic|socks5|socks4|socks"
LINK_RE = re.compile(rf"(?:{SCHEMES})://[^\s<>\"'\u200c،,()]+", re.I)
# لینک پروکسی MTProto تلگرام
PROXY_LINK_RE = re.compile(r"(?:tg|https?)://proxy\?[^\s<>\"'\u200c،,)]+", re.I)
# بلاک‌های بزرگ base64 (محتوای سابسکریپشن که کانال‌ها به‌صورت متن می‌فرستند)
B64_BLOB_RE = re.compile(r"[A-Za-z0-9+/=_\-]{200,}")

FOLLOWED_SCHEMES = {"vmess", "vless", "trojan", "ss", "hysteria2", "hysteria", "tuic", "socks", "socks5", "socks4"}


def b64decode(s):
    """دکود base64 با تحمل کاراکترهای URL-safe و پدینگ ناقص"""
    s = s.strip().replace("-", "+").replace("_", "/")
    s += "=" * (-len(s) % 4)
    try:
        return base64.b64decode(s).decode("utf-8", "replace")
    except Exception:
        return None


def _parse_hostport(hp):
    """پارس host:port — با پشتیبانی از IPv6 داخل براکت"""
    hp = hp.strip().strip("[]").strip()
    # حذف پارامترهای plugin یا مسیر
    hp = hp.split("?")[0].split("/")[0]
    if hp.startswith("[") and "]" in hp:  # [v6]:port
        host, _, rest = hp[1:].partition("]")
        port = rest.lstrip(":")
    else:
        host, _, port = hp.rpartition(":")
    try:
        return host.strip("[]"), int(port)
    except Exception:
        return None, None


def extract_host_port(link):
    """استخراج host و port از هر نوع لینک کانفیگ"""
    try:
        scheme, rest = link.split("://", 1)
    except ValueError:
        return None, None
    scheme = scheme.lower()

    # MTProto proxy
    if scheme == "tg" or "proxy?" in link.lower()[:40]:
        try:
            q = parse_qs(link.split("?", 1)[1])
            return unquote(q["server"][0]), int(q["port"][0])
        except Exception:
            return None, None

    if scheme == "vmess":
        data = b64decode(rest.split("#")[0])
        if not data:
            return None, None
        try:
            j = json.loads(data)
            return str(j.get("add")), int(j.get("port", 0) or 0)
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
    return None, None


def _get_name(link):
    """استخراج نام/تگ کانفیگ از بخش fragment یا فیلد ps"""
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
    if "#" in rest:
        return unquote(rest.split("#", 1)[1]).strip()
    return ""


def config_key(link):
    """کلید یکتا برای حذف تکراری‌ها — مستقل از نام/تگ"""
    try:
        scheme, rest = link.split("://", 1)
    except ValueError:
        return ("?", link)
    scheme = scheme.lower()
    core = rest.split("#")[0]

    if scheme == "vmess":
        data = b64decode(core)
        if data:
            try:
                j = json.loads(data)
                return ("vmess", j.get("add"), j.get("port"), j.get("id"))
            except Exception:
                pass
        return ("vmess-raw", core)

    if scheme == "tg" or "proxy?" in link.lower()[:40]:
        try:
            q = parse_qs(link.split("?", 1)[1])
            return ("mtproto", unquote(q["server"][0]), q["port"][0], q.get("secret", [""])[0])
        except Exception:
            return ("mtproto-raw", core)

    if "@" in core:
        auth, hostport = core.rsplit("@", 1)
    elif scheme == "ss":
        dec = b64decode(core)
        if dec and "@" in dec:
            auth, hostport = dec.rsplit("@", 1)
        else:
            auth, hostport = "", core
    else:
        auth, hostport = "", core
    host, port = _parse_hostport(hostport)
    return (scheme, host, port, auth.split("?")[0])


def extract_from_text(text, source="", post_id=""):
    """استخراج همه کانفیگ‌ها از یک متن (لینک‌ها + href ها + بلاک base64)"""
    found = {}

    def add(link):
        link = link.strip().rstrip(".,؛")
        if len(link) > 2000:
            return
        key = config_key(link)
        if key[0] == "?" or key in found:
            return
        host, port = extract_host_port(link)
        if not host or not port:
            return
        scheme = "mtproto" if ("proxy?" in link.lower()[:40]) else link.split("://", 1)[0].lower()
        found[key] = {
            "link": link,
            "scheme": scheme,
            "host": host,
            "port": port,
            "name": _get_name(link),
            "source": source,
            "post_id": post_id,
        }

    # ۱) لینک‌های مستقیم داخل متن
    for m in LINK_RE.finditer(text):
        add(m.group(0))
    # ۲) لینک‌های پروکسی MTProto
    for m in PROXY_LINK_RE.finditer(text):
        add(m.group(0))
    # ۳) بلاک‌های base64 (محتوای اشتراک کامل)
    for m in B64_BLOB_RE.finditer(text):
        dec = b64decode(m.group(0))
        if dec and "://" in dec:
            for inner in LINK_RE.finditer(dec):
                add(inner.group(0))
            for inner in PROXY_LINK_RE.finditer(dec):
                add(inner.group(0))

    return list(found.values())
