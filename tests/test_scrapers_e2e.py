# -*- coding: utf-8 -*-
"""端到端冒烟测试：四大爬虫 main() 全流程离线实跑（网络打桩 + 临时数据目录）。

回归背景（2026-12-12）：v2.0.0 把 save_state 收进 scraper.common.resilience 后签名变为
(path, state)，四个爬虫的调用点仍写 save_state(state)；而既有单测只覆盖解析函数、
从不执行 main()，于是每轮抓取都在最后一步 TypeError 崩溃、state.json 永不更新，
却连续两个版本「全绿」。本文件保证 main() 级别的回归会直接变红。

每个用例断言三件事：退出码契约（0=成功 / 1=致命 / 2=部分失败）、state.json 落盘、
以及该模块最关键的产物（索引 / 缩略图 / 详情缓存 / 重试队列）。
"""
import io
import json
import logging
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from PIL import Image  # noqa: E402

from scraper import bandori_scrape, onotes_scrape, scrape, shinycolors_scrape  # noqa: E402
from scraper.common.net import NotFoundError  # noqa: E402


def _image_bytes(fmt="PNG", size=(24, 32), color=(200, 120, 60)):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, fmt)
    return buf.getvalue()


class _Capture(logging.Handler):
    """替代正式 FileHandler：既不让测试写 data/logs，也顺手收下日志文本。"""

    def __init__(self):
        super().__init__()
        self.messages = []

    def emit(self, record):
        self.messages.append(record.getMessage())


class ScraperE2EBase(unittest.TestCase):
    """把一个爬虫模块重定向到临时数据目录、静音日志；网络桩由各用例自行安装。"""

    module = None

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="radar-e2e-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.calls = []  # 所有被打桩的网络请求 URL（线程池内 append，CPython 下原子）
        self.capture = _Capture()

        log = getattr(self.module, "logger", None) or self.module.log
        old_handlers = log.handlers[:]
        log.handlers = [self.capture]
        self.addCleanup(self._restore, log, old_handlers)

        self.paths = {}
        for name in ("DB_DIR", "THUMB_DIR", "STATE_PATH", "RETRY_PATH", "ORIGINAL_DIR", "COSTUME_THUMB_DIR"):
            if hasattr(self.module, name):
                target = os.path.join(self.tmp, f"{name.lower()}.json" if name.endswith("_PATH") else name.lower())
                self.paths[name] = target
                self._stub(mock.patch.object(self.module, name, target))
        # 限速 sleep 与命令行参数都不参与被测逻辑
        self._stub(mock.patch("time.sleep", lambda _s: None))
        self._stub(mock.patch.object(sys, "argv", ["scraper.py"]))

    @staticmethod
    def _restore(log, old_handlers):
        log.handlers = old_handlers

    def _stub(self, patcher):
        patcher.start()
        self.addCleanup(patcher.stop)

    def install(self, **funcs):
        for name, func in funcs.items():
            self._stub(mock.patch.object(self.module, name, func))

    def json(self, name_or_path):
        path = self.paths.get(name_or_path, name_or_path)
        with open(path, encoding="utf-8") as f:
            return json.load(f)

    def assert_state(self, runs, result):
        st = self.json("STATE_PATH")
        self.assertEqual((st["runs"], st["last_result"]), (runs, result))
        return st


