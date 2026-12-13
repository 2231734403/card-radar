# -*- coding: utf-8 -*-
"""
统一网络层（零第三方依赖）：
  - 三通路自适应回退（直连 → 127.0.0.1:7890 → 7897）+ 按域名粘性缓存可用通路
  - 多源并发竞速 race_fetch（VPN 开关自适配，按进度判停而非总时长）
  - Magic Bytes 图片验真（彻底免疫 T7 0 字节与 T21 SPA 壳假 200）
  - 轻量数据源探活 probe_url
"""
import os
import socket
import ssl
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from server.config import UA

DEFAULT_PROXIES = (
    ("直连", None),
    ("代理7890", "http://127.0.0.1:7890"),
    ("代理7897", "http://127.0.0.1:7897"),
)

_SSL_CTX = ssl.create_default_context()
_HOST_CHANNEL_LOCK = threading.Lock()
_HOST_PREFERRED = {}  # host -> (tag, proxy)

# 竞速判停参数（T28）：看「进度」而不是总时长
RACE_SPEED_WINDOW = 10.0  # 测速窗口（秒）
RACE_MIN_SPEED = 16 * 1024  # 窗口均速低于此值视为慢（字节/秒）
RACE_MAX_ETA = 120.0  # 慢源的剩余量按当前速度还要等超过这么久才放弃（秒）
RACE_MAX_TIME = 600.0  # 单源总耗时兜底（秒）
_LOSER_GRACE = 5.0  # 胜者出炉后最多再等败者这么久（秒）


class NotFoundError(Exception):
    """资源不存在（HTTP 404 或 SPA 假壳）。"""


class _RacerAbort(Exception):
    """竞速败者正常退出路径。"""


class _RacerGiveUp(Exception):
    """竞速中某个源因停滞 / 低速 / 超时被放弃。"""


def is_valid_image_bytes(data):
    """校验图片头 Magic Bytes（PNG / JPEG / WEBP / GIF），防止 SPA HTML 壳或 0 字节落盘。"""
    if not data or len(data) < 12:
        return False
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return True
    if data.startswith(b"\xff\xd8\xff"):
        return True
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return True
    if data.startswith((b"GIF87a", b"GIF89a")):
        return True
    return False


def _ordered_channels(url, proxies=None):
    channels = list(proxies if proxies is not None else DEFAULT_PROXIES)
    host = urlsplit(url).netloc
    with _HOST_CHANNEL_LOCK:
        pref = _HOST_PREFERRED.get(host)
    if pref and pref in channels:
        channels.remove(pref)
        channels.insert(0, pref)
    return host, channels


def _remember_channel(host, channel):
    with _HOST_CHANNEL_LOCK:
        _HOST_PREFERRED[host] = channel


def _build_opener(proxy, verify_ssl=True):
    ctx = _SSL_CTX if verify_ssl else ssl._create_unverified_context()
    handlers = [urllib.request.HTTPSHandler(context=ctx)]
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    return urllib.request.build_opener(*handlers)


