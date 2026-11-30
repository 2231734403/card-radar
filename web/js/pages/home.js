// 四游戏统一首页画廊渲染器
// 含几何雷达星弧策展舞台、最新 3 卡交互扇形卡叠、本命组合直达条与 6 列高锐度画廊
import { getModule, cardUniqueKey } from '../modules/registry.js?v=2.1.1';
import { fetchModuleStatus, probeSources } from '../api.js?v=2.1.1';
import { ensureModuleIndex, getModuleCards, getModuleUpdatedAt } from '../store.js?v=2.1.1';
import { esc, cardCellHtml, fmtDate, skeletonGridHtml } from '../ui.js?v=2.1.1';
import { getFavorites } from '../userSettings.js?v=2.1.1';
import { icon } from '../icons.js?v=2.1.1';

const RADAR_WATERMARK_SVG = `
<svg class="home-stage-radar" viewBox="0 0 360 360" fill="none" aria-hidden="true">
  <circle cx="220" cy="140" r="64" stroke="currentColor" stroke-width="1.2"/>
  <circle cx="220" cy="140" r="118" stroke="currentColor" stroke-width="1.1" stroke-dasharray="6 6"/>
  <circle cx="220" cy="140" r="172" stroke="currentColor" stroke-width="1"/>
  <path d="M220 12V268M92 140H348" stroke="currentColor" stroke-width=".9" opacity=".6"/>
  <path d="M120 74l3.5 9.5 9.5 3.5-9.5 3.5-3.5 9.5-3.5-9.5-9.5-3.5 9.5-3.5 3.5-9.5z" fill="currentColor"/>
  <path d="M308 214l2.2 6 6 2.2-6 2.2-2.2 6-2.2-6-6-2.2 6-2.2 2.2-6z" fill="currentColor" opacity=".8"/>
</svg>`;

function renderFanStack(mod, latest) {
  const picks = latest.slice(0, 3);
  if (!picks.length) return '';
  // 左: 第2张，中: 第1张最新，右: 第3张
  const slots = [];
  if (picks[1]) slots.push({ card: picks[1], cls: 'f-left' });
  slots.push({ card: picks[0], cls: 'f-center' });
  if (picks[2]) slots.push({ card: picks[2], cls: 'f-right' });

  return `
  <div class="fan-stack" aria-label="最新精选卡面速览">
    ${slots.map(({ card, cls }) => `
      <a class="fan-card ${cls}" href="${mod.detailHash(card)}" title="${esc(card.prefix)} · ${esc(card.characterName || '')}">
        <img src="${mod.thumbUrl(card)}" alt="${esc(card.prefix)}"
             onerror="if(!this.dataset.fb){this.dataset.fb=1;this.src='${mod.fallbackThumbUrl(card)}'}">
      </a>`).join('')}
  </div>`;
}

