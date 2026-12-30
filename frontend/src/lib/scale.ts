/** Màu lối ra, thang thời gian, khu của một điểm, vùng vật rơi.
 * Nhận: mặt bằng, kết quả, tọa độ mét. Trả: màu, số, mã khu. */
import type { Fallen, FireArea, Frames, Layout, Outcome, Point } from './api'

/** Màu của một lối ra, dùng chung ở mọi trang. Ở cả tầng tên lối có mã khu đứng trước, như A-3 */
export const exitColor = (door: string) => `--e${((+door.split('-').pop()! - 1) % 4) + 1}`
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
const rect = (l: number, b: number, r: number, t: number): Point[] => [[l, b], [r, b], [r, t], [l, t]]

/** Từng lối đi của khu có cầu thang giữa hàng ghế, [trái, dưới, phải, trên]. Cùng cách tính với passages() ở evac/stairwell.py. */
function passages({ aisles, wells }: Layout) {
  const top = Math.max(...aisles[0].map((p) => p[1]))
  return wells.flatMap((w) => {
    const inner = w.width / 2 + 0.165
    const outer = inner + w.side
    return [[w.x - w.aisle / 2, 0, w.x + w.aisle / 2, w.mouth], [w.x - w.aisle / 2, w.landing, w.x + w.aisle / 2, top],
      [w.x - w.width / 2, w.wall, w.x + w.width / 2, w.back], [w.x - outer, w.mouth, w.x + outer, w.wall], [w.x - outer, w.back + 0.2, w.x + outer, w.landing],
      [w.x - outer, w.wall, w.x - inner, w.back + 0.2], [w.x + inner, w.wall, w.x + outer, w.back + 0.2]]
  })
}

/** Vùng bị vật rơi hoặc cháy chặn, để xem trước khi chạy, gồm một hay nhiều mảnh. Cùng cách tính với evac/incident.py và evac/fire.py. */
export function fallenArea(layout: Layout, f: Omit<Fallen, 'at'> | FireArea): Point[][] {
  const { aisles, seats } = layout
  const ys = [...new Set(seats.map((p) => p[1]))].sort((a, b) => a - b).filter((y, i, all) => !i || y - all[i - 1] > 0.2)
  const span = (a: Point[]) => [Math.min(...a.map((p) => p[0])), Math.max(...a.map((p) => p[0]))]
  const xs = 'aisle' in f ? span(aisles[f.aisle - 1]) : [f.left, f.right, ...aisles.map(span).filter(([l, r]) => l < f.right && r > f.left).flat()]
  const half = ys.length > 1 ? (ys[1] - ys[0]) / 2 : 0.4
  const [l, r, b, t] = [Math.min(...xs), Math.max(...xs), ys[f.row_from - 1] - half, ys[Math.min(f.row_to, ys.length) - 1] + half]
  const w = 'aisle' in f ? layout.wells[f.aisle - 1] : undefined
  if (w && 'aisle' in f) {
    const inner = w.width / 2 + 0.165
    const outer = inner + w.side
    const [low, high] = [Math.max(b, w.mouth), Math.min(t, w.landing)]
    if (f.side) return low < high ? [f.side === 'trai' ? rect(w.x - outer, low, w.x - inner, high) : rect(w.x + inner, low, w.x + outer, high)] : []
    return [[w.aisle / 2, b, Math.min(t, w.mouth)], [outer, low, high], [w.aisle / 2, Math.max(b, w.landing), t]]
      .filter(([, y0, y1]) => y0 < y1).map(([half, y0, y1]) => rect(w.x - half, y0, w.x + half, y1))
  }
  if ('left' in f && layout.wells.length) {
    const hit = passages(layout).filter(([x0, y0, x1, y1]) => x0 < f.right && x1 > f.left && y0 < t && y1 > b)
    return [rect(f.left, b, f.right, t), ...hit.map(([x0, y0, x1, y1]) => rect(x0, Math.max(y0, b), x1, Math.min(y1, t)))]
  }
  return [rect(l, b, r, t)]
}

/** Hàng ghế này ngang cầu thang, tức có hai lối phụ để chọn bên. */
export function besideWell({ wells, seats }: Layout, f: Pick<Fallen, 'aisle' | 'row_from' | 'row_to'>) {
  const ys = [...new Set(seats.map((p) => p[1]))].sort((a, b) => a - b).filter((y, i, all) => !i || y - all[i - 1] > 0.2)
  const w = wells[f.aisle - 1]
  const half = ys.length > 1 ? (ys[1] - ys[0]) / 2 : 0.4
  return !!w && ys[f.row_from - 1] - half < w.landing && ys[Math.min(f.row_to, ys.length) - 1] + half > w.mouth
}

/** Trục giữa lối bậc. Không lấy trung bình các đỉnh vì đỉnh đầu lặp lại ở cuối. */
export const laneOf = (aisle: Point[]) => (Math.min(...aisle.map((p) => p[0])) + Math.max(...aisle.map((p) => p[0]))) / 2

/** Dời chỗ vật rơi tới lối bậc gần điểm bấm nhất, giữ số hàng bị chặn, không ra ngoài khán đài. */
export function fallenAround(layout: Layout, x: number, row: number, now: Fallen, rows: number): Fallen {
  const mids = layout.aisles.map(laneOf)
  const deep = now.row_to - now.row_from
  const from = Math.min(rows - deep, Math.max(1, row - Math.floor(deep / 2)))
  const next = { ...now, aisle: mids.reduce((best, m, i) => (Math.abs(m - x) < Math.abs(mids[best] - x) ? i : best), 0) + 1, row_from: from, row_to: from + deep }
  return next.side && !besideWell(layout, next) ? { ...next, side: '' } : next
}

/** Khán giả ngồi tại chỗ trước giờ sơ tán, cùng dạng với một khung hình của lượt chạy. */
export const seated = ({ taken }: Layout): Frames['frames'][number] | undefined => taken?.map(([x, y]) => [x, y, 2])

/** Vùng cháy cỡ w × số hàng quanh một điểm, không ra ngoài khán đài. */
export function fireAround(x: number, row: number, now: FireArea, bounds: [number, number], rows: number): FireArea {
  const [wide, deep] = [now.right - now.left, now.row_to - now.row_from]
  const left = Math.min(bounds[1] - wide, Math.max(bounds[0], x - wide / 2))
  const from = Math.min(rows - deep, Math.max(1, row - Math.floor(deep / 2)))
  return { ...now, left: Math.round(left * 10) / 10, right: Math.round((left + wide) * 10) / 10, row_from: from, row_to: from + deep }
}
