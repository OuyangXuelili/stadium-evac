/** Trang một kịch bản: chọn cách đi, sửa phiếu, chạy, xem kết quả.
 * Nhận: dữ liệu kịch bản và các phương án. Trả: phương án mới, phần xem kết quả. */
import { useEffect, useMemo, useState } from 'react'
import { blockedText, call, clock, fallenText, isActive, isFire, MODES, modesOf, narrowText, orderText, tone, verdictText, vi, zoneName } from '../lib/api'
import type { Me, Mode, Option, Plan, Priority, Queue, ScenarioPage } from '../lib/api'
import { Load } from '../lib/Load'
import { Acceptance } from '../components/Acceptance'
import { Compare } from '../components/Compare'
import { FireResult, RunBefore } from '../components/Fire'
import { FallenResult } from '../components/Leds'
import { AreaResult, OrderFields, OrderResult } from '../components/Orders'
import { StandMap } from '../components/StandMap'
import { WhatIf } from '../components/Twin'
import { TimeBar } from '../components/TimeBar'
import { barEnd, exitColor, fallenArea } from '../lib/scale'
import { Sheets } from './Sheets'

/** Chọn cách đi, sửa phiếu đề xuất rồi chạy. */
function Launch({ data, rows, onStarted }: { data: ScenarioPage; rows: number; onStarted: () => void }) {
  const { layout, scenario } = data
  const [modes, setModes] = useState<Mode[]>(modesOf(data.scenario.incident))
  const [priority, setPriority] = useState<Priority | null>(null)
  const [edits, setEdits] = useState<Plan>({})
  const [repeats, setRepeats] = useState(10)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const plan = useMemo(() => ({ ...layout.suggested, ...edits }), [layout, edits])
  const open = Object.keys(layout.exits).filter((d) => !scenario.blocked.includes(d))
  const load = (door: string) => Object.entries(plan).reduce((n, [z, d]) => n + (d === door ? layout.zones[z] : 0), 0)
  async function start() {
    setBusy(true)
    setError('')
    try {
      for (const mode of modes) await call(`/scenarios/${scenario.id}/runs`, { mode, repeats, plan: mode === 'plan' ? plan : null, priority })
    } catch (e) { setError((e as Error).message) }
    setBusy(false)
    onStarted()
  }
  return <section className="panel">
    <h2>Chạy mô phỏng</h2>
    <div className="split">
      <div>
        <StandMap layout={layout} blocked={scenario.blocked} plan={scenario.incident ? undefined : plan} fallen={scenario.incident ? fallenArea(layout, scenario.incident) : undefined} label={scenario.incident ? 'Vùng đỏ là chỗ không đi qua được' : 'Mỗi màu là một lối ra theo phiếu'} />
        {scenario.incident ? <p className="note">Vùng đỏ là {isFire(scenario.incident) ? 'vùng cháy' : 'chỗ vật rơi'}, không đi qua được sau {clock(scenario.incident.at)}.</p> : <p className="legend">{open.map((d) => <span key={d}><i className="dot" style={{ background: `var(${exitColor(d)})` }} />Lối {d}: {vi(load(d))} người</span>)}</p>}
      </div>
      <div className="stack">
        <div role="group" aria-label="Cách đi cần chạy" className="modes">{modesOf(scenario.incident).map((m) => <label key={m}>
          <input type="checkbox" checked={modes.includes(m)} onChange={() => setModes(modes.includes(m) ? modes.filter((x) => x !== m) : [...modes, m])} />
          <span>{MODES[m].name}<small>{MODES[m].hint}</small></span></label>)}</div>
        {!scenario.incident && <table className="zones"><thead><tr><th>Phiếu đề xuất, sửa được</th><th className="num">Người</th><th>Lối</th></tr></thead>
          <tbody>{Object.entries(layout.zones).filter(([, n]) => n).map(([z, n]) => <tr key={z}>
            <td>{zoneName(z, rows)}</td><td className="num">{vi(n)}</td>
            <td><select aria-label={`Lối ra cho ${zoneName(z, rows)}`} value={plan[z]} onChange={(e) => setEdits({ ...edits, [z]: e.target.value })}>
              {layout.choices[z].map((d) => <option key={d}>{d}</option>)}</select></td></tr>)}</tbody></table>}
        {data.headcount && <p className="note"><a href={`/api/v1/scenarios/${scenario.id}/guests.csv${priority ? `?order=${priority.order.map((l) => l.join('/')).join(',')}&head_start=${priority.head_start}` : ''}`}>Tải danh sách khách</a>: ghế, nhóm, mức ra, lối đề xuất của từng người.</p>}
        <OrderFields fire={!!scenario.incident} vip={data.areas.some((a) => a.seat_class === 'vip')} value={priority} onChange={setPriority} />
        <label><span>Số lượt mỗi cách đi</span><input type="number" min={1} max={65} value={repeats || ''} onChange={(e) => setRepeats(e.target.valueAsNumber || 0)} /></label>
        <p className="note">Mỗi lượt đổi tốc độ và thời gian phản ứng của khán giả. Cần ít nhất 10 lượt. Nếu kết quả còn dao động, trang sẽ báo cần chạy thêm bao nhiêu.
          {scenario.people > 1000 && ' Khán đài đông mất hàng giờ. Bạn đóng trang được, miễn là cửa sổ Mo phong còn mở.'}</p>
        <button className="primary" disabled={busy || !modes.length || repeats < 1 || repeats > 65 || (!!priority && !(priority.head_start >= 1 && priority.head_start <= 300))} onClick={start}>{busy ? 'Đang gửi…' : `Chạy ${modes.length * repeats} lượt`}</button>
        {error && <p className="error" role="alert">{error}</p>}
      </div>
    </div>
  </section>
}

