/** Trang một kịch bản: chọn cách đi, sửa phiếu, chạy, xem kết quả.
 * Nhận: dữ liệu kịch bản và các phương án. Trả: phương án mới, phần xem kết quả. */
import { useEffect, useMemo, useState } from 'react'
import { blockedText, call, chooseStand, clock, fallenText, isActive, mixOf, MODES, modesOf, narrowText, orderText, placesOf, tone, verdictText, vi, WORDS, zoneName } from '../../lib/api'
import { Stop } from '../../components/Stop'
import type { Me, Mode, Option, Plan, Priority, Product, Queue, ScenarioPage } from '../../lib/api'
import { Load } from '../../lib/Load'
import { Acceptance } from './Acceptance'
import { Compare } from './Compare'
import { RoleNote } from '../../components/Guide'
import { FireResult, RunBefore } from '../incidents/Fire'
import { Icon } from '../../components/Icon'
import { FallenResult } from '../incidents/Leds'
import { AreaResult, OrderFields, OrderResult } from './Orders'
import { StandMap } from '../../components/StandMap'
import { WhatIf } from './Twin'
import { TimeBar } from '../../components/TimeBar'
import { labelsOf, previewOf } from '../../lib/hazards'
import { barEnd, exitColor, fallenArea, seated } from '../../lib/scale'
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
      window.scrollTo(0, 0) // dòng trạng thái nằm ở đầu trang
    } catch (e) { setError((e as Error).message) }
    setBusy(false)
    onStarted()
  }
  const wrong = !modes.length ? 'Chọn ít nhất một cách đi.' : !(repeats >= 1 && repeats <= 65) ? 'Số lượt phải từ 1 đến 65.'
    : priority && !(priority.head_start >= 1 && priority.head_start <= 300) ? 'Nhập số giây đợt sau chậm hơn, từ 1 đến 300, ở mục Ai ra trước.' : ''
  return <section className="panel">
    <h2>Chạy mô phỏng</h2>
    <div className="split">
      <div>
        <StandMap layout={layout} blocked={scenario.blocked} people={scenario.incident ? seated(layout) : undefined} plan={scenario.incident ? undefined : plan} fallen={placesOf(scenario.incident).flatMap((h) => fallenArea(layout, h))} names={labelsOf(previewOf(layout, placesOf(scenario.incident)))} label={scenario.incident ? 'Vùng đỏ là chỗ không đi qua được' : 'Mỗi màu là một lối ra theo phiếu'} />
        {scenario.incident ? <p className="note">Vùng đỏ là chỗ có {WORDS[mixOf(scenario.incident)].what}, không đi qua được sau {[...new Set(placesOf(scenario.incident).map((h) => clock(h.at)))].join('; ')}.</p> : <p className="legend">{open.map((d) => <span key={d}><i className="dot" style={{ background: `var(${exitColor(d)})` }} />Lối {d}: {vi(load(d))} người</span>)}</p>}
      </div>
      <div className="stack">
        <div role="group" aria-label="Cách đi cần chạy" className="modes">{modesOf(scenario.incident).map((m) => <label key={m}>
          <input type="checkbox" checked={modes.includes(m)} onChange={() => setModes(modes.includes(m) ? modes.filter((x) => x !== m) : [...modes, m])} />
          <span>{MODES[m].name}<small>{MODES[m].hint}</small></span></label>)}</div>
        <label><span>Số lượt mỗi cách đi</span><input type="number" min={1} max={65} value={repeats || ''} onChange={(e) => setRepeats(e.target.valueAsNumber || 0)} /></label>
        <p className="note">Cần ít nhất 10 lượt để kết luận, vì mỗi lượt khán giả phản ứng khác nhau. Muốn xem nhanh thì chạy 1 lượt.
          {scenario.people > 1000 && ' Khán đài đông mất hàng giờ. Bạn đóng trang được, miễn là cửa sổ Mo phong còn mở.'}</p>
        <button className="primary" disabled={busy || !!wrong} onClick={start}>{busy ? 'Đang gửi…' : `Chạy ${modes.length * repeats} lượt`}</button>
        {wrong && <p className="note" role="status">{wrong}</p>}
        {error && <p className="error" role="alert">{error}</p>}
        {!scenario.incident && <details><summary>Xem và sửa phiếu đề xuất</summary><table className="zones"><thead><tr><th>Phiếu đề xuất, sửa được</th><th className="num">Người</th><th>Lối</th></tr></thead>
          <tbody>{Object.entries(layout.zones).filter(([, n]) => n).map(([z, n]) => <tr key={z}>
            <td>{zoneName(z, rows)}</td><td className="num">{vi(n)}</td>
            <td><select aria-label={`Lối ra cho ${zoneName(z, rows)}`} value={plan[z]} onChange={(e) => setEdits({ ...edits, [z]: e.target.value })}>
              {layout.choices[z].map((d) => <option key={d}>{d}</option>)}</select></td></tr>)}</tbody></table></details>}
        <details><summary>Ai ra trước</summary>
        <OrderFields fire={!!scenario.incident} vip={data.areas.some((a) => a.seat_class === 'vip')} value={priority} onChange={setPriority} /></details>
        {data.headcount && <p className="note"><a href={`/api/v1/scenarios/${scenario.id}/guests.csv${priority ? `?order=${priority.order.map((l) => l.join('/')).join(',')}&head_start=${priority.head_start}` : ''}`}>Tải danh sách khách</a>: ghế, nhóm, mức ra, lối đề xuất của từng người.</p>}
      </div>
    </div>
  </section>
}

