# -*- coding: utf-8 -*-
"""单元测试：server.net.race_fetch 的判停规则（T28）。

用本地慢速 HTTP 服务器模拟各种源：匀速慢源、中途停顿、长停滞、涓流限速、404、快源。
背景：PJSK 原图走双源竞速，旧实现按「25s 总时长」判停——5MB 原图在慢源上下到一半
就被掐掉并报「25s 预算耗尽」。新规则看进度：只要还有源在持续推进就不放弃；
停滞 / 涓流源及时放弃，报错带上各源进度与速度。
"""
import os
import sys
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from scraper import common as _scraper_common  # noqa: E402, F401
from scraper.common import net as scraper_net  # noqa: E402
from server import net as server_net  # noqa: E402
from server.net import NotFoundError, fetch_bytes, race_fetch  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 58  # 合法 PNG 文件头

# path -> (声明的 Content-Length；None = 按实际字节数, [(发送前等待秒数, 字节数), ...])
SPECS = {
    "/fast": (None, [(0, 200_000)]),
    "/steady": (None, [(0.03, 8_000)] * 12),  # ≈266KB/s 匀速，总时长超过 budget
    "/gap": (None, [(0, 16_000), (1.0, 0), (0, 4_000), (0.15, 0), (0, 12_000)]),  # 中途停顿 1s 后恢复
    "/stall": (None, [(0, 8_000), (6.0, 0), (0, 8_000)]),  # 长停滞（超过读超时）
    "/trickle": (None, [(0.03, 1_000)] * 400),  # ≈33KB/s 涓流限速
    "/slowtail": (None, [(0, 180_000)] + [(0.05, 1_000)] * 20),  # 先快后慢的收尾尾巴
    "/slowlong": (None, [(0.02, 1_000)] * 5000),  # ≈50KB/s，永远下不完
    "/truncated": (40_000, [(0, 12_000)]),  # 连接中途断开，正文不完整
}
# 测试用判停参数：停顿 0.4s、读超时 1.5s、测速窗口 0.3s、速度下限 60KB/s
KW = dict(budget=0.4, timeout=1.5, speed_window=0.3, min_speed=60_000, max_time=30)


class _SlowHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/missing":
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if self.path == "/html":
            body = b"<html>shell</html>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        declared, spec = SPECS[self.path]
        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.send_header("Content-Length", str(declared or sum(n for _, n in spec)))
        self.end_headers()
        try:
            first = True
            for delay, n in spec:
                if delay:
                    time.sleep(delay)
                if n and first:
                    self.wfile.write(PNG + b"\x00" * (n - len(PNG)))
                    first = False
                elif n:
                    self.wfile.write(b"\x00" * n)
        except OSError:
            pass  # 客户端已放弃（判停 / 被取消），正常退出

    def log_message(self, *_args):
        pass


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    block_on_close = False  # 停滞的 handler 不阻塞测试收尾