function History({ options, engineer, reload }: { options: Option[]; engineer: boolean; reload: () => void }) {
  const [error, setError] = useState('')
  const act = (o: Option, action: string) => call(`/options/${o.id}/${action}`, {}).then(reload).catch((e: Error) => setError(e.message))
  return <>
    <h2>Các lần chạy</h2>
    {options.some(isActive) && <Load<Queue> path="/queue" every={() => 5000}>{(q) => q.workers === 0
      ? <p className="bad">Chương trình chạy mô phỏng chưa mở. {vi(q.queued)} lượt đang chờ và sẽ tự chạy khi mở lại bằng run.cmd.</p>
      : <p className="note">Cả hàng đợi: {vi(q.running)} lượt đang chạy, {vi(q.queued)} lượt chờ.{!q.same_core && ' Chương trình chạy mô phỏng đang dùng lõi cũ, hãy tắt rồi mở lại.'}</p>}</Load>}
    {error && <p className="error" role="alert">{error}</p>}
    <ul className="runs">{options.map((o) => {
      const done = o.runs.filter((r) => r.status === 'done').length
      const failed = o.runs.filter((r) => r.status === 'failed')
      const out = o.runs.reduce((n, r) => n + (r.status === 'canceled' ? 0 : o.people - r.remaining), 0)
      return <li key={o.id}>
        <span><strong>{MODES[o.request.mode].name}</strong><small>{o.request.priority && `${orderText(o.request.priority)}. `}{new Date(o.created).toLocaleString('vi')}</small></span>
        <span>{isActive(o) ? <>Xong {done} trong {o.runs.length} lượt<progress aria-label="Số người đã ra, gộp mọi lượt" max={o.people * o.runs.length} value={out} /></>
          : <span className={tone(o.verdict)}>{verdictText(o.verdict, o.stats)}</span>}
          {failed.length > 0 && <small className="bad">{failed.length} lượt lỗi: {failed[0].error}</small>}</span>
        {done > 0 && <a href={`/api/v1/options/${o.id}/runs.csv`}>Tải CSV</a>}
        {engineer && isActive(o) && <button onClick={() => act(o, 'cancel')}>Hủy</button>}
        {engineer && !isActive(o) && failed.length > 0 && !o.stale && !o.old_core && <button onClick={() => act(o, 'retry')}>Chạy lại lượt lỗi</button>}
      </li>
    })}</ul>
  </>
}

