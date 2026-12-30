import { reel } from './reel.ts'
import { mountFilm } from './film.ts'
import { FONT_MONO, FONT_SANS, FONTS, FPS } from './spec.ts'
import { shotAt, shotIndex, type Shot } from './timeline.ts'
import './style.css'

const fontCss = FONTS.map(
  (font) =>
    `@font-face{font-family:"${font.family}";src:url("${font.url}") format("woff2");font-weight:${font.weight};font-display:swap;}`,
).join('')
const fontStyle = document.createElement('style')
fontStyle.textContent = fontCss
document.head.appendChild(fontStyle)
document.body.style.fontFamily = `"${FONT_MONO}", "${FONT_SANS}", sans-serif`

const frameEl = document.querySelector<HTMLCanvasElement>('#frame')
const readoutEl = document.querySelector<HTMLElement>('#readout')
const shotRowEl = document.querySelector<HTMLElement>('#shots')
if (!frameEl || !readoutEl || !shotRowEl) throw new Error('预览页面缺少画面或分镜控件')
const canvas = frameEl
const readout = readoutEl
const shotRow = shotRowEl

const params = new URLSearchParams(location.search)
const exportMode = params.get('export') === '1'
if (exportMode) document.body.classList.add('export')

const film = mountFilm(canvas)
let time = initialTime()
let playing = false
let looping = false
let loopShot: Shot | null = null
let last = 0
let frame = 0
let armed = false

for (const shot of reel.shots) {
  const button = document.createElement('button')
  button.type = 'button'
  button.textContent = shot.name
  button.dataset.name = shot.name
  button.addEventListener('click', () => seek(shot.start))
  shotRow.appendChild(button)
}

film.ready.then(() => {
  armed = true
  window.__renderAt = (t, samples = 1) => {
    time = t
    film.renderAt(t, samples)
    if (!exportMode) updateChrome()
  }
  window.__captureFeed = (t) => film.captureFeed(t)
  window.__ready = true
  if (exportMode) film.renderAt(time)
  else {
    seek(time)
    window.addEventListener('keydown', onKey)
  }
}).catch((err: unknown) => {
  const message = err instanceof Error ? err.message : String(err)
  window.__error = message
  window.__ready = true
  readout.textContent = message
})

function initialTime() {
  const named = params.get('shot')
  const shot = named ? reel.shots.find((item) => item.name === named) : undefined
  const raw = shot ? shot.start : Number(params.get('t') ?? '0')
  if (!Number.isFinite(raw)) return 0
  return clamp(raw)
}

function seek(t: number) {
  if (!armed) return
  time = clamp(t)
  if (looping) loopShot = shotAt(reel.shots, time >= reel.duration ? reel.duration - 1e-4 : time)
  paint()
}

function paint() {
  film.renderAt(time)
  updateChrome()
}

function updateChrome() {
  const shot = shotAt(reel.shots, time >= reel.duration ? reel.duration - 1e-4 : time)
  const loopMark = looping ? '  循环' : ''
  readout.textContent = `${shot.name}  ${formatTime(time)} / ${formatTime(reel.duration)}${loopMark}`
  for (const button of shotRow.querySelectorAll('button')) {
    button.classList.toggle('active', button.dataset.name === shot.name)
  }
}

function requestDraw() {
  if (frame) return
  frame = requestAnimationFrame((now) => {
    frame = 0
    if (playing) {
      const dt = Math.min(0.1, (now - last) / 1000)
      last = now
      time += dt
      if (looping && loopShot) {
        if (time >= loopShot.end || time < loopShot.start) time = loopShot.start
      } else if (time >= reel.duration) {
        time = reel.duration
        playing = false
      }
    }
    paint()
    if (playing) requestDraw()
  })
}

function togglePlay() {
  playing = !playing
  if (playing) {
    if (time >= reel.duration) time = looping && loopShot ? loopShot.start : 0
    last = performance.now()
    requestDraw()
  }
}

function stepShot(dir: number) {
  const index = shotIndex(reel.shots, time >= reel.duration ? time - 1e-4 : time)
  const next = Math.min(reel.shots.length - 1, Math.max(0, index + dir))
  seek(reel.shots[next].start)
}

function onKey(event: KeyboardEvent) {
  if (event.key === ' ' && !event.repeat) {
    event.preventDefault()
    togglePlay()
    return
  }
  if (event.key === 'ArrowRight') {
    event.preventDefault()
    seek(time + (event.shiftKey ? 5 : 1))
    return
  }
  if (event.key === 'ArrowLeft') {
    event.preventDefault()
    seek(time - (event.shiftKey ? 5 : 1))
    return
  }
  if (event.key === ',') {
    event.preventDefault()
    seek(time - 1 / FPS)
    return
  }
  if (event.key === '.') {
    event.preventDefault()
    seek(time + 1 / FPS)
    return
  }
  if (event.key === '[') {
    event.preventDefault()
    stepShot(-1)
    return
  }
  if (event.key === ']') {
    event.preventDefault()
    stepShot(1)
    return
  }
  if (event.key === 'l' || event.key === 'L') {
    event.preventDefault()
    looping = !looping
    loopShot = looping ? shotAt(reel.shots, time >= reel.duration ? reel.duration - 1e-4 : time) : null
    updateChrome()
    return
  }
  if (event.key === 'h' || event.key === 'H') {
    event.preventDefault()
    document.body.classList.toggle('hide-ui')
  }
}

function clamp(t: number) {
  return Math.min(reel.duration, Math.max(0, t))
}

function formatTime(t: number) {
  const frameIndex = Math.max(0, Math.round(t * FPS))
  const frames = frameIndex % FPS
  const totalSec = Math.floor(frameIndex / FPS)
  const min = Math.floor(totalSec / 60)
  const sec = totalSec % 60
  return `${min}:${String(sec).padStart(2, '0')}:${String(frames).padStart(2, '0')}`
}
