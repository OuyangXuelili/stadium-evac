/** Nhịp vẽ chung của trang: bình thường theo màn hình, lúc quay video thì đi từng hình một.
 * Nhận: việc cần làm ở hình kế tiếp. Trả: mã để bỏ việc đó.
 * Mọi chuyển động đều hỏi giờ ở đây, nên máy chậm chỉ quay lâu hơn chứ hình trong video vẫn cách đều nhau. */
type Step = (time: number) => void

const waiting = new Map<number, Step>()
let [ids, pump, now, shift, hand] = [0, 0, 0, 0, false]

function run(time: number) {
  now = time
  for (const [id, step] of [...waiting]) if (waiting.delete(id)) step(time)
}
function arm() {
  if (hand || pump || !waiting.size) return
  pump = requestAnimationFrame((t) => {
    pump = 0
    try { run(t + shift) } finally { arm() }
  })
}

export function nextFrame(step: Step) {
  waiting.set(++ids, step)
  arm()
  return ids
}
export const dropFrame = (id: number) => { waiting.delete(id) }

/** Tự cầm nhịp. step: đi tới một khoảng rồi làm các việc đang chờ, 0 là làm nốt ở đúng lúc này. back: trả nhịp về màn hình, giờ đi tiếp chứ không nhảy. */
export function takeOver() {
  hand = true
  cancelAnimationFrame(pump)
  pump = 0
  now ||= performance.now()
  return { step: (ms: number) => run(now + ms), back() {
    hand = false
    shift = now - performance.now()
    arm()
  } }
}
