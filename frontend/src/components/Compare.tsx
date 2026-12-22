import { memo, useEffect, useMemo, useRef, useState } from 'react'
import { getFrames, getLayout, MODES, optionName, vi, zoneName } from '../lib/api'
import type { Frames, Layout, Option, Stats } from '../lib/api'
import { heatOf } from '../lib/heat'
import { StandMap } from './StandMap'

type Loaded = { frames: Frames; layout: Layout }

const situation = ({ request: { spec, blocked }, people }: Option) => JSON.stringify([spec, blocked, people])
const escaped = (o: Option) =>
  new Map(o.runs.flatMap((r) => (r.summary && !r.summary.remaining ? [[r.seed, r.summary.total_time] as const] : [])))

/** So từng cặp lượt cùng seed (cùng khán giả, cùng phản ứng). Chỉ nói nhanh hơn khi mọi cặp đều nhanh hơn. */
function verdict(base: Option, other: Option) {
  const before = escaped(base)
  const pairs = [...escaped(other)].flatMap(([seed, t]) => (before.has(seed) ? [[before.get(seed)!, t]] : []))
  if (!pairs.length) return null
  const gains = pairs.map(([b, t]) => b - t)
  const mean = (x: number[]) => x.reduce((a, b) => a + b, 0) / x.length
  const gain = mean(gains)
  const percent = Math.abs((gain / mean(pairs.map((p) => p[0]))) * 100)
  const name = MODES[other.request.mode].name
  if (pairs.length < 10) return `${name}: cần ít nhất 10 cặp lượt để kết luận.`
  if (gains.every((g) => g > 0) || gains.every((g) => g < 0))
    return `${name} ${gain > 0 ? 'nhanh hơn' : 'chậm hơn'} ${vi(Math.abs(gain))} giây (${vi(percent)}%) so với đi cửa gần nhất, đúng ở cả ${pairs.length} lượt.`
  return `${name} chưa khác rõ so với đi cửa gần nhất: có lượt nhanh hơn, có lượt chậm hơn.`
}