class TestPjskScraperE2E(ScraperE2EBase):
    module = scrape

    CARDS = [
        {"id": 3, "seq": 3, "characterId": 21, "prefix": "JP名丙", "cardSkillName": "JP技",
         "cardRarityType": "rarity_4", "attr": "cool", "assetbundleName": "res021_no003",
         "releaseAt": 1_700_000_000_000, "skillId": 1},
        {"id": 2, "seq": 2, "characterId": 21, "prefix": "JP名乙", "cardSkillName": "JP技",
         "cardRarityType": "rarity_2", "attr": "cute", "assetbundleName": "res021_no002",
         "releaseAt": 1_700_000_000_000, "skillId": 1},
        {"id": 1, "seq": 1, "characterId": 21, "prefix": "JP名甲", "cardSkillName": "JP技",
         "cardRarityType": "rarity_3", "attr": "happy", "assetbundleName": "res021_no001",
         "releaseAt": 9_999_999_999_999, "skillId": 1},  # 未上架：缩略图 404
    ]
    META = {
        "cards.json": CARDS,
        "skills.json": [{"id": 1, "description": "JP描"}],
        "gameCharacters.json": [{"id": 21, "characterName": "初音ミク"}],
        "gameCharacterUnits.json": [{"gameCharacterId": 21, "unit": "piapro"}],
        "moe_costume.json": {"costumes": [
            {"costumeNumber": 1, "name": "JP服", "designer": "JP设", "cardIds": [3],
             "parts": {"body": [{"assetbundleName": "body001"}]}},
        ]},
        "cardEpisodes.json": [{"id": 1}],
    }
    TRANSLATION = {
        "cards.json": {"prefix": {"JP名丙": "中文卡名丙"}, "skillName": {}},
        "skills.json": {"description": {"JP描": "中文描述"}},
        "costumes.json": {"name": {"JP服": "中文服装"}, "designer": {}},
    }

    def _install_network(self, online):
        png = _image_bytes()

        def race_download(urls, out_path, budget=25, timeout=30):
            self.calls.append(urls[0])
            if not online["on"]:
                raise ConnectionError("全部源失败")
            name = urls[0].rsplit("/", 1)[1]
            tmp = out_path + ".stub"
            with open(tmp, "wb") as f:
                f.write(json.dumps(self.META[name], ensure_ascii=False).encode("utf-8"))
            return tmp, urls[0]

        def fetch_bytes(url, timeout=30, **_kw):
            self.calls.append(url)
            name = url.rsplit("/", 1)[1]
            return json.dumps(self.TRANSLATION[name], ensure_ascii=False).encode("utf-8")

        def download_image_to(path, url, timeout=12, **_kw):
            self.calls.append(url)
            if "res021_no001" in url:  # 未上架：主备源都 404
                raise NotFoundError(url)
            with open(path, "wb") as f:
                f.write(png)
            return len(png)

        self.install(race_download=race_download, fetch_bytes=fetch_bytes, download_image_to=download_image_to)

    def test_full_run_then_incremental_then_offline_fallback(self):
        online = {"on": True}
        self._install_network(online)

        # 第 1 轮：全量首跑
        self.assertEqual(scrape.main(), 0)
        st = self.assert_state(1, "ok")
        self.assertEqual((st["counts"]["downloaded"], st["counts"]["failed"]), (3, 0))
        self.assertEqual(st["counts"]["trained_missing"], 2)  # 未上架卡的普通 + 特训各缺一张
        self.assertEqual(st["trained_missing"], [1])
        cards = self.json(os.path.join(self.paths["DB_DIR"], "index.json"))["cards"]
        self.assertEqual([c["id"] for c in cards], [3, 2, 1])
        self.assertEqual((cards[0]["prefix"], cards[0]["characterName"]), ("中文卡名丙", "初音未来"))
        self.assertEqual(cards[0]["costumes"][0]["name"], "中文服装")
        self.assertTrue(os.path.isfile(os.path.join(self.paths["DB_DIR"], "cardEpisodes.json")))
        thumbs = {os.path.basename(p) for p in os.listdir(self.paths["THUMB_DIR"])}
        self.assertEqual(thumbs, {"3_normal.webp", "3_trained.webp", "2_normal.webp"})
        items = self.json("RETRY_PATH")["items"]
        self.assertEqual(list(items), ["1:normal"])  # 特训缺图不进重试队列，由 trained_missing 承接
        self.assertEqual(items["1:normal"]["backoffDays"], 1)
        self.assertTrue(any("抓取结束" in m for m in self.capture.messages))

        # 第 2 轮：增量——零下载，且冷却期内的未上架资源不再发请求
        self.calls.clear()
        self.assertEqual(scrape.main(), 0)
        st = self.assert_state(2, "ok")
        self.assertEqual((st["counts"]["downloaded"], st["counts"]["skipped"]), (0, 5))
        self.assertEqual([u for u in self.calls if "/storage." in u.replace("//", "/")], [])
        self.assertEqual(st["trained_missing"], [1])

        # 第 3 轮：主数据源全挂——沿用本地索引，离线降级且不破坏现网数据
        online["on"] = False
        self.assertEqual(scrape.main(), 0)
        st = self.assert_state(3, "ok")
        self.assertTrue(st["counts"]["offline"])
        self.assertEqual(len(self.json(os.path.join(self.paths["DB_DIR"], "index.json"))["cards"]), 3)

    def test_cold_start_without_network_is_fatal(self):
        self._install_network({"on": False})
        self.assertEqual(scrape.main(), 1)
        self.assertFalse(os.path.exists(self.paths["STATE_PATH"]))


