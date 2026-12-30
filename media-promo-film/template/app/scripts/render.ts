import { spawn, type ChildProcess } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium, type Page } from 'playwright-core'
import { mixGraph, readWav, type Hit, type Stem } from '../src/audio-mix.ts'
import { reel } from '../src/reel.ts'
import { FPS, HEIGHT, WIDTH } from '../src/spec.ts'
import { shotAt } from '../src/timeline.ts'

const appDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')

type Mode = 'video' | 'stills'

async function main() {
  const args = parseArgs(process.argv.slice(2))
  if (args.feed) await renderFeeds(args)
  else if (args.mode === 'stills') await renderStills(args)
  else await renderVideo(args)
}

async function renderFeeds(args: ReturnType<typeof parseArgs>) {
  fs.mkdirSync(args.feed, { recursive: true })
  await withPage(async (page) => {
    for (let i = 0; i < args.times.length; i++) {
      const t = args.times[i]
      if (!Number.isFinite(t)) throw new Error('--t 里有无法识别的时间')
      const url = await page.evaluate((time) => window.__captureFeed!(time), t)
      const png = Buffer.from(url.replace(/^data:image\/png;base64,/, ''), 'base64')
      const shot = shotAt(reel.shots, t)
      const file = path.join(args.feed, `${String(i).padStart(2, '0')}-${shot.name}.png`)
      fs.writeFileSync(file, png)
      console.log(file)
    }
  })
}

function parseArgs(argv: string[]) {
  const tokens = [...argv]
  const head = tokens[0]
  const mode: Mode = head === 'stills' ? 'stills' : 'video'
  if (head === 'stills' || head === 'video') tokens.shift()
  const from = numberArg(tokens, '--from', 0)
  const to = numberArg(tokens, '--to', reel.duration)
  const samples = numberArg(tokens, '--samples', 1)
  const out = stringArg(tokens, '--out', mode === 'stills' ? '../out/stills' : '../out/draft.mp4')
  const times = stringArg(tokens, '--t', '')
  const feed = stringArg(tokens, '--feed', '')
  if (tokens.length > 0) throw new Error(`无法识别的参数：${tokens.join(' ')}`)
  if (samples < 1) throw new Error('--samples 至少为 1')
  return {
    mode,
    from,
    to,
    samples: Math.round(samples),
    out: path.resolve(process.cwd(), out),
    times: times ? times.split(',').map((item) => Number(item)) : reel.shots.map((shot) => shot.start),
    feed: feed ? path.resolve(process.cwd(), feed) : '',
  }
}

function stringArg(argv: string[], flag: string, fallback: string) {
  const index = argv.indexOf(flag)
  if (index < 0) return fallback
  const value = argv[index + 1]
  if (!value || value.startsWith('--')) throw new Error(`${flag} 需要一个值`)
  argv.splice(index, 2)
  return value
}

function numberArg(argv: string[], flag: string, fallback: number) {
  const text = stringArg(argv, flag, '')
  if (!text) return fallback
  const value = Number(text)
  if (!Number.isFinite(value)) throw new Error(`${flag} 不是数字`)
  return value
}

async function renderStills(args: ReturnType<typeof parseArgs>) {
  fs.mkdirSync(args.out, { recursive: true })
  await withPage(async (page) => {
    for (let i = 0; i < args.times.length; i++) {
      const t = args.times[i]
      if (!Number.isFinite(t)) throw new Error('--t 里有无法识别的时间')
      const png = await capture(page, t, args.samples)
      assertPng(png)
      const shot = shotAt(reel.shots, t)
      const file = path.join(args.out, `${String(i).padStart(2, '0')}-${shot.name}.png`)
      fs.writeFileSync(file, png)
      console.log(file)
    }
  })
}

async function renderVideo(args: ReturnType<typeof parseArgs>) {
  const i0 = Math.round(args.from * FPS)
  const i1 = Math.round(args.to * FPS)
  if (i1 <= i0) throw new Error('导出区间是空的')
  fs.mkdirSync(path.dirname(args.out), { recursive: true })
  const seconds = (i1 - i0) / FPS
  console.log(`导出 ${args.from}–${args.to} 秒，${i1 - i0} 帧，每帧 ${args.samples} 次采样`)
  const ffmpeg = spawn(ffmpegBin(), ffmpegArgs(args.out, args.samples, args.from, seconds), {
    stdio: ['pipe', 'inherit', 'inherit'],
    windowsHide: true,
  })
  const closed = new Promise<number>((resolve, reject) => {
    ffmpeg.on('error', reject)
    ffmpeg.on('close', resolve)
  })
  try {
    await withPage(async (page) => {
      for (let i = i0; i < i1; i++) {
        const png = await capture(page, i / FPS, args.samples)
        if (i === i0) assertPng(png)
        if (!ffmpeg.stdin.write(png)) {
          await new Promise((resolve) => ffmpeg.stdin.once('drain', resolve))
        }
        if ((i - i0) % FPS === 0) console.log(`${((i - i0) / FPS).toFixed(0)} / ${seconds.toFixed(0)} 秒`)
      }
    })
  } finally {
    ffmpeg.stdin.end()
  }
  const code = await closed
  if (code !== 0) throw new Error(`ffmpeg 退出码 ${code}`)
  console.log(args.out)
}

