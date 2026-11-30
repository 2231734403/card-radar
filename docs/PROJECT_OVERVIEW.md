# 卡牌雷达（Card Radar）· v2.1.1 架构与设计档案

> 版本：**v2.1.1** ｜ 平台：Windows 10/11 ｜ 语言：Python 3.10+（零第三方依赖，仅 Pillow）/ 原生 JavaScript ES Module（零构建）
> 仓库：`card-radar`（MIT License）

---

## 1. 架构与视觉演进摘要（v1.16.2 → v2.0.0 → v2.1.1）

| 维度 | v1.16.2 原状 | v2.0.0 架构强化 | v2.1.1 光影策展画廊重构 |
|---|---|---|---|
| **后端结构** | `server.py` 2415 行巨石 + if-elif 正则链 | `server/` 微内核 11 模块 + 声明式 `Router`（57 路由）+ `GameModule` / `ResourceKey` 统一契约 | 保持后端零破坏，完整承接全部 `/api/v2/*` 与 v1 兼容路由 |
| **并发与稳定性** | 内存 Job 字典、下载与 AI 混跑易爆显存、`SO_REUSEADDR` 双绑风险 | `RLock` + `data/jobs.json` 原子持久化与重启恢复 + 下载池与 `GPU_SEMAPHORE(1)` 分离 + `SO_EXCLUSIVEADDRUSE` 互斥锁 | 同 v2.0.0，前端实时显示缓存矩阵与源站延迟 |
| **爬虫体系** | 4 个爬虫互不复用、容错参差不齐 | `scraper/common/` 公共底座：三通路粘性代理、Magic Bytes 验真、熔断器、离线降级、独立 `retry.json` 指数退避 | 同 v2.0.0，四模块全部稳定运行 |
| **前端结构与视觉** | `module.js` 750 行与 `home.js`/`detail.js` 割裂、通用白盒风格 | `web/js/modules/registry.js` 单一配置真源 + 四游戏统一 `home/cards/detail` 引擎 + 收藏夹 + PWA `sw.js` | **定制几何小鲸鱼雷达 SVG 与 `icons.js` 线性图标库**、浅色画廊/深色暗室正交令牌（WCAG AA）、3 级正文字阶、首页雷达星弧扇形卡叠舞台与本命组合直达、圆润细字筛选栏与 6 列高密度卡墙、等高双卡详情展台、去套娃编辑式设置页、`prefers-reduced-motion` 支持 |
| **工程化与验证** | 手工双处改版本号、仅简易 JS 静态脚本 | 根目录 `VERSION` 单一真源 + `bump_version.py` + `check_integrity.py` + 27 项零依赖单测与 HTTP E2E + GitHub Actions CI | 升级覆盖 `icons.js` 在内的 66 处静态资源版本对齐，桌面 `1440×900` 与移动 `390×844` 双视口实机验收通过 |

---

## 2. 架构重构顺带修复的原版线上缺陷

1. **启动误删缓存 Bug**：旧版 `server.py:main()` 每次启动自动删除 `data/originals/*_2k.png`，导致 2K 超分缓存重启即毁，现已彻底移除。
2. **PJSK / 邦多利突破后超分 404 Bug**：旧版超分落盘 `{id}_trained_{tier}.png`，而 GET 路由与 URL 读取 `{id}_after_training_{tier}.png`；现统一规范为 `after_training`，且 `find_existing_original` 兼容读取历史遗留 `_trained_{tier}.png`。
3. **邦多利原图缺失 `cn` 区域回退**：`resolve_bandori_original` 原仅查 `("jp", "en")`，现补齐 `("jp", "cn", "en")` 支持 bilibili 特有卡 `bili_res*` 并接入 SPA HTML 壳验真。
4. **邦多利爬虫 404 误报失败 Bug**：旧版返回 `"missing:..."` 而判断条件写 `status == "missing"` 导致全部 404 落入 `failed` 且永不记入缺失队列，现已彻底修复。
5. **Our Notes 支援卡属性补全 100% 熔断 Bug**：旧版 `fetch_bytes` 拒绝所有 `text/html`，导致抓 HTML 详情页必抛异常熔断跳过 82 张；现通过 `allow_html=True` 彻底修复。
6. **Our Notes 原图与前端下载遗漏复合键**：补齐 `resolve_original` 与前端下载标签按 `(kind, id)` 严格查卡。
7. **闪彩爬虫代理 URL 缺前缀 & 下载无进度**：补齐 `http://127.0.0.1:` 代理前缀与 `progress_cb` 传递，所有 Pillow `Image.open` 统一使用上下文管理器防 Windows 文件句柄锁冲突。
8. **缓存管理漏计其余三模块**：`/api/v2/cache` 与 `/api/cache-stats` 现覆盖全部 4 模块并支持按模块精准清理。
9. **无查询参数 POST 超分 500 崩溃**：`split_path_query` 取代 `split("?")[1]`，杜绝 `IndexError`。
10. **前端筛选与视觉细节修复**：活跃筛选计数实时更新、角色下拉外部点击稳定关闭、重置恢复完整角色列表、下载面板按模块准确显示 `kindLabel`、全四模块下载完成后自动刷新详情页、侧栏底部安全留白避让下载球、详情页双卡面等高齐平对齐。

---

## 3. 核心 API 速查（v2）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/v2/health` | 版本、PID、AI 引擎状态、四模块汇总 |
| GET | `/api/v2/modules/{mod}/index` | 模块索引（支持 `ETag` / `304`） |
| GET | `/api/v2/modules/{mod}/cards/{id}` 或 `/cards/{kind}/{id}` | 统一详情（含原图与 2K/4K 缓存矩阵 `media`） |
| GET | `/api/v2/modules/{mod}/thumbs/{id}/{kind}` | 统一缩略图 |
| GET | `/api/v2/modules/{mod}/originals/{id}/{kind}?tier=2k\|4k` | 统一原图/超分图 |
| GET/POST/DELETE | `/api/v2/jobs`、`/jobs/download`、`/jobs/superres`、`/jobs/batch`、`/jobs/{id}/retry` | 持久化任务管理与批量调度 |
| POST | `/api/v2/export/zip` | 按乐队/稀有度/平铺打包导出卡面 ZIP |
| GET/DELETE | `/api/v2/cache?mod=all\|pjsk\|bandori\|shinycolors\|onotes` | 全模块缓存统计与按模块清理 |
| GET/PUT | `/api/v2/user-data` | 收藏夹、分组与偏好持久化（`data/user_profile.json`） |
| GET | `/api/v2/sources/probe` | 四数据源连通性与延迟探测 |

所有旧版 `/api/*` 路由均保持向后兼容。