class TestBandoriScraperE2E(ScraperE2EBase):
    module = bandori_scrape

    CARDS = {
        "3": {"characterId": 11, "rarity": 4, "attribute": "powerful", "skillId": 1, "type": "permanent",
              "prefix": ["日3", "EN3", "繁3", "简3", "韩3"],
              "releasedAt": ["1700000000000", None, None, "1710000000000", None],
              "resourceSetName": "res011003"},
        "2": {"characterId": 11, "rarity": 2, "attribute": "cool", "skillId": 1, "type": "permanent",
              "prefix": ["日2", "EN2", "繁2", "简2", "韩2"],
              "releasedAt": ["1700000000000", None, None, None, None],
              "resourceSetName": "res011002"},
        "1": {"characterId": 11, "rarity": 4, "attribute": "happy", "skillId": 1, "type": "permanent",
              "prefix": ["日1", "EN1", "繁1", "简1", "韩1"],
              "releasedAt": ["9466886400000", None, None, None, None],
              "resourceSetName": "res011001"},  # 未上架：三区域卡面都缺失
    }
    CHARS = {"11": {"characterName": ["日", "EN", "繁", "丸山彩", "韩"], "bandId": 4, "characterType": "band"}}
    BANDS = {"4": {"bandName": ["pa1", "pa2", "pa3", "Pastel*Palettes", "pa5"]}}
    SKILLS = {"1": {"skillName": ["日技", "EN技", "繁技", "简技", "韩技"]}}

    def _install_network(self):
        png = _image_bytes()
        api = {
            bandori_scrape.API_CARDS: self.CARDS,
            bandori_scrape.API_CHARS: self.CHARS,
            bandori_scrape.API_BANDS: self.BANDS,
            bandori_scrape.API_SKILLS: self.SKILLS,
        }

        def fetch_json(url, timeout=90, **_kw):
            self.calls.append(url)
            if url in api:
                return api[url]
            cid = url.rsplit("/", 1)[1].split(".")[0]
            return {"cardId": int(cid), "stat": {"1": {"power": 100}, "50": {"power": 200}}}

        def fetch_bytes(url, timeout=60, **_kw):
            self.calls.append(url)
            if "res011001" in url:  # 每个区域都是 404
                raise NotFoundError(url)
            return png

        self.install(fetch_json=fetch_json, fetch_bytes=fetch_bytes)

    def test_full_run_then_incremental(self):
        self._install_network()

        self.assertEqual(bandori_scrape.main(), 0)
        st = self.assert_state(1, "ok")
        self.assertEqual((st["counts"]["downloaded"], st["counts"]["failed"]), (3, 0))
        self.assertEqual(st["trained_missing"], [1])
        cards = self.json(os.path.join(self.paths["DB_DIR"], "index.json"))["cards"]
        self.assertEqual([(c["id"], c["prefix"], c["unitName"]) for c in cards[:1]], [(3, "简3", "Pastel*Palettes")])
        self.assertEqual((cards[0]["releaseJp"], cards[0]["releaseCn"]), (1700000000000, 1710000000000))
        for name in ("bands.json", "skills_all.json", "card_3.json", "card_2.json", "card_1.json"):
            self.assertTrue(os.path.isfile(os.path.join(self.paths["DB_DIR"], name)), name)
        thumbs = {os.path.basename(p) for p in os.listdir(self.paths["THUMB_DIR"])}
        self.assertEqual(thumbs, {"3_normal.webp", "3_trained.webp", "2_normal.webp"})
        items = self.json("RETRY_PATH")["items"]
        self.assertEqual(list(items), ["1:normal"])
        # 缺图走 jp -> cn -> en 三区域回退后才判定
        self.assertEqual(len([u for u in self.calls if "res011001" in u]), 6)

        # 第 2 轮：详情已缓存、缺图在退避期——图床零请求
        self.calls.clear()
        self.assertEqual(bandori_scrape.main(), 0)
        st = self.assert_state(2, "ok")
        self.assertEqual((st["counts"]["downloaded"], st["counts"]["skipped"]), (0, 5))
        self.assertEqual([u for u in self.calls if "/assets/" in u], [])
        self.assertEqual(st["trained_missing"], [1])


