/** Đặt, dời, bỏ nhiều vùng cháy và chỗ vật rơi trên khán đài bằng cách bấm hoặc kéo.
 * Nhận: mặt bằng, các chỗ đã đặt, điểm bấm. Trả: các chỗ sau khi bấm, cỡ có sẵn, tên từng chỗ. */
import { isFire } from './api'
import type { Fallen, FireArea, Layout, Place, Point, Scene } from './api'
import { fallenArea, fallenAround, fireAround, laneOf } from './scale'

export type Tool = 'fire' | 'fallen'
/** Cùng mức với máy chủ, xem MAX_HAZARDS ở scenarios/situation.py */
export const MOST = 12

export const levelsOf = (layout: Layout) => [...new Set(layout.seats.map((p) => p[1]))].sort((a, b) => a - b).filter((y, i, all) => !i || y - all[i - 1] > 0.2)
/** Chỗ này còn nằm trên mặt bằng không: dùng khi lấy lại kịch bản lập trên bản vẽ cũ. Máy chủ vẫn kiểm lại lúc lưu. */
export function fitting(layout: Layout, h: Place) {
  const [low, high] = sidesOf(layout)
  return h.row_to <= levelsOf(layout).length && (isFire(h) ? h.left < high && h.right > low : h.aisle <= layout.aisles.length)
}
/** Mép trái, mép phải của khán đài, làm tròn vào trong để ô số không bị coi là sai. */
export const sidesOf = ({ bounds }: Layout) => [Math.ceil(bounds[0] * 10) / 10, Math.floor(bounds[2] * 10) / 10] as [number, number]
const rowAt = (levels: number[], y: number) => levels.reduce((best, v, i) => (Math.abs(v - y) < Math.abs(levels[best] - y) ? i : best), 0) + 1

/** Cỡ chọn nhanh: bề ngang (mét) và số hàng của vùng cháy, số hàng của vật rơi. */
export const FIRE_SIZES = [[2, 3], [4, 4], [8, 6]] as const
export const FALLEN_SIZES = [1, 3, 6] as const

/** Chỗ đặt sẵn trùng với bộ năm kịch bản ở scripts/five.py: giây 60, ba hàng quanh giữa lối bậc giữa khu. Đổi bên đó thì đổi theo. */
const AT = 60
const START = 0.4

/** Chỗ mới lấy cỡ và giờ của chỗ cùng loại đặt gần nhất, để đặt liền nhiều chỗ không phải nhập lại. Khói và nhiệt thì không chép. */
function fresh(items: Place[], tool: Tool, rows: number): Place {
  const last = items.findLast((h) => isFire(h) === (tool === 'fire'))
  if (tool === 'fire') {
    const f = last as FireArea | undefined
    return f ? { ...f, air: null } : { kind: 'fire', left: 0, right: 2, row_from: 1, row_to: Math.min(3, rows), at: AT, see: 10 }
  }
  const f = last as Fallen | undefined
  return f ? { ...f, side: '' } : { aisle: 1, row_from: 1, row_to: Math.min(3, rows), at: AT }
}
const moved = (layout: Layout, h: Place, x: number, row: number, rows: number): Place =>
  (isFire(h) ? fireAround(x, row, h, sidesOf(layout), rows) : fallenAround(layout, x, row, h, rows))

function covers(ring: Point[], x: number, y: number) {
  let inside = false
  ring.forEach(([x1, y1], i) => {
    const [x0, y0] = ring[(i || ring.length) - 1]
    if (y1 > y !== y0 > y && x < ((x0 - x1) * (y - y1)) / (y0 - y1) + x1) inside = !inside
  })
  return inside
}
const sameSpot = (a: Place, b: Place) => !isFire(a) && !isFire(b) && a.aisle === b.aisle && a.row_from <= b.row_to && a.row_to >= b.row_from

/** Bấm một điểm: trúng chỗ đã đặt thì bỏ chỗ đó, không thì đặt thêm. gone: thứ tự của chỗ vừa bỏ. */
export function press(layout: Layout, items: Place[], tool: Tool, px: number, py: number): { items: Place[]; gone?: number } {
  const levels = levelsOf(layout)
  const [low, high] = sidesOf(layout)
  // bấm lệch ra ngoài mép thì tính như bấm vào ghế sát mép
  const [x, y] = [Math.min(high - 0.01, Math.max(low + 0.01, px)), Math.min(levels[levels.length - 1], Math.max(levels[0], py))]
  const next = moved(layout, fresh(items, tool, levels.length), x, rowAt(levels, y), levels.length)
  // vật rơi được đưa về lối bậc gần nhất nên bấm lại đúng ghế cũ vẫn phải hiểu là bỏ
  const hit = items.findLastIndex((h) => fallenArea(layout, h).some((ring) => covers(ring, x, y)) || sameSpot(h, next))
  return hit >= 0 ? { items: items.filter((_, i) => i !== hit), gone: hit } : { items: items.length < MOST ? [...items, next] : items }
}

