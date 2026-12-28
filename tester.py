# -*- coding: utf-8 -*-
"""
تست کانفیگ‌ها:
۱) تست TCP: آیا host:port باز و پاسخگو است؟ (فیلتر اولیه سریع)
۲) تست کامل (پیش‌فرض با --xray auto): کانفیگ را روی هسته xray بالا می‌آورد
   و از داخل تونل به https://www.gstatic.com/generate_204 درخواست می‌زند.
"""
import base64
import json
import os
import socket
import subprocess
import tempfile
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from itertools import cycle
from urllib.parse import urlsplit, parse_qs, unquote

import requests

from parser import b64decode

CHECK_URL = "https://www.gstatic.com/generate_204"
SOCKS_PORT = 10801
# نسخهٔ xray روی آخرین پایدار v25 قفل شده — از v26 به بعد فرمت قدیمی outbound
# (settings.vnext برای vmess و servers برای trojan/ss) حذف شده و کد ما با همان می‌سازد
XRAY_VERSION = "v25.12.8"
XRAY_RELEASE_URL = f"https://github.com/XTLS/Xray-core/releases/download/{XRAY_VERSION}/Xray-linux-64.zip"


def tcp_ping(host, port, timeout=4.0):
    """میلی‌ثانیه تا اتصال TCP موفق؛ ناموفق = None"""
    start = time.time()
    try:
        s = socket.create_connection((host, int(port)), timeout=timeout)
        s.close()
        return int((time.time() - start) * 1000)
    except Exception:
        return None


def _endpoint_key(cfg):
    return (cfg["host"], int(cfg["port"]))


def test_endpoints(configs, workers=60, timeout=4.0, attempts=2):
    """تست TCP برای endpoint های یکتا — خروجی: {(host,port): latency_ms یا None}"""
    endpoints = list({_endpoint_key(c) for c in configs})

    def _try(ep):
        best = None
        for _ in range(max(1, attempts)):
            ms = tcp_ping(ep[0], ep[1], timeout)
            if ms is not None and (best is None or ms < best):
                best = ms
        return ep, best

    results = {}
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        futs = [ex.submit(_try, ep) for ep in endpoints]
        done = 0
        for f in as_completed(futs):
            ep, ms = f.result()
            results[ep] = ms
            done += 1
            if done % 25 == 0 or done == len(futs):
                print(f"    تست {done}/{len(futs)} نقطه اتصال ...")
    return results


# ---------------------------------------------------------------------------
#  تست کامل با هسته xray (پیش‌فرض فعال با فلگ --xray auto)
# ---------------------------------------------------------------------------

def ensure_xray(spec="auto", out_dir="output"):
    """مسیر باینری xray را پیدا یا دانلود می‌کند. خروجی: مسیر یا None
    spec:
      - "auto" → جستجو در PATH/پوشه پروژه، در نبود دانلود از ریلیز رسمی به /tmp
      - "off"  → غیرفعال
      - هر مسیر دیگر → همان مسیر استفاده می‌شود
    """
    if not spec or spec == "off":
        return None
    if spec != "auto":
        return spec if os.path.isfile(spec) else None

    candidates = [os.environ.get("XRAY_BIN"), os.path.abspath("xray"),
                  os.path.join(out_dir, "xray")]
    for c in candidates:
        if c and os.path.isfile(c):
            return os.path.abspath(c)

    # دانلود از ریلیز رسمی Xray-core (زیپ شامل خود باینری + geoip.dat/geosite.dat)
    dest_dir = os.path.join(tempfile.gettempdir(), "miti-xray")
    bin_path = os.path.join(dest_dir, "xray")
    if os.path.isfile(bin_path):
        return bin_path
    try:
        os.makedirs(dest_dir, exist_ok=True)
        zip_path = os.path.join(dest_dir, "xray.zip")
        print("[*] دانلود خودکار هسته Xray از ریلیز رسمی ...")
        with requests.get(XRAY_RELEASE_URL, stream=True, timeout=120) as r:
            r.raise_for_status()
            with open(zip_path, "wb") as f:
                for chunk in r.iter_content(1 << 16):
                    f.write(chunk)
        with zipfile.ZipFile(zip_path) as z:
            for member in ("xray", "geoip.dat", "geosite.dat"):
                try:
                    with z.open(member) as src, open(os.path.join(dest_dir, member), "wb") as dst:
                        dst.write(src.read())
                except KeyError:
                    pass
        os.chmod(bin_path, 0o755)
        os.remove(zip_path)
        return bin_path
    except Exception as e:
        print(f"[!] دانلود xray ناموفق بود — فقط تست TCP انجام می‌شود ({type(e).__name__}: {e})")
        return None