export async function renderHome(app, modId = 'pjsk') {
  const mod = getModule(modId);
  app.innerHTML = `
    <div class="skeleton-head shimmer" style="height:220px;border-radius:22px"></div>
    ${skeletonGridHtml(12, 'home-grid')}`;

  try {
    const [, status] = await Promise.all([
      ensureModuleIndex(mod.apiMod),
      fetchModuleStatus(mod.apiMod).catch(() => null),
    ]);
    const cards = getModuleCards(mod.apiMod);
    if (!cards.length) {
      app.innerHTML = `
      <div class="placeholder-hero">
        <div class="big">${icon('image', 26)}</div>
        <h2>还没有 ${esc(mod.name)} 数据</h2>
        <p>请先运行项目中的 <code>${esc(mod.emptyCmd)}</code> 完成首次抓取，完成后刷新本页面即可浏览与下载。</p>
      </div>`;
      return;
    }

    const latest = [...cards].sort((a, b) => {
      if (mod.latestSort === 'release_desc') {
        return (b.releaseAt || 0) - (a.releaseAt || 0) || b.id - a.id;
      }
      return b.id - a.id;
    }).slice(0, 12);

    const maxId = Math.max(...cards.map(c => c.id));
    const updated = status?.lastRun
      ? fmtDate(status.lastRun)
      : (getModuleUpdatedAt(mod.apiMod) ? fmtDate(getModuleUpdatedAt(mod.apiMod)) : '暂无');
    const cnt = status?.lastCounts;
    const offline = Boolean(cnt?.offline);
    const partial = status?.lastResult === 'partial';

    const favMap = getFavorites();
    const modFavCount = cards.filter(c => Boolean(favMap[cardUniqueKey(mod.apiMod, c)])).length;

    let countDisplay = `${cards.length.toLocaleString()} 张`;
    if (mod.apiMod === 'onotes') {
      const mCnt = cards.filter(c => c.cardKind !== 'support').length;
      countDisplay = `${cards.length} 张（角色 ${mCnt} / 支援 ${cards.length - mCnt}）`;
    }

    const presentUnits = new Set(cards.map(c => c.unitName).filter(Boolean));
    const quickUnits = mod.unitOrder.filter(u => presentUnits.has(u));

    const engineSummary = status?.aiEngine
      ? 'Real-ESRGAN AI 引擎就绪（GPU 串行保护）'
      : 'Pillow 渐进抗锯齿超分就绪';
    const syncNote = offline
      ? '离线降级缓存中'
      : partial
        ? `部分资源自愈重试中${status?.retryPending ? `（待重试 ${status.retryPending}）` : ''}`
        : `计划同步：${mod.schedule}`;

    app.innerHTML = `
  <section class="home-stage">
    ${RADAR_WATERMARK_SVG}
    <div class="home-stage-main">
      <div class="home-stage-copy">
        <h1>${esc(mod.shortName)} <span class="hl">卡面画廊</span></h1>
        <p>${esc(mod.heroDesc)}</p>
        <div class="home-stage-acts">
          <button class="btn primary" id="home-go-all">${icon('grid', 16)}<span>浏览全部卡面</span></button>
          <button class="inline-link" id="home-go-recent">近 30 天新卡 →</button>
          <a class="inline-link" href="#/favorites">我的收藏 (${modFavCount}) →</a>
        </div>
      </div>
      ${renderFanStack(mod, latest)}
    </div>

    <div class="telemetry-strip" aria-label="图鉴概览">
      <div class="telemetry-items">
        <div class="tel-item">
          <span class="tel-label">已收录卡面</span>
          <span class="tel-val">${esc(countDisplay)}</span>
        </div>
        <div class="tel-item">
          <span class="tel-label">最新编号</span>
          <span class="tel-val">#${maxId}</span>
        </div>
        <div class="tel-item">
          <span class="tel-label">上次同步</span>
          <span class="tel-val">${esc(updated)}</span>
        </div>
        <div class="tel-item">
          <span class="tel-label">原图缓存</span>
          <span class="tel-val">${status?.cacheMB ?? 0} MB</span>
        </div>
        <div class="tel-item">
          <span class="tel-label">数据源</span>
          <span class="tel-val" id="home-source-val">检测中…</span>
        </div>
      </div>
    </div>
  </section>

  ${quickUnits.length ? `
  <nav class="unit-rail" aria-label="按${esc(mod.unitLabel)}快捷直达">
    <span class="unit-rail-label">按${esc(mod.unitLabel)}直达</span>
    ${quickUnits.map(u => `<button class="unit-pill" data-go-unit="${esc(u)}">${esc(u)}</button>`).join('')}
  </nav>` : ''}

  <div class="home-sec-head">
    <h2>最新收录</h2>
    <a href="#/${mod.routeId}/cards">查看全部 ${cards.length.toLocaleString()} 张 →</a>
  </div>
  <div class="card-grid home-grid">${latest.map(c => cardCellHtml(c, mod.apiMod)).join('')}</div>

  <footer class="footer-strip">
    <span>本地微内核运行中${status?.version ? ` · v${esc(status.version)}` : ''} · ${esc(engineSummary)} · ${esc(syncNote)}</span>
    <a class="inline-link" href="#/settings">管理设置与缓存 →</a>
  </footer>`;

    app.querySelector('#home-go-all').onclick = () => {
      location.hash = `#/${mod.routeId}/cards`;
    };
    app.querySelector('#home-go-recent').onclick = () => {
      sessionStorage.setItem('cardRadar.openRecent', mod.routeId);
      location.hash = `#/${mod.routeId}/cards`;
    };
    app.querySelectorAll('[data-go-unit]').forEach(btn => {
      btn.onclick = () => {
        sessionStorage.setItem('cardRadar.openUnit', JSON.stringify({
          mod: mod.routeId,
          unit: btn.dataset.goUnit,
        }));
        location.hash = `#/${mod.routeId}/cards`;
      };
    });

    // 异步探测数据源连通性（不阻塞首屏渲染）
    probeSources(false).then(res => {
      const el = app.querySelector('#home-source-val');
      if (!el) return;
      const src = res?.sources?.[mod.apiMod];
      const host = mod.sourceName.split('（')[0].split(' ')[0];
      if (src?.ok) {
        el.className = 'tel-val ok';
        el.textContent = `${host} · 在线 ${src.latencyMs}ms`;
      } else {
        el.className = 'tel-val offline';
        el.textContent = `${host} · 离线缓存`;
      }
    }).catch(() => {
      const el = app.querySelector('#home-source-val');
      if (el) {
        el.className = 'tel-val offline';
        el.textContent = '离线缓存模式';
      }
    });
  } catch (e) {
    app.innerHTML = `
    <div class="placeholder-hero">
      <div class="big">${icon('alert', 26)}</div>
      <h2>数据服务未就绪</h2>
      <p>${esc(e.message)}。请运行 <code>scripts\\verify_setup.cmd</code> 自检修复。</p>
    </div>`;
  }
}
