# -*- coding: utf-8 -*-
"""HTTP 工具：安全路径拼接、查询参数与请求体解析、ETag 与统一响应封装。"""
import hashlib
import json
import mimetypes
import os
from urllib.parse import parse_qs, quote, urlsplit

# 补充标准库在部分 Windows 注册表下可能缺失的 MIME 类型
mimetypes.add_type("application/javascript; charset=utf-8", ".js")
mimetypes.add_type("application/javascript; charset=utf-8", ".mjs")
mimetypes.add_type("text/css; charset=utf-8", ".css")
mimetypes.add_type("image/webp", ".webp")
mimetypes.add_type("application/manifest+json; charset=utf-8", ".webmanifest")

_LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def _extract_host_name(host_header):
    """解析 Host 头中的纯主机名（兼容 IPv6 方括号与 :port）。"""
    raw = (host_header or "").strip().lower()
    if not raw:
        return ""
    if raw.startswith("["):
        end = raw.find("]")
        return raw[1:end] if end > 0 else ""
    return raw.split(":", 1)[0]


def check_local_request_security(handler, method):
    """纯本地服务安全护栏（DNS Rebinding + 跨站 CSRF 防护）：
    1. 校验 Host 头，仅放行本机回环主机（127.0.0.1 / localhost / [::1]）；
    2. 对写操作（POST/PUT/DELETE）拦截跨站 Sec-Fetch-Site 与非同源 Origin。
    无 Origin 的本地脚本/curl/自动化测试保持兼容。返回 (allowed: bool, reason: str)。"""
    host_hdr = handler.headers.get("Host") or ""
    host_name = _extract_host_name(host_hdr)
    if host_hdr and host_name not in _LOCAL_HOSTS:
        return False, f"拒绝非本机 Host 请求：{host_hdr}"

    if method in ("POST", "PUT", "DELETE"):
        sec_site = (handler.headers.get("Sec-Fetch-Site") or "").strip().lower()
        if sec_site == "cross-site":
            return False, "拒绝跨站写请求（CSRF 防护）"

        origin = (handler.headers.get("Origin") or "").strip()
        if origin:
            if origin.lower() == "null":
                return False, "拒绝匿名来源（Origin: null）写请求"
            parsed = urlsplit(origin)
            orig_host = (parsed.hostname or "").lower()
            if parsed.scheme not in ("http", "https") or orig_host not in _LOCAL_HOSTS:
                return False, f"拒绝非本机来源写请求：{origin}"
            # 若双方都显式带端口，端口必须一致（防止本机其它端口上的不可信服务跨端口调用）
            srv_port = getattr(getattr(handler, "server", None), "server_port", None)
            orig_port = parsed.port or (443 if parsed.scheme == "https" else 80)
            if srv_port and orig_port != srv_port:
                return False, f"拒绝跨端口来源写请求：{origin}"

    return True, ""


def safe_join(base, sub):
    """防目录穿越：拼接后的绝对路径必须严格位于 base 内部。"""
    rel = (sub or "").lstrip("/\\")
    base_abs = os.path.abspath(base)
    full = os.path.abspath(os.path.join(base_abs, rel))
    if full == base_abs or not full.startswith(base_abs + os.sep):
        return None
    return full


def split_path_query(raw_path):
    """安全拆分 path 与 query dict（彻底避免缺少 '?' 时 split IndexError）。"""
    parsed = urlsplit(raw_path or "/")
    return parsed.path, parse_qs(parsed.query, keep_blank_values=False)


def query_first(qs, key, default=""):
    vals = qs.get(key)
    if vals and vals[0] is not None:
        return vals[0]
    return default


def read_json_body(handler, max_bytes=2 * 1024 * 1024):
    """读取 POST/PUT JSON 请求体；空请求体返回 {}。"""
    length_raw = handler.headers.get("Content-Length")
    if not length_raw:
        return {}
    try:
        length = int(length_raw)
    except ValueError as exc:
        raise ValueError("无效的 Content-Length") from exc
    if length <= 0:
        return {}
    if length > max_bytes:
        raise ValueError(f"请求体过大（上限 {max_bytes} 字节）")
    raw = handler.rfile.read(length)
    if not raw.strip():
        return {}
    try:
        return json.loads(raw.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"JSON 解析失败：{exc}") from exc


def file_etag(path):
    st = os.stat(path)
    raw = f"{st.st_mtime_ns}:{st.st_size}".encode("ascii")
    return '"' + hashlib.sha1(raw).hexdigest()[:16] + '"'


def send_json(handler, code, payload, cache_control="no-store", etag=None):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    if etag and handler.headers.get("If-None-Match") == etag:
        handler.send_response(304)
        handler.send_header("ETag", etag)
        handler.send_header("Cache-Control", cache_control)
        handler.end_headers()
        return
    handler.send_response(code)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", cache_control)
    if etag:
        handler.send_header("ETag", etag)
    handler.end_headers()
    handler.wfile.write(body)


def send_file(handler, path, ctype=None, cache_control=None):
    try:
        etag = file_etag(path)
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        send_json(handler, 404, {"error": "文件不存在"})
        return

    ext = os.path.splitext(path)[1].lower()
    if cache_control is None:
        if ext in (".html", ".js", ".css", ".mjs", ".vbs", ".json"):
            cache_control = "no-cache"
        else:
            cache_control = "public, max-age=600"

    if handler.headers.get("If-None-Match") == etag:
        handler.send_response(304)
        handler.send_header("ETag", etag)
        handler.send_header("Cache-Control", cache_control)
        handler.end_headers()
        return

    if ctype is None:
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        if ext == ".json":
            ctype = "application/json; charset=utf-8"
        elif ext == ".html":
            ctype = "text/html; charset=utf-8"

    handler.send_response(200)
    handler.send_header("Content-Type", ctype)
    handler.send_header("Content-Length", str(len(data)))
    handler.send_header("Cache-Control", cache_control)
    handler.send_header("ETag", etag)
    handler.end_headers()
    handler.wfile.write(data)


def send_attachment_bytes(handler, data, filename, ascii_name, ctype="application/octet-stream"):
    handler.send_response(200)
    handler.send_header("Content-Type", ctype)
    handler.send_header("Content-Length", str(len(data)))
    handler.send_header("Cache-Control", "no-store")
    handler.send_header(
        "Content-Disposition",
        f'attachment; filename="{ascii_name}"; filename*=UTF-8\'\'{quote(filename)}',
    )
    handler.end_headers()
    handler.wfile.write(data)


def send_attachment_file(handler, path, filename, ascii_name, ctype="application/octet-stream", chunk_size=262144):
    """分块流式发送大附件文件，避免将数百 MB 的 ZIP 全量载入内存。"""
    size = os.path.getsize(path)
    handler.send_response(200)
    handler.send_header("Content-Type", ctype)
    handler.send_header("Content-Length", str(size))
    handler.send_header("Cache-Control", "no-store")
    handler.send_header(
        "Content-Disposition",
        f'attachment; filename="{ascii_name}"; filename*=UTF-8\'\'{quote(filename)}',
    )
    handler.end_headers()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            handler.wfile.write(chunk)
