# -*- coding: utf-8 -*-
"""端到端 HTTP 测试：拉起临时端口隔离服务器，真发 HTTP 请求验证 v2 + v1 API、缓存治理、收藏持久化与 ZIP 导出。"""
import io
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from PIL import Image  # noqa: E402

from server.config import SERVER_VERSION, atomic_write_json  # noqa: E402
from server.server import create_server  # noqa: E402


def _write_img(path, fmt="PNG", size=(64, 64)):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.new("RGB", size, (100, 180, 240)).save(path, fmt)


class TestApiE2E(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = os.path.join(self.tmp.name, "data")
        self.dl_dir = os.path.join(self.tmp.name, "downloads")
        os.environ["CARD_RADAR_DOWNLOADS"] = self.dl_dir

        self.httpd = create_server("127.0.0.1", 0, data_dir=self.data_dir)
        self.port = self.httpd.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"
        self._seed_fixture()

        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.httpd.ctx.jobs.shutdown(wait=True)
        os.environ.pop("CARD_RADAR_DOWNLOADS", None)
        self.tmp.cleanup()

    def _seed_fixture(self):
        reg = self.httpd.ctx.registry
        # PJSK
        pjsk = reg.require("pjsk")
        atomic_write_json(pjsk.index_path, {
            "updatedAt": 1700000000000,
            "cards": [{
                "id": 1, "seq": 1, "prefix": "测试卡", "characterId": 21,
                "characterName": "初音未来", "characterFullName": "初音未来",
                "unitName": "虚拟歌手", "attr": "cool", "rarity": 4,
                "rarityType": "rarity_4", "trainable": True, "assetbundleName": "res021_no001",
            }],
        })
        atomic_write_json(os.path.join(pjsk.db_dir, "skills.json"), [])
        atomic_write_json(os.path.join(pjsk.db_dir, "gameCharacters.json"), [{"id": 21, "birthday": "8/31"}])
        atomic_write_json(os.path.join(pjsk.db_dir, "cardEpisodes.json"), [])
        _write_img(os.path.join(pjsk.thumb_dir, "1_normal.webp"), "WEBP")
        _write_img(pjsk.original_path(1, "normal"), "PNG")

        # Bandori
        bd = reg.require("bandori")
        atomic_write_json(bd.index_path, {
            "updatedAt": 1700000000000,
            "cards": [{
                "id": 5, "prefix": "邦多利卡", "characterName": "户山香澄",
                "unitName": "Poppin'Party", "attr": "powerful", "rarity": 4, "trainable": True,
                "releaseJp": 1700000000000, "releaseCn": 0, "assetbundleName": "res001001",
            }],
        })
        atomic_write_json(os.path.join(bd.db_dir, "card_5.json"), {"prefix": ["JP", "", "", "邦多利卡", ""]})
        _write_img(bd.original_path(5, "normal"), "PNG")

        # Our Notes（重叠 ID #1 角色卡 + 支援卡）
        on = reg.require("onotes")
        atomic_write_json(on.index_path, {
            "updatedAt": 1700000000000,
            "characters": [{"id": 1, "name": "高松灯"}],
            "cards": [
                {"id": 1, "cardKind": "card", "prefix": "角色卡1", "characterName": "高松灯", "unitName": "MyGO!!!!!", "rarity": "SSR", "attr": "Red"},
                {"id": 1, "cardKind": "support", "prefix": "支援卡1", "characterName": "丰川祥子", "unitName": "Ave Mujica", "rarity": "特殊", "attr": "Blue"},
            ],
        })
        atomic_write_json(os.path.join(on.db_dir, "card_1.json"), {"fields": {}, "flavor": "台词1", "skills": []})
        atomic_write_json(os.path.join(on.db_dir, "support_1.json"), {"fields": {}, "flavor": "支援2", "skills": []})

    def _req(self, method, path, body=None, headers=None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        hdrs = dict(headers or {})
        if data is not None:
            hdrs["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base + path, data=data, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, dict(resp.headers), resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, dict(exc.headers), exc.read()

    def test_health_and_etag_index(self):
        code, _, raw = self._req("GET", "/api/v2/health")
        self.assertEqual(code, 200)
        h = json.loads(raw)
        self.assertEqual(h["version"], SERVER_VERSION)
        self.assertEqual(h["totalCards"], 4)

        code1, hdrs1, body1 = self._req("GET", "/api/v2/modules/pjsk/index")
        self.assertEqual(code1, 200)
        etag = hdrs1.get("ETag")
        self.assertTrue(etag)
        # PJSK #1 预置了缩略图 -> hasThumb 必为 True；Bandori #5 未预置缩略图 -> hasThumb 必为 False
        self.assertTrue(json.loads(body1)["cards"][0]["hasThumb"])
        code_bd, _, body_bd = self._req("GET", "/api/v2/modules/bandori/index")
        self.assertEqual(code_bd, 200)
        self.assertFalse(json.loads(body_bd)["cards"][0]["hasThumb"])
        code2, _, _ = self._req("GET", "/api/v2/modules/pjsk/index", headers={"If-None-Match": etag})
        self.assertEqual(code2, 304)

    def test_onotes_composite_detail_endpoint(self):
        c1, _, r1 = self._req("GET", "/api/v2/modules/onotes/cards/card/1")
        c2, _, r2 = self._req("GET", "/api/v2/modules/onotes/cards/support/1")
        self.assertEqual(c1, 200)
        self.assertEqual(c2, 200)
        self.assertEqual(json.loads(r1)["flavor"], "台词1")
        self.assertEqual(json.loads(r2)["flavor"], "支援2")

    def test_multi_module_cache_stats_and_selective_clear(self):
        code, _, raw = self._req("GET", "/api/v2/cache")
        self.assertEqual(code, 200)
        st = json.loads(raw)
        self.assertEqual(st["count"], 2)  # pjsk + bandori

        # 仅清除 bandori 缓存，pjsk 必须完好保留
        code2, _, raw2 = self._req("DELETE", "/api/v2/cache?mod=bandori")
        self.assertEqual(code2, 200)
        self.assertEqual(json.loads(raw2)["removed"], 1)

        _, _, raw3 = self._req("GET", "/api/v2/cache")
        self.assertEqual(json.loads(raw3)["count"], 1)

    def test_user_data_roundtrip(self):
        payload = {"favorites": {"pjsk:card:1": {"mod": "pjsk", "id": 1, "kind": "card", "group": "精选"}}, "groups": ["精选", "壁纸"]}
        c_put, _, _ = self._req("PUT", "/api/v2/user-data", body=payload)
        self.assertEqual(c_put, 200)
        c_get, _, raw = self._req("GET", "/api/v2/user-data")
        self.assertEqual(c_get, 200)
        self.assertIn("pjsk:card:1", json.loads(raw)["favorites"])

    def test_v1_superres_no_query_string_and_zip_export(self):
        # 回归：无 ?query 的 v1 POST superres 不得 500 IndexError（预置 4k 缓存避免测试调用真实 GPU exe）
        pjsk = self.httpd.ctx.registry.require("pjsk")
        _write_img(pjsk.original_path(1, "normal", tier="4k"), "PNG")
        c, _, raw = self._req("POST", "/api/superres/1/normal")
        self.assertEqual(c, 200)
        self.assertTrue(json.loads(raw)["ok"])

        # ZIP 打包导出
        zc, zhdrs, zbytes = self._req(
            "POST",
            "/api/v2/export/zip",
            body={"items": [{"mod": "pjsk", "cardId": 1, "kind": "normal"}], "groupBy": "rarity", "fetchMissing": False},
        )
        self.assertEqual(zc, 200)
        self.assertEqual(zhdrs.get("Content-Type"), "application/zip")
        with zipfile.ZipFile(io.BytesIO(zbytes)) as zf:
            self.assertEqual(len(zf.namelist()), 1)

    def test_path_traversal_blocked(self):
        code, _, _ = self._req("GET", "/../../VERSION")
        self.assertEqual(code, 404)

    def test_security_blocks_dns_rebinding_and_csrf(self):
        # 1. DNS Rebinding：非法 Host 头直接 403
        c_host, _, _ = self._req("GET", "/api/v2/health", headers={"Host": "evil.example.com:8819"})
        self.assertEqual(c_host, 403)

        # 2. 跨站 CSRF：写操作携带跨站 Origin / Origin: null / Sec-Fetch-Site: cross-site 均拦截
        c_csrf1, _, _ = self._req("POST", "/api/v2/jobs/clear", headers={"Origin": "https://evil.example"})
        self.assertEqual(c_csrf1, 403)
        c_csrf2, _, _ = self._req("DELETE", "/api/v2/cache?mod=pjsk", headers={"Origin": "null"})
        self.assertEqual(c_csrf2, 403)
        c_csrf3, _, _ = self._req("POST", "/api/v2/jobs/clear", headers={"Sec-Fetch-Site": "cross-site"})
        self.assertEqual(c_csrf3, 403)

        # 3. 合法本机同源写操作放行
        c_ok, _, _ = self._req(
            "POST",
            "/api/v2/jobs/clear",
            headers={"Origin": f"http://127.0.0.1:{self.port}", "Sec-Fetch-Site": "same-origin"},
        )
        self.assertEqual(c_ok, 200)

    def test_sync_status_and_validation(self):
        c_all, _, raw = self._req("GET", "/api/v2/sync/status")
        self.assertEqual(c_all, 200)
        st = json.loads(raw)
        self.assertEqual(set(st["modules"].keys()), {"pjsk", "bandori", "shinycolors", "onotes"})
        self.assertFalse(st["anyRunning"])

        # 别名 sc 自动解析为 shinycolors
        c_sc, _, raw_sc = self._req("GET", "/api/v2/sync/status?mod=sc")
        self.assertEqual(c_sc, 200)
        self.assertEqual(json.loads(raw_sc)["mod"], "shinycolors")

        # 缺 mod / 未知 mod 正确报错
        c_bad, _, _ = self._req("POST", "/api/v2/sync/run", body={})
        self.assertEqual(c_bad, 400)
        c_unk, _, _ = self._req("POST", "/api/v2/sync/run", body={"mod": "unknown_game"})
        self.assertEqual(c_unk, 404)


if __name__ == "__main__":
    unittest.main()