/** Đang chạy tới đâu, hiện ở mọi phần xem của kịch bản. */
export function Running({ options, first }: { options: Option[]; first: boolean }) {
  if (!options.some(isActive)) return null
  // gồm cả cách đi đã xong, không thì xong một cách là số lượt lùi về 0
  const active = options.filter((o) => o.runs.length)
  const runs = active.flatMap((o) => o.runs)
  const done = runs.filter((r) => r.status === 'done').length
  const people = active.reduce((n, o) => n + o.people * o.runs.length, 0)
  const out = active.reduce((n, o) => n + o.runs.reduce((k, r) => k + (r.status === 'canceled' ? 0 : o.people - r.remaining), 0), 0)
  return <div className="running" role="status">
    <p><strong>Đang chạy: xong {done} trong {runs.length} lượt.</strong> {first ? 'Có lượt đầu tiên xong thì kết quả hiện ở đây.' : 'Số bên dưới là tạm tính, tự cập nhật.'}</p>
    <progress aria-label="Số người đã ra, gộp mọi lượt" max={people} value={out} />
    <Load<Queue> path="/queue" every={() => 5000}>{(q) => q.workers === 0
      ? <p className="bad">Chương trình chạy mô phỏng chưa mở. {vi(q.queued)} lượt đang chờ và sẽ tự chạy khi mở lại bằng run.cmd.</p>
      : <p className="note">Cả hàng đợi: {vi(q.running)} lượt đang chạy, {vi(q.queued)} lượt chờ.{!q.same_core && ' Chương trình chạy mô phỏng đang dùng lõi cũ, hãy tắt rồi mở lại.'}</p>}</Load>
  </div>
}

function History({ options, engineer, reload }: { options: Option[]; engineer: boolean; reload: () => void }) {
  const [error, setError] = useState('')
  const act = (o: Option, action: string) => call(`/options/${o.id}/${action}`, {}).then(reload).catch((e: Error) => setError(e.message))
  return <>
    <h2>Các lần chạy</h2>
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
        {engineer && isActive(o) && <Stop text="Hủy" count={o.runs.filter((r) => r.status === 'queued' || r.status === 'running').length} onStop={() => act(o, 'cancel')} />}
        {engineer && !isActive(o) && failed.length > 0 && !o.stale && !o.old_core && <button onClick={() => act(o, 'retry')}>Chạy lại lượt lỗi</button>}
      </li>
    })}</ul>
  </>
}

const PARTS = { xem: 'Xem lại', 'ket-luan': 'Kết luận', 'so-lieu': 'Số liệu', phieu: 'Phiếu', chay: 'Chạy mô phỏng' }
type Part = keyof typeof PARTS

