/** Chạy một chuyển động ngắn theo nhịp màn hình.
 * Nhận: mili giây, hàm vẽ ứng với phần đã đi từ 0 đến 1. Trả: hàm dừng giữa chừng. */
import { dropFrame, nextFrame } from './beat'

export function tween(takes: number, step: (part: number) => void) {
  let began: number | undefined // tính từ hình đầu tiên, giờ của trình duyệt có thể lệch performance.now()
  let id = nextFrame(function tick(t) {
    began ??= t
    const part = Math.min(1, (t - began) / takes)
    if (part < 1) id = nextFrame(tick)
    step(part)
  })
  return () => dropFrame(id)
}
/** Người dùng đã chọn bớt chuyển động trong máy. */
export const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches
