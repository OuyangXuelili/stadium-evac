/** Bản đồ nóng.
 * Nhận: các khung hình của một lượt, mặt bằng. Trả: số giây người đứng chờ ở từng ô. */
import type { Frames, Layout } from './api'

/** Cạnh mỗi ô, mét */
export const CELL = 0.5
/** Tổng thời gian đứng chờ trên mỗi m², theo từng ô. top: giá trị tô đậm nhất. */
export type Heat = { cols: number; values: Float32Array; top: number }

/** Cộng thời gian đứng chờ của mọi người vào từng ô, rồi làm mượt 3x3 ô. */
export function heatOf({ fps, frames }: Frames, { bounds: [x0, y0, x1, y1] }: Layout): Heat {
  const cols = Math.ceil((x1 - x0) / CELL)
  const rows = Math.ceil((y1 - y0) / CELL)
  const clamp = (v: number, n: number) => Math.min(n - 1, Math.max(0, Math.floor(v / CELL)))
  const raw = new Float32Array(cols * rows)
  for (const frame of frames) {
    for (const [x, y, state] of frame) {
      if (state === 1) raw[clamp(y - y0, rows) * cols + clamp(x - x0, cols)] += 1 / fps / CELL ** 2
    }
  }
  const values = raw.map((_, i) => {
    let sum = 0
    for (let dr = -1; dr <= 1; dr++) {
      for (let dc = -1; dc <= 1; dc++) {
        const r = Math.floor(i / cols) + dr
        const c = (i % cols) + dc
        if (r >= 0 && r < rows && c >= 0 && c < cols) sum += raw[r * cols + c]
      }
    }
    return sum / 9
  })
  return { cols, values, top: values.reduce((a, b) => Math.max(a, b), 0) }
}