export function Scenario({ data, options, rows, me, reload }: {
  data: ScenarioPage; options: Option[]; rows: number; me: Me; reload: () => void
}) {
  const { scenario, headcount, facts, layout, stale } = data
  const engineer = me.role === 'engineer'
  // máy chủ trả mới nhất trước
  const latest = modesOf(scenario.incident).flatMap((m) => options.find((o) => o.request.mode === m && !o.request.priority && o.stats) ?? [])
  const end = barEnd(latest, facts.limit)
  const fire = isFire(scenario.incident)
  const [before, setBefore] = useState<Option | null>()
  useEffect(() => {
    if (!fire) return
    const abort = new AbortController()
    call<Option | null>(`/scenarios/${scenario.id}/before-fire`, undefined, abort.signal).then(setBefore).catch(() => {})
    return () => abort.abort()
  }, [fire, scenario.id])
  const sheet = options.find((o) => o.request.mode === 'plan' && !o.request.priority && o.approval && (o.approval.status !== 'draft' || o.stats))
  const outside = headcount?.total != null ? headcount.total - headcount.simulated! : 0
  const [again, setAgain] = useState(false)
  return <>
    <a href="#/kich-ban">Mọi kịch bản</a>
    <h1>{scenario.name}<small>{vi(scenario.people)} người được mô phỏng{layout.bays.length > 0 && `, thêm ${vi(layout.bays.reduce((n, b) => n + b.places, 0))} xe lăn có người đi cùng`}. {blockedText(scenario.blocked)}{narrowText(scenario.narrowed)}{fallenText(scenario.incident)}{headcount?.source === 'sample' && '. Dữ liệu giả lập'}</small></h1>
    {stale && <p className="bad">Mặt bằng đã đổi. Kịch bản này chỉ để đối chiếu, không chạy hay duyệt được nữa.</p>}
    {outside > 0 && <p className="bad">Kết quả chưa gồm {vi(outside)} người dùng xe lăn và đi kèm. Xem phiếu hỗ trợ.</p>}
    {latest.length > 0 && <section className="verdicts">{latest.map((o) => <div key={o.id} className="lane big">
      <span>{MODES[o.request.mode].name}</span>
      <TimeBar outcome={o} limit={facts.limit} end={end} />
      <strong className={tone(o.verdict)}>{isActive(o) && o.stats?.total_time ? `Đang chạy, tạm tính trung bình ${clock(o.stats.total_time.mean)}` : verdictText(o.verdict, o.stats)}</strong>
    </div>)}</section>}
    {fire ? <FireResult after={latest[0]} before={before ?? undefined} /> : scenario.incident && <FallenResult options={latest} />}
    {fire && engineer && !stale && latest.length > 0 && (before === null || before?.old_core) && <RunBefore data={data} repeats={Math.max(10, latest[0].runs.length)} />}
    <OrderResult options={options} />
    <AreaResult options={latest} />
    {latest.length > 0 && <Acceptance options={latest} engineer={engineer} reload={reload} />}
    {engineer && !stale && (!options.length || again
      ? <Launch data={data} rows={rows} onStarted={() => {
        setAgain(false)
        reload()
      }} />
      : <p><button onClick={() => setAgain(true)}>Chạy thêm</button></p>)}
    {options.length > 0 && <History options={options} engineer={engineer} reload={reload} />}
    {!options.length && !engineer && <p className="note">Kịch bản này chưa được chạy.</p>}
    {latest.length > 0 && <Compare options={latest} before={before ?? undefined} layout={layout} limit={facts.limit} slope={facts.slope ?? 0} cameras={data.cameras} rows={rows} engineer={engineer && !stale}>
      {engineer && !stale && !scenario.incident && <WhatIf data={data} options={latest} />}
    </Compare>}
    {sheet && <Sheets option={sheet} layout={layout} rows={rows} me={me} reload={reload} />}
  </>
}
