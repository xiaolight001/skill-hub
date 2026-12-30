import fs from 'node:fs'

/** 与成片 0 对齐的整轨。导出区间用 -ss 切开。 */
export type Stem = {
  path: string
  volume: number
}

/** 一条已经换成成片绝对时间的音效。until 有值时循环到该时刻。 */
export type Hit = {
  path: string
  start: number
  until?: number
  gain: number
  /** 素材秒数。 */
  duration: number
  /** 单声道采样数，循环长度按它对齐。 */
  samples: number
}

export function readWav(file: string) {
  const buf = fs.readFileSync(file)
  if (buf.toString('ascii', 0, 4) !== 'RIFF' || buf.toString('ascii', 8, 12) !== 'WAVE') {
    throw new Error(`音效不是 wav：${file}`)
  }
  let rate = 0
  let channels = 0
  let bits = 0
  let dataBytes = 0
  let offset = 12
  while (offset + 8 <= buf.length) {
    const id = buf.toString('ascii', offset, offset + 4)
    const size = buf.readUInt32LE(offset + 4)
    const start = offset + 8
    if (id === 'fmt ') {
      channels = buf.readUInt16LE(start + 2)
      rate = buf.readUInt32LE(start + 4)
      bits = buf.readUInt16LE(start + 14)
    } else if (id === 'data') {
      dataBytes = size
      break
    }
    offset = start + size + (size % 2)
  }
  if (!rate || !channels || !bits || !dataBytes) throw new Error(`音效读不出时长：${file}`)
  const samples = dataBytes / (channels * (bits / 8))
  if (!Number.isInteger(samples)) throw new Error(`音效采样数不是整数：${file}`)
  return { seconds: samples / rate, samples }
}

/**
 * 视频占输入 0。整轨和音效从 1 起。
 * 音效铺不满导出区间时补齐，避免短素材把成片截断。
 */
export function mixGraph(from: number, seconds: number, stems: Stem[], hits: Hit[]) {
  const to = from + seconds
  const args: string[] = []
  const chains: string[] = []
  const labels: string[] = []
  let index = 1

  for (const stem of stems) {
    args.push('-ss', from.toFixed(3), '-t', seconds.toFixed(3), '-i', stem.path)
    const label = `a${index}`
    chains.push(`[${index}:a]volume=${stem.volume.toFixed(3)}[${label}]`)
    labels.push(`[${label}]`)
    index += 1
  }

  for (const hit of hits) {
    const end = hit.until ?? hit.start + hit.duration
    if (end <= from + 1e-4 || hit.start >= to - 1e-4) continue
    const label = `s${index}`
    if (hit.until !== undefined) {
      const playFrom = Math.max(hit.start, from)
      const playTo = Math.min(end, to)
      const into = (playFrom - hit.start) % hit.duration
      const playLen = playTo - playFrom
      const delay = Math.round((playFrom - from) * 1000)
      args.push('-i', hit.path)
      chains.push(
        `[${index}:a]aloop=loop=-1:size=${hit.samples},atrim=start=${into.toFixed(4)}:end=${(into + playLen).toFixed(4)},asetpts=PTS-STARTPTS,aformat=channel_layouts=stereo,volume=${hit.gain.toFixed(3)},adelay=${delay}:all=1[${label}]`,
      )
    } else {
      const into = Math.max(0, from - hit.start)
      if (into >= hit.duration - 1e-3) continue
      const delay = Math.round(Math.max(0, hit.start - from) * 1000)
      if (into > 0) args.push('-ss', into.toFixed(4))
      args.push('-i', hit.path)
      chains.push(
        `[${index}:a]aformat=channel_layouts=stereo,volume=${hit.gain.toFixed(3)},adelay=${delay}:all=1[${label}]`,
      )
    }
    labels.push(`[${label}]`)
    index += 1
  }

  if (labels.length === 0) return null
  const pad = `apad=whole_dur=${seconds.toFixed(3)},atrim=0:${seconds.toFixed(3)}`
  if (labels.length === 1) {
    return { args, filter: chains[0].replace(/\[[^\]]+\]$/, `,${pad}[a]`) }
  }
  chains.push(
    `${labels.join('')}amix=inputs=${labels.length}:duration=longest:normalize=0:dropout_transition=0,${pad}[a]`,
  )
  return { args, filter: chains.join(';') }
}
