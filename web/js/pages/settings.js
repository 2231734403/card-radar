// 编辑式去套娃设置页：连体分段控件、无嵌套单选行、全模块缓存数据表与四源站连通状态表
import { MODULES } from '../modules/registry.js?v=2.1.1';
import { esc, toast, openShortcutsModal } from '../ui.js?v=2.1.1';
import {
  getSettings,
  setSetting,
  getFavorites,
  getGroups,
  replaceUserData,
} from '../userSettings.js?v=2.1.1';
import { resetFabPos } from '../dlpanel.js?v=2.1.1';
import { cacheStats, cacheClear, fetchHealth, probeSources } from '../api.js?v=2.1.1';
import { icon } from '../icons.js?v=2.1.1';

const MODE_OPTIONS = [
  { v: 'light', label: '浅色画廊' },
  { v: 'dark', label: '深色暗室' },
  { v: 'auto', label: '跟随系统' },
];

const SR_OPTIONS = [
  { v: '4k', label: '4K 超清 · 长边 3840' },
  { v: '2k', label: '2K 高清 · 长边 2560' },
];

const SR_ENGINE_OPTIONS = [
  {
    v: 'ai',
    title: 'Real-ESRGAN AI 动漫模型',
    desc: '独立 GPU 信号量串行保护，批量超分不爆显存；异常或缺失时自动回退至经典管线。',
  },
  {
    v: 'pillow',
    title: 'Pillow 渐进抗锯齿管线',
    desc: '纯 CPU 稳定放大，零显卡占用。',
  },
];