def fetch_bytes(
    url,
    timeout=60,
    allow_html=False,
    expect_image=False,
    progress_cb=None,
    proxies=None,
    headers=None,
    verify_ssl=True,
):
    """三通路回退 GET：返回 (bytes, channel_tag)。
    404 或非预期 HTML 壳抛出 NotFoundError（expect_image/allow_html=False 时）。"""
    host, channels = _ordered_channels(url, proxies)
    req_headers = {"User-Agent": UA}
    if headers:
        req_headers.update(headers)

    last_err = None
    for tag, proxy in channels:
        opener = _build_opener(proxy, verify_ssl=verify_ssl)
        req = urllib.request.Request(url, headers=req_headers)
        try:
            with opener.open(req, timeout=timeout) as resp:
                ct = (resp.headers.get("Content-Type") or "").lower()
                total = int(resp.headers.get("Content-Length") or 0)
                if not allow_html and ct.startswith("text/html"):
                    raise NotFoundError(f"{url} -> SPA HTML 壳")
                chunks = []
                done = 0
                while True:
                    chunk = resp.read(131072)
                    if not chunk:
                        break
                    chunks.append(chunk)
                    done += len(chunk)
                    if progress_cb:
                        progress_cb(done, total, tag)
                data = b"".join(chunks)
            if total and done != total:
                raise ConnectionError(f"{url} -> 下载不完整（{done // 1024}/{total // 1024} KB）")
            if not data:
                raise ConnectionError(f"{url} -> 空响应")
            if expect_image and not is_valid_image_bytes(data):
                raise NotFoundError(f"{url} -> 非有效图片（疑似 SPA 壳或损坏）")
            _remember_channel(host, (tag, proxy))
            return data, tag
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise NotFoundError(url) from exc
            last_err = f"{tag}: HTTP {exc.code}"
        except NotFoundError:
            raise
        except Exception as exc:  # noqa: BLE001
            last_err = f"{tag}: {exc}"
        time.sleep(0.4)
    raise ConnectionError(f"{url} -> {last_err or '全部通路失败'}")


def fetch_to_file(
    url,
    dst_path,
    timeout=60,
    expect_image=True,
    progress_cb=None,
    proxies=None,
    verify_ssl=True,
):
    """三通路流式下载并原子落盘（带图片 Magic Bytes 校验）。返回 (size, tag)。"""
    data, tag = fetch_bytes(
        url,
        timeout=timeout,
        allow_html=False,
        expect_image=expect_image,
        progress_cb=progress_cb,
        proxies=proxies,
        verify_ssl=verify_ssl,
    )
    os.makedirs(os.path.dirname(os.path.abspath(dst_path)), exist_ok=True)
    tmp = f"{dst_path}.{os.getpid()}.{threading.get_ident()}.part"
    try:
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, dst_path)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
    return len(data), tag


def _abort_response(resp):
    """尽量打断另一线程阻塞在 recv() 上的败者连接，及时释放线程与句柄。"""
    try:
        fp = getattr(resp, "fp", None)
        candidates = (
            getattr(getattr(fp, "raw", None), "_sock", None),
            getattr(fp, "_sock", None),
            getattr(resp, "_sock", None),
        )
        for sock in candidates:
            if sock is not None:
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                try:
                    sock.close()
                except OSError:
                    pass
                break
    except Exception:  # noqa: BLE001
        pass
    try:
        resp.close()
    except Exception:  # noqa: BLE001
        pass


def _race_failure_text(stats):
    """把各源的失败情况拼成一句话：主机、进度、均速、原因。"""
    parts = []
    for host, done, total, elapsed, reason in stats:
        progress = f"{done * 100 // total}%" if total else f"{done // 1024}KB"
        speed = done / 1024 / elapsed if elapsed > 0 else 0.0
        parts.append(f"{host} {progress}（均速 {speed:.0f} KB/s，{reason}）")
    return "；".join(parts)