class TestShinyColorsScraperE2E(ScraperE2EBase):
    module = shinycolors_scrape

    IDOLS = [{"idolId": 30, "idolName": "浅倉透"}]
    IDOL_INFO = {
        "idolId": 30, "idolName": "浅倉透", "unit": {"unitName": "noctchill"},
        "cardLists": [
            {"cardIndex": 500, "enzaId": "1040200010", "cardType": "P_SSR", "cardName": "【测试】浅倉透",
             "releaseDate": "2025-01-10", "cardUuid": "uuid-500"},
            {"cardIndex": 499, "enzaId": "1099900001", "cardType": "S_SSR", "cardName": "支援卡",
             "releaseDate": "2025-01-10", "cardUuid": "uuid-499"},
            {"cardIndex": 498, "enzaId": "1040200008", "cardType": "P_SSR", "cardName": "未上架",
             "releaseDate": "2027-01-10", "cardUuid": "uuid-498"},
        ],
    }

    def _install_network(self):
        jpg = _image_bytes("JPEG")
        api = {
            shinycolors_scrape.API_BASE + shinycolors_scrape.API_IDOL_LIST: self.IDOLS,
            shinycolors_scrape.API_BASE + shinycolors_scrape.API_IDOL_INFO.format(n=30): self.IDOL_INFO,
        }

        def fetch_json(url, timeout=90, **_kw):
            self.calls.append(url)
            if url in api:
                return api[url]
            self.assertIn(("pCardInfo" if "uuid-500" in url else "sCardInfo"), url)
            return {"cardIndex": 1, "cardUuid": url.rsplit("=", 1)[1]}

        def fetch_bytes(url, timeout=60, **_kw):
            self.calls.append(url)
            if "1040200008" in url:  # 未上架：普通 + 特训都 404
                raise NotFoundError(url)
            return jpg

        self.install(fetch_json=fetch_json, fetch_bytes=fetch_bytes)

    def test_full_run(self):
        self._install_network()

        self.assertEqual(shinycolors_scrape.main(), 0)
        st = self.assert_state(1, "ok")
        self.assertEqual((st["counts"]["downloaded"], st["counts"]["failed"]), (3, 0))
        self.assertEqual(st["trained_missing"], [498])
        cards = self.json(os.path.join(self.paths["DB_DIR"], "index.json"))["cards"]
        self.assertEqual([(c["id"], c["cardKind"], c["rarity"], c["spoiler"]) for c in cards],
                         [(500, "P", "SSR", False), (499, "S", "SSR", False), (498, "P", "SSR", True)])
        self.assertTrue(os.path.isfile(os.path.join(self.paths["DB_DIR"], "card_500.json")))
        thumbs = {os.path.basename(p) for p in os.listdir(self.paths["THUMB_DIR"])}
        self.assertEqual(thumbs, {"500_normal.webp", "500_trained.webp", "499_normal.webp"})
        items = self.json("RETRY_PATH")["items"]
        self.assertEqual(list(items), ["498:normal"])
        self.assertIn("fes_card/1040200010.jpg", " ".join(self.calls))  # P 卡特训 = fes_card 目录


