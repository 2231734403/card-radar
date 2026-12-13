// 泛型化多模块数据仓库 + 统一高性能筛选引擎
// 消除四份重复缓存代码；支持收藏筛选、近 N 天新卡筛选与严格 String() 稀有度比较（严防 T13）。
import { fetchModuleIndex } from './api.js?v=2.2.0';
import { getModule } from './modules/registry.js?v=2.2.0';

const _cache = new Map();    // apiMod -> {updatedAt, cards, characters?, ...}
const _inflight = new Map(); // apiMod -> Promise

export async function ensureModuleIndex(modKey, force = false) {
  const mod = getModule(modKey);
  if (!force && _cache.has(mod.apiMod)) return _cache.get(mod.apiMod);
  if (!force && _inflight.has(mod.apiMod)) return _inflight.get(mod.apiMod);
  const p = fetchModuleIndex(mod.apiMod)
    .then(data => {
      _cache.set(mod.apiMod, data);
      _inflight.delete(mod.apiMod);
      return data;
    })
    .catch(err => {
      _inflight.delete(mod.apiMod);
      throw err;
    });
  _inflight.set(mod.apiMod, p);
  return p;
}

export function getModuleIndex(modKey) {
  return _cache.get(getModule(modKey).apiMod) || null;
}

export function invalidateModuleIndex(modKey = null) {
  if (!modKey) {
    _cache.clear();
    return;
  }
  _cache.delete(getModule(modKey).apiMod);
}

export function getModuleCards(modKey) {
  return getModuleIndex(modKey)?.cards || [];
}

export function getModuleUpdatedAt(modKey) {
  return getModuleIndex(modKey)?.updatedAt || 0;
}

export function getModuleCard(modKey, id, kind = null) {
  const mod = getModule(modKey);
  const cards = getModuleCards(mod.apiMod);
  const numId = Number(id);
  if (mod.compositeKey && kind) {
    const want = kind === 'support' ? 'support' : 'card';
    return cards.find(c => c.id === numId && (c.cardKind === 'support' ? 'support' : 'card') === want);
  }
  return cards.find(c => c.id === numId);
}

export function getModuleCharacters(modKey) {
  const idx = getModuleIndex(modKey);
  if (idx?.characters?.length) {
    return idx.characters.map(c => [c.id, c.name]).sort((a, b) => a[0] - b[0]);
  }
  const seen = new Map();
  for (const c of getModuleCards(modKey)) {
    if (c.characterId != null && !seen.has(c.characterId)) {
      seen.set(c.characterId, c.characterName || `角色${c.characterId}`);
    }
  }
  return [...seen.entries()].sort((a, b) => a[0] - b[0]);
}

/**
 * 计算卡面有效「首发时间戳」（毫秒）：
 * 优先取日服首发 releaseJp，缺失时回退国服 releaseCn 或通用 releaseAt；
 * 过滤 <= 0 或超出当前 90 天以上的远期占位时间戳（如 2100/2270 年），防止占位卡霸占「最新」首位。
 */
export function effectiveReleaseTs(card, nowMs = Date.now()) {
  const ts = Number(card?.releaseJp || card?.releaseCn || card?.releaseAt || 0);
  if (!Number.isFinite(ts) || ts <= 0) return 0;
  const maxFuture = nowMs + 90 * 86400 * 1000;
  return ts > maxFuture ? 0 : ts;
}

function compareCardId(a, b, desc = true, isMainSeries = null) {
  if (typeof isMainSeries === 'function') {
    const am = isMainSeries(a) ? 1 : 0;
    const bm = isMainSeries(b) ? 1 : 0;
    if (am !== bm) return bm - am; // 主系列始终优先于 5000+/10000+/90000+ 特殊号段
  }
  return desc ? (b.id - a.id) : (a.id - b.id);
}

