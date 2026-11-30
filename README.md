# 卡牌雷达 · Card Radar v2.1.1

多游戏二次元卡面图鉴的纯本地镜像站：把四款音乐/偶像游戏的公开数据库同步到本地，提供画廊级图鉴浏览、批量原图下载、ZIP 收藏包打包导出、GPU 串行保护的 Real-ESRGAN AI 超分与交互画质对比。

严守**零第三方 Python 依赖**（标准库 + Pillow）、**零前端框架/零构建**（原生 ES Module SPA + PWA 离线缓存）、**纯本地运行**（`127.0.0.1:8819`）与**高清素材按需抓取**原则。

## 界面预览（v2.1.1 光影策展画廊）

| PJSK 卡面画廊（浅色画廊 · 碧青水蓝） | Our Notes 卡面画廊（浅色画廊 · 静谧星紫） |
|---|---|
| ![PJSK 卡面画廊首页](docs/screenshot-pjsk.png) | ![Our Notes 卡面画廊首页](docs/screenshot-onotes.png) |

| 邦多利卡面图鉴（深色暗室 · 跃动玫红） | 编辑式设置与缓存管理（浅色画廊） |
|---|---|
| ![邦多利深色暗室图鉴与筛选栏](docs/screenshot-bandori-dark.png) | ![编辑式设置与缓存管理页](docs/screenshot-settings.png) |

## 支持的游戏

