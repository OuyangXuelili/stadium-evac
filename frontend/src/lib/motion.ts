/** Làm mượt chuyển động giữa hai khung hình của một lượt.
 * Nhận: các khung hình (khoảng 2,5 khung mỗi giây), giây đang chiếu. Trả: vị trí từng người đúng lúc đó. */
import type { Frames } from './api'

type People = Frames['frames'][number]
/** Quá mức này thì hai khung hình khác nhau nhiều, ghép người dễ nhầm nên không làm mượt. */
const MOST_GONE = 80
/** Mét, trung bình một người đi được giữa hai khung hình. Lớn hơn là đã ghép nhầm. */
const MOST_STEP = 1.2

/** Nhiều nhất bấy nhiêu người từ khu bên cạnh đi vào giữa hai khung hình. */
const MOST_NEW = 8
/** Mét. Coi một người là mới vào chỉ khi nhờ vậy những người khác khớp hơn hẳn. */
const NEW = 3

/** Người ở khung trước là ai ở khung sau. Khung hình giữ thứ tự người nhưng không ghi mã; người đã ra thì mất khỏi danh sách, người từ khu bên cạnh thì chen vào,
 * nên tìm cách bỏ người đã ra và nhận người mới sao cho tổng quãng đường là ngắn nhất. -1 là người đã rời khu này. */
function follow(a: People, b: People): Int32Array | null {
  const gone = a.length - b.length
  if (gone < -MOST_NEW || gone > MOST_GONE) return null
  // cột c ứng với số người đã rời trừ số người mới vào, tính tới lúc đó
  const wide = Math.max(gone, 0) + 2 * MOST_NEW + 1
  const cost = new Float64Array((b.length + 1) * wide).fill(Infinity)
  // chép ra mảng số liền nhau và tự khai căn: đoạn này chạy cả triệu lần mỗi giây chiếu
  const column = (all: People, k: 0 | 1) => Float64Array.from(all, (p) => p[k])
  const [ax, ay, bx, by] = [column(a, 0), column(a, 1), column(b, 0), column(b, 1)]
  const from = new Uint8Array(cost.length) // 0 là cùng một người, 1 là người đã rời, 2 là người mới vào
  for (let j = 0; j <= b.length; j++) for (let c = 0; c < wide; c++) {
    const i = j + c - MOST_NEW
    if (i < 0 || i > a.length) continue
    const at = j * wide + c
    if (!i && !j) {
      cost[at] = 0
      continue
    }
    let [least, how] = [Infinity, 0]
    if (i && j) {
      const [dx, dy] = [ax[i - 1] - bx[j - 1], ay[i - 1] - by[j - 1]]
      least = cost[at - wide] + Math.sqrt(dx * dx + dy * dy) + (a[i - 1][3] === b[j - 1][3] ? 0 : 100)
    }
    if (i && c && cost[at - 1] <= least) {
      least = cost[at - 1]
      how = 1
    }
    if (j && c + 1 < wide && cost[at - wide + 1] + NEW < least) {
      least = cost[at - wide + 1] + NEW
      how = 2
    }
    cost[at] = least
    from[at] = how
  }
  let c = gone + MOST_NEW
  if (cost[b.length * wide + c] > MOST_STEP * b.length + NEW * MOST_NEW) return null
  const next = new Int32Array(a.length).fill(-1)
  for (let j = b.length; j + c > MOST_NEW || j;) {
    const how = from[j * wide + c]
    if (how === 1) c--
    else {
      j--
      if (how === 2) c++
      else next[j + c - MOST_NEW] = j
    }
  }
  return next
}

const known = new WeakMap<People, Int32Array | null>()
/** Hướng đang đi của từng người, radian; NaN là gần như đứng yên. */
const ways = new WeakMap<People, Float32Array>()
/** Hướng đi của từng người trong danh sách vừa trả ra, trống nếu chưa biết. */
export const waysOf = (people: People) => ways.get(people)

/** Nối hai khung liền nhau và nhớ hướng đi của từng người ở khung trước; mỗi cặp chỉ tính một lần. */
function link(a: People, b: People) {
  if (!known.has(a)) {
    const next = follow(a, b)
    known.set(a, next)
    if (next) ways.set(a, Float32Array.from(a, (p, k) => {
      const q = b[next[k]]
      return q && Math.hypot(q[0] - p[0], q[1] - p[1]) > 0.12 ? Math.atan2(q[0] - p[0], p[1] - q[1]) : NaN
    }))
  }
  return known.get(a)
}

/** Vị trí mọi người ở giây now. Hết khung hình thì trả danh sách rỗng. */
export function peopleAt({ fps, frames }: Frames, now: number): People {
  const i = Math.floor(now * fps)
  const [a, b] = [frames[i], frames[i + 1]]
  const part = now * fps - i
  if (!a || !b) return a ?? []
  const next = link(a, b)
  if (!next || part < 0.01) return a
  const between = a.map((p, k): People[number] => {
    const q = b[next[k]]
    return q ? [p[0] + (q[0] - p[0]) * part, p[1] + (q[1] - p[1]) * part, p[2], p[3]] : p
  })
  // xoay người dần sang hướng kế tiếp, không quay ngoắt ở mỗi khung hình
  if (frames[i + 2]) link(b, frames[i + 2])
  const [from, to] = [ways.get(a)!, ways.get(b)]
  ways.set(between, from.map((w, k) => {
    const v = to?.[next[k]] ?? NaN
    return Number.isNaN(v) ? w : w + (((v - w + Math.PI * 3) % (Math.PI * 2)) - Math.PI) * part
  }))
  return between
}
