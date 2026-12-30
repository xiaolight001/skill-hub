import { layout, type Shot, type ShotDraft } from './timeline.ts'

/** 分镜只写时长。绝对起止由 layout 排出来。示例两镜，换成本片的表。 */
const drafts: ShotDraft[] = [
  {
    name: '01镜',
    duration: 4,
    transition: 1.2,
    labels: [{ text: '屏幕字' }],
    lines: [{ at: 0, text: '换成这一镜的旁白。', en: 'Replace with this shot’s narration.' }],
  },
  {
    name: '02镜',
    duration: 4,
    labels: [{ text: '下一镜' }],
    lines: [{ at: 0, text: '第二句也从本镜开头写时刻。', en: 'The next line also starts from this shot.' }],
  },
]

const placed = layout(drafts)

export const reel = {
  duration: placed.duration,
  shots: placed.shots,
  transitions: placed.transitions,
}

export function shotByName(name: string): Shot {
  const shot = reel.shots.find((item) => item.name === name)
  if (!shot) throw new Error(`没有这一镜：${name}`)
  return shot
}
