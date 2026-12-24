/** Thanh phát lại dùng chung cho mọi bản chiếu.
 * Nhận: đồng hồ từ lib/player.ts và giây cuối. Trả: nút phát, tốc độ, thanh kéo thời gian. */
import { clock } from '../lib/api'
import type { usePlayer } from '../lib/player'

export function PlayerBar({ player: { now, setNow, setPlaying, rate, setRate, running }, end }: { player: ReturnType<typeof usePlayer>; end: number }) {
  return <div className="player">
    <button type="button" onClick={() => {
      if (now >= end) setNow(0)
      setPlaying(!running)
    }}>{running ? 'Dừng' : now >= end ? 'Xem lại' : 'Phát'}</button>
    <select aria-label="Tốc độ phát" value={rate} onChange={(e) => setRate(+e.target.value)}>
      {[1, 5, 10, 20].map((r) => <option key={r} value={r}>nhanh {r} lần</option>)}
    </select>
    <input type="range" aria-label="Thời điểm" min={0} max={end} step={0.4} value={Math.min(now, end)}
      onChange={(e) => {
        setPlaying(false)
        setNow(+e.target.value)
      }} />
    <output>{clock(Math.min(now, end))}</output>
  </div>
}
