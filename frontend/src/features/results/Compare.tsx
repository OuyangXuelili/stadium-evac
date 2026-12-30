/** Chiếu lại và so các phương án của một kịch bản trên 2D hoặc 3D.
 * Nhận: các phương án, mặt bằng, mốc, phương án lúc chưa cháy nếu có. Trả: hình chuyển động, chênh lệch từng cặp lượt cùng seed. */
import { memo, useEffect, useMemo, useRef, useState } from 'react'
import { call, clock, fallenText, GROUPS, mixOf, MODES, vi, WORDS } from '../../lib/api'
import type { CameraPlan, Frames, Group, Layout, Option, Order } from '../../lib/api'
import { scenesOf } from '../../lib/hazard3d'
import { labelsOf } from '../../lib/hazards'
import { GroupBehaviour } from '../incidents/Fire'
import { gains } from '../../lib/pairs'
import { heatOf } from '../../lib/heat'
import { peopleAt } from '../../lib/motion'
import { Lazy3D } from '../../components/Lazy3D'
import { LedDesk, LedState } from '../incidents/Leds'
import { PlayerBar } from '../../components/Player'
import { usePlayer } from '../../lib/player'
import { StandMap } from '../../components/StandMap'
import { CameraList, Counters, DeadSpots, Live } from './Twin'

/** So từng cặp lượt cùng seed (cùng khán giả, cùng phản ứng). Chỉ nói nhanh hơn khi mọi cặp đều nhanh hơn. */
function difference(self: Option, plan: Option, what: string) {
  const each = gains(self, plan)
  if (!each.length) return null
  const gain = each.reduce((a, b) => a + b, 0) / each.length
  if (each.length < plan.verdict.needed)
    return `Mới so được ${each.length} cặp lượt, cần ${plan.verdict.needed} cặp để nói cách nào nhanh hơn.`
  if (each.every((g) => g > 0) || each.every((g) => g < 0))
    return `${what} ${gain > 0 ? 'nhanh hơn' : 'chậm hơn'} trung bình ${clock(Math.abs(gain))}, đúng ở cả ${each.length} cặp lượt.`
  return 'Hai cách chưa khác rõ: có lượt nhanh hơn, có lượt chậm hơn.'
}

/** Mỗi lượt chạy một dòng, mở được bằng Excel. */
function download(options: Option[]) {
  const head = ['Phương án', 'Số khán giả', 'Lượt', 'Ra hết (giây)', '95% đã ra (giây)', 'Một nửa đã ra (giây)',
    'Đứng chờ trung bình (giây)', 'Đông nhất ở chân lối bậc (người/m²)', 'Còn kẹt']
  const rows = options.flatMap((o) => o.runs.flatMap((r) => r.summary ? [[MODES[o.request.mode].name, o.people, r.seed, r.summary.total_time,
    r.summary.t95 ?? '', r.summary.half_time, r.summary.mean_wait, r.summary.peak_density, r.summary.remaining]] : []))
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

const time = (x: number | null | undefined) => (x == null ? '–' : clock(x))

/** options: kết quả mới nhất của từng cách đi, theo thứ tự cố định để màu không đổi. before: cùng tình huống nhưng không cháy, đặt ở cột đầu. */
export function Compare({ part, options, before, layout, limit, slope, cameras, rows: rowCount, engineer }: {
  /** Đang mở phần nào của kịch bản. Phần xem lại chỉ ẩn đi chứ không gỡ, để quay lại thì vẫn ở đúng giây và góc nhìn cũ. */
  part: string
  options: Option[]; before?: Option; layout: Layout; limit?: number; slope: number; cameras: CameraPlan; rows: number; engineer: boolean
}) {
  // chiếu lượt xong có seed nhỏ nhất; bảng là trung bình mọi lượt
  const fire = options.some((o) => o.request.incident && mixOf(o.request.incident) === 'fire')
  const nameOf = (o: Option) => (!fire ? MODES[o.request.mode].name : o === before ? 'Không cháy' : 'Có cháy')
  const runs = (before ? [before, ...options] : options).flatMap((option) => {
    const run = option.runs.find((r) => r.summary)
    const slot = option === before || (!fire && option.request.mode === 'nearest') ? 0 : 1
    return option.stats && run?.summary ? [{ option, slot, stats: option.stats, run, summary: run.summary }] : []
  })
  const [self, plan] = [0, 1].map((slot) => runs.find((r) => r.slot === slot)?.option)
  const [loaded, setLoaded] = useState<Record<string, Frames>>({})
  const [error, setError] = useState('')
  const [view, setView] = useState<'3d' | 'move' | 'heat'>('3d')
  const [showCameras, setShowCameras] = useState(true)
  const [showLeds, setShowLeds] = useState(true)
  const [order, setOrder] = useState<Order | null>(null)
  const [showSpots, setShowSpots] = useState(true)
  const [group, setGroup] = useState<Group | null>(null)
  const tint = group ? Object.keys(GROUPS).indexOf(group) : undefined
  const requested = useRef(new Set<string>())
  const end = Math.max(1, ...runs.map((r) => r.summary.total_time))
  const player = usePlayer(end)
  const { now, setNow, setPlaying } = player
  const watching = part === 'xem'
  useEffect(() => { if (!watching) setPlaying(false) }, [watching, setPlaying])

  useEffect(() => {
    for (const { run } of runs) {
      if (requested.current.has(run.id)) continue
      requested.current.add(run.id)
      call<Frames>(`/runs/${run.id}/frames`)
        .then((frames) => setLoaded((l) => ({ ...l, [run.id]: frames })))
        .catch((e: Error) => setError(e.message))
    }
  })

  const heats = useMemo(() => view === 'heat'
    ? Object.fromEntries(Object.entries(loaded).map(([id, f]) => [id, heatOf(f, layout)])) : {}, [view, loaded, layout])
  // cùng một thang màu để so được các phương án với nhau
  const top = Math.max(1, ...runs.map((r) => heats[r.run.id]?.top ?? 0))

  type Row = (typeof runs)[number]
  const rows: [string, (r: Row) => string][] = [
    ['Ra hết, trung bình', ({ stats: s }) => time(s.total_time?.mean)],
    ['Nhanh nhất', ({ stats: s }) => time(s.total_time?.min)],
    ['Lâu nhất', ({ stats: s }) => time(s.total_time?.max)],
    ['95% khán giả đã ra', ({ stats: s }) => time(s.t95)],
    ['Đứng chờ trung bình mỗi người', ({ stats: s }) => time(s.mean_wait)],
    ['Đông nhất ở chân lối bậc', ({ stats: s }) => (s.peak_density == null ? '–' : `${vi(s.peak_density, 1)} người/m²`)],
    ['Số người qua từng lối, lượt đang chiếu', ({ summary: s }) => Object.entries(s.used).map(([d, n]) => `lối ${d}: ${vi(n)}`).join(', ')],
    ['Cặp đi cùng nhau bị tách quá 5 m', ({ stats: s }) => (s.pairs ? `${s.pairs.apart} trong ${s.pairs.count} cặp` : s.count ? 'Không có cặp nào' : '–')],
  ]
  const groups = (Object.keys(GROUPS) as Group[]).filter((g) => runs.some((r) => r.stats.groups[g]))
  const head = <tr><th />{runs.map(({ option, slot }) => <th key={option.id}><i className={`swatch s${slot}`} />{nameOf(option)}</th>)}</tr>

  return <section className="compare">
    <div hidden={!watching}>
    <div className="bar">
      <h2>Xem lại từng người thoát ra<small>{runs.length > 1 ? 'Hai hình chạy cùng lúc, cùng khán giả. ' : ''}Mỗi chấm là một người. Bấm Phát để xem, kéo thanh thời gian để tới lúc cần xem.</small></h2>
      <div className="tabs" role="group" aria-label="Cách xem">
        <button type="button" aria-pressed={view === '3d'} onClick={() => setView('3d')}>3D</button>
        <button type="button" aria-pressed={view === 'move'} onClick={() => setView('move')}>Mặt bằng</button>
        <button type="button" aria-pressed={view === 'heat'} onClick={() => {
          setPlaying(false)
          setView('heat')
        }}>Chỗ ùn</button>
      </div>
    </div>
    {error && <p className="error" role="alert">{error}</p>}
    {view !== 'heat' && <PlayerBar player={player} end={end} ready={!!error || runs.every((r) => loaded[r.run.id])} />}
    {view === '3d' && <div className="layers" role="group" aria-label="Lớp hiển thị">
      <label><input type="checkbox" checked={showCameras} onChange={() => setShowCameras(!showCameras)} />Camera</label>
      <label><input type="checkbox" checked={showSpots} onChange={() => setShowSpots(!showSpots)} />Chỗ nghẽn lâu</label>
      {(order || runs.some((r) => r.summary.incident?.led)) && <label><input type="checkbox" checked={showLeds} onChange={() => setShowLeds(!showLeds)} />Đèn LED</label>}
    </div>}
    {runs[0] && <Live scenario={runs[0].option.scenario_id} run={runs[0].run} onTime={(at) => {
      setPlaying(false)
      setNow(Math.min(end, at))
    }} />}
    <div className="maps">
      {runs.map(({ option, run, slot, summary, stats }) => {
        const data = loaded[run.id]
        // khung hình cuối chụp ngay trước khi người cuối cùng ra, nên hết giờ của lượt thì không còn ai
        const over = now >= summary.total_time - 0.05 && !summary.remaining
        const people = over || !data || !watching ? [] : peopleAt(data, now)
        const name = nameOf(option)
        const inc = order && run === runs[0].run ? { ...order, lit: order.status === 'confirmed' ? order.at : null } : summary.incident
        const hit = scenesOf(inc, now).filter((s) => s.area.length && now >= s.at)
        return <article key={run.id}>
          <h3><i className={`swatch s${slot}`} />{name}</h3>
          <p className="note">
            {!data ? 'Đang tải…' : view === 'heat' ? `Lượt ${run.seed}, cộng cả quá trình`
              : people.length ? `Lượt ${run.seed}: còn ${vi(people.length)} người, ${vi(people.filter((p) => p[2] === 1).length)} người đứng chờ`
              : summary.remaining ? `Dừng sau ${clock(summary.total_time)}, còn kẹt ${summary.remaining} người`
              : `Lượt ${run.seed}: đã ra hết sau ${clock(summary.total_time)}`}
          </p>
          {inc && view !== 'heat' && <LedState inc={inc} now={Math.min(now, end)} />}
          {view === '3d' ? <Lazy3D layout={layout} blocked={option.request.blocked} slope={slope} people={people} label={name}
            cameras={showCameras ? cameras : undefined} spots={showSpots ? stats.hotspots?.filter((h) => h.dead) : undefined}
            incident={inc ?? undefined} showLeds={showLeds} now={now} group={tint} />
            : <StandMap layout={layout} blocked={option.request.blocked} people={people} fallen={hit.map((s) => s.area)} names={labelsOf(hit)}
              heat={heats[run.id] && { ...heats[run.id], top }} group={tint} label={name} />}
          {view !== 'heat' && <Counters run={run} now={Math.min(now, end)} name={name} />}
        </article>
      })}
    </div>
    {view === 'heat' ? <p className="legend">
      <span>Ít đứng chờ <i className="ramp" /> Nhiều</span>
      <span>Đậm nhất: {clock(top)} đứng chờ trên mỗi m²</span>
    </p> : <p className="legend">
      <span><i className="dot sit" />Còn ngồi</span><span><i className="dot move" />Đang đi</span><span><i className="dot wait" />Đứng chờ</span><span><i className="dot seat" />Ghế trống</span>
    </p>}
    <Curve time={Math.min(now, end)} end={Math.max(end, limit ?? 0) * 1.02} limit={limit} series={runs.flatMap(({ option, run, slot }) => {
      const f = loaded[run.id]
      return f ? [{ name: nameOf(option), slot, fps: f.fps, counts: f.frames }] : []
    })} />

    {engineer && runs[0] && layout.tunnels && !fire && <LedDesk scenario={runs[0].option.scenario_id} run={runs[0].run} now={Math.min(now, end)}
      layout={layout} rows={rowCount} order={order} onOrder={setOrder} />}
    <GroupBehaviour runs={runs.map(({ option }) => ({ name: nameOf(option), option }))} picked={group} onPick={setGroup} />
    {group && <p className="note">Trên hình chỉ {GROUPS[group].toLowerCase()} được tô màu, các nhóm khác để nhạt.{runs.some((r) => loaded[r.run.id]?.frames[0]?.[0]?.length === 3) && ' Lượt chạy bằng phiên bản cũ chưa ghi nhóm nên không tô được.'}</p>}
    </div>
    {part === 'so-lieu' && <>
    <h2>Chỗ nghẽn lâu trên mặt bằng<small>Nghẽn lâu là lối bậc có từ 5 người đứng chờ liên tục 60 giây trở lên, lặp lại ở ít nhất 8 trong 10 lượt, hoặc chỗ có người kẹt lại. Ngưỡng này do nhóm đề xuất.</small></h2>
    {runs.some((r) => r.summary.incident) && <p>Do {WORDS[mixOf(runs.find((r) => r.summary.incident)!.summary.incident)].what}: {fallenText(runs.find((r) => r.summary.incident)!.summary.incident).slice(2)}. Các chỗ dưới đây là do ùn.</p>}
    {runs.map(({ option, slot, stats }) => <div key={option.id}><h3><i className={`swatch s${slot}`} />{nameOf(option)}</h3><DeadSpots spots={stats.hotspots ?? []} /></div>)}
    <div className="bar"><h2>Số liệu</h2><button type="button" onClick={() => download(runs.map((r) => r.option))}>Tải CSV</button></div>
    {self && plan && <p>{difference(self, plan, fire ? 'Khi có cháy, mọi người ra hết' : 'Đi theo phiếu')}</p>}
    <div className="scroll" tabIndex={0} role="region" aria-label="Bảng so sánh">
      <table>
        <thead>{head}</thead>
        <tbody>{rows.map(([name, value]) => <tr key={name}><th scope="row">{name}</th>{runs.map((r) => <td key={r.run.id}>{value(r)}</td>)}</tr>)}</tbody>
      </table>
    </div>
    {groups.length > 0 && <>
      <h3>Người cuối cùng của từng nhóm ra lúc nào</h3>
      <div className="scroll" tabIndex={0} role="region" aria-label="Kết quả từng nhóm">
        <table>
          <thead>{head}</thead>
          <tbody>{groups.map((g) => <tr key={g}>
            <th scope="row">{GROUPS[g]}<small>{vi(runs.find((r) => r.stats.groups[g])!.stats.groups[g]!.people)} người</small></th>
            {runs.map((r) => {
              const t = r.stats.groups[g]?.total_time
              return <td key={r.run.id} className={t && limit && t.max > limit ? 'bad' : ''}>{t ? <>{clock(t.mean)}<small>lâu nhất {clock(t.max)}</small></> : '–'}</td>
            })}
          </tr>)}</tbody>
        </table>
      </div>
    </>}
    <p className="note">
      Hình và biểu đồ là một lượt, bảng là trung bình các lượt. Thời gian tính từ lúc có báo động tới khi ra hành lang, gồm cả
      thời gian phản ứng. Mô hình mới chỉnh theo một thí nghiệm nên kết quả không thay cho thẩm định an toàn.
    </p>
    <h2>Camera</h2>
    <CameraList plan={cameras} />
    </>}
  </section>
}

type Series = { name: string; slot: number; fps: number; counts: unknown[][] }

function Curve({ series, time, end, limit }: { series: Series[]; time: number; end: number; limit?: number }) {
  const [hover, setHover] = useState<number | null>(null)
  const [width, setWidth] = useState(320)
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
  const tick = [10, 30, 60, 120, 300, 600].find((s) => end / s <= Math.max(3, width / 110)) ?? 1200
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
          <text key={i} x={X(i * tick)} y={H - 10} textAnchor={i ? 'middle' : 'start'}>{clock(i * tick)}</text>))}
        {series.map((s) => <Line key={s.slot} slot={s.slot} fps={s.fps} counts={s.counts} end={end} top={top} left={L} right={width - R} y0={H - B} y1={T} />)}
        {limit && <g className="limit"><line x1={X(limit)} x2={X(limit)} y1={T} y2={H - B} />
          <text x={X(limit) - 6} y={T + 12} textAnchor="end">Mốc {clock(limit)}</text></g>}
        <line className="cursor" x1={X(mark)} x2={X(mark)} y1={T} y2={H - B} />
        {series.map((s, i) => <circle key={i} className={`s${s.slot}`} cx={X(mark)} cy={Y(at(s, mark))} r={5} />)}
      </svg>
      {hover !== null && (
        <div className="tip" style={hover > end / 2 ? { right: width - X(hover) + 12 } : { left: X(hover) + 12 }}>
          {clock(hover)}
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