def _build_xray_outbound(link, socks_port):
    """ساخت outbound برای vmess/vless/trojan/ss از روی لینک"""
    scheme, rest = link.split("://", 1)

    if scheme == "vmess":
        j = json.loads(b64decode(rest.split("#")[0]))
        transport = j.get("net", "tcp")
        stream = {"network": transport, "security": j.get("tls", "none")}
        if stream["security"] == "tls":
            stream["tlsSettings"] = {"serverName": j.get("sni") or j.get("host", ""), "allowInsecure": True}
        if transport == "ws":
            stream["wsSettings"] = {"path": j.get("path", "/"), "headers": {"Host": j.get("host", "")}}
        elif transport == "grpc":
            stream["grpcSettings"] = {"serviceName": j.get("path", "")}
        return {
            "tag": "out", "protocol": "vmess", "mux": {"enabled": False},
            "settings": {"vnext": [{"address": j["add"], "port": int(j["port"]),
                                    "users": [{"id": j["id"], "security": j.get("scy", "auto")}]}]},
            "streamSettings": stream,
        }

    u = urlsplit(link)
    q = parse_qs(u.query)
    g = lambda k, d="": unquote(q.get(k, [d])[0])
    port = u.port
    addr = u.hostname
    uid = unquote(u.username or "")

    if scheme == "vless":
        stream = {"network": g("type", "tcp"), "security": g("security", "none")}
        if stream["security"] == "tls":
            stream["tlsSettings"] = {"serverName": g("sni") or addr or g("host"), "allowInsecure": True,
                                     "fingerprint": g("fp", "chrome"), "alpn": g("alpn")}
        elif stream["security"] == "reality":
            stream["realitySettings"] = {"serverName": g("sni") or addr, "fingerprint": g("fp", "chrome"),
                                         "publicKey": g("pbk"), "shortId": g("sid"), "spiderX": g("spx")}
        if g("type") == "ws":
            stream["wsSettings"] = {"path": g("path", "/"), "headers": {"Host": g("host")}}
        elif g("type") == "grpc":
            stream["grpcSettings"] = {"serviceName": g("serviceName", g("path"))}
        return {
            "tag": "out", "protocol": "vless",
            "settings": {"vnext": [{"address": addr, "port": port,
                                    "users": [{"id": uid, "encryption": "none", "flow": g("flow")}]}]},
            "streamSettings": stream,
        }

    if scheme == "trojan":
        stream = {"network": g("type", "tcp"), "security": g("security", "tls")}
        if stream["security"] == "tls":
            stream["tlsSettings"] = {"serverName": g("sni") or addr, "allowInsecure": True}
        if g("type") == "ws":
            stream["wsSettings"] = {"path": g("path", "/"), "headers": {"Host": g("host")}}
        return {
            "tag": "out", "protocol": "trojan",
            "settings": {"servers": [{"address": addr, "port": port, "password": uid}]},
            "streamSettings": stream,
        }

    if scheme == "ss":
        main = rest.split("#")[0]
        if "@" in main:
            userinfo, hostport = main.rsplit("@", 1)
            if ":" not in userinfo:
                userinfo = b64decode(userinfo) or userinfo
            method, pwd = userinfo.split(":", 1)
            addr, port = hostport.split("?")[0].rsplit(":", 1)
        else:
            dec = b64decode(main)
            userinfo, hostport = dec.rsplit("@", 1)
            method, pwd = userinfo.split(":", 1)
            addr, port = hostport.split("?")[0].rsplit(":", 1)
        return {
            "tag": "out", "protocol": "shadowsocks",
            "settings": {"servers": [{"address": addr, "port": int(port), "method": method, "password": pwd}]},
            "streamSettings": {"network": "tcp", "security": "none"},
        }

    raise ValueError(f"تست کامل برای {scheme} پشتیبانی نمی‌شود")


def _xray_full_test(link, xray_bin, timeout=12, socks_port=SOCKS_PORT):
    """کانفیگ را روی xray بالا می‌آورد و از داخل تونل generate_204 می‌گیرد. خروجی: ms یا None
    socks_port برای هر thread یکتا است تا تست موازی تداخل نکند."""
    try:
        outbound = _build_xray_outbound(link, socks_port)
    except Exception:
        return None
    conf = {
        "log": {"loglevel": "warning"},
        "inbounds": [{"tag": "in", "listen": "127.0.0.1", "port": socks_port, "protocol": "socks",
                      "settings": {"udp": False}}],
        "outbounds": [outbound, {"tag": "direct", "protocol": "freedom"}],
        "routing": {"rules": [{"type": "field", "ip": ["geoip:private"], "outboundTag": "direct"}]},
    }
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(conf, f)
        conf_path = f.name
    proc = None
    try:
        env = dict(os.environ, XRAY_LOCATION_ASSET=os.path.dirname(os.path.abspath(xray_bin)))
        proc = subprocess.Popen([xray_bin, "run", "-c", conf_path],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
        time.sleep(1.2)
        start = time.time()
        r = subprocess.run(
            ["curl", "--socks5-hostname", f"127.0.0.1:{socks_port}", "-m", str(timeout - 3),
             "-s", "-o", "/dev/null", "-w", "%{http_code}", CHECK_URL],
            capture_output=True, text=True, timeout=timeout)
        code = (r.stdout or "").strip()
        if code == "204":
            return int((time.time() - start) * 1000)
        return None
    except Exception:
        return None
    finally:
        if proc:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except Exception:
                proc.kill()
        try:
            os.unlink(conf_path)
        except Exception:
            pass


def full_test_with_xray(configs, xray_bin, workers=6, timeout=15):
    """تست کامل پروتکلی روی کانفیگ‌ها — هر thread روی پورت SOCKS جداگانه"""
    testable = [c for c in configs if c["scheme"] in ("vmess", "vless", "trojan", "ss")]
    results = {}
    ports = cycle(range(SOCKS_PORT, SOCKS_PORT + max(1, workers)))
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        futs = {ex.submit(_xray_full_test, c["link"], xray_bin, timeout, next(ports)): c for c in testable}
        done = 0
        for f in as_completed(futs):
            c = futs[f]
            results[c["link"]] = f.result()
            done += 1
            if done % 10 == 0 or done == len(futs):
                ok = sum(1 for v in results.values() if v)
                print(f"    تست کامل {done}/{len(futs)} کانفیگ — پاس‌شده: {ok} ...")
    return results