/** Mỗi lượt chạy một dòng, mở được bằng Excel. */
function download(options: Option[]) {
  const head = ['Phương án', 'Số khán giả', 'Lượt', 'Thoát hết (giây)', '95% đã ra (giây)', 'Một nửa đã ra (giây)',
    'Đứng chờ trung bình (giây)', 'Đông nhất trước cửa (người/m²)', 'Còn kẹt']
  const rows = options.flatMap((o) => o.runs.flatMap((r) => r.summary ? [[optionName(o), o.people, r.seed, r.summary.total_time,
    r.summary.t95 ?? '', r.summary.half_time, r.summary.mean_wait, r.summary.peak_density, r.summary.remaining ?? r.remaining]] : []))
  const cell = (v: unknown) => `"${(typeof v === 'number' ? String(Math.round(v * 100) / 100) : String(v)).replaceAll('"', '""')}"`
  const text = [head, ...rows].map((r) => r.map(cell).join(',')).join('\r\n')
  // ký hiệu đầu file để Excel đọc đúng tiếng Việt
  const url = URL.createObjectURL(new Blob(['\ufeff' + text], { type: 'text/csv' }))
  const a = document.createElement('a')
  a.href = url
  a.download = 'ket-qua-mo-phong.csv'
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

/** slots: ba vị trí cố định, để màu của một phương án không đổi khi bỏ phương án khác. */
export function Compare({ slots }: { slots: (Option | null)[] }) {
  // chiếu lượt xong có seed nhỏ nhất; bảng là trung bình mọi lượt
  const runs = slots.flatMap((option, slot) => {
    const run = option?.runs.find((r) => r.summary)
    return option?.stats && run?.summary ? [{ option, slot, stats: option.stats, run, summary: run.summary }] : []
  })
  const base = runs.find((r) => r.option.request.mode === 'nearest')?.option
  const verdicts = base ? runs.flatMap(({ option }) => {
    const text = option !== base && situation(option) === situation(base) && verdict(base, option)
    return text ? [text] : []
  }) : []
  const [loaded, setLoaded] = useState<Record<string, Loaded>>({})
  const [error, setError] = useState('')
  const [time, setTime] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [rate, setRate] = useState(5)
  const [view, setView] = useState<'move' | 'heat'>('move')
  const requested = useRef(new Set<string>())
  const end = Math.max(1, ...runs.map((r) => r.summary.total_time))

  useEffect(() => {
    for (const { run, option } of runs) {
      if (requested.current.has(run.id)) continue
      requested.current.add(run.id)
      Promise.all([getFrames(run.id), getLayout(option.request.spec, option.request.blocked)])
        .then(([frames, layout]) => setLoaded((l) => ({ ...l, [run.id]: { frames, layout } })))
        .catch((e: Error) => {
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

  const heats = useMemo(() => view === 'heat'
    ? Object.fromEntries(Object.entries(loaded).map(([id, d]) => [id, heatOf(d.frames, d.layout)])) : {}, [view, loaded])
  // cùng một thang màu để so được các phương án với nhau
  const top = Math.max(1, ...runs.map((r) => heats[r.run.id]?.top ?? 0))

  const rows: [string, (r: (typeof runs)[number]) => string][] = [
    ['Thoát hết, trung bình', ({ stats: s }) => number(s.total_time?.mean, 0, 'giây')],
    ['Nhanh nhất đến chậm nhất', ({ stats: s }) => s.total_time ? `${vi(s.total_time.min)} đến ${vi(s.total_time.max)} giây` : '–'],
    ['Số lượt tính trung bình', ({ stats: s }) => `${s.count}${s.stuck ? ` (bỏ ${s.stuck} lượt còn người kẹt)` : ''}`],
    ['95% khán giả đã ra', ({ stats: s }) => number(s.t95, 0, 'giây')],
    ['Một nửa đã ra', ({ stats: s }) => number(s.half_time, 0, 'giây')],
    ['Đứng chờ trung bình mỗi người', ({ stats: s }) => number(s.mean_wait, 1, 'giây')],
    ['Đông nhất trước cửa', ({ stats: s }) => number(s.peak_density, 1, 'người/m²')],
    ['Số người qua từng cửa, lượt đang chiếu', ({ summary: s }) => Object.entries(s.used ?? {}).map(([d, n]) => `${d}: ${n}`).join(' · ')],
    ['Số khán giả', ({ option }) => vi(option.people)],
  ]

  return (
    <section className="compare">
      {error && <p className="error" role="alert">{error}</p>}
      {verdicts.map((v) => <p key={v} className="verdict">{v}</p>)}
      <div className="toolbar">
        <div className="tabs" role="group" aria-label="Cách xem">
          <button type="button" aria-pressed={view === 'move'} onClick={() => setView('move')}>Chuyển động</button>
          <button type="button" aria-pressed={view === 'heat'} onClick={() => {
            setPlaying(false)
            setView('heat')
          }}>Chỗ ùn</button>
        </div>
        <button type="button" onClick={() => download(runs.map((r) => r.option))}>Tải số liệu (CSV)</button>
      </div>
      {view === 'move' && <div className="player">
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
      </div>}

      <div className="maps">
        {runs.map(({ option, run, slot, summary }) => {
          const data = loaded[run.id]
          const people = data?.frames.frames[Math.floor(time * data.frames.fps)] ?? []
          const waiting = people.filter((p) => p[2] === 1).length
          return (
            <article key={run.id}>
              <h3><i className={`swatch s${slot}`} />{optionName(option)}</h3>
              <p className="note">
                {!data ? 'Đang tải…' : view === 'heat' ? `Lượt ${run.seed}, cộng cả quá trình` : people.length ? `Lượt ${run.seed}: còn ${vi(people.length)} người, ${vi(waiting)} người đứng chờ`
                  : summary.remaining ? `Dừng ở giây ${vi(summary.total_time)}, còn kẹt ${summary.remaining} người`
                  : `Lượt ${run.seed}: đã thoát hết sau ${vi(summary.total_time)} giây`}
              </p>
              {data && <StandMap layout={data.layout} blocked={option.request.blocked} people={people}
                heat={heats[run.id] && { ...heats[run.id], top }} label={optionName(option)} />}
            </article>
          )
        })}
      </div>
      {view === 'heat' ? <p className="legend">
        <span>Ít đứng chờ <i className="ramp" /> Nhiều</span>
        <span>Đậm nhất: {vi(top)} giây đứng chờ trên mỗi m²</span>
      </p> : <p className="legend">
        <span><i className="dot sit" />Còn ngồi</span><span><i className="dot move" />Đang đi</span>
        <span><i className="dot wait" />Đứng chờ</span><span><i className="dot open" />Cửa mở</span>
        <span><i className="dot shut" />Cửa bị chặn</span>
      </p>}

      <Curve time={Math.min(time, end)} end={end} series={runs.flatMap(({ option, run, slot }) => {
        const f = loaded[run.id]?.frames
        return f ? [{ name: optionName(option), slot, fps: f.fps, counts: f.frames }] : []
      })} />

      <div className="scroll" tabIndex={0} role="region" aria-label="Bảng so sánh">
        <table>
          <thead><tr><th>So sánh</th>{runs.map(({ option, slot }) => (
            <th key={option.id}><i className={`swatch s${slot}`} />{optionName(option)}</th>))}</tr></thead>
          <tbody>{rows.map(([name, value]) => (
            <tr key={name}><td>{name}</td>{runs.map((r) => <td key={r.run.id}>{value(r)}</td>)}</tr>))}</tbody>
        </table>
      </div>
      <p className="note">
        Hình và biểu đồ là một lượt, bảng là trung bình các lượt. Khán đài là giả định. Thông số đã hiệu chỉnh theo một thí nghiệm. Kết quả không dùng thay cho thẩm
        định an toàn.
      </p>

      {runs.filter((r) => r.option.approval || (!r.option.scenario_id && r.option.request.plan)).map(({ option, stats }) => <Sheet key={option.id} option={option} stats={stats} />)}
    </section>
  )
}

const number = (x: number | null | undefined, digits: number, unit: string) => (x == null ? '–' : `${vi(x, digits)} ${unit}`)

function Sheet({ option, stats: { total_time: total, stuck, count } }: { option: Option; stats: Stats }) {
  const print = () => {
    const node = document.getElementById(`sheet-${option.id}`)!
    node.classList.add('printing')
    window.print()
    node.classList.remove('printing')
  }
  return (
    <div className="sheet" id={`sheet-${option.id}`}>
      <h2>Phiếu phân luồng</h2>
      <p>{option.context}</p>
      <p>
        {option.request.blocked?.length ? `Cửa bị chặn: ${option.request.blocked.join(', ')}. ` : 'Mở hết cửa. '}
        {vi(option.people)} khán giả. {stuck || !total ? 'Có lượt mô phỏng còn người kẹt, chưa nên dùng.'
          : `Mô phỏng ${count} lượt: thoát hết trung bình ${vi(total.mean)} giây, lâu nhất ${vi(total.max)} giây.`}
      </p>
      <table>
        <thead><tr><th>Khu</th><th>Hướng dẫn đi</th></tr></thead>
        <tbody>{Object.entries(option.request.plan ?? {}).map(([z, d]) => (
          <tr key={z}><td>{zoneName(z)}</td><td>Cửa {d}</td></tr>))}</tbody>
      </table>
      <p className="note">{option.stale ? 'Phiếu lỗi thời. Không sử dụng.' : option.approval?.status === 'approved' ? 'Đã duyệt' : 'Chưa được duyệt'}</p>
      {!option.stale && option.approval?.status === 'approved' && <button type="button" className="noprint" onClick={print}>In phiếu</button>}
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