/** Kéo từ góc này sang góc kia: vùng cháy đúng bằng khung kéo, vật rơi lấy các hàng trong khung ở lối bậc gần giữa khung. */
export function draw(layout: Layout, items: Place[], tool: Tool, [xa, ya]: Point, [xb, yb]: Point): Place[] {
  if (items.length >= MOST) return items
  const levels = levelsOf(layout)
  const [low, high] = sidesOf(layout)
  const [from, to] = [rowAt(levels, Math.min(ya, yb)), rowAt(levels, Math.max(ya, yb))]
  const base = { ...fresh(items, tool, levels.length), row_from: from, row_to: to }
  const tenth = (v: number) => Math.round(Math.min(high, Math.max(low, v)) * 10) / 10
  const [l, r] = [tenth(Math.min(xa, xb)), tenth(Math.max(xa, xb))]
  if (isFire(base)) return [...items, { ...base, left: Math.min(l, tenth(high - 0.5)), right: Math.max(r, tenth(l + 0.5)) }]
  const next = moved(layout, base, (xa + xb) / 2, Math.floor((from + to) / 2), levels.length) as Fallen
  return items.some((h) => sameSpot(h, next)) ? items : [...items, next]
}

/** Thêm bằng nút: lối bậc giữa khu trước, rồi lần lượt các lối và hàng khác, lấy chỗ trống đầu tiên. */
export function add(layout: Layout, items: Place[], tool: Tool): Place[] {
  const levels = levelsOf(layout)
  const mids = layout.aisles.map(laneOf)
  const [center] = mids.splice(Math.ceil(mids.length / 2) - 1, 1)
  const start = Math.max(1, Math.round(levels.length * START)) + 1
  for (const row of [start, 1, levels.length]) for (const x of [center, ...mids]) {
    const next = press(layout, items, tool, x, levels[row - 1])
    if (next.gone == null) return next.items
  }
  return items
}

/** Đổi cỡ quanh tâm đang có. size: thứ tự trong FIRE_SIZES hoặc FALLEN_SIZES. */
export function resize(layout: Layout, h: Place, size: number): Place {
  const rows = levelsOf(layout).length
  const [deep, row] = [isFire(h) ? FIRE_SIZES[size][1] : FALLEN_SIZES[size], Math.floor((h.row_from + h.row_to) / 2)]
  const tall = { ...h, row_from: 1, row_to: Math.min(rows, deep) }
  if (!isFire(tall)) return fallenAround(layout, laneOf(layout.aisles[tall.aisle - 1]), row, tall, rows)
  const [low, high] = sidesOf(layout)
  return fireAround((tall.left + tall.right) / 2, row, { ...tall, left: 0, right: Math.min(FIRE_SIZES[size][0], high - low) }, [low, high], rows)
}
/** Đang đúng cỡ có sẵn nào, -1 là cỡ tự chỉnh. */
export const sizeOf = (h: Place) => (isFire(h)
  ? FIRE_SIZES.findIndex(([w, n]) => Math.abs(h.right - h.left - w) < 0.05 && h.row_to - h.row_from + 1 === n)
  : FALLEN_SIZES.findIndex((n) => h.row_to - h.row_from + 1 === n))

/** "Cháy 1", "Vật rơi 2": số thứ tự tính riêng từng loại, dùng chung ở danh sách và trên hình. */
export const namesOf = (items: Place[]) => items.map((h, i) => `${isFire(h) ? 'Cháy' : 'Vật rơi'} ${items.slice(0, i + 1).filter((o) => isFire(o) === isFire(h)).length}`)

/** Khung bao các mảnh của vùng bị chặn, vì khu có cầu thang giữa hàng ghế thì vật rơi chặn nhiều mảnh. */
function around(parts: Point[][]): Point[] {
  if (parts.length < 2) return parts[0] ?? []
  const [xs, ys] = [0, 1].map((k) => parts.flat().map((p) => p[k]))
  const [l, r, b, t] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)]
  return [[l, b], [r, b], [r, t], [l, t]]
}
/** Các chỗ đang đặt, để vẽ trước khi chạy. */
export const previewOf = (layout: Layout, items: Place[]): Scene[] => items.map((h, i) => ({ ...h, area: around(fallenArea(layout, h)), leds: [], lit: null, led: false, power: null, name: namesOf(items)[i] }))
/** Tên ghi giữa từng chỗ trên mặt bằng. */
export const labelsOf = (scenes: Pick<Scene, 'area' | 'name'>[]) => scenes.flatMap(({ area, name }) => {
  const mid = (k: 0 | 1) => (Math.min(...area.map((p) => p[k])) + Math.max(...area.map((p) => p[k]))) / 2
  return name && area.length ? [{ text: name, at: [mid(0), mid(1)] as Point }] : []
})
