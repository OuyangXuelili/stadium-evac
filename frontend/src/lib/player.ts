/** Đồng hồ phát lại.
 * Nhận: giây cuối của lượt dài nhất. Trả: giây đang chiếu và các hàm điều khiển. */
import { useEffect, useState } from 'react'
import { dropFrame, nextFrame } from './beat'

/** Mili giây giữa hai lần vẽ, khoảng 30 hình mỗi giây: đủ mượt mà máy yếu vẫn theo kịp. */
const EVERY = 32

/** Đồng hồ phát lại, tính bằng giây sau hiệu lệnh. end: giây cuối của lượt dài nhất. */
export function usePlayer(end: number) {
  const [now, setNow] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [rate, setRate] = useState(10)
  useEffect(() => {
    if (!playing) return
    let last: number | undefined
    let id = nextFrame(function tick(t) {
      id = nextFrame(tick)
      last ??= t // tính từ hình đầu tiên, giờ của trình duyệt có thể lệch performance.now()
      if (t - last < EVERY) return
      // tab bị ẩn rồi mở lại thì chiếu tiếp từ chỗ cũ, không nhảy cóc
      const step = (Math.min(t - last, 250) / 1000) * rate
      last = t
      setNow((n) => Math.min(end, n + step))
    })
    return () => dropFrame(id)
  }, [playing, rate, end])
  return { now, setNow, setPlaying, rate, setRate, running: playing && now < end }
}
