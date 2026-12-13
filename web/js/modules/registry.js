// 四游戏模块统一注册表（单一前端配置真源）
// 扩充新游戏只需在此追加一项，首页/图鉴/详情/侧栏/收藏/主题自动接管。

export const ATTR_COLORS = {
  cool: '#4f8ef7',
  cute: '#f76fa4',
  happy: '#f7a94f',
  pure: '#55c96e',
  mysterious: '#9b6ef7',
};
export const ATTR_NAMES = {
  cool: 'Cool', cute: 'Cute', happy: 'Happy', pure: 'Pure', mysterious: 'Mysterious',
};

export const BANDORI_ATTR_COLORS = {
  powerful: '#ff396a',
  cool: '#49c1e8',
  pure: '#5ee282',
  happy: '#f6a231',
};
export const BANDORI_ATTR_NAMES = {
  powerful: 'Powerful', cool: 'Cool', pure: 'Pure', happy: 'Happy',
};

export const ONOTES_ATTR_COLORS = {
  Red: '#ff396a',
  Blue: '#49c1e8',
  Green: '#5ee282',
  Yellow: '#f6c231',
  Purple: '#9b6ef7',
};
export const ONOTES_ATTR_NAMES = {
  Red: '紅赤', Blue: '紺碧', Green: '翡翠', Yellow: '山吹', Purple: '紫苑',
};
export const ONOTES_RARITY_ICON = {
  R: 'R', SR: 'SR', SSR: 'SSR', BD: 'BD', 特殊: 'EX',
};

