import { memo, useEffect, useRef, useState } from 'react'
import { getFrames, getLayout, runName, zoneName } from './api'
import type { Frames, Layout, Run } from './api'
import { StandMap } from './StandMap'

type Loaded = { frames: Frames; layout: Layout }
const vi = (x: number, digits = 0) =>
  x.toLocaleString('vi', { minimumFractionDigits: digits, maximumFractionDigits: digits })

/** slots: ba vị trí cố định, để màu của một lượt không đổi khi bỏ lượt khác. */
export function Compare({ slots }: { slots: (Run | null)[] }) {
  const runs = slots.flatMap((run, slot) => (run?.summary ? [{ run, slot, summary: run.summary }] : []))
  const [loaded, setLoaded] = useState<Record<string, Loaded>>({})
  const [error, setError] = useState('')
  const [time, setTime] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [rate, setRate] = useState(2)
  const requested = useRef(new Set<string>())
  const end = Math.max(1, ...runs.map((r) => r.summary.total_time))

  useEffect(() => {
    for (const { run } of runs) {
      if (requested.current.has(run.id)) continue
      requested.current.add(run.id)
      Promise.all([getFrames(run.id), getLayout(run.request.spec, run.request.blocked)])
        .then(([frames, layout]) => setLoaded((l) => ({ ...l, [run.id]: { frames, layout } })))
        .catch((e: Error) => {
          requested.current.delete(run.id)
          setError(e.message)
        })
    }
  })

  useEffect(() => {
    if (!playing) return
    let last = performance.now()
    let id = requestAnimationFrame(function tick(now) {
      const step = ((now - last) / 1000) * rate
      last = now
      setTime((t) => Math.min(end, t + step))
      id = requestAnimationFrame(tick)
    })
    return () => cancelAnimationFrame(id)
  }, [playing, rate, end])
  const running = playing && time < end

  const rows: [string, (r: (typeof runs)[number]) => string][] = [
    ['Thời gian thoát hết', ({ summary: s }) => s.remaining ? `Còn kẹt ${s.remaining} người` : `${vi(s.total_time)} giây`],
    ['Một nửa đã ra', ({ summary: s }) => `${vi(s.half_time)} giây`],
    ['Đứng chờ trung bình', ({ summary: s }) => `${vi(s.mean_wait, 1)} giây`],
    ['Đông nhất trước cửa', ({ summary: s }) => `${vi(s.peak_density, 1)} người/m² (cửa ${s.peak_door})`],
    ['Số người qua từng cửa', ({ summary: s }) => Object.entries(s.used).map(([d, n]) => `${d}: ${n}`).join(' · ')],
    ['Số khán giả', ({ run }) => vi(run.people)],
  ]

  return (
    <section className="compare">
      {error && <p className="error" role="alert">{error}</p>}
      <div className="player">
        <button type="button" onClick={() => {
          if (time >= end) setTime(0)
          setPlaying(!running)
        }}>
          {running ? 'Dừng' : time >= end ? 'Xem lại' : 'Phát'}
        </button>
        <select aria-label="Tốc độ phát" value={rate} onChange={(e) => setRate(+e.target.value)}>
          {[1, 2, 5, 10].map((r) => <option key={r} value={r}>{r}x</option>)}
        </select>
        <input type="range" aria-label="Thời điểm" min={0} max={end} step={0.2} value={Math.min(time, end)}
          onChange={(e) => {
            setPlaying(false)
            setTime(+e.target.value)
          }} />
        <output>{vi(Math.min(time, end))} giây</output>
      </div>

      <div className="maps">
        {runs.map(({ run, slot, summary }) => {
          const data = loaded[run.id]
          const people = data?.frames.frames[Math.floor(time * data.frames.fps)] ?? []
          const waiting = people.filter((p) => p[2] === 1).length
          return (
            <article key={run.id}>
              <h3><i className={`swatch s${slot}`} />{runName(run)}</h3>
              <p className="note">
                {!data ? 'Đang tải…' : people.length ? `Còn ${vi(people.length)} người, ${vi(waiting)} người đứng chờ`
                  : summary.remaining ? `Dừng ở giây ${vi(summary.total_time)}, còn kẹt ${summary.remaining} người`
                  : `Đã thoát hết sau ${vi(summary.total_time)} giây`}
              </p>
              {data && <StandMap layout={data.layout} blocked={run.request.blocked} people={people} label={runName(run)} />}
            </article>
          )
        })}
      </div>
      <p className="legend">
        <span><i className="dot sit" />Còn ngồi</span><span><i className="dot move" />Đang đi</span>
        <span><i className="dot wait" />Đứng chờ</span><span><i className="dot open" />Cửa mở</span>
        <span><i className="dot shut" />Cửa bị chặn</span>
      </p>

      <Curve time={Math.min(time, end)} end={end} series={runs.flatMap(({ run, slot }) => {
        const f = loaded[run.id]?.frames
        return f ? [{ name: runName(run), slot, fps: f.fps, counts: f.frames }] : []
      })} />

      <div className="scroll">
        <table>
          <thead><tr><th>So sánh</th>{runs.map(({ run, slot }) => (
            <th key={run.id}><i className={`swatch s${slot}`} />{runName(run)}</th>))}</tr></thead>
          <tbody>{rows.map(([name, value]) => (
            <tr key={name}><td>{name}</td>{runs.map((r) => <td key={r.run.id}>{value(r)}</td>)}</tr>))}</tbody>
        </table>
      </div>
      <p className="note">
        Mỗi phương án ở đây là một lượt chạy. Chênh lệch vài giây có thể do ngẫu nhiên. Khán đài là giả định, kết quả
        không dùng thay cho thẩm định an toàn.
      </p>

      {runs.filter((r) => r.run.request.mode === 'plan').map(({ run, summary }) => <Sheet key={run.id} run={run} total={summary.total_time} stuck={summary.remaining} />)}
    </section>
  )
}