def race_fetch(
    urls,
    progress_cb=None,
    budget=25,
    timeout=30,
    expect_image=False,
    max_time=RACE_MAX_TIME,
    speed_window=RACE_SPEED_WINDOW,
    min_speed=RACE_MIN_SPEED,
    max_eta=RACE_MAX_ETA,
):
    """多源并发竞速 GET：先完成的源胜出，其余线程立即中止。

    判停看「进度」而不是总时长（T28：固定 25s 总预算会把下到一半的大文件掐掉）：
      - 连续 budget 秒没有新数据，或单次读超时 → 放弃该源；
      - 任一 speed_window 秒窗口内均速低于 min_speed，且剩余量按该速度还要等超过 max_eta 秒
        → 放弃该源（对付 2KB/s 级限速；收尾变慢的尾巴放行）；
      - 单源耗时超过 max_time 秒仍未下完 → 放弃该源（兜底）。
    只要还有一个源在持续推进就一直等。返回 (bytes, winner_url)；
    全部 404 抛 NotFoundError，其余失败抛 ConnectionError（附各源进度与速度）。"""
    result = {"data": None, "url": None, "err": None, "not_found": 0, "stats": [], "best_done": -1}
    cancel = threading.Event()
    lock = threading.Lock()
    active_resps = set()

    def _close_losers(winner_resp=None):
        with lock:
            losers = [r for r in active_resps if r is not winner_resp]
        for r in losers:
            try:
                r.close()
            except Exception:  # noqa: BLE001
                pass

    def _run_round(proxy=None):
        round_result = {"data": None, "url": None, "err": None, "not_found": 0, "stats": [], "best_done": -1}
        round_cancel = threading.Event()
        round_resps = set()

        def _close_round_losers(winner_resp=None):
            with lock:
                losers = [r for r in round_resps if r is not winner_resp]
            for r in losers:
                _abort_response(r)

        def work(url):
            host = urlsplit(url).netloc
            started = time.time()
            done = 0
            total = 0
            not_found = False
            reason = "未知错误"
            resp_ref = None
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA})
                if proxy:
                    opener = _build_opener(proxy)
                    cm = opener.open(req, timeout=timeout)
                else:
                    cm = urllib.request.urlopen(req, timeout=timeout, context=_SSL_CTX)
                with cm as resp:
                    resp_ref = resp
                    with lock:
                        if round_cancel.is_set():
                            raise _RacerAbort()
                        round_resps.add(resp)
                    ct = (resp.headers.get("Content-Type") or "").lower()
                    if expect_image and ct.startswith("text/html"):
                        not_found = True
                        raise NotFoundError("返回 HTML 壳")
                    total = int(resp.headers.get("Content-Length") or 0)
                    chunks = []
                    win_t, win_b = None, 0  # 当前测速窗口的起点与起始字节
                    last_data = time.time()
                    while True:
                        if round_cancel.is_set():
                            raise _RacerAbort()
                        chunk = resp.read1(65536)  # 有数据就返回，涓流/停滞才能被及时发现
                        now = time.time()
                        if not chunk:
                            break
                        chunks.append(chunk)
                        done += len(chunk)
                        with lock:
                            # 仅允许进度领先的源刷新回调，避免主备竞速时前端进度条来回倒跳
                            if round_result["data"] is None and progress_cb and done >= round_result["best_done"]:
                                round_result["best_done"] = done
                                progress_cb(done, total, url)
                        if total and done >= total:
                            break  # Content-Length 已收满
                        if now - last_data > budget:
                            raise _RacerGiveUp(f"{budget:g}s 没有新数据")
                        last_data = now
                        if now - started > max_time:
                            raise _RacerGiveUp(f"{max_time:g}s 仍未下完")
                        if win_t is None:
                            win_t, win_b = now, done
                        elif now - win_t >= speed_window:
                            speed = (done - win_b) / (now - win_t)
                            # 低速只有在「剩余量按当前速度还要等很久」时才算无望；收尾变慢的尾巴一律放行
                            eta = (total - done) / max(speed, 1) if total else float("inf")
                            if speed < min_speed and eta > max_eta:
                                raise _RacerGiveUp("速度过低")
                            win_t, win_b = now, done
                    if round_cancel.is_set():
                        raise _RacerAbort()
                    if total and done != total:
                        raise ConnectionError(f"下载不完整（{done // 1024}/{total // 1024} KB）")
                    data = b"".join(chunks)
                if not data or (expect_image and not is_valid_image_bytes(data)):
                    raise ConnectionError("响应无效或非图片")
                won = False
                with lock:
                    if round_result["data"] is None:
                        round_result["data"] = data
                        round_result["url"] = url
                        round_cancel.set()
                        won = True
                if won:
                    _close_round_losers(resp_ref)
            except _RacerAbort:
                return
            except _RacerGiveUp as exc:
                reason = str(exc)
            except urllib.error.HTTPError as exc:
                not_found = exc.code == 404
                reason = f"HTTP {exc.code}"
            except NotFoundError as exc:
                reason = str(exc)
            except TimeoutError:
                reason = f"{timeout:g}s 读超时"
            except Exception as exc:  # noqa: BLE001
                if round_cancel.is_set():
                    return
                reason = str(exc) or exc.__class__.__name__
            finally:
                if resp_ref is not None:
                    with lock:
                        round_resps.discard(resp_ref)
            with lock:
                if not_found:
                    round_result["not_found"] += 1
                if round_result["data"] is None:
                    round_result["stats"].append((host, done, total, time.time() - started, reason))
                    if round_result["err"] is None:
                        round_result["err"] = f"{url} -> {reason}"

        threads = [threading.Thread(target=work, args=(u,), daemon=True) for u in urls]
        for t in threads:
            t.start()
        # 没有胜者时等到全部收场；胜者出炉后最多再等败者 _LOSER_GRACE 秒（卡在停滞读上的败者不拖住任务）
        give_up_waiting_at = None
        for t in threads:
            while t.is_alive():
                with lock:
                    has_winner = round_result["data"] is not None
                if has_winner and give_up_waiting_at is None:
                    give_up_waiting_at = time.time() + _LOSER_GRACE
                if give_up_waiting_at is not None and time.time() > give_up_waiting_at:
                    break
                t.join(timeout=0.1)
        return round_result

    # 首轮走系统网络配置（直连或已开启的系统代理）
    del result, cancel, active_resps, _close_losers
    res = _run_round(proxy=None)
    # 若公网源首轮全部零字节连接失败（非 404），顺手尝试本机常用代理端口（7890 / 7897）兜底
    is_loopback = all((urlsplit(u).hostname or "") in ("127.0.0.1", "localhost", "::1") for u in urls)
    if (
        res["data"] is None
        and res["not_found"] < len(urls)
        and not is_loopback
        and all(done == 0 for _, done, _, _, _ in res["stats"])
    ):
        for _tag, pxy in DEFAULT_PROXIES:
            if not pxy:
                continue
            retry_res = _run_round(proxy=pxy)
            if retry_res["data"] is not None:
                res = retry_res
                break

    if res["data"] is None:
        if res["not_found"] == len(urls):
            raise NotFoundError(res["err"] or "全部源 404")
        raise ConnectionError(_race_failure_text(res["stats"]) or res["err"] or "全部源失败")
    return res["data"], res["url"]


