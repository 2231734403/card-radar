# 卡牌雷达 · Card Radar v2.2.0

多游戏二次元卡面图鉴的纯本地镜像站：把四款音乐/偶像游戏的公开数据库同步到本地，提供画廊级图鉴浏览、Web 端一键增量同步、批量原图下载、流式 ZIP 收藏包打包导出、GPU 串行保护的 Real-ESRGAN AI 超分与交互画质对比。

严守**零第三方 Python 依赖**（标准库 + Pillow）、**零前端框架/零构建**（原生 ES Module SPA + PWA 离线缓存）、**纯本地运行**（`127.0.0.1:8819`，含 DNS Rebinding 与跨站 CSRF 防护）与**高清素材按需抓取**原则。

## 界面预览（光影策展画廊）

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

## v2.2.0 核心特性与强化

### 1. 光影策展画廊与丝滑交互体验（`web/`）
- **定制几何矢量小鲸鱼徽标与线性图标库（`web/js/icons.js`）**：保留经典小鲸鱼轮廓与腹纹，将喷水柱化为两道极简同心雷达波纹，随四大游戏主题色平滑染色；全站功能图标统一为零依赖 `1.75px` 单色矢量 SVG。
- **浅色画廊 × 深色暗室 × 四游戏正交主题**：以净白画廊（`#F6F7F9`）与墨黑暗室（`#0B0E14`）为纯净底台，全面满足 WCAG AA（`>= 4.5:1`）文本对比度、严格 3 级正文字阶与 `prefers-reduced-motion` 无障碍支持；切换模块延续平滑全站染色过渡（T10 护栏）。
- **首页雷达星弧策展舞台**：集成柔和主题柔光、极淡几何雷达星弧水印、最新 3 卡交互微倾扇形卡叠、一体化数据脉络条、本命组合/乐团快捷直达条与 6 列 × 2 行最新卡墙。
- **长列表无感滚动、邦多利智能排序 & 返回位置记忆**：图鉴页接入 `IntersectionObserver` 哨兵无感分页 + CSS `content-visibility: auto` 渲染减负，同模块从详情返回自动恢复加载页数与滚动位置（跨模块切换严守 T14 清空筛选）；邦多利默认按日服首发时间倒序（国服独占自然融入、远期/无时间特殊号段沉底、编号排序主系列优先），提供「本体卡面 / 国服独占 / 特殊·活动」来源筛选并默认隐藏无图占位（搜索编号自动放行）；悬浮圆角筛选栏支持搜索 `/`、组合→角色二级联动、仅看收藏、近 30 天与批量多选。
- **画廊详情展台 & 原图/超分对比滑块**：双卡面等高齐平展示，支持全屏灯箱、拖拽/键盘微调对比原图与 2K/4K 超分细节、`←/→` 翻卡与自定义收藏分组。
- **去套娃编辑式设置与 Web 端一键增量同步**：集成「四游戏增量同步」控制台（单模块互斥后台拉起、自动跳过网络失败退避、实时展示尾部日志、同步完成自动刷新前端缓存）、全模块缓存明细表与四源站探活表；下载面板轮询合并为单次列表请求（降低 95% 轮询开销）。

### 2. 后端安全微内核、进度判停网络层与爬虫韧性底座（`server/` & `scraper/`）
- **后端微内核与本地安全防线（`server/`）**：声明式路由表（59 条路由，含 `/api/v2/sync/*` 与全量 v1 兼容）+ 统一 `ResourceKey(mod, id, kind)` 契约 + **DNS Rebinding（本机 Host 白名单）与跨站 CSRF 写请求防护** + mtime JSON 缓存 + Windows `SO_EXCLUSIVEADDRUSE` 单实例锁。
- **按进度判停竞速与完整性校验（T28）**：服务端 `race_fetch` 与爬虫 `race_download` 均采用 `read1` 流式按进度判停（停滞/涓流+ETA/总时长三层保护）、单调递增进度回调、胜出主动关闭败者连接、以及全通路 `Content-Length` 完整性校验，彻底杜绝大原图半途掐断或截断落盘。
- **GPU 串行超分、批量合并写盘与流式 ZIP**：下载线程池与 Real-ESRGAN Vulkan 推理信号量分离；批量入队合并为单次 `data/jobs.json` 原子落盘；ZIP 导出改用临时文件分块流式传输，彻底消除大包导出内存峰值。
- **爬虫公共韧性底座（`scraper/common/`）**：四模块独立运行日志防并发静默互斥（T26）、`RotatingFileHandler` 日志轮转、`save_state` 全流程回归保护（T27）、三通路粘性代理、Magic Bytes 图像验真、连续失败熔断器、断网离线降级与支持 `--retry-network` 的 `retry.json` 指数退避队列。
- **工程化与自动化护栏**：根目录 `VERSION` 单一版本真源（`scripts/bump_version.py` + `scripts/check_integrity.py` 7 项护栏）、48 项零依赖自动化测试（44 Python `unittest` 含四大爬虫 `main()` 端到端冒烟与慢速服务器竞速测试 + 4 Node `node:test`）与 GitHub Actions CI。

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
VERSION                   单一版本真源（当前 2.2.0）
server/                   后端微内核（路由 / 安全护栏 / 网络 / GPU 串行超分 / 持久化队列 / 手动同步调度 / 四游戏适配器）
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
py -X utf8 scripts\bump_version.py 2.2.1

:: 工程完整性护栏（编译校验 + 版本一致性 + 路由校验 + ASCII/T18 + 重定向唯一性/T26 + 隐私路径扫描）
py -X utf8 scripts\check_integrity.py

:: 运行全部后端/爬虫/HTTP E2E 单元测试
py -X utf8 -m unittest discover -s tests -p "test_*.py" -v

:: 运行前端 ESM 符号与筛选器测试（需 Node 20+）
node --test tests\frontend.test.mjs
```

## 免责声明

本项目仅为个人学习研究用途的纯本地镜像工具，通过各公开资料站的开放接口获取数据。
所有游戏图片、名称与商标版权归 **Craft Egg / Bushiroad / SEGA / Colorful Palette / Bandai Namco** 及各权利方所有。请勿将抓取到的素材二次分发或用于商业用途。