export const MODULES = [
  {
    id: 'pjsk',
    apiMod: 'pjsk',
    routeId: 'pjsk',
    name: 'PJSK 卡面',
    galleryTitle: 'PJSK 卡面画廊',
    shortName: 'PJSK',
    icon: '🐳',
    accentColor: '#0D9488',
    theme: 'pjsk',
    schedule: '每两周 · 周一 09:00',
    sourceName: 'pjsk.moe（JP 服务器 · 中文显示）',
    heroDesc: '本地常驻轻量缩略图，按需即取 PNG 无损原图与 AI 4K 超分。',
    cardsDesc: '浏览本地镜像的全部 PJSK 卡面，支持两级联动筛选、批量超分与收藏管理。',
    unitLabel: '组合',
    unitOrder: [
      'Leo/need', 'MORE MORE JUMP!', 'Vivid BAD SQUAD',
      'Wonderlands×Showtime', '25时，Nightcord见。', '虚拟歌手',
    ],
    specialUnits: [],
    attrColors: ATTR_COLORS,
    attrNames: ATTR_NAMES,
    rarityChips: [
      { v: '4', label: '4★' }, { v: '3', label: '3★' }, { v: '2', label: '2★' },
      { v: '1', label: '1★' }, { v: 'birthday', label: '生日' },
    ],
    kindLabel: '',
    kindChips: [],
    compositeKey: false,
    emptyCmd: 'scripts\\run_scrape.cmd',
    latestSort: 'id_desc',
    defaultArtKind: c => (c.trainable ? 'after_training' : 'normal'),
    detailHash: c => `#/card/${c.id}`,
    thumbUrl: (c, kind = null) => {
      const k = kind || (c.trainable ? 'after_training' : 'normal');
      return `/api/v2/modules/pjsk/thumbs/${c.id}/${k}`;
    },
    fallbackThumbUrl: c => `/api/v2/modules/pjsk/thumbs/${c.id}/normal`,
  },
  {
    id: 'bandori',
    apiMod: 'bandori',
    routeId: 'bandori',
    name: '邦多利卡面',
    galleryTitle: '邦多利卡面画廊',
    shortName: '邦多利',
    icon: '🎸',
    accentColor: '#E82A6B',
    theme: 'bandori',
    schedule: '每两周 · 周一 09:20',
    sourceName: 'bestdori.com（双服时间 · 简体）',
    heroDesc: '完整收录日服与国服上线时间，支持乐团两级筛选与无损 PNG 原图下载。',
    cardsDesc: '浏览本地镜像的全部邦多利卡面，支持乐团、角色与属性联动筛选及批量处理。',
    unitLabel: '乐团',
    unitOrder: [
      "Poppin'Party", 'Afterglow', 'Hello, Happy World!', 'Pastel*Palettes',
      'Roselia', 'Morfonica', 'RAISE A SUILEN', 'MyGO!!!!!',
    ],
    specialUnits: [],
    attrColors: BANDORI_ATTR_COLORS,
    attrNames: BANDORI_ATTR_NAMES,
    rarityChips: [
      { v: '5', label: '5★' }, { v: '4', label: '4★' }, { v: '3', label: '3★' },
      { v: '2', label: '2★' }, { v: '1', label: '1★' },
    ],
    kindLabel: '卡面来源',
    kindChips: [
      { v: 'main', label: '本体卡面' },
      { v: 'cn_exclusive', label: '国服独占' },
      { v: 'special', label: '特殊 / 活动' },
    ],
    isMainSeries: c => Number(c.id) < 3000,
    cardGroup: c => {
      const id = Number(c.id);
      if (id < 3000) return 'main';
      if (id >= 10000 && id < 90000) return 'cn_exclusive';
      return 'special';
    },
    compositeKey: false,
    emptyCmd: 'scripts\\run_bandori_scrape.cmd',
    latestSort: 'release_desc',
    defaultArtKind: c => (c.trainable ? 'after_training' : 'normal'),
    detailHash: c => `#/bandori/card/${c.id}`,
    thumbUrl: (c, kind = null) => {
      const k = kind || (c.trainable ? 'after_training' : 'normal');
      return `/api/v2/modules/bandori/thumbs/${c.id}/${k}`;
    },
    fallbackThumbUrl: c => `/api/v2/modules/bandori/thumbs/${c.id}/normal`,
  },
  {
    id: 'onotes',
    apiMod: 'onotes',
    routeId: 'onotes',
    name: 'Our Notes 卡面',
    galleryTitle: 'Our Notes 卡面画廊',
    shortName: 'Our Notes',
    icon: '🎶',
    accentColor: '#7B68EE',
    theme: 'onotes',
    schedule: '每两周 · 周一 10:00',
    sourceName: 'bdon.moe（Moenotes · 简体）',
    heroDesc: '角色卡与支援卡复合索引，支持 1440×1920 高清无损原图直出与超分。',
    cardsDesc: '浏览本地镜像的全部 Our Notes 角色卡与支援卡，支持五属性与稀有度筛选。',
    unitLabel: '乐队',
    unitOrder: ['MyGO!!!!!', 'Ave Mujica', '梦限大MewType', 'millsage', '一家Dumb Rock!'],
    specialUnits: [],
    attrColors: ONOTES_ATTR_COLORS,
    attrNames: ONOTES_ATTR_NAMES,
    rarityChips: [
      { v: 'SSR', label: 'SSR' }, { v: 'SR', label: 'SR' }, { v: 'R', label: 'R' },
      { v: 'BD', label: 'BD' }, { v: '特殊', label: 'EX' },
    ],
    kindLabel: '卡面种类',
    kindChips: [
      { v: 'card', label: '角色卡' }, { v: 'support', label: '支援卡' },
    ],
    compositeKey: true,
    emptyCmd: 'scripts\\run_onotes_scrape.cmd',
    latestSort: 'release_desc',
    defaultArtKind: c => (c.cardKind === 'support' ? 'support' : 'card'),
    detailHash: c => `#/onotes/card/${c.cardKind === 'support' ? 'support' : 'card'}/${c.id}`,
    thumbUrl: (c, kind = null) => {
      const k = kind || (c.cardKind === 'support' ? 'support' : 'card');
      return `/api/v2/modules/onotes/thumbs/${c.id}/${k}`;
    },
    fallbackThumbUrl: c => `/api/v2/modules/onotes/thumbs/${c.id}/${c.cardKind === 'support' ? 'support' : 'card'}`,
  },
  {
    id: 'sc',
    apiMod: 'shinycolors',
    routeId: 'sc',
    name: '闪彩卡面',
    galleryTitle: '闪彩卡面画廊',
    shortName: '闪彩',
    icon: '✨',
    accentColor: '#2E9FD6',
    theme: 'sc',
    schedule: '每两周 · 周一 09:40',
    sourceName: 'shinycolors.moe + gameo 2×',
    heroDesc: '优先抓取 2272×1280 高清档并无损转存 PNG，完整支持 Fes 特训立绘。',
    cardsDesc: '浏览本地镜像的全部闪耀色彩卡面，支持主组合、特殊组合与 P/S 卡种筛选。',
    unitLabel: '组合',
    unitOrder: [
      'illumination STARS', "L'Antica", '放課後クライマックスガールズ',
      'ALSTROEMERIA', 'Straylight', 'noctchill', 'SHHis', 'CoMETIK',
    ],
    specialUnits: ['２８３プロ', 'B小町', '劇団ララライ'],
    attrColors: {},
    attrNames: {},
    rarityChips: [
      { v: 'UR', label: 'UR' }, { v: 'SSR', label: 'SSR' }, { v: 'SR', label: 'SR' },
      { v: 'R', label: 'R' }, { v: 'N', label: 'N' },
    ],
    kindLabel: '卡面种类',
    kindChips: [
      { v: 'P', label: 'Produce' }, { v: 'S', label: 'Support' },
    ],
    compositeKey: false,
    emptyCmd: 'scripts\\run_shinycolors_scrape.cmd',
    latestSort: 'release_desc',
    defaultArtKind: c => (c.trainable ? 'fes' : 'normal'),
    detailHash: c => `#/sc/card/${c.id}`,
    thumbUrl: (c, kind = null) => {
      const k = kind || (c.trainable ? 'fes' : 'normal');
      return `/api/v2/modules/shinycolors/thumbs/${c.id}/${k}`;
    },
    fallbackThumbUrl: c => `/api/v2/modules/shinycolors/thumbs/${c.id}/normal`,
  },
];

export function getModule(key) {
  const k = String(key || 'pjsk').toLowerCase();
  return MODULES.find(m => m.id === k || m.apiMod === k || m.routeId === k) || MODULES[0];
}

export function cardUniqueKey(modKey, card) {
  const mod = getModule(modKey);
  const kind = mod.compositeKey ? (card.cardKind === 'support' ? 'support' : 'card') : 'card';
  return `${mod.apiMod}:${kind}:${card.id}`;
}