/** tab: phần đang xem, lấy từ địa chỉ trang. Bỏ trống thì mở phần chạy khi chưa có kết quả, phần xem lại khi đã có. */
export function Scenario({ data, options, product, me, tab, reload }: {
  data: ScenarioPage; options: Option[]; product: Product; me: Me; tab?: string; reload: () => void
}) {
  const { rows } = product
  const { scenario, headcount, facts, layout, stale } = data
  const engineer = me.role === 'engineer'
  // máy chủ trả mới nhất trước
  const latest = modesOf(scenario.incident).flatMap((m) => options.find((o) => o.request.mode === m && !o.request.priority && o.stats) ?? [])
  const end = barEnd(latest, facts.limit)
  const fire = !!scenario.incident && mixOf(scenario.incident) === 'fire'
  const [before, setBefore] = useState<Option | null>()
  useEffect(() => {
    if (!fire) return
    const abort = new AbortController()
    call<Option | null>(`/scenarios/${scenario.id}/before-fire`, undefined, abort.signal).then(setBefore).catch(() => {})
    return () => abort.abort()
  }, [fire, scenario.id])
  const sheet = options.find((o) => o.request.mode === 'plan' && !o.request.priority && o.approval && (o.approval.status !== 'draft' || o.stats))
  const outside = headcount?.total != null ? headcount.total - headcount.simulated! : 0
  const parts = (Object.keys(PARTS) as Part[]).filter((p) => (p === 'chay' ? engineer || options.length > 0 : p === 'phieu' ? sheet : p === 'ket-luan' ? options.some((o) => o.stats) : latest.length))
  const part = parts.find((p) => p === tab) ?? parts[0]
  // đọc phiếu thì chỉ để phiếu và nút duyệt, phần khác mở từ cột bên cạnh
  const signing = part === 'phieu'
  // kịch bản của khu khác, mở từ trang Phiếu hoặc Cả tầng: chuyển sang khu đó để tên khu và số hàng khớp
  const home = data.version.stand_id
  const elsewhere = home !== product.stand.id && product.stands.some((s) => s.id === home)
  useEffect(() => { if (elsewhere) chooseStand(home) }, [elsewhere, home])
  return <>
    {signing ? <a className="up" href="#/phieu"><Icon name="back" />Mọi phiếu</a> : <a className="up" href="#/kich-ban"><Icon name="back" />Mọi kịch bản</a>}
    <h1>{scenario.name}<small>{vi(scenario.people)} người được mô phỏng{layout.bays.length > 0 && `, cộng xe lăn trong khoang`}. {blockedText(scenario.blocked)}{narrowText(scenario.narrowed)}{fallenText(scenario.incident)}{headcount?.source === 'sample' && '. Dữ liệu giả lập'}</small></h1>
    {engineer && !signing && !elsewhere && <p><a href={`#/kich-ban/tao/${scenario.id}`}>Sửa thành kịch bản mới</a></p>}
    {stale && <p className="bad">Mặt bằng đã đổi. Kịch bản này chỉ để đối chiếu, không chạy hay duyệt được nữa.</p>}
    {outside > 0 && <p className="bad">Kết quả chưa gồm {vi(outside)} người dùng xe lăn và đi kèm. Xem phiếu hỗ trợ.</p>}
    {!signing && <Running options={options} first={!latest.length} />}
    {latest.length > 0 && !signing && <section className="verdicts">{latest.map((o) => <div key={o.id} className="lane big">
      <span>{MODES[o.request.mode].name}</span>
      <TimeBar outcome={o} limit={facts.limit} end={end} />
      <strong className={tone(o.verdict)}>{isActive(o) && o.stats?.total_time ? `Đang chạy, tạm tính trung bình ${clock(o.stats.total_time.mean)}` : verdictText(o.verdict, o.stats)}</strong>
    </div>)}</section>}
    {parts.length > 1 && !signing && <nav className="parts" aria-label="Các phần của kịch bản">{parts.map((p) =>
      <a key={p} href={`#/kich-ban/${scenario.id}/${p}`} aria-current={p === part ? 'page' : undefined}>{PARTS[p]}</a>)}</nav>}
    {latest.length > 0 && <Compare part={part} options={latest} before={before ?? undefined} layout={layout} limit={facts.limit} slope={facts.slope ?? 0} cameras={data.cameras} engineer={engineer && !stale} />}
    {part === 'ket-luan' && <>
    {latest.length > 0 && <Acceptance options={latest} engineer={engineer} reload={reload} />}
    {fire ? <FireResult after={latest[0]} before={before ?? undefined} /> : scenario.incident && <FallenResult options={latest} />}
    {fire && engineer && !stale && latest.length > 0 && (before === null || before?.old_core) && <RunBefore data={data} repeats={Math.max(10, latest[0].runs.length)} />}
    <OrderResult options={options} />
    <AreaResult options={latest} />
    </>}
    {part === 'chay' && <>
    {options.length > 0 && <History options={options} engineer={engineer} reload={reload} />}
    {engineer && !stale && <Launch key={scenario.id} data={data} rows={rows} onStarted={() => {
      // ở lại phần này để theo dõi, không nhảy sang phần khác khi lượt đầu xong
      location.hash = `/kich-ban/${scenario.id}/chay`
      reload()
    }} />}
    {latest.length > 0 && engineer && !stale && !scenario.incident && <WhatIf data={data} options={latest} />}
    </>}
    {!options.length && !engineer && <><p>Kịch bản này chưa được chạy.</p><RoleNote me={me} /></>}
    {part === 'phieu' && sheet && <Sheets option={sheet} layout={layout} rows={rows} me={me} reload={reload} />}
  </>
}
