/** Thanh phát lại dùng chung cho mọi bản chiếu.
 * Nhận: đồng hồ từ lib/player.ts, giây cuối, đã tải xong người chưa, số người còn lại theo thời gian. Trả: nút phát, tốc độ, thanh kéo thời gian. */
import { useMemo } from 'react'
import { clock } from '../lib/api'
import type { usePlayer } from '../lib/player'
import { Icon } from './Icon'

/** left: số người chưa ra ở từng khung hình, cách đều nhau. marks: vạch mốc trên thanh thời gian. */
export function PlayerBar({ player: { now, setNow, setPlaying, rate, setRate, running }, end, ready = true, left, marks = [] }: {
  player: ReturnType<typeof usePlayer>; end: number; ready?: boolean; left?: number[]; marks?: { at: number; text: string; tone?: string }[]
}) {
  // đường cong dốc xuống: còn bao nhiêu người ở từng lúc, để thấy đoạn nào ra chậm trước khi kéo tới đó
  const curve = useMemo(() => {
    if (!left?.length) return ''
    const [most, step] = [Math.max(...left), Math.max(1, Math.floor(left.length / 160))]
    const points = left.flatMap((n, i) => (i % step ? [] : [`${((i / left.length) * 100).toFixed(2)} ${(30 - (n / most) * 28).toFixed(2)}`]))
    return `M0 30L${points.join('L')}L100 30Z`
  }, [left])
  const done = Math.min(now, end)
  // hai mốc sát nhau thì chữ quay về hai phía; kẹt giữa hai mốc khác thì chỉ còn vạch
  const seen = marks.filter((m) => m.at > 0 && m.at <= end).sort((a, b) => a.at - b.at)
  return <div className="player">
    <button type="button" className="play" disabled={!ready} onClick={() => {
      if (now >= end) setNow(0)
      setPlaying(!running)
    }}><Icon name={running ? 'pause' : now >= end ? 'again' : 'play'} /><span>{!ready ? 'Đang tải…' : running ? 'Dừng' : now >= end ? 'Xem lại' : 'Phát'}</span></button>
    <output><strong>{clock(done)}</strong><small> / {clock(end)}</small></output>
    <div className={curve ? 'track curved' : 'track'} style={{ '--at': `${(done / end) * 100}%` } as React.CSSProperties}>
      {curve && <svg viewBox="0 0 100 30" preserveAspectRatio="none" aria-hidden="true"><path d={curve} /><path className="past" d={curve} /></svg>}
      {seen.map((m, i) => <i key={m.text} className={`mark ${m.tone ?? ''} ${m.at > end * 0.8 || (seen[i + 1]?.at - m.at < end * 0.2 && !(m.at - seen[i - 1]?.at < end * 0.2)) ? 'late' : m.at - seen[i - 1]?.at < end * 0.2 && seen[i + 1]?.at - m.at < end * 0.2 ? 'mute' : ''}`} style={{ left: `${(m.at / end) * 100}%` }}><span>{m.text}</span></i>)}
      <input type="range" aria-label="Thời điểm sau hiệu lệnh" min={0} max={end} step={0.4} disabled={!ready} value={done}
        onChange={(e) => {
          setPlaying(false)
          setNow(+e.target.value)
        }} />
    </div>
    <select aria-label="Tốc độ phát" value={rate} onChange={(e) => setRate(+e.target.value)}>
      {[1, 2, 5, 10, 20].map((r) => <option key={r} value={r}>{r === 1 ? 'Tốc độ thật' : `Nhanh ${r} lần`}</option>)}
    </select>
  </div>
}
