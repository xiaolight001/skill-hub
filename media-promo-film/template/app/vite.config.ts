import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import type { Connect } from 'vite'
import { defineConfig } from 'vite'

const appDir = path.dirname(fileURLToPath(import.meta.url))
const assetsDir = path.resolve(appDir, '../assets')
const audioDir = path.resolve(appDir, '../audio')

const types: Record<string, string> = {
  '.glb': 'model/gltf-binary',
  '.gltf': 'model/gltf+json',
  '.woff2': 'font/woff2',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.wav': 'audio/wav',
}

function serveDir(root: string): Connect.NextHandleFunction {
  return (req, res, next) => {
    const raw = decodeURIComponent((req.url ?? '/').split('?')[0])
    const rel = raw.replace(/^\/+/, '')
    const file = path.resolve(root, rel)
    const fromRoot = path.relative(root, file)
    if (fromRoot.startsWith('..') || path.isAbsolute(fromRoot)) {
      next()
      return
    }
    fs.stat(file, (err, stat) => {
      if (err || !stat.isFile()) {
        next()
        return
      }
      res.setHeader('Content-Type', types[path.extname(file).toLowerCase()] ?? 'application/octet-stream')
      res.setHeader('Content-Length', String(stat.size))
      fs.createReadStream(file).pipe(res)
    })
  }
}

export default defineConfig({
  server: {
    host: '127.0.0.1',
    strictPort: true,
    fs: { allow: [appDir, assetsDir, audioDir] },
    ...(process.env.RENDER === '1' ? { hmr: false as const } : {}),
  },
  plugins: [
    {
      name: 'video-assets',
      configureServer(server) {
        server.middlewares.use('/assets', serveDir(assetsDir))
        server.middlewares.use('/audio', serveDir(audioDir))
      },
      configurePreviewServer(server) {
        server.middlewares.use('/assets', serveDir(assetsDir))
        server.middlewares.use('/audio', serveDir(audioDir))
      },
    },
  ],
})
