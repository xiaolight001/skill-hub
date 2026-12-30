export type Line = {
  /** 相对这一镜开头的秒数。排进成片后会换成绝对时间。 */
  at: number
  /** 中文字幕，只占一行。放不下就拆成下一句，不在画面里换行。 */
  text: string
  /** 英文翻译，排在这句中文下面。 */
  en: string
}

/** 屏幕字的一段。时刻相对这一镜开头。 */
export type LabelDraft = {
  text: string
  /** 与这一镜的第几句同时换。从 0 计。 */
  atLine?: number
  /** 相对本镜开头的秒。与 atLine 二选一。多段都不写时刻时，按镜长均分。 */
  at?: number
}

/** 一条音效。时刻相对这一镜开头。 */
export type CueDraft = {
  at: number
  /** `audio/sfx/` 下的文件名。 */
  file: string
  /** 相对旁白音量 1。不写则用 0.3，低于旁白。 */
  gain?: number
  /** 循环铺到这一镜的这一秒。不写就只播一遍素材。 */
  until?: number
}

/** 写成片时只写时长。绝对起止由排片算出来。 */
export type ShotDraft = {
  name: string
  duration: number
  /** 这一镜结束后的转场秒数，不计入本镜时长。 */
  transition?: number
  labels: LabelDraft[]
  aside?: string
  lines: Line[]
  cues?: CueDraft[]
}

export type Shot = {
  name: string
  duration: number
  start: number
  end: number
  /** 各段屏幕字。start 已换成成片绝对时间。 */
  labels: Array<{ start: number; text: string }>
  /** 各段用间隔号接起来。画面上显示的是当前这一段。 */
  label: string
  aside?: string
  /** 旁白的 start 已换成成片绝对时间。 */
  lines: Array<{ start: number; text: string; en: string }>
  /** 音效的 start 已换成成片绝对时间。until 有值时循环到该时刻。 */
  cues: Cue[]
}

export type Cue = {
  start: number
  file: string
  gain: number
  until?: number
}

export type Transition = {
  after: string
  duration: number
  start: number
  end: number
}

export function layout(drafts: ShotDraft[]) {
  if (drafts.length === 0) throw new Error('分镜表是空的')
  const names = new Set<string>()
  const shots: Shot[] = []
  const transitions: Transition[] = []
  let cursor = 0
  for (const draft of drafts) {
    if (names.has(draft.name)) throw new Error(`镜名重复：${draft.name}`)
    names.add(draft.name)
    if (draft.duration <= 0) throw new Error(`镜「${draft.name}」没有时长`)
    if (draft.lines.length > 0 && draft.lines[0].at !== 0) {
      throw new Error(`镜「${draft.name}」的第一句没有从本镜开始`)
    }
    for (let j = 0; j < draft.lines.length; j++) {
      const line = draft.lines[j]
      if (line.at < 0 || line.at >= draft.duration) {
        throw new Error(`镜「${draft.name}」的旁白落在镜外`)
      }
      if (j > 0 && line.at <= draft.lines[j - 1].at) {
        throw new Error(`镜「${draft.name}」的旁白时间没有往后排`)
      }
    }
    const start = cursor
    const end = start + draft.duration
    const labels = placeLabels(draft, start)
    shots.push({
      name: draft.name,
      duration: draft.duration,
      start,
      end,
      labels,
      label: labels.map((part) => part.text).join(' · '),
      aside: draft.aside,
      lines: draft.lines.map((line) => ({
        start: start + line.at,
        text: line.text,
        en: line.en,
      })),
      cues: placeCues(draft, start),
    })
    cursor = end
    if (draft.transition !== undefined) {
      if (draft.transition <= 0) throw new Error(`镜「${draft.name}」的转场没有时长`)
      transitions.push({
        after: draft.name,
        duration: draft.transition,
        start: cursor,
        end: cursor + draft.transition,
      })
      cursor += draft.transition
    }
  }
  return { shots, transitions, duration: cursor }
}

function placeCues(draft: ShotDraft, start: number): Cue[] {
  return (draft.cues ?? []).map((cue) => {
    if (!/^[a-z0-9-]+\.wav$/.test(cue.file)) {
      throw new Error(`镜「${draft.name}」的音效文件名不对`)
    }
    if (cue.at < 0 || cue.at >= draft.duration) {
      throw new Error(`镜「${draft.name}」的音效落在镜外`)
    }
    if (cue.until !== undefined && (cue.until <= cue.at || cue.until > draft.duration)) {
      throw new Error(`镜「${draft.name}」的音效没有铺在镜内`)
    }
    if (cue.gain !== undefined && !(cue.gain > 0 && cue.gain <= 1)) {
      throw new Error(`镜「${draft.name}」的音效音量要在 0 和 1 之间`)
    }
    return {
      start: start + cue.at,
      file: cue.file,
      gain: cue.gain ?? 0.3,
      until: cue.until === undefined ? undefined : start + cue.until,
    }
  })
}

function placeLabels(draft: ShotDraft, start: number) {
  const parts = draft.labels
  if (parts.length === 0) return []
  const timed = parts.some((part) => part.at !== undefined || part.atLine !== undefined)
  if (!timed) {
    const step = draft.duration / parts.length
    return parts.map((part, index) => ({ start: start + index * step, text: part.text }))
  }
  return parts.map((part, index) => {
    let at = 0
    if (part.atLine !== undefined) {
      const line = draft.lines[part.atLine]
      if (!line) throw new Error(`镜「${draft.name}」的屏幕字指向不存在的句子`)
      at = line.at
    } else if (part.at !== undefined) {
      at = part.at
    } else if (index !== 0) {
      throw new Error(`镜「${draft.name}」的屏幕字要写时刻，或全部不写`)
    }
    if (at < 0 || at >= draft.duration) throw new Error(`镜「${draft.name}」的屏幕字落在镜外`)
    return { start: start + at, text: part.text }
  })
}

/** 时间落在哪一镜。转场仍算上一镜，片尾落在最后一镜。 */
export function shotAt(shots: Shot[], t: number): Shot {
  let hit = shots[0]
  for (const shot of shots) {
    if (t >= shot.start) hit = shot
    else break
  }
  return hit
}

/** 当前这一句旁白。句与句的边界算下一句。 */
export function lineAt(shot: Shot, t: number): { start: number; text: string; en: string } {
  let hit = shot.lines[0]
  for (const line of shot.lines) {
    if (t >= line.start) hit = line
    else break
  }
  return hit
}

/** 某一句相对这一镜开头的秒数。 */
export function lineOffset(shot: Shot, index: number) {
  const line = shot.lines[index]
  if (!line) throw new Error(`镜「${shot.name}」没有第 ${index + 1} 句`)
  return line.start - shot.start
}

export function shotIndex(shots: Shot[], t: number): number {
  const name = shotAt(shots, t).name
  return shots.findIndex((shot) => shot.name === name)
}