/** 首页与精选区域共用的「最新收录」排序：自动隐藏无图占位并按模块策略排序 */
export function sortLatestCards(cards = [], mod = null, nowMs = Date.now()) {
  const visible = cards.filter(c => c.hasThumb !== false);
  const pool = visible.length ? visible : cards.slice();
  const isMain = mod?.isMainSeries || null;
  if (mod?.latestSort === 'release_desc') {
    return pool.slice().sort((a, b) => {
      const ta = effectiveReleaseTs(a, nowMs);
      const tb = effectiveReleaseTs(b, nowMs);
      if (ta !== tb) return tb - ta;
      return compareCardId(a, b, true, isMain);
    });
  }
  return pool.slice().sort((a, b) => compareCardId(a, b, true, isMain));
}

/**
 * 通用筛选 + 排序（纯函数，易于自动化单测）
 * @param {object} f - { q, unit, characterId, attr, rarity, kind, sort, favOnly, recentDays }
 * @param {Array} cards - 卡面数组
 * @param {object} [opts] - { favSet?, keyFn?, nowMs?, hideNoThumb?, kindFn?, isMainSeries? }
 */
export function filterCards(f, cards = [], opts = {}) {
  let list = cards.slice();
  const q = (f.q || '').trim().toLowerCase();
  const now = opts.nowMs || Date.now();
  // 未输入搜索词时按开关隐藏无图占位卡；主动搜索编号/名称时始终放行不丢数据
  if (opts.hideNoThumb && !q) {
    list = list.filter(c => c.hasThumb !== false);
  }
  if (q) {
    list = list.filter(c =>
      (c.prefix || '').toLowerCase().includes(q)
      || (c.characterName || '').toLowerCase().includes(q)
      || (c.characterFullName || '').toLowerCase().includes(q)
      || (c.unitName || '').toLowerCase().includes(q)
      || String(c.id).includes(q)
      || (c.skillName || '').toLowerCase().includes(q));
  }
  if (f.unit) list = list.filter(c => c.unitName === f.unit);
  if (f.characterId) list = list.filter(c => String(c.characterId) === String(f.characterId));
  if (f.attr) list = list.filter(c => c.attr === f.attr);
  if (f.rarity === 'birthday') {
    list = list.filter(c => c.rarityType === 'rarity_birthday');
  } else if (f.rarity) {
    // 严格按 String 比较，杜绝 Number('SSR')=NaN 导致闪彩/Our Notes 筛空（T13）
    list = list.filter(c => String(c.rarity) === String(f.rarity));
  }
  if (f.kind) {
    const kindFn = typeof opts.kindFn === 'function' ? opts.kindFn : (c => String(c.cardKind || ''));
    list = list.filter(c => String(kindFn(c)) === String(f.kind));
  }
  if (f.favOnly && opts.favSet && opts.keyFn) {
    list = list.filter(c => opts.favSet.has(opts.keyFn(c)));
  }
  if (f.recentDays && Number(f.recentDays) > 0) {
    const cutoff = now - Number(f.recentDays) * 86400 * 1000;
    list = list.filter(c => {
      const ts = effectiveReleaseTs(c, now);
      return ts > 0 && ts >= cutoff;
    });
  }
  const isMain = opts.isMainSeries || null;
  if (f.sort === 'id_asc') {
    list.sort((a, b) => compareCardId(a, b, false, isMain));
  } else if (f.sort === 'release_desc') {
    list.sort((a, b) => {
      const ta = effectiveReleaseTs(a, now);
      const tb = effectiveReleaseTs(b, now);
      if (ta !== tb) return tb - ta;
      return compareCardId(a, b, true, isMain);
    });
  } else if (f.sort === 'release_asc') {
    list.sort((a, b) => {
      const ta = effectiveReleaseTs(a, now);
      const tb = effectiveReleaseTs(b, now);
      if (ta === 0 && tb !== 0) return 1; // 无上线时间的特殊卡仍排末尾
      if (tb === 0 && ta !== 0) return -1;
      if (ta !== tb) return ta - tb;
      return compareCardId(a, b, false, isMain);
    });
  } else {
    list.sort((a, b) => compareCardId(a, b, true, isMain));
  }
  return list;
}
