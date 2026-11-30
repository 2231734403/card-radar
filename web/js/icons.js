// 卡牌雷达 v2.1 统一矢量图标库（零外部依赖、单色自适应 currentColor）
// 含定制几何矢量小鲸鱼雷达主徽标（保留经典鲸鱼轮廓与腹纹，喷水柱化为同心雷达波纹）

/**
 * 定制几何矢量小鲸鱼雷达 SVG（40×40 坐标系）
 * @param {number} size 渲染宽高像素
 * @param {string} detailColor 眼睛与腹纹填充色（默认跟随当前主题渐变起色）
 */
export function whaleLogoSvg(size = 28, detailColor = 'var(--grad-a)') {
  return `<svg viewBox="0 0 40 40" width="${size}" height="${size}" fill="none" aria-hidden="true">
    <path d="M12.2 10.4 A3.5 3.5 0 0 1 17.4 10.4" stroke="#FFFFFF" stroke-width="1.85" stroke-linecap="round" opacity=".95"/>
    <path d="M9.7 7.5 A6.8 6.8 0 0 1 19.9 7.5" stroke="#FFFFFF" stroke-width="1.85" stroke-linecap="round" opacity=".58"/>
    <path d="M6.4 23.2 C6.4 16.0 10.8 12.6 16.6 12.6 C22.0 12.6 25.0 16.2 26.8 20.4 C27.6 22.0 28.8 22.2 29.8 20.6 C30.4 19.5 30.2 18.2 28.6 16.4 C28.0 15.7 28.6 14.5 29.7 14.7 C31.4 15.0 32.4 16.4 32.6 17.6 C33.5 16.6 34.8 15.8 36.2 16.1 C36.9 16.3 37.0 17.3 36.2 18.1 C34.5 19.8 33.4 20.6 32.6 21.8 C31.4 25.6 27.6 29.0 19.8 29.0 C11.4 29.0 6.4 27.4 6.4 23.2 Z" fill="#FFFFFF"/>
    <circle cx="12.6" cy="21.0" r="1.65" fill="${detailColor}"/>
    <path d="M7.2 25.0 C10.6 26.2 15.0 26.2 19.4 25.2" stroke="${detailColor}" stroke-width="1.45" stroke-linecap="round" opacity=".58"/>
    <path d="M11.6 26.8 L11.6 28.4 M14.8 26.9 L14.8 28.5 M18.0 26.6 L18.0 28.2" stroke="${detailColor}" stroke-width="1.25" stroke-linecap="round" opacity=".45"/>
  </svg>`;
}

const PATHS = {
  home: '<path d="M3 10.5 12 3l9 7.5"/><path d="M5.5 9.5V20h13V9.5"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  list: '<path d="M4 6h16M4 12h16M4 18h16"/>',
  star: '<polygon points="12 2.5 14.9 8.4 21.5 9.3 16.7 14 17.9 20.5 12 17.4 6.1 20.5 7.3 14 2.5 9.3 9.1 8.4 12 2.5"/>',
  starFill: '<polygon points="12 2.5 14.9 8.4 21.5 9.3 16.7 14 17.9 20.5 12 17.4 6.1 20.5 7.3 14 2.5 9.3 9.1 8.4 12 2.5" fill="currentColor"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
  book: '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v16H6.5A2.5 2.5 0 0 0 4 21.5z"/><path d="M4 5.5V21.5"/><path d="M8 7.5h8M8 11.5h6"/>',
  moon: '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M4.2 4.2l1.4 1.4M18.4 18.4l1.4 1.4M2.5 12h2M19.5 12h2M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4"/>',
  menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.6-3.6"/>',
  sliders: '<path d="M4 7h10M18 7h2M4 17h4M12 17h8"/><circle cx="16" cy="7" r="2"/><circle cx="10" cy="17" r="2"/>',
  download: '<path d="M12 4v11m0 0-4.5-4.5M12 15l4.5-4.5M5 20h14"/>',
  spark: '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8L19 15z"/>',
  compare: '<path d="M12 3v18"/><path d="M8 9l-3 3 3 3M16 9l3 3-3 3"/>',
  eye: '<path d="M2.5 12s3.5-6.5 9.5-6.5S21.5 12 21.5 12s-3.5 6.5-9.5 6.5S2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.6"/>',
  archive: '<rect x="3" y="4" width="18" height="4" rx="1"/><path d="M5 8v10a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8"/><path d="M10 13h4"/>',
  checkSquare: '<rect x="3.5" y="3.5" width="17" height="17" rx="3"/><path d="m8.2 12.2 2.6 2.6 5-5.4"/>',
  check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
  close: '<path d="M6 6l12 12M18 6 6 18"/>',
  trash: '<path d="M4 7h16"/><path d="M9.5 7V4.8a1 1 0 0 1 1-1h3a1 1 0 0 1 1 1V7"/><path d="M6.5 7l.9 12a1.8 1.8 0 0 0 1.8 1.6h5.6a1.8 1.8 0 0 0 1.8-1.6l.9-12"/>',
  refresh: '<path d="M20 11a8 8 0 1 0 2 5.3"/><path d="M20 4v7h-7"/>',
  keyboard: '<rect x="2.5" y="5.5" width="19" height="13" rx="2.5"/><path d="M6.5 10h.01M10 10h.01M13.5 10h.01M17 10h.01M7.5 14h9"/>',
  image: '<rect x="3" y="4" width="18" height="16" rx="2.5"/><circle cx="8.5" cy="9.5" r="1.5"/><path d="m3 16 5-4.5L13 16l3.2-2.8L21 17"/>',
  clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5v4.8l3.2 1.8"/>',
  alert: '<path d="M12 3.8 21 19.5H3L12 3.8z"/><path d="M12 10v4.2"/><circle cx="12" cy="16.8" r=".7" fill="currentColor"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  user: '<circle cx="12" cy="8.5" r="3.5"/><path d="M5 19.5a7 7 0 0 1 14 0"/>',
  arrowLeft: '<path d="M15 6l-6 6 6 6"/>',
  arrowRight: '<path d="M9 6l6 6-6 6"/>',
  chevronDown: '<path d="m6 9 6 6 6-6"/>',
  upload: '<path d="M12 16V5m0 0-4.5 4.5M12 5l4.5 4.5M5 20h14"/>',
  folder: '<path d="M3.5 6.5A2 2 0 0 1 5.5 4.5h4l2 2h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/>',
  target: '<circle cx="12" cy="12" r="7.5"/><circle cx="12" cy="12" r="2.2"/><path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5"/>',
};

/**
 * 输出统一 1.75px 线性内联 SVG 图标
 * @param {string} name 图标名称
 * @param {number} size 尺寸（px）
 * @param {string} cls 附加 class
 */
export function icon(name, size = 16, cls = '') {
  const body = PATHS[name] || PATHS.spark;
  const classAttr = cls ? ` class="svg-ico ${cls}"` : ' class="svg-ico"';
  return `<svg${classAttr} viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${body}</svg>`;
}