export function renderSettings(app) {
  const s = getSettings();
  app.innerHTML = `
  <section class="masthead">
    <div>
      <h1>设置与缓存</h1>
      <p class="masthead-desc">统一管理外观模式、超分引擎、全模块本地缓存、数据源连通探测与收藏档案备份。</p>
    </div>
    <button class="btn small" id="s-shortcuts">${icon('keyboard', 15)}<span>快捷键一览 (?)</span></button>
  </section>

  <div class="settings-list">
    <section class="setting-row">
      <div>
        <h2>外观模式</h2>
        <p>与四游戏品牌主题色正交组合，随时可按键盘 <kbd>D</kbd> 快速切换。</p>
      </div>
      <div class="setting-ctrl">
        <div class="seg" id="mode-opts" role="radiogroup" aria-label="外观模式">
          ${MODE_OPTIONS.map(o => `
            <button role="radio" aria-checked="${s.colorMode === o.v}" class="${s.colorMode === o.v ? 'on' : ''}" data-v="${o.v}">${esc(o.label)}</button>`).join('')}
        </div>
      </div>
    </section>

    <section class="setting-row">
      <div>
        <h2>超分辨率档位</h2>
        <p>下载面板、详情页与批量超分统一遵循此设定，2K 与 4K 缓存互不覆盖。</p>
      </div>
      <div class="setting-ctrl">
        <div class="seg" id="sr-opts" role="radiogroup" aria-label="超分辨率档位">
          ${SR_OPTIONS.map(o => `
            <button role="radio" aria-checked="${s.srTarget === o.v}" class="${s.srTarget === o.v ? 'on' : ''}" data-v="${o.v}">${esc(o.label)}</button>`).join('')}
        </div>
      </div>
    </section>

    <section class="setting-row">
      <div>
        <h2>超分推理引擎</h2>
        <p>检测本地推理环境状态。<span id="ai-engine-state"></span></p>
      </div>
      <div class="setting-ctrl">
        <div class="radio-list" id="sr-engine-opts" role="radiogroup" aria-label="超分引擎">
          ${SR_ENGINE_OPTIONS.map(o => `
            <button class="radio-row ${s.srEngine === o.v ? 'on' : ''}" role="radio" aria-checked="${s.srEngine === o.v}" data-v="${o.v}">
              <span class="radio-dot" aria-hidden="true"></span>
              <span>
                <div class="radio-title">${esc(o.title)}</div>
                <div class="radio-desc">${esc(o.desc)}</div>
              </span>
            </button>`).join('')}
        </div>
      </div>
    </section>

    <section class="setting-row">
      <div>
        <h2>全模块原图缓存</h2>
        <p>统计并按模块清理 <code>data/originals*</code> 内部缓存，系统「下载」文件夹中的成品不受影响。</p>
      </div>
      <div class="setting-ctrl">
        <div class="cache-summary-row">
          <span class="tnum" id="cache-total-label" style="font-weight:700">统计中…</span>
          <button class="btn small" id="cache-clear-all" disabled>${icon('trash', 14)}<span>清空全部缓存</span></button>
        </div>
        <div id="cache-stats-box" style="width:100%"></div>
      </div>
    </section>

    <section class="setting-row">
      <div>
        <h2>四数据源连通探测</h2>
        <p>实时检测各公网数据源经直连或本机代理（7890 / 7897）的可达性与延迟。</p>
      </div>
      <div class="setting-ctrl">
        <div id="probe-box" style="width:100%"><span class="muted-sm">正在探测…</span></div>
        <button class="btn small" id="btn-probe">${icon('refresh', 14)}<span>重新探测源站</span></button>
      </div>
    </section>

    <section class="setting-row">
      <div>
        <h2>收藏档案与悬浮球</h2>
        <p>收藏夹已自动双写至 <code>data/user_profile.json</code>，可随时导出或导入 JSON 备份。</p>
      </div>
      <div class="setting-ctrl">
        <div class="tool-btn-row">
          <button class="btn small" id="btn-export-profile">${icon('download', 14)}<span>导出收藏备份 JSON</span></button>
          <button class="btn small" id="btn-import-profile">${icon('upload', 14)}<span>导入收藏备份</span></button>
          <input type="file" id="import-profile-input" accept="application/json" style="display:none">
          <button class="btn ghost small" id="reset-fab-pos">${icon('target', 14)}<span>复位下载球位置</span></button>
        </div>
      </div>
    </section>
  </div>`;

  app.querySelector('#s-shortcuts').onclick = openShortcutsModal;

  app.querySelectorAll('#mode-opts button').forEach(el => {
    el.onclick = () => {
      setSetting('colorMode', el.dataset.v);
      app.querySelectorAll('#mode-opts button').forEach(x => {
        const active = x === el;
        x.classList.toggle('on', active);
        x.setAttribute('aria-checked', String(active));
      });
    };
  });
  app.querySelectorAll('#sr-opts button').forEach(el => {
    el.onclick = () => {
      setSetting('srTarget', el.dataset.v);
      app.querySelectorAll('#sr-opts button').forEach(x => {
        const active = x === el;
        x.classList.toggle('on', active);
        x.setAttribute('aria-checked', String(active));
      });
    };
  });
  app.querySelectorAll('#sr-engine-opts .radio-row').forEach(el => {
    el.onclick = () => {
      setSetting('srEngine', el.dataset.v);
      app.querySelectorAll('#sr-engine-opts .radio-row').forEach(x => {
        const active = x === el;
        x.classList.toggle('on', active);
        x.setAttribute('aria-checked', String(active));
      });
    };
  });

  fetchHealth().then(st => {
    const el = app.querySelector('#ai-engine-state');
    if (!el) return;
    el.innerHTML = st.aiEngine
      ? ' <span class="ok-txt">Real-ESRGAN Vulkan 已就绪</span>'
      : ' <span class="warn-txt">未检测到 ai_engine/，当前自动回退 Pillow</span>';
  }).catch(() => {});

  const cacheBox = app.querySelector('#cache-stats-box');
  const cacheTotal = app.querySelector('#cache-total-label');
  const clearAllBtn = app.querySelector('#cache-clear-all');

  async function refreshCache() {
    try {
      const st = await cacheStats();
      clearAllBtn.disabled = !st.count;
      cacheTotal.textContent = `共 ${st.count} 个文件 · ${st.mb} MB`;
      const rows = MODULES.map(m => {
        const mc = st.modules?.[m.apiMod] || { count: 0, mb: 0 };
        return `
        <tr>
          <td>${esc(m.name)}</td>
          <td class="num">${mc.count} 文件 · ${mc.mb} MB</td>
          <td class="act"><button class="btn ghost tiny" data-clear-mod="${esc(m.apiMod)}" ${mc.count ? '' : 'disabled'}>清理</button></td>
        </tr>`;
      }).join('');
      cacheBox.innerHTML = `<table class="data-table">${rows}</table>`;
      cacheBox.querySelectorAll('[data-clear-mod]').forEach(btn => {
        btn.onclick = async () => {
          btn.disabled = true;
          try {
            const r = await cacheClear(btn.dataset.clearMod);
            toast(`已清理 ${r.removed} 个缓存文件，释放 ${r.freedMB} MB`);
            refreshCache();
          } catch (e) { toast(`清理失败：${e.message}`, true); }
        };
      });
    } catch (e) {
      cacheTotal.textContent = '统计失败';
      cacheBox.innerHTML = `<span class="danger-txt">${esc(e.message)}</span>`;
    }
  }
  refreshCache();

  clearAllBtn.onclick = async () => {
    clearAllBtn.disabled = true;
    try {
      const r = await cacheClear('all');
      toast(`已清空全部缓存：${r.removed} 个文件，释放 ${r.freedMB} MB`);
      refreshCache();
    } catch (e) {
      toast(`清空失败：${e.message}`, true);
    } finally {
      clearAllBtn.disabled = false;
    }
  };

  const probeBox = app.querySelector('#probe-box');
  const probeBtn = app.querySelector('#btn-probe');
  async function runProbe(force = false) {
    probeBtn.disabled = true;
    probeBox.innerHTML = '<span class="muted-sm">正在并发探测四大数据源…</span>';
    try {
      const res = await probeSources(force);
      const rows = MODULES.map(m => {
        const info = res.sources?.[m.apiMod] || {};
        const host = m.sourceName.split('（')[0].split(' ')[0];
        return `
        <tr>
          <td>${esc(m.shortName)} <span class="muted-sm">${esc(host)}</span></td>
          <td class="num">${info.ok ? `${esc(info.channel)} · ${info.latencyMs} ms` : esc(info.error || '超时')}</td>
          <td class="act"><span class="status-cell ${info.ok ? 'ok' : 'offline'}">${info.ok ? '在线' : '不可达'}</span></td>
        </tr>`;
      }).join('');
      probeBox.innerHTML = `<table class="data-table">${rows}</table>`;
    } catch (e) {
      probeBox.innerHTML = `<span class="danger-txt">探测失败：${esc(e.message)}</span>`;
    } finally {
      probeBtn.disabled = false;
    }
  }
  probeBtn.onclick = () => runProbe(true);
  runProbe(false);

  app.querySelector('#btn-export-profile').onclick = () => {
    const payload = {
      exportedAt: new Date().toISOString(),
      favorites: getFavorites(),
      groups: getGroups(),
      settings: getSettings(),
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `card-radar-backup-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    toast('收藏档案备份已导出');
  };

  const fileInput = app.querySelector('#import-profile-input');
  app.querySelector('#btn-import-profile').onclick = () => fileInput.click();
  fileInput.onchange = async () => {
    const file = fileInput.files?.[0];
    if (!file) return;
    try {
      const parsed = JSON.parse(await file.text());
      replaceUserData(parsed);
      toast('收藏与分组档案导入成功');
    } catch (e) {
      toast(`导入失败：${e.message}`, true);
    }
    fileInput.value = '';
  };

  app.querySelector('#reset-fab-pos').onclick = () => {
    resetFabPos();
    toast('下载球已复位到左下角');
  };
}
