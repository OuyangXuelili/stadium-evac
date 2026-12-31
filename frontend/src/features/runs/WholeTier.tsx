/** Số liệu cả khán đài: các khu chiếu cùng lúc, bảng từng khu, chỗ nghẽn, camera. Chạy tình huống mới thì ở luồng năm bước.
 * Nhận: các khu, lượt kín ghế của từng khu, các lượt chạy chung. Trả: bản 3D và các bảng. */
import { lazy, Suspense, useEffect, useMemo, useState } from 'react'
import { call, clock, many, mixOf, placesOf, tierText, vi, WORDS } from '../../lib/api'
import type { Frames, Incident, Me, TierFrames, TierOption, WholeTier as Data } from '../../lib/api'
import { Checks } from '../results/Acceptance'
import { Next } from '../../components/Guide'
import { PlayerBar } from '../../components/Player'
import { TierResult } from './TierRuns'
import { RunTag } from '../../components/RunTag'
import { TimeBar } from '../../components/TimeBar'
import { DeadSpots } from '../results/Twin'
import { couplesAt, useCouples } from '../../lib/couples'
import { peopleAt } from '../../lib/motion'
import { usePlayer } from '../../lib/player'
import { Stop } from '../../components/Stop'
import { useTierFilm } from '../../lib/useFilm'
import { spreadAt } from '../../lib/useWhole'
import { alongStand, codeOf, doorsRead, titleOf, wayName, wideVerdict } from '../../lib/whole'

const Tier3D = lazy(() => import('../../components/Tier3D'))

/** Các phương án chạy chung; còn lượt đang chạy thì hỏi lại đều đặn. */
function useOptions() {
  const [options, setOptions] = useState<TierOption[]>([])
  const [asked, setAsked] = useState(false)
  const [error, setError] = useState('')
  const busy = options.some((o) => o.runs.some((r) => r.status === 'queued' || r.status === 'running'))
  useEffect(() => {
    let [stopped, timer] = [false, 0]
    async function ask() {
      const began = performance.now()
      try {
        const all = await call<TierOption[]>('/product/tier/options')
        if (!stopped) {
          setOptions(all)
          setAsked(true)
          setError('')
        }
      } catch (e) { if (!stopped) setError((e as Error).message) }
      // trả lời xong mới hẹn lần sau, máy chủ chậm thì hỏi thưa ra
      if (busy && !stopped) timer = setTimeout(ask, Math.max(3000, (performance.now() - began) * 3))
    }
    ask()
    return () => {
      stopped = true
      clearTimeout(timer)
    }
  }, [busy])
  return { options, setOptions, asked, error }
}

