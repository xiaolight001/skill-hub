import * as THREE from 'three'
import { reel } from './reel.ts'
import { createCard } from './shots/card.ts'
import {
  BACKDROP,
  FONT_MONO,
  FONT_SANS,
  FONTS,
  FPS,
  GRID,
  HEIGHT,
  SHUTTER,
  STROKE_RATIO,
  TRACK_CJK,
  TRACK_LATIN,
  WIDTH,
} from './spec.ts'
import { lineAt, shotAt, type Shot } from './timeline.ts'

export type Film = {
  ready: Promise<void>
  /** 把片长时间 t 画到画布上。samples 为 1 时画该时刻；大于 1 时在快门内取平均。 */
  renderAt: (t: number, samples?: number) => void
  /** 没有单独小窗时，导出的就是整幅画面。 */
  captureFeed: (t: number) => string
}

export function mountFilm(canvas: HTMLCanvasElement): Film {
  canvas.width = WIDTH
  canvas.height = HEIGHT
  const context = canvas.getContext('2d', { willReadFrequently: true })
  if (!context) throw new Error('无法创建画面画布')
  const paint = context

  const glCanvas = document.createElement('canvas')
  glCanvas.width = WIDTH
  glCanvas.height = HEIGHT
  const renderer = new THREE.WebGLRenderer({ canvas: glCanvas, antialias: true, alpha: false })
  renderer.setSize(WIDTH, HEIGHT, false)
  renderer.setPixelRatio(1)
  renderer.outputColorSpace = THREE.SRGBColorSpace
  renderer.toneMapping = THREE.NoToneMapping

  const scene = new THREE.Scene()
  scene.background = new THREE.Color(BACKDROP)
  const camera = new THREE.PerspectiveCamera(40, WIDTH / HEIGHT, 0.05, 40)
  scene.add(new THREE.AmbientLight(0xffffff, 0.7))
  const sun = new THREE.DirectionalLight(0xffffff, 1.4)
  sun.position.set(3, 6, 4)
  scene.add(sun)
  const grid = new THREE.GridHelper(12, 24, GRID, GRID)
  scene.add(grid)
  const box = new THREE.Mesh(
    new THREE.BoxGeometry(0.8, 0.5, 0.8),
    new THREE.MeshStandardMaterial({ color: BACKDROP, roughness: 0.6, metalness: 0.05 }),
  )
  scene.add(box)
  const applyCard = createCard(camera, box)

  let readyToDraw = false
  const ready = (async () => {
    await loadFonts()
    readyToDraw = true
  })()

  function renderAt(t: number, samples = 1) {
    if (!readyToDraw) throw new Error('画面尚未准备好')
    const count = Math.max(1, Math.round(samples))
    if (count === 1) {
      drawSample(t)
      return
    }
    const acc = new Float32Array(WIDTH * HEIGHT * 4)
    const span = SHUTTER / FPS
    for (let i = 0; i < count; i++) {
      const u = i / (count - 1)
      drawSample(t + (u - 0.5) * span)
      const img = paint.getImageData(0, 0, WIDTH, HEIGHT)
      for (let p = 0; p < acc.length; p++) acc[p] += img.data[p]
    }
    const out = paint.createImageData(WIDTH, HEIGHT)
    for (let p = 0; p < acc.length; p++) out.data[p] = Math.round(acc[p] / count)
    paint.putImageData(out, 0, 0)
  }

  function drawSample(t: number) {
    applyCard(t)
    renderer.render(scene, camera)
    paint.drawImage(glCanvas, 0, 0, WIDTH, HEIGHT)
    drawHud(paint, t)
  }

  function captureFeed(t: number) {
    renderAt(t)
    return canvas.toDataURL('image/png')
  }

  return { ready, renderAt, captureFeed }
}

async function loadFonts() {
  const loaded = await Promise.all(
    FONTS.map((font) => new FontFace(font.family, `url(${font.url})`, { weight: font.weight }).load()),
  )
  for (const face of loaded) document.fonts.add(face)
}

function labelAt(shot: Shot, t: number) {
  if (shot.labels.length === 0) return ''
  let text = shot.labels[0].text
  for (const part of shot.labels) {
    if (t >= part.start) text = part.text
    else break
  }
  return text
}

function drawHud(ctx: CanvasRenderingContext2D, t: number) {
  const shot = shotAt(reel.shots, t)
  const label = labelAt(shot, t)
  if (label) drawShotLabel(ctx, label)
  if (shot.lines.length === 0) return
  const line = lineAt(shot, t)
  let y = HEIGHT - 36
  drawOutlined(ctx, line.en, WIDTH / 2, y, 28, 'center')
  y -= 48
  drawOutlined(ctx, line.text, WIDTH / 2, y, 34, 'center')
  if (shot.aside) {
    drawOutlined(ctx, shot.aside, WIDTH / 2, y - 44, fit(ctx, shot.aside, WIDTH - 160, 28), 'center')
  }
}

function drawShotLabel(ctx: CanvasRenderingContext2D, text: string) {
  const size = fit(ctx, text, WIDTH - 160, 48)
  drawOutlined(ctx, text, 72, 68, size, 'left', 'top')
}

function drawOutlined(
  ctx: CanvasRenderingContext2D,
  text: string,
  x: number,
  y: number,
  size: number,
  align: CanvasTextAlign,
  baseline: CanvasTextBaseline = 'middle',
) {
  ctx.textAlign = align
  ctx.textBaseline = baseline
  ctx.letterSpacing = track(text)
  ctx.font = fontFor(text, size)
  ctx.lineJoin = 'round'
  ctx.miterLimit = 2
  ctx.lineWidth = size * STROKE_RATIO
  ctx.strokeStyle = '#000'
  ctx.strokeText(text, x, y)
  ctx.fillStyle = '#fff'
  ctx.fillText(text, x, y)
  ctx.letterSpacing = '0px'
}

function track(text: string) {
  return /[\u3400-\u9fff]/.test(text) ? TRACK_CJK : TRACK_LATIN
}

function fontFor(text: string, px: number) {
  const cjk = /[\u3400-\u9fff]/.test(text)
  const family = cjk ? `"${FONT_SANS}", sans-serif` : `"${FONT_MONO}", sans-serif`
  return `500 ${px}px ${family}`
}

function fit(ctx: CanvasRenderingContext2D, text: string, maxWidth: number, px: number) {
  const prev = ctx.letterSpacing
  ctx.letterSpacing = track(text)
  let size = px
  while (size > 28) {
    ctx.font = fontFor(text, size)
    if (ctx.measureText(text).width <= maxWidth) break
    size -= 2
  }
  ctx.letterSpacing = prev
  return size
}
