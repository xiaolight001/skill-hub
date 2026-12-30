export const WIDTH = 1920
export const HEIGHT = 1080
export const FPS = 60
/** 快门占一帧时间的比例。正式导出在这段时间里取 8 次，草稿取 1 次。 */
export const SHUTTER = 0.2

export const GRID = 0x93c0dc
export const BACKDROP = 0xd7ebf7

/** 白字黑描边。48px 时描边为 8。中文与拉丁字距分开。 */
export const STROKE_RATIO = 8 / 48
export const TRACK_CJK = '0.12em'
export const TRACK_LATIN = '0.06em'

export const FONT_MONO = 'IBM Plex Mono'
export const FONT_SANS = 'Noto Sans SC'
export const FONTS = [
  { family: FONT_MONO, url: '/assets/fonts/IBMPlexMono-500.woff2', weight: '500' },
  { family: FONT_SANS, url: '/assets/fonts/NotoSansSC-500.woff2', weight: '500' },
] as const