def probe_url(url, timeout=6):
    """轻量探测数据源可达性（支持三通路回退）。返回 {ok, latencyMs, channel, status, error}。"""
    t0 = time.perf_counter()
    _, channels = _ordered_channels(url)
    last_err = ""
    for tag, proxy in channels:
        opener = _build_opener(proxy)
        req = urllib.request.Request(
            url,
            method="GET",
            headers={"User-Agent": UA, "Range": "bytes=0-63"},
        )
        try:
            with opener.open(req, timeout=timeout) as resp:
                resp.read(64)
                ms = int((time.perf_counter() - t0) * 1000)
                return {
                    "ok": True,
                    "latencyMs": ms,
                    "channel": tag,
                    "status": getattr(resp, "status", 200),
                    "error": "",
                }
        except urllib.error.HTTPError as exc:
            # 416 Range Not Satisfiable 等说明源站已响应在线
            if exc.code in (200, 206, 304, 405, 416):
                ms = int((time.perf_counter() - t0) * 1000)
                return {"ok": True, "latencyMs": ms, "channel": tag, "status": exc.code, "error": ""}
            last_err = f"{tag}: HTTP {exc.code}"
        except Exception as exc:  # noqa: BLE001
            last_err = f"{tag}: {exc}"
    return {
        "ok": False,
        "latencyMs": int((time.perf_counter() - t0) * 1000),
        "channel": "",
        "status": 0,
        "error": last_err or "连接失败",
    }