function ffmpegArgs(out: string, samples: number, from: number, seconds: number) {
  const audio = audioMix(from, seconds)
  const video = [
    '-y',
    '-f', 'image2pipe',
    '-framerate', String(FPS),
    '-i', 'pipe:0',
  ]
  const encode = [
    '-c:v', 'libx264',
    '-pix_fmt', 'yuv420p',
    '-preset', samples > 1 ? 'medium' : 'veryfast',
    '-crf', samples > 1 ? '16' : '18',
  ]
  if (!audio) return [...video, '-an', ...encode, out]
  return [
    ...video,
    ...audio.args,
    '-filter_complex', audio.filter,
    '-map', '0:v:0',
    '-map', '[a]',
    ...encode,
    '-c:a', 'aac',
    '-b:a', '192k',
    '-shortest',
    out,
  ]
}

function audioMix(from: number, seconds: number) {
  const stems: Stem[] = [
    { path: path.resolve(appDir, '../audio/vo.wav'), volume: 1 },
    { path: path.resolve(appDir, '../audio/music.wav'), volume: 0.35 },
  ].filter((item) => fs.existsSync(item.path))
  const sfxDir = path.resolve(appDir, '../audio/sfx')
  const wavs = new Map<string, ReturnType<typeof readWav>>()
  const hits: Hit[] = []
  for (const shot of reel.shots) {
    for (const cue of shot.cues) {
      const file = path.resolve(sfxDir, cue.file)
      if (!wavs.has(file)) {
        if (!fs.existsSync(file)) throw new Error(`音效没有找到：${cue.file}`)
        wavs.set(file, readWav(file))
      }
      const wav = wavs.get(file)!
      hits.push({
        path: file,
        start: cue.start,
        until: cue.until,
        gain: cue.gain,
        duration: wav.seconds,
        samples: wav.samples,
      })
    }
  }
  return mixGraph(from, seconds, stems, hits)
}

function ffmpegBin() {
  if (process.env.FFMPEG && fs.existsSync(process.env.FFMPEG)) return process.env.FFMPEG
  const local = process.env.LOCALAPPDATA
  if (local) {
    const found = findFile(path.join(local, 'Microsoft', 'WinGet', 'Packages'), 'ffmpeg.exe', 4)
    if (found) return found
  }
  return 'ffmpeg'
}

function findFile(root: string, name: string, depth: number): string | null {
  if (depth < 0 || !fs.existsSync(root)) return null
  for (const entry of fs.readdirSync(root, { withFileTypes: true })) {
    const full = path.join(root, entry.name)
    if (entry.isFile() && entry.name.toLowerCase() === name) return full
    if (entry.isDirectory()) {
      const found = findFile(full, name, depth - 1)
      if (found) return found
    }
  }
  return null
}

async function capture(page: Page, t: number, samples: number) {
  await page.evaluate(({ t, samples }) => window.__renderAt!(t, samples), { t, samples })
  return page.locator('#frame').screenshot({ type: 'png' })
}

function assertPng(png: Buffer) {
  const width = png.readUInt32BE(16)
  const height = png.readUInt32BE(20)
  if (width !== WIDTH || height !== HEIGHT) {
    throw new Error(`画面是 ${width}×${height}，应为 ${WIDTH}×${HEIGHT}`)
  }
}

async function withPage(run: (page: Page) => Promise<void>) {
  const port = 5190
  const server = await startVite(port)
  const browser = await chromium.launch({
    channel: 'chrome',
    headless: true,
    args: ['--enable-webgl', '--ignore-gpu-blocklist', '--use-angle=d3d11'],
  })
  try {
    const page = await browser.newPage({
      viewport: { width: WIDTH, height: HEIGHT },
      deviceScaleFactor: 1,
    })
    const errors: string[] = []
    page.on('pageerror', (err) => errors.push(String(err)))
    page.on('console', (msg) => {
      if (msg.type() === 'error') errors.push(msg.text())
    })
    await page.goto(`http://127.0.0.1:${port}/?export=1`, { waitUntil: 'load', timeout: 120_000 })
    await page.waitForFunction(() => window.__ready === true, undefined, { timeout: 120_000 })
    const error = await page.evaluate(() => window.__error ?? '')
    if (error) throw new Error(error)
    for (const line of errors) console.error(line)
    await run(page)
  } finally {
    await browser.close()
    server.kill()
  }
}

function startVite(port: number) {
  const viteBin = path.join(appDir, 'node_modules/vite/bin/vite.js')
  return new Promise<ChildProcess>((resolve, reject) => {
    const child = spawn(process.execPath, [viteBin, '--host', '127.0.0.1', '--port', String(port), '--strictPort'], {
      cwd: appDir,
      env: { ...process.env, RENDER: '1' },
      stdio: ['ignore', 'pipe', 'pipe'],
      windowsHide: true,
    })
    let log = ''
    let started = false
    const finish = (err?: Error) => {
      if (started) return
      started = true
      clearTimeout(timer)
      if (err) reject(err)
      else resolve(child)
    }
    const timer = setTimeout(() => finish(new Error(`预览服务没有起来\n${log}`)), 30_000)
    const onData = (buf: Buffer) => {
      log += buf.toString()
      if (log.includes('Local:')) finish()
    }
    child.stdout?.on('data', onData)
    child.stderr?.on('data', onData)
    child.on('error', (err) => finish(err))
    child.on('exit', (code) => {
      if (!started) finish(new Error(`预览服务退出 ${code}\n${log}`))
    })
  })
}

main().catch((err: unknown) => {
  console.error(err instanceof Error ? err.message : err)
  process.exitCode = 1
})