function Sheet({ run, total, stuck }: { run: Run; total: number; stuck: number }) {
  const print = () => {
    const node = document.getElementById(`sheet-${run.id}`)!
    node.classList.add('printing')
    window.print()
    node.classList.remove('printing')
  }
  return (
    <div className="sheet" id={`sheet-${run.id}`}>
      <h2>Phiếu phân luồng</h2>
      <p>
        {run.request.blocked.length ? `Cửa bị chặn: ${run.request.blocked.join(', ')}. ` : 'Mở hết cửa. '}
        {vi(run.people)} khán giả. {stuck ? `Mô phỏng còn kẹt ${stuck} người, chưa nên dùng.` : `Mô phỏng thoát hết sau ${vi(total)} giây.`}
      </p>
      <table>
        <thead><tr><th>Khu</th><th>Hướng dẫn đi</th></tr></thead>
        <tbody>{Object.entries(run.request.plan ?? {}).map(([z, d]) => (
          <tr key={z}><td>{zoneName(z)}</td><td>Cửa {d}</td></tr>))}</tbody>
      </table>
      <p className="note">Cần người phụ trách an toàn duyệt trước khi dùng.</p>
      <button type="button" className="noprint" onClick={print}>In phiếu</button>
    </div>
  )
}

type Series = { name: string; slot: number; fps: number; counts: unknown[][] }

function Curve({ series, time, end }: { series: Series[]; time: number; end: number }) {
  const [hover, setHover] = useState<number | null>(null)
  const [width, setWidth] = useState(800)
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const observer = new ResizeObserver(([e]) => setWidth(e.contentRect.width))
    observer.observe(box.current!)
    return () => observer.disconnect()
  }, [])
  const H = 240, L = 48, R = 16, T = 12, B = 32
  const top = Math.max(1, ...series.map((s) => s.counts[0]?.length ?? 0))
  const X = (s: number) => L + (s / end) * (width - L - R)
  const Y = (n: number) => H - B - (n / top) * (H - T - B)
  const at = (s: Series, t: number) => s.counts[Math.floor(t * s.fps)]?.length ?? 0
  const tick = [5, 10, 20, 30, 60, 120, 300, 600].find((s) => end / s <= Math.max(3, width / 110)) ?? 1200
  const mark = hover ?? time
  return (
    <div className="curve" ref={box}>
      <h3>Số người còn trong khán đài</h3>
      <svg width={width} height={H} role="img" aria-label="Số người còn lại theo thời gian, số liệu chính ở bảng bên dưới"
        onPointerMove={(e) => {
          const x = e.clientX - e.currentTarget.getBoundingClientRect().left
          setHover(Math.max(0, Math.min(end, ((x - L) / (width - L - R)) * end)))
        }} onPointerLeave={() => setHover(null)}>
        {[0, 0.5, 1].map((p) => (
          <g key={p}><line className="grid" x1={L} x2={width - R} y1={Y(top * p)} y2={Y(top * p)} />
            <text x={L - 8} y={Y(top * p)} textAnchor="end" dominantBaseline="middle">{vi(top * p)}</text></g>))}
        {Array.from({ length: Math.floor(end / tick) + 1 }, (_, i) => (
          <text key={i} x={X(i * tick)} y={H - 10} textAnchor={i ? 'middle' : 'start'}>{i * tick} giây</text>))}
        {series.map((s) => <Line key={s.slot} slot={s.slot} fps={s.fps} counts={s.counts} end={end} top={top} left={L} right={width - R} y0={H - B} y1={T} />)}
        <line className="cursor" x1={X(mark)} x2={X(mark)} y1={T} y2={H - B} />
        {series.map((s, i) => <circle key={i} className={`s${s.slot}`} cx={X(mark)} cy={Y(at(s, mark))} r={5} />)}
      </svg>
      {hover !== null && (
        <div className="tip" style={hover > end / 2 ? { right: width - X(hover) + 12 } : { left: X(hover) + 12 }}>
          {vi(hover)} giây
          {series.map((s, i) => <div key={i}><i className={`swatch s${s.slot}`} />{vi(at(s, hover))} người</div>)}
        </div>
      )}
    </div>
  )
}

type LineProps = Pick<Series, 'slot' | 'fps' | 'counts'> & {
  end: number; top: number; left: number; right: number; y0: number; y1: number
}
/** Tách riêng và ghi nhớ: khi phát chỉ vạch thời gian chạy, đường cong không phải vẽ lại. */
const Line = memo(function Line({ slot, fps, counts, end, top, left, right, y0, y1 }: LineProps) {
  const points = counts.map((c, i) => {
    const x = left + (Math.min(end, i / fps) / end) * (right - left)
    return `${x.toFixed(1)} ${(y0 - (c.length / top) * (y0 - y1)).toFixed(1)}`
  })
  return <path className={`line s${slot}`} d={'M' + points.join('L')} />
})