class TestRaceFetch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = _Server(("127.0.0.1", 0), _SlowHandler)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def test_steady_source_finishes_even_when_slower_than_budget(self):
        seen = []
        data, winner = race_fetch(
            [self.base + "/steady"], progress_cb=lambda d, t, u: seen.append((d, t)), expect_image=True, **KW
        )
        self.assertEqual(len(data), 96_000)
        self.assertTrue(winner.endswith("/steady"))
        self.assertEqual(seen[-1], (96_000, 96_000))

    def test_pause_longer_than_budget_gives_up_with_progress(self):
        t0 = time.time()
        with self.assertRaises(ConnectionError) as ctx:
            race_fetch([self.base + "/gap"], **KW)
        msg = str(ctx.exception)
        self.assertIn("没有新数据", msg)
        self.assertIn("62%", msg)  # 32KB 里已收到 20KB
        self.assertIn("KB/s", msg)
        self.assertLess(time.time() - t0, 5)

    def test_truncated_body_is_rejected(self):
        with self.assertRaises(ConnectionError) as ctx:
            race_fetch([self.base + "/truncated"], expect_image=True, **KW)
        self.assertIn("下载不完整", str(ctx.exception))

    def test_stalled_source_times_out(self):
        with self.assertRaises(ConnectionError) as ctx:
            race_fetch([self.base + "/stall"], **KW)
        self.assertIn("读超时", str(ctx.exception))

    def test_trickling_source_is_abandoned_by_speed_floor(self):
        t0 = time.time()
        with self.assertRaises(ConnectionError) as ctx:
            race_fetch(
                [self.base + "/trickle"],
                budget=30, timeout=30, speed_window=0.3, min_speed=60_000, max_eta=1.0,
            )
        self.assertIn("速度过低", str(ctx.exception))
        self.assertLess(time.time() - t0, 5)  # 不必等总时长兜底

    def test_slow_tail_near_completion_is_not_abandoned(self):
        # 主源实况：越到后面越慢。收尾变慢但剩余量很小时必须放行，不能在 93% 处放弃
        data, _winner = race_fetch([self.base + "/slowtail"], expect_image=True, max_eta=2.0, **KW)
        self.assertEqual(len(data), 200_000)

    def test_hard_cap_still_applies(self):
        with self.assertRaises(ConnectionError) as ctx:
            race_fetch([self.base + "/slowlong"], budget=5, timeout=5, speed_window=0.2, min_speed=1, max_time=0.6)
        self.assertIn("仍未下完", str(ctx.exception))

    def test_fast_source_wins_and_stalled_loser_does_not_block(self):
        with mock.patch.object(server_net, "_LOSER_GRACE", 0.3):
            t0 = time.time()
            data, winner = race_fetch([self.base + "/stall", self.base + "/fast"], expect_image=True, **KW)
        self.assertEqual(len(data), 200_000)
        self.assertTrue(winner.endswith("/fast"))
        self.assertLess(time.time() - t0, 3)  # 败者还卡在 6s 停顿里，但不应拖住胜者

    def test_not_found_and_html_shell(self):
        with self.assertRaises(NotFoundError):
            race_fetch([self.base + "/missing"], **KW)
        with self.assertRaises(NotFoundError):
            race_fetch([self.base + "/html"], expect_image=True, **KW)
        # 一个源 404 不影响另一个源胜出
        data, winner = race_fetch([self.base + "/missing", self.base + "/fast"], expect_image=True, **KW)
        self.assertEqual((len(data), winner.rsplit("/", 1)[1]), (200_000, "fast"))

    def test_progress_callback_is_monotonic_across_racers(self):
        reported = []
        data, winner = race_fetch(
            [self.base + "/steady", self.base + "/fast"],
            progress_cb=lambda d, t, u: reported.append(d),
            expect_image=True,
            **KW,
        )
        self.assertEqual(len(data), 200_000)
        self.assertTrue(winner.endswith("/fast"))
        self.assertTrue(reported)
        self.assertEqual(reported, sorted(reported))  # 绝不因慢源落后回调导致进度条倒跳

    def test_fetch_bytes_rejects_truncated_body(self):
        with self.assertRaises(ConnectionError) as ctx:
            fetch_bytes(self.base + "/truncated", timeout=2, expect_image=True, proxies=(("直连", None),))
        self.assertIn("下载不完整", str(ctx.exception))

    def test_scraper_race_download_progress_and_truncation(self):
        import tempfile  # noqa: PLC0415

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            out = os.path.join(tmp, "meta.bin")
            # 匀速慢源总时长超过 budget 仍必须完整落盘
            winner_path, winner_url = scraper_net.race_download([self.base + "/steady"], out_path=out, **KW)
            self.assertTrue(winner_url.endswith("/steady"))
            self.assertEqual(os.path.getsize(winner_path), 96_000)

            # 截断正文必须被拦截
            with self.assertRaises(ConnectionError) as ctx:
                scraper_net.race_download([self.base + "/truncated"], out_path=out + ".2", **KW)
            self.assertIn("下载不完整", str(ctx.exception))

            # 快源胜出时不被卡死败者拖住
            with mock.patch.object(scraper_net, "_LOSER_GRACE", 0.3):
                t0 = time.time()
                wp, wu = scraper_net.race_download([self.base + "/stall", self.base + "/fast"], out_path=out + ".3", **KW)
                self.assertEqual(os.path.getsize(wp), 200_000)
                self.assertTrue(wu.endswith("/fast"))
                self.assertLess(time.time() - t0, 3)


if __name__ == "__main__":
    unittest.main()
