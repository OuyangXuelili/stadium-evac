/** Làm mượt chuyển động giữa hai khung hình của một lượt.
 * Nhận: các khung hình (khoảng 2,5 khung mỗi giây), giây đang chiếu. Trả: vị trí từng người đúng lúc đó. */
import type { Frames } from './api'

type People = Frames['frames'][number]
/** Quá mức này thì hai khung hình khác nhau nhiều, ghép người dễ nhầm nên không làm mượt. */
const MOST_GONE = 80
/** Mét, trung bình một người đi được giữa hai khung hình. Lớn hơn là đã ghép nhầm. */
const MOST_STEP = 1.2

/** Người ở khung trước là ai ở khung sau. Khung hình giữ thứ tự người nhưng không ghi mã, và người đã ra thì mất khỏi danh sách,
 * nên tìm cách bỏ đúng số người đã ra sao cho tổng quãng đường là ngắn nhất. -1 là người đã ra. */
function follow(a: People, b: People): Int32Array | null {
  const gone = a.length - b.length
  if (gone < 0 || gone > MOST_GONE) return null
  const wide = gone + 1
  const cost = new Float64Array((b.length + 1) * wide)
  const skip = new Uint8Array((b.length + 1) * wide)
  for (let j = 0; j <= b.length; j++) for (let r = 0; r <= gone; r++) {
    const at = j * wide + r
    if (!j) {
      skip[at] = 1
      continue
    }
    const [p, q] = [a[j - 1 + r], b[j - 1]]
    const stay = cost[at - wide] + Math.hypot(p[0] - q[0], p[1] - q[1]) + (p[3] === q[3] ? 0 : 100)
    const left = r ? cost[at - 1] : Infinity
    skip[at] = left < stay ? 1 : 0
    cost[at] = Math.min(left, stay)
  }
  if (cost[cost.length - 1] > MOST_STEP * b.length) return null
  const next = new Int32Array(a.length).fill(-1)
  for (let j = b.length, r = gone; j > 0;) {
    if (skip[j * wide + r]) r--
    else {
      j--
      next[j + r] = j
    }
  }
  return next
}

const known = new WeakMap<People, Int32Array | null>()

/** Vị trí mọi người ở giây now. Hết khung hình thì trả danh sách rỗng. */
export function peopleAt({ fps, frames }: Frames, now: number): People {
  const i = Math.floor(now * fps)
  const [a, b] = [frames[i], frames[i + 1]]
  const part = now * fps - i
  if (!a || !b || part < 0.01) return a ?? []
  if (!known.has(a)) known.set(a, follow(a, b))
  const next = known.get(a)
  if (!next) return a
  return a.map((p, k) => {
    const q = b[next[k]]
    return q ? [p[0] + (q[0] - p[0]) * part, p[1] + (q[1] - p[1]) * part, p[2], p[3]] : p
  })
}