| 模块 | 数据来源 | 同步计划 | 特点 |
|---|---|---|---|
| PJSK 卡面 | [pjsk.moe](https://pjsk.moe)（JP 服） | 每两周 · 周一 09:00 | 主备源竞速、中文翻译覆盖层、3D 服装预览、PNG 无损原档 |
| 邦多利卡面 | [bestdori.com](https://bestdori.com) | 每两周 · 周一 09:20 | 日服/国服双服上线时间、`jp→cn→en` 三区回退（含 B 站服特有卡）、多语言技能 |
| Our Notes 卡面 | [bdon.moe](https://bdon.moe)（Moenotes） | 每两周 · 周一 10:00 | 角色卡 + 支援卡 `(kind, id)` 复合键双图鉴、1440×1920 高清原图、官方属性/稀有度图标 |
| 闪彩卡面 | [shinycolors.moe](https://shinycolors.moe) + gameo 2× | 每两周 · 周一 09:40 | 优先抓取 2272×1280 高清档无损转 PNG、P 卡 Fes 特训双图盒、萌百团体自检 |

## v2.1.1 视觉重构与核心特性

### 1. 光影策展画廊前端设计（`web/`）
- **定制几何矢量小鲸鱼徽标与线性图标库（`web/js/icons.js`）**：保留经典小鲸鱼轮廓与腹纹，将喷水柱化为两道极简同心雷达波纹，随四大游戏主题色平滑染色；全站功能图标统一为零依赖 `1.75px` 单色矢量 SVG。
- **浅色画廊 × 深色暗室 × 四游戏正交主题**：以净白画廊（`#F6F7F9`）与墨黑暗室（`#0B0E14`）为纯净底台，全面满足 WCAG AA（`>= 4.5:1`）文本对比度、严格 3 级正文字阶与 `prefers-reduced-motion` 无障碍支持；切换模块延续平滑全站染色过渡（T10 护栏）。
- **首页雷达星弧策展舞台**：集成柔和主题柔光、极淡几何雷达星弧水印、最新 3 卡交互微倾扇形卡叠、一体化数据脉络条、本命组合/乐团快捷直达条与 6 列 × 2 行最新卡墙。
- **圆润细字筛选栏与高密度卡墙**：悬浮圆角筛选面板搭配全圆角细字药丸标签（搜索 `/`、排序/视图分段、两级联动组合→角色下拉、仅看收藏、近 30 天、批量多选与 ZIP 导出）；`150px` 精致网格每行展示更多锐利卡面，完整保留四游戏原生官方属性与稀有度角标。
- **画廊详情展台 & 原图/超分对比滑块**：双卡面等高齐平展示，支持全屏灯箱、拖拽/键盘微调对比原图与 2K/4K 超分细节、`←/→` 翻卡与自定义收藏分组。
- **去套娃编辑式设置与阅读型关于页**：彻底消除多层嵌套卡片与冗余装饰徽章，改用连体分段控件、无嵌套单选行与全模块缓存/源站探活明细表；左下角可拖拽渐变下载球与队列面板完整保留并适配双端抽屉。

### 2. 后端微内核与爬虫韧性底座（`server/` & `scraper/`）
- **后端微内核（`server/`）**：声明式路由表（57 条路由，覆盖统一 RESTful `/api/v2/*` 与全部 v1 兼容路径）+ 统一 `ResourceKey(mod, id, kind)` 契约 + mtime JSON 内存缓存 + Windows `SO_EXCLUSIVEADDRUSE` 与命名互斥体防双实例。
- **GPU 串行超分 + 任务持久化**：下载线程池与 Real-ESRGAN Vulkan 推理信号量分离，批量超分不爆显存；任务队列原子落盘 `data/jobs.json`，重启后自动恢复历史并支持失败/中断任务一键重试；收藏夹双写浏览器 `localStorage` 与 `data/user_profile.json`。
- **爬虫公共韧性底座（`scraper/common/`）**：四模块共享三通路粘性代理（直连 → 7890 → 7897）、Magic Bytes 图像验真、连续失败熔断器、断网离线降级与独立 `retry.json` 指数退避队列（1d → 3d → 7d → 14d）。
- **工程化与自动化护栏**：根目录 `VERSION` 单一版本真源（`scripts/bump_version.py` + `scripts/check_integrity.py`）、零依赖 Python `unittest` + HTTP E2E + Node `node:test` 测试套件与 GitHub Actions CI。

## 键盘快捷键

| 快捷键 | 功能 |
|---|---|
| `/` | 聚焦图鉴搜索框 |
| `←` / `→` | 详情页切换较新 / 较旧卡面（对比弹窗内微调滑块） |
| `D` | 快速切换浅色画廊 / 深色暗室 |
| `?` | 打开快捷键帮助弹窗 |
| `Esc` | 关闭当前弹窗或取消搜索聚焦 |

## 环境要求

- Windows 10 / 11
- Python 3.10+（仅需 `pip install --user pillow`）
- 可选：独立显卡（放入 `ai_engine/` 启用 Real-ESRGAN Vulkan AI 超分；缺失自动回退 Pillow 渐进抗锯齿管线）

## 快速开始

```bat
git clone https://github.com/2231734403/card-radar.git
cd card-radar

:: 方式一：一键环境检测、安装 Pillow、注册任务并启动打开浏览器（推荐）
scripts\setup.cmd

:: 方式二：手动运行
pip install --user pillow
scripts\run_server.cmd                 :: 隐藏窗口启动 127.0.0.1:8819
scripts\run_scrape.cmd                 :: 首次抓取 PJSK
scripts\run_bandori_scrape.cmd         :: 首次抓取邦多利
scripts\run_onotes_scrape.cmd          :: 首次抓取 Our Notes
scripts\run_shinycolors_scrape.cmd     :: 首次抓取闪彩
```

遇到任何服务打不开的问题，双击运行 `scripts\verify_setup.cmd` 即可一键自检修复全部 5 个计划任务并校验 `/api/v2/health`。

## 目录结构

```
VERSION                   单一版本真源（当前 2.1.1）
server/                   后端微内核（路由 / 网络 / GPU 串行超分 / 持久化队列 / 四游戏适配器）
scraper/                  爬虫体系（common/ 公共韧性底座 + 4 个游戏增量爬虫）
web/                      纯原生 ES Module SPA（光影策展画廊 / 矢量图标库 icons.js / 统一模块注册表 / PWA sw.js）
scripts/                  纯 ASCII .cmd/.vbs 启动与自愈脚本 + 一键安装 + 版本同步/完整性校验
tests/                    零依赖自动化测试套件（Python unittest + HTTP E2E + Node node:test）
docs/                     架构技术档案与界面预览图
.github/workflows/ci.yml  GitHub Actions 持续集成
data/                     抓取与运行产物（.gitignore，不入库）
ai_engine/                可选 Real-ESRGAN 二进制与模型（.gitignore，不入库）
```

## 开发与验证命令

```bat
:: 同步版本号（自动更新 VERSION、sw.js、index.html 与全部 web/js ?v=）
py -X utf8 scripts\bump_version.py 2.1.2

:: 工程完整性护栏（编译校验 + 版本一致性 + 路由校验 + ASCII/T18 + 隐私路径扫描）
py -X utf8 scripts\check_integrity.py

:: 运行全部后端/爬虫/HTTP E2E 单元测试
py -X utf8 -m unittest discover -s tests -p "test_*.py" -v

:: 运行前端 ESM 符号与筛选器测试（需 Node 20+）
node --test tests\frontend.test.mjs
```

## 免责声明

本项目仅为个人学习研究用途的纯本地镜像工具，通过各公开资料站的开放接口获取数据。
所有游戏图片、名称与商标版权归 **Craft Egg / Bushiroad / SEGA / Colorful Palette / Bandai Namco** 及各权利方所有。请勿将抓取到的素材二次分发或用于商业用途。