/** open: phương án mở sẵn, lấy từ địa chỉ trang. */
export function WholeTier({ data, me, open = '' }: { data: Data; me: Me; open?: string }) {
  const { options, setOptions, asked, error: lost } = useOptions()
  const [pick, setPick] = useState(open)
  const [seen, setSeen] = useState('')
  const joint = options.find((o) => o.id === pick)
  const verdict = joint && wideVerdict(joint, data.areas)
  // lượt chạy chung cũng chiếu lượt lâu nhất, trừ khi người xem chọn lượt khác
  const film = joint?.runs.find((r) => r.id === seen && r.status === 'done') ?? joint?.runs.filter((r) => r.status === 'done').reduce<TierOption['runs'][number] | undefined>((x, y) => (x && x.total_time! >= y.total_time! ? x : y), undefined)
  const [films, setFilms] = useState<Record<string, TierFrames>>({})
  // xếp theo vị trí thật dọc khán đài
  const areas = useMemo(() => alongStand(data.areas), [data])
  // chiếu lượt lâu nhất của mỗi khu, không chọn lượt đẹp
  const runs = useMemo(() => areas.map((a) => a.replay?.runs.reduce((x, y) => (y.total_time > x.total_time ? y : x))), [areas])
  const [frames, setFrames] = useState<Record<string, Frames>>({})
  const [error, setError] = useState('')
  const [bays, setBays] = useState(false)
  const [spots, setSpots] = useState(true)
  const [cameras, setCameras] = useState(true)
  const [paired, setPaired] = useState(true)
  const end = Math.max(1, ...(joint ? [film?.total_time ?? 0] : runs.map((r) => r?.total_time ?? 0)))
  const player = usePlayer(end)
  const now = Math.min(player.now, end)
  useEffect(() => {
    const abort = new AbortController()
    for (const run of runs) if (run) call<Frames>(`/runs/${run.id}/frames`, undefined, abort.signal)
      .then((f) => setFrames((all) => ({ ...all, [run.id]: f })))
      .catch((e: Error) => { if (!abort.signal.aborted) setError(e.message) })
    return () => abort.abort()
  }, [runs])
  const wanted = film?.id
  useEffect(() => {
    if (!wanted) return
    const abort = new AbortController()
    // chỉ giữ một bản ghi trong máy, bản cả tầng khá nặng
    call<TierFrames>(`/runs/${wanted}/frames`, undefined, abort.signal).then((f) => setFilms({ [wanted]: f }))
      .catch((e: Error) => { if (!abort.signal.aborted) setError(e.message) })
    return () => abort.abort()
  }, [wanted])
  // khung hình cuối chụp ngay trước khi người cuối cùng ra, nên hết giờ của lượt thì lấy khung trống phía sau
  const alone = useMemo(() => runs.map((r) => (r && frames[r.id] ? now >= r.total_time - 0.05 && !r.remaining ? [] : peopleAt(frames[r.id], now) : undefined)), [runs, frames, now])
  const shown = film && films[film.id]
  const spread = spreadAt(areas, film, shown, now)
  const together = spread ?? areas.map(() => undefined)
  const people = joint ? together : alone
  const incidents = useMemo(() => areas.map((a) => {
    const here = film?.incident?.by_area[a.facts.place!.code]
    return here && { ...film!.incident!, ...here } as unknown as Incident
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }), [areas, wanted])
  // hỏi lại tiến độ thì joint là vật mới, chỉ dựng lại 3D khi đổi phương án hoặc có thêm lượt xong
  const arrived = !!joint
  const ready = joint?.runs.filter((r) => r.status === 'done').length
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const shut = useMemo(() => joint?.shut ?? [], [pick, arrived])
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const hotspots = useMemo(() => joint?.hotspots, [pick, ready])

  const inside = people.reduce((n, p) => n + (p?.length ?? 0), 0)
  // người bị chặn tại chỗ không còn trong khung hình, phải đếm riêng, không thì trông như họ đã thoát
  const held = film?.incident && now >= (placesOf(joint?.incident)[0]?.at ?? 0) ? film.incident.hit : 0
  const limits = areas.flatMap((a) => a.facts.limit ?? [])
  const known = useCouples(wanted)
  const couples = useMemo(() => (known ? couplesAt(known, now) : []), [known, now])
  const split = couples.filter((c) => c.apart).length
  const pairText = known && paired ? `${vi(known.pairs.length)} cặp đi cùng, ${split ? vi(split) : 'không'} cặp${split ? ' đang' : ' nào'} cách nhau quá ${vi(known.apart)} m` : undefined
  const { tour, film: filming } = useTierFilm({ player, end, option: joint, run: film, left: inside, limit: limits.length ? Math.max(...limits) : undefined, ready: !!shown, note: pairText, warn: split > 0 })

  if (areas.length < 2) return <>
    <h1>Cả khán đài</h1>
    <p>Chưa đủ hai khu có vị trí trên mặt bằng chung. Cần thêm mục place vào file cấu hình của từng khu rồi nạp lại.</p>
  </>
  const playable = joint ? !!film : runs.some(Boolean)
  const loaded = joint ? people.every(Boolean) : people.every((p, i) => p || !runs[i])
  const scale = 1.1 * Math.max(end, ...areas.flatMap((a) => [a.facts.limit ?? 0, ...(a.replay?.runs.map((x) => x.total_time) ?? [])]))
  const total = joint?.people ?? areas.reduce((n, a) => n + (a.replay?.people ?? 0), 0)
  const left = joint?.runs.filter((r) => r.status === 'queued' || r.status === 'running') ?? []
  const broken = joint?.runs.find((r) => r.status === 'failed')
  const some = (o: TierOption) => o.id === pick || o.runs.some((r) => r.status !== 'canceled')
  const list = (all: TierOption[]) => all.filter(some).map((o) => <option key={o.id} value={o.id}>{doorsRead(o.name)}, {wayName(o).replace(/^./, (c) => c.toLowerCase())}{o.share < 1 ? `, ${vi(o.share * 100)}% khán giả` : ''}</option>)
  const old: [string, TierOption[]][] = [['Phiên bản mô phỏng cũ, không dùng để báo số', options.filter((o) => !o.stale && o.old_core)], ['Mặt bằng cũ, chỉ để đối chiếu', options.filter((o) => o.stale)]]
  return <>
    <div className="head"><h1>Cả khán đài<small>{data.venue}. Số liệu đầy đủ của các lượt chạy chung và từng khu.</small></h1>{me.role === 'engineer' && <a className="button primary" href="#/buoc/khu">Chạy tình huống mới</a>}</div>
    <label className="showing"><span>Đang chiếu</span><select value={pick} onChange={(e) => {
      player.setPlaying(false)
      player.setNow(0)
      setError('')
      setPick(e.target.value)
    }}><option value="">Từng khu mô phỏng riêng, chiếu cùng lúc</option>{list(options.filter((o) => !o.stale && !o.old_core))}{old.map(([label, all]) => all.some(some) && <optgroup key={label} label={label}>{list(all)}</optgroup>)}</select></label>
    <p>{joint ? `${tierText(joint)}. Các khu nằm chung một mặt bằng, người khu này đi được sang lối ra của khu bên cạnh.`
      : `${areas.length} khu đặt đúng vị trí trên bản vẽ. Mỗi khu được mô phỏng riêng rồi chiếu cùng lúc, nên chưa tính việc người của các khu gặp nhau ở hành lang.`}</p>
    {joint && verdict && film && <section className="panel acceptance"><h2>Kết quả nghiệm thu</h2>
      <p className={`result ${verdict.tone}`}>{verdict.word}</p><p>{verdict.why}</p>
      <Checks verdict={joint.verdict} areas={data.areas.map((a) => titleOf(a))} />
      <p className="note">Mỗi khu xét theo mốc của khu đó, cùng tiêu chí với khi chạy riêng một khu. Khu kém nhất quyết định cho cả khán đài.{data.areas.flatMap((a) => {
        const door = joint.areas[codeOf(a)]?.door
        return door ? [` ${titleOf(a)}: mốc tính tới hành lang ngoài. Khán giả ra tới chân cầu thang lúc ${clock(door)}, đoạn đi tiếp chỉ là ước tính.`] : []
      })}</p>
      {joint.can_sheet && <p><a className="button" href={`#/ca-tang/${joint.id}/phieu`}>Phiếu cho nhân viên</a></p>}</section>}
    {left.length > 0 && <p role="status">{left.map((r) => (r.status === 'queued' ? `Lượt ${r.seed} đang chờ` : `Lượt ${r.seed} đang chạy: ${clock(r.sim_time)}, còn ${vi(r.remaining)} người`)).join('; ')}.{' '}
      {me.role === 'engineer' && <Stop text="Hủy các lượt này" count={left.length} onStop={() => call<TierOption>(`/product/tier/options/${pick}/cancel`, {}).then((o) => setOptions((all) => all.map((x) => (x.id === o.id ? o : x)))).catch((e: Error) => setError(e.message))} />}</p>}
    {joint?.old_core && !joint.stale && <p className="bad">Lượt này chạy bằng phiên bản mô phỏng cũ, không dùng để báo số.</p>}
    {joint?.stale && <p className="bad">Lượt này chạy trên mặt bằng cũ, người trên hình có thể lệch so với ghế và lối của mặt bằng mới.</p>}
    {broken && <p className="error" role="alert">Lượt {broken.seed} lỗi: {broken.error}</p>}
    {lost && <p className="error" role="alert">{lost}</p>}
    {error && <p className="error" role="alert">{error}</p>}
    {pick && !joint && !lost ? <p className="note counters" role="status">{asked ? 'Sân đang xem không có lượt chạy này. Lượt cũ đang được ẩn, muốn xem thì bấm Hiện kết quả cũ ở Mục khác. Về bước Khu chọn đúng sân, ví dụ sân có khoang xe lăn, rồi mở lại.' : 'Đang tải lượt chạy…'}</p> : joint && !film ? <p className="note counters" role="status">Chưa có lượt nào xong để chiếu</p> : playable ? <>
      <PlayerBar player={player} end={end} ready={!!error || loaded} />
      <p className="note counters" role="status">{loaded ? `Còn ${vi(inside)} trong ${vi(total)} người chưa ra${held ? `, thêm ${vi(held)} người ${WORDS[mixOf(joint!.incident)].hit}` : ''}${pairText ? `. ${pairText}` : ''}` : 'Đang tải từng người…'}</p>
      {joint && film && <RunTag name={doorsRead(joint.name)} mode={wayName(joint)} runs={joint.runs.filter((r) => r.status === 'done').map((r) => ({ ...r, time: r.total_time! }))} shown={film.id} onPick={setSeen} film={filming} />}
    </> : <Next text="Chưa khu nào có lượt kín ghế để chiếu. Chạy một kịch bản kín ghế, mở mọi lối thì hình hiện ở đây." href="#/kich-ban" button="Mở kịch bản" />}
    <div className="layers" role="group" aria-label="Lớp hiển thị">
      <label><input type="checkbox" checked={spots} onChange={() => setSpots(!spots)} />Chỗ nghẽn lâu</label>
      <label><input type="checkbox" checked={cameras} onChange={() => setCameras(!cameras)} />Camera đếm người</label>
      {known && <label><input type="checkbox" checked={paired} onChange={() => setPaired(!paired)} />Cặp đi cùng: chấm tím, cách quá {vi(known.apart)} m thì đỏ</label>}
    </div>
    <Suspense fallback={<div className="stage tall"><p className="wait" role="status">Đang dựng 3D…</p></div>}>
      <Tier3D areas={areas} people={people} showBays={bays && !tour} showSpots={spots} showCameras={cameras} shut={shut} incidents={incidents} now={now} hotspots={hotspots} tour={tour} couples={paired ? couples : undefined} label="Mô hình 3D cả khán đài" />
    </Suspense>
    <p className="legend">
      <span><i className="dot sit" />Còn ngồi</span><span><i className="dot move" />Đang đi</span><span><i className="dot wait" />Đứng chờ</span>
      <span><i className="dot seat" />Ghế trống</span>
      {areas.some((a) => a.facts.links?.length) && <span><i className="dot link" />Hành lang nối hai khu{!joint && ', lượt đang chiếu chưa dùng'}</span>}
      {areas.some((a) => a.facts.bays?.length) && <label><input type="checkbox" checked={bays} onChange={() => setBays(!bays)} />Khoang xe lăn đề xuất, chưa có trong lượt đang chiếu</label>}
    </p>
    {joint ? <TierResult option={joint} areas={areas} /> : <div className="scroll" tabIndex={0} role="region" aria-label="Kết quả từng khu"><table>
      <thead><tr><th>Khu</th><th>Số người</th><th>Chưa ra lúc này</th><th>Lượt đang chiếu</th><th>Trung bình các lượt</th><th>Mốc</th><th>So với mốc</th><th>Kịch bản</th></tr></thead>
      <tbody>{areas.map((a, i) => {
        const [r, run] = [a.replay, runs[i]]
        if (!r || !run) return <tr key={a.id}><th scope="row">{a.facts.place!.label ?? a.name}</th><td colSpan={7}>Chưa có lượt kín ghế, mở hết lối</td></tr>
        const mean = r.runs.reduce((n, x) => n + x.total_time, 0) / r.runs.length
        return <tr key={a.id}><th scope="row">{a.facts.place!.label ?? a.name}</th><td className="whole">{vi(r.people)}</td><td className="whole">{people[i] ? vi(people[i].length) : '…'}</td>
          <td>Lượt {run.seed}, {clock(run.total_time)}{run.remaining > 0 && `, kẹt ${vi(run.remaining)} người`}</td>
          <td>{clock(mean)}, {r.runs.length} lượt{r.runs.length < 10 && ', chưa đủ 10'}</td>
          <td>{a.facts.limit ? <>{clock(a.facts.limit)}, {run.total_time > a.facts.limit ? 'lượt này vượt' : 'lượt này kịp'}</> : 'Chưa có'}</td>
          <td><TimeBar outcome={{ stats: { total_time: { mean, min: Math.min(...r.runs.map((x) => x.total_time)), max: Math.max(...r.runs.map((x) => x.total_time)) } } }} limit={a.facts.limit} end={scale} /></td>
          <td><a href={`#/kich-ban/${r.scenario_id}/xem`}>{r.name}</a>{r.old_core && ', phiên bản mô phỏng cũ'}</td></tr>
      })}</tbody>
    </table></div>}
    <h2>Chỗ nghẽn lâu ở từng khu<small>Nghẽn lâu là lối bậc có từ 5 người đứng chờ liên tục 60 giây trở lên, lặp lại ở ít nhất 8 trong 10 lượt, hoặc chỗ có người kẹt lại. Ngưỡng này do nhóm đề xuất.</small></h2>
    {areas.map((a) => (joint ? joint.hotspots[a.facts.place!.code] : a.replay) && <div key={a.id}><h3>{a.facts.place!.label ?? a.name}</h3><DeadSpots spots={(joint ? joint.hotspots[a.facts.place!.code] : a.replay!.hotspots) ?? []} /></div>)}
    <h2>Camera từng khu</h2>
    <div className="scroll" tabIndex={0} role="region" aria-label="Camera từng khu"><table>
      <thead><tr><th>Khu</th><th>Camera đếm người</th><th>Camera bao quát</th><th>Ghế camera bao quát thấy được</th></tr></thead>
      <tbody>{areas.map((a) => <tr key={a.id}><th scope="row">{a.facts.place!.label ?? a.name}</th><td>{a.cameras.count}</td><td>{a.cameras.view}</td><td>{many(a.cameras.covered * 100)}%</td></tr>)}</tbody>
    </table></div>
    <p className="note">{joint ? 'Mở ra thì chiếu lượt lâu nhất. Người đứng ở khu nào thì vẽ ở khu đó, dù ngồi ở khu khác.' : 'Mỗi khu đang chiếu lượt lâu nhất.'} Độ dốc khán đài và cầu thang chỉ để hiển thị. Độ dốc cầu thang khu VIP là giả định 30 độ, vì bản vẽ mặt bằng không ghi.{areas.some((a) => a.layout.wells.length) && ' Mốc của khu VIP tính tới hành lang ngoài câu lạc bộ, nên giờ so với mốc có cộng thêm quãng đi từ chân cầu thang. Phần cộng thêm là ước tính, chưa tính chỗ đông.'}</p>
  </>
}