ONOTES_CARDS_MD = """---
data_version: "2026.11.24"
---
| ID | Character | Title | Band | Rarity | Attr | Power |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 高松灯 | [迷星叫](/cards/1.md) | MyGO!!!!! | SSR | Red | 35,000 |
"""
ONOTES_SUPPORT_MD = """| ID | Character | Title | Band | Rarity | Power |
| --- | --- | --- | --- | --- | --- |
| 1 | 丰川祥子 | [纪念照](/support-cards/1.md) | Ave Mujica | 10 | 12,000 |
"""
ONOTES_CHARS_MD = """| ID | Name | Band | Part | CV | Birthday |
| --- | --- | --- | --- | --- | --- |
| 11 | [高松灯](/characters/11.md) | MyGO!!!!! | Vo. | CV. 羊宫妃那 | 11-22 |
| 12 | [丰川祥子](/characters/12.md) | Ave Mujica | Key. | CV. 相良茉优 | 01-26 |
"""
ONOTES_DETAIL_MD = """---
title: test
---
> 台词测试

| Field | Value |
| --- | --- |
| Release | 2026-11-18 15:00:00 |
| Performance | 11,500 |

### 星空之歌 (live)
| Level | Effect |
| --- | --- |
| Lv.5 | 分数提升 120% |
"""


class TestOnotesScraperE2E(ScraperE2EBase):
    module = onotes_scrape

    def _install_network(self, failing=()):
        png = _image_bytes()
        pages = {
            onotes_scrape.MD_CARDS: ONOTES_CARDS_MD,
            onotes_scrape.MD_SUPPORT: ONOTES_SUPPORT_MD,
            onotes_scrape.MD_CHARS: ONOTES_CHARS_MD,
            onotes_scrape.MD_CARD_DETAIL.format(id=1): ONOTES_DETAIL_MD,
            onotes_scrape.MD_SUPPORT_DETAIL.format(id=1): ONOTES_DETAIL_MD,
            onotes_scrape.SUPPORT_PAGE.format(id=1): '<img src="RarityIcon_EX.png" alt="特殊"><span>Purple</span>',
        }

        def fetch_bytes(url, timeout=60, **_kw):
            self.calls.append(url)
            return pages[url].encode("utf-8")

        def download_image_to(path, url, timeout=60, **_kw):
            self.calls.append(url)
            if any(flag in url for flag in failing):
                raise ConnectionError(f"{url} -> 网络中断")
            with open(path, "wb") as f:
                f.write(png)
            return len(png)

        self.install(fetch_bytes=fetch_bytes, download_image_to=download_image_to)

    def test_full_run_then_idempotent_then_partial(self):
        self._install_network()

        # 第 1 轮：全量首跑
        self.assertEqual(onotes_scrape.main(), 0)
        st = self.assert_state(1, "ok")
        self.assertEqual((st["counts"]["downloaded"], st["counts"]["details_cached"]), (2, 2))
        index = self.json(os.path.join(self.paths["DB_DIR"], "index.json"))
        card, support = index["cards"]
        self.assertEqual((card["releaseDate"] > "", card["releaseAt"] > 0, card["characterId"]), (True, True, 11))
        self.assertEqual((support["rarity"], support["attr"]), ("特殊", "Purple"))  # 支援卡内部编号 10 -> 特殊
        self.assertEqual([c["id"] for c in index["characters"]], [11, 12])
        for name in ("card_1.json", "support_1.json", "support_meta_1.json"):
            self.assertTrue(os.path.isfile(os.path.join(self.paths["DB_DIR"], name)), name)
        thumbs = {os.path.basename(p) for p in os.listdir(self.paths["THUMB_DIR"])}
        self.assertEqual(thumbs, {"1_card.webp", "1_support.webp"})

        # 第 2 轮：内容没变——缩略图与详情都只跳过不重写
        self.assertEqual(onotes_scrape.main(), 0)
        st = self.assert_state(2, "ok")
        self.assertEqual((st["counts"]["downloaded"], st["counts"]["skipped"], st["counts"]["details_cached"]),
                         (0, 2, 0))

        # 第 3 轮：一张缩略图断连——退出码 2（部分失败）并入重试队列
        os.remove(os.path.join(self.paths["THUMB_DIR"], "1_support.webp"))
        self._install_network(failing=("SupportCard",))
        self.assertEqual(onotes_scrape.main(), 2)
        st = self.assert_state(3, "partial")
        self.assertEqual(st["counts"]["failed"], 1)
        entry = self.json("RETRY_PATH")["items"]["support:1:thumb"]
        self.assertEqual((entry["kind"], entry["backoffDays"]), ("network", 1))


if __name__ == "__main__":
    unittest.main()
