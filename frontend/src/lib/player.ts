/** Đồng hồ phát lại.
 * Nhận: giây cuối của lượt dài nhất. Trả: giây đang chiếu và các hàm điều khiển. */
import { useEffect, useState } from 'react'

/** Đồng hồ phát lại, tính bằng giây sau hiệu lệnh. end: giây cuối của lượt dài nhất. */
export function usePlayer(end: number) {
  const [now, setNow] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [rate, setRate] = useState(10)
  useEffect(() => {
    if (!playing) return
    let last = performance.now()
    let id = requestAnimationFrame(function tick(t) {
      const step = ((t - last) / 1000) * rate
      last = t
      setNow((n) => Math.min(end, n + step))
      id = requestAnimationFrame(tick)
    })
    return () => cancelAnimationFrame(id)
  }, [playing, rate, end])
  return { now, setNow, setPlaying, rate, setRate, running: playing && now < end }
}
