export {}

declare global {
  interface Window {
    __ready?: boolean
    __error?: string
    __renderAt?: (t: number, samples?: number) => void
    __captureFeed?: (t: number) => string
  }
}
