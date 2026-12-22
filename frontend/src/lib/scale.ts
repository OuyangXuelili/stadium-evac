import type { Layout, Outcome } from './api'

/** Màu của một lối ra, dùng chung ở mọi trang */
export const exitColor = (door: string) => `--e${((+door - 1) % 4) + 1}`
/** Cùng một thang cho mọi thanh trên trang, để so bằng mắt được. */
export const barEnd = (outcomes: (Outcome | undefined)[], limit = 0) =>
  Math.max(limit * 1.35, 60, ...outcomes.map((o) => (o?.stats?.total_time?.max ?? 0) * 1.05))
/** Cùng cách chia khu với máy chủ: khối theo lối bậc gần nhất, nửa trái hay phải, gần hay xa lối ra. */
export function zoneAt({ aisles, zones }: Layout, x: number, y: number) {
  const boxes = aisles.map((a) => {
    const xs = a.map((p) => p[0])
    const ys = a.map((p) => p[1])
    return { mid: (Math.min(...xs) + Math.max(...xs)) / 2, half: (Math.min(...ys) + Math.max(...ys)) / 2 }
  })
  const i = boxes.reduce((best, b, k) => (Math.abs(b.mid - x) < Math.abs(boxes[best].mid - x) ? k : best), 0)
  const side = x < boxes[i].mid ? 'trai' : 'phai'
  const level = y < boxes[i].half ? 'duoi' : 'tren'
  const full = `${i + 1}-${side}-${level}`
  return full in zones ? full : `${i + 1}-${level}`
}
