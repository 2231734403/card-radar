// 关于与策略页（编辑式阅读文档布局，正文行宽 <= 65ch）
import { MODULES } from '../modules/registry.js?v=2.1.1';
import { fetchHealth } from '../api.js?v=2.1.1';
import { esc } from '../ui.js?v=2.1.1';

export async function renderAbout(app) {
  app.innerHTML = '<div class="loading-block">正在加载…</div>';
  let health = null;
  try { health = await fetchHealth(); } catch { /* 静默 */ }

  app.innerHTML = `
  <section class="masthead">
    <div>
      <h1>关于卡牌雷达</h1>
      <p class="masthead-desc">纯本地多游戏卡面镜像图鉴，零第三方依赖、按需获取高清无损原图${health?.version ? ` · 当前版本 v${esc(health.version)}` : ''}。</p>
    </div>
  </section>

  <div class="about-doc">
    <section class="about-sec">
      <h2>覆盖的四款游戏与同步节奏</h2>
      <table class="data-table" style="max-width:740px">
        ${MODULES.map(m => `
          <tr>
            <td style="font-weight:700">${esc(m.name)}</td>
            <td class="muted-sm">${esc(m.sourceName)}</td>
            <td class="num">${esc(m.schedule)}</td>
          </tr>`).join('')}
      </table>
      <p style="margin-top:12px">四个采集任务共用统一韧性网络底座，内置三通路粘性代理、图像真实格式校验、熔断离线降级与指数退避重试队列。</p>
    </section>

    <section class="about-sec">
      <h2>本地性能与稳定保障</h2>
      <ul>
        <li><b>按需抓取节省空间</b>：本地常驻仅保留轻量 WebP 缩略图，点击下载原图、超分或导出压缩包时才按需拉取无损 PNG。</li>
        <li><b>独立并发与显存保护</b>：网络下载线程池与 Real-ESRGAN GPU 推理串行信号量分离，批量超分自动排队，避免显存溢出。</li>
        <li><b>断点续接与档案双写</b>：下载队列持久化到 <code>data/jobs.json</code>，重启后支持一键重试；收藏夹与分组自动双写至 <code>data/user_profile.json</code>。</li>
        <li><b>离线可读体验</b>：集成轻量 Service Worker，断网环境下仍可顺畅浏览已缓存的缩略图与最近索引。</li>
      </ul>
    </section>

    <section class="about-sec">
      <h2>版权与免责声明</h2>
      <ul>
        <li>本工具仅面向个人学习、欣赏与收藏整理，服务仅监听本机回环地址 <code>127.0.0.1:8819</code>。</li>
        <li>所有游戏图像、角色名称与商标版权归 <b>SEGA / Colorful Palette / Bushiroad / Craft Egg / Bandai Namco</b> 及各权利方所有。</li>
        <li>公开数据与技术致谢：pjsk.moe、bestdori.com、bdon.moe、shinycolors.moe 与 Real-ESRGAN。</li>
        <li>请勿将下载的图像素材用于二次公开分发或任何商业用途。</li>
      </ul>
    </section>
  </div>`;
}
