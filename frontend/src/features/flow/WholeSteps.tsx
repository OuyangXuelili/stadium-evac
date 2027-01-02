/** Phần bên cạnh khán đài ở từng bước, khi chạy chung cả khán đài. Cùng thứ tự và cùng kiểu với luồng một khu.
 * Nhận: dữ liệu của luồng cả khán đài, bản nháp. Trả: lựa chọn mới của người dùng. */
import { useEffect, useState } from 'react'
import { clock, glue, hour, isFire, mean1, vi } from '../../lib/api'
import type { Group, Headcount, Intake, Place, TierArea, TierOption } from '../../lib/api'
import { isPlacing } from './draft'
import type { Draft, Kind } from './draft'
import type { Tool } from '../../lib/hazards'
import { usePlacing } from '../../lib/placing'
import { originOf } from '../../lib/ready'
import { exitColor } from '../../lib/scale'
import type { Paper } from '../results/sheet'
import { KEEP_FULL } from '../../lib/useWhole'
import type { Whole } from '../../lib/useWhole'
import { codeOf, doneOf, hazardWord, isBusy, NEEDED, placesAt, seatsOf, shortName, simulatedOf, slowest, titleOf, totalOf, triesOf, wayName, wayOf, wayShort, wideLine, wideVerdict } from '../../lib/whole'
import { Choose, Groups } from '../audience/Audience'
import { HazardList } from '../incidents/Hazards'
import { Arrived } from '../audience/Arrived'
import { Icon } from '../../components/Icon'
import { QueueState } from '../../components/QueueState'
import { Stop } from '../../components/Stop'
import { Choice, Kinds, Past, Remarks, Repeats, Rolling, SheetState, Title } from './Steps'

/** Các chỗ đã đặt ở một khu, sửa ngay trên dòng. */
function AreaHazards({ area, items, onItems }: { area: TierArea; items: Place[]; onItems: (next: Place[]) => void }) {
  const placing = usePlacing(area.layout, items, null, onItems)
  if (!items.length && !placing.undo) return null
  return <section className="where-at"><h2>{titleOf(area)}</h2><HazardList layout={area.layout} items={items} placing={placing} tool={null} onItems={onItems} /></section>
}

export function WideSituation({ whole, draft, form, tool, onKind, onDoor, onNext, onOpen }: {
  whole: Whole; draft: Draft; form: string; tool: Tool | null; onKind: (k: Kind) => void; onDoor: (door: string) => void; onNext: () => void; onOpen: (o: TierOption) => void
}) {
  const { areas, options } = whole
  const { kind, blocked, items } = draft
  const placed = (k: Kind) => (isPlacing(draft) && (k === 'fire' || k === 'fallen') ? items.filter((h) => isFire(h) === (k === 'fire')).length : 0)
  const kinds: Kind[] = ['open', 'shut', ...(areas.some((a) => a.layout.tunnels) ? ['fire' as const, 'fallen' as const] : [])]
  // chạy lại cùng tình huống thì chỉ hiện lần nhiều lượt nhất của phiên bản mô phỏng đang dùng, chưa có mới lấy bản cũ
  const past = (options ?? []).filter((o) => doneOf(o) > 0 && !o.stale).sort((a, b) => +a.old_core - +b.old_core).filter((o, _, all) => !all.some((x) => shortName(x) === shortName(o) && (x.old_core === o.old_core ? doneOf(x) > doneOf(o) || (doneOf(x) === doneOf(o) && all.indexOf(x) < all.indexOf(o)) : o.old_core)))
  const gates = <div className="gates">{areas.map((a) => <div key={a.id} role="group" aria-label={`Lối ra bị chặn, ${titleOf(a)}`}><span>Khu {codeOf(a)}</span>{Object.keys(a.layout.exits).map((d) => {
      const door = `${codeOf(a)}-${d}`
      return <button key={door} type="button" aria-pressed={blocked.includes(door)} aria-label={`Lối ${door}${blocked.includes(door) ? ', đang chặn' : ', đang mở'}`} onClick={() => onDoor(door)}><i className="dot" style={{ background: `var(${exitColor(d)})` }} />{d}</button>
    })}</div>)}</div>
  return <form id={form} onSubmit={(e) => {
    e.preventDefault()
    onNext()
  }}>
    <Title text={tool ? `Bấm lên khu nào thì ${tool === 'fire' ? 'chỗ đó cháy' : 'vật rơi chặn lối bậc gần đó'}, đặt được ở nhiều khu.` : kind === 'shut' ? 'Bấm vào lối ra trên hình để chặn hoặc mở lại. Khu bị chặn hết lối thì người đi sang khu bên.' : 'Chọn một tình huống, hoặc bấm vào lối ra trên hình để chặn.'}>Chuyện gì xảy ra?</Title>
    <Kinds kinds={kinds} kind={kind} placed={placed} onKind={onKind} />
    {isPlacing(draft) && areas.map((a) => <AreaHazards key={a.id} area={a} items={placesAt(draft, codeOf(a))} onItems={(next) => whole.setPlaces(codeOf(a), next)} />)}
    {tool && <div className="doors add"><span className="note">Hoặc thêm {tool === 'fire' ? 'vùng cháy' : 'chỗ vật rơi'} ở</span>{areas.filter((a) => a.layout.tunnels).map((a) => <button key={a.id} type="button" onClick={() => whole.addAt(codeOf(a))}>{titleOf(a)}</button>)}</div>}
    {kind === 'shut' && gates}
    {isPlacing(draft) && <details open={blocked.length > 0 || undefined}><summary>Chặn thêm lối ra</summary>{gates}</details>}
    {kind === 'open' && <Past items={past.map((o) => ({ id: o.id, name: shortName(o), note: wideLine(o, areas), open: () => onOpen(o) }))} />}
  </form>
}

/** Trận nào đã được hỏi số trong lần mở trang này, để không chốt trùng. */
const asked = new Set<string>()

/** Cộng từng nhóm khán giả của mọi khu. */
function together(heads: Headcount[]) {
  const sum: NonNullable<Headcount['groups']> = {}
  for (const h of heads) for (const [g, n] of Object.entries(h.groups ?? {}) as [Group, number][]) sum[g] = (sum[g] ?? 0) + n
  return sum
}

export function WidePeople({ whole, draft, onBusy, onPick }: { whole: Whole; draft: Draft; onBusy: (on: boolean) => void; onPick: (head: string) => void }) {
  const { areas, live, crowd, torn, empty, heads } = whole
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function fetchMatch(i: Intake) {
    setBusy(true)
    onBusy(true)
    setError('')
    try {
      await whole.settle(i)
      onPick(i.id)
    } catch (e) { setError((e as Error).message) }
    setBusy(false)
    onBusy(false)
  }
  const full = !!crowd && !crowd.heads
  const have = crowd?.heads && live && crowd.intake?.id === live.id
  // có trận đang gửi mà chưa chốt số lần nào thì tự hỏi
  const first = live && draft.head !== KEEP_FULL && heads && !Object.keys(heads).length ? live.id : ''
  useEffect(() => {
    if (!first || !live || asked.has(first)) return
    const id = setTimeout(() => {
      asked.add(first)
      fetchMatch(live)
    })
    return () => clearTimeout(id)
    // chỉ hỏi một lần khi gặp trận mới, không hỏi lại mỗi lần vẽ
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [first])
  const at = have ? Math.max(...Object.values(crowd!.heads!).map((h) => h.created)) : 0
  return <>
    <Title text={busy ? 'Đang lấy số từ vé, cổng và camera…' : full ? 'Đông nhất có thể: ghế nào cũng có người, tính từ số ghế trên mặt bằng.' : crowd ? <>{crowd.name}. <b className="origin">Nguồn: {[...new Set(Object.values(crowd.heads!).map(originOf))].join('; ')}, lấy qua API.</b></> : 'Số người đếm từ vé hoặc camera.'}>
      {crowd && !torn.length ? <><Rolling value={totalOf(crowd, areas)} /> người</> : 'Bao nhiêu người?'}</Title>
    {error && <p className="error" role="alert">{error.replace(/[.]$/, '')}. Tạm chọn Kín ghế, hoặc bấm lại vào trận đó.</p>}
    {torn.map((h) => <section key={h.id}><h2>{titleOf(areas.find((a) => heads![codeOf(a)] === h)!)}</h2><Choose item={h} reload={whole.reloadHeads} /></section>)}
    {empty.length > 0 && <p className="error" role="alert">Chưa có ai ở {empty.map(titleOf).join(', ')} theo số nhận được. Chờ thêm dữ liệu rồi lấy lại, hoặc chọn Kín ghế.</p>}
    <div className="choices">
      {live && <Choice on={!!have} busy={busy} icon="live" title={live.name} note={have ? `Gửi qua API, lấy lúc ${hour(at)}` : busy ? 'Đang lấy số…' : 'Lấy số từ vé và camera qua API'} onPick={() => (heads && Object.keys(heads).length ? onPick(live.id) : fetchMatch(live))} />}
      <Choice on={full} busy={busy} icon="full" title="Kín ghế" note={`Đủ ${vi(seatsOf(areas))} ghế ở ${areas.length} khu`} onPick={() => onPick(KEEP_FULL)} />
    </div>
    {live && have && live.last_received_at! > at && <p className="note">Trận này vừa gửi thêm dữ liệu lúc {hour(live.last_received_at!)}. <button type="button" className="link" disabled={busy} onClick={() => fetchMatch(live)}>Lấy số mới nhất</button></p>}
    {live && !full && <Arrived item={live} nameOf={(code) => { const a = areas.find((x) => codeOf(x) === code); return a ? titleOf(a) : `Khu ${code}` }} />}
    {!!crowd?.heads && <Remarks heads={Object.values(crowd.heads)} />}
    {crowd && (full || !live) && <ul className="shares">{areas.map((a) => {
      const n = crowd.heads ? crowd.heads[codeOf(a)]?.total : a.layout.seats.length
      return <li key={a.id}><span>Khu {codeOf(a)}</span><i style={{ '--part': (n ?? 0) / a.layout.seats.length } as React.CSSProperties} /><b>{n == null ? 'chưa có' : vi(n)}</b></li>
    })}</ul>}
    {crowd?.heads && !torn.length && <details><summary>Gồm những ai</summary><Groups groups={together(Object.values(crowd.heads))} total={totalOf(crowd, areas)} /></details>}
    {!live && <div className="connect"><Icon name="live" /><p>Chưa có trận nào gửi số từ vé, cổng, camera.</p><a className="button" href="#/khan-gia">Mở đợt nhận</a></div>}
  </>
}

export function WideRun({ whole, draft, onRepeats }: { whole: Whole; draft: Draft; onRepeats: (n: number) => void }) {
  const { areas, crowd, found, text } = whole
  // mở thẳng bước này, hoặc trận vừa đóng đợt
  if (!crowd) return <><Title text="Phải biết bao nhiêu người thì mới chạy được. Lấy số từ vé và camera, hoặc thử với Kín ghế.">Chưa có số người</Title><a className="button" href="#/buoc/so-nguoi">Chọn số người</a></>
  const [known] = found
  const ways = triesOf(draft)
  const people = simulatedOf(crowd, areas)
  const waiting = totalOf(crowd, areas) - people
  return <>
    <Title text={!known ? 'Xem lại lần cuối. Bấm vào một dòng để sửa.' : doneOf(known) ? 'Tình huống này đã chạy rồi, mở ra xem được ngay, không tốn thêm giờ máy.' : 'Tình huống này đang chạy dở, mở ra để theo dõi.'}>{!known ? 'Sẵn sàng chạy' : doneOf(known) ? 'Đã có kết quả' : 'Đang chạy'}</Title>
    <dl className="recap">
      <a href="#/buoc/khu"><Icon name="stand" /><dt>Khu</dt><dd>Cả khán đài, {areas.length} khu</dd><Icon name="into" /></a>
      <a href="#/buoc/tinh-huong"><Icon name={draft.kind} /><dt>Tình huống</dt><dd>{glue(text)}</dd><Icon name="into" /></a>
      <a href="#/buoc/so-nguoi"><Icon name="people" /><dt>Số người</dt><dd>{vi(totalOf(crowd, areas))} người<small>{crowd.heads ? `${crowd.name}, theo vé và camera` : 'kín ghế, tính từ số ghế trên mặt bằng'}</small></dd><Icon name="into" /></a>
      {ways.length > 1 && <div><Icon name="route" /><dt>So hai cách</dt><dd>{ways[1] === 'led' ? 'Có và không có đèn LED' : 'Tự đi và theo phiếu phân luồng'}</dd></div>}
    </dl>
    {!known && <>
      <Repeats value={draft.repeats} ways={ways.length} onPick={onRepeats} />
      <p className="cost"><Icon name="clock" /><span><strong>{vi(people)} người chạy cùng lúc, mỗi lượt có thể mất từ nửa giờ trở lên.</strong> Đóng trang được, chỉ cần để cửa sổ Mo phong mở.</span></p></>}
    {waiting > 0 && <p className="note">{vi(waiting)} người dùng xe lăn và đi kèm được tính riêng: ngồi trong khoang thì ra lối không bậc, hết chỗ thì chờ nhân viên.</p>}
  </>
}

/** Lượt nào đang chạy tới đâu. */
function Progress({ option, onCancel }: { option: TierOption; onCancel: () => void }) {
  const total = option.runs.length
  const out = option.runs.reduce((n, r) => n + (r.status === 'canceled' ? 0 : option.people - r.remaining), 0)
  return <div className="running" role="status">
    <p><strong>{wayName(option)}: xong {doneOf(option)} trong {total} lượt.</strong> {doneOf(option) ? 'Số bên dưới là tạm tính, tự cập nhật.' : 'Có lượt đầu tiên xong thì kết quả hiện ở đây.'}</p>
    <progress aria-label="Số người đã ra, gộp mọi lượt" max={option.people * total} value={out} />
    <Stop link text="Dừng các lượt chưa xong" count={option.runs.filter((r) => r.status === 'queued' || r.status === 'running').length} onStop={onCancel} />
  </div>
}

export function WideResult({ whole, paper, onCancel, onSend }: { whole: Whole; paper?: Paper; onCancel: (o: TierOption) => void; onSend?: () => void }) {
  const { areas, ways, pairs, shown } = whole
  if (!shown) return null
  const v = wideVerdict(shown, areas)
  const met = shown.runs.flatMap((r) => (r.incident ? [r.incident] : []))
  const mean = (get: (i: (typeof met)[number]) => number) => met.reduce((n, i) => n + get(i), 0) / met.length
  const [hit, cut, turned] = met.length ? [mean((i) => i.hit), mean((i) => i.cut_off), mean((i) => i.rerouted)] : [0, 0, 0]
  const rows = areas.map((a) => ({ a, r: shown.areas[codeOf(a)] })).filter((x) => x.r)
  const end = Math.max(60, ...rows.map(({ r }) => Math.max((r.limit ?? 0) * 1.35, r.last_max * 1.05)))
  const place = (t: number) => `${Math.min(100, (t / end) * 100)}%`
  const waiting = Math.max(0, ...shown.runs.map((r) => r.chairs_waiting ?? 0))
  const limits = [...new Set(rows.map(({ r }) => r.limit).filter(Boolean))]
  const least = Math.min(...pairs)
  return <>
    <Title text={<>{wayName(shown)}. {v.why}{limits.length === 1 && ` Mốc là ${clock(limits[0]!)}.`}</>}>
      <span className={`verdict ${v.tone}`}><i><Icon name={v.tone === 'good' ? 'check' : v.tone === 'bad' ? 'cross' : 'clock'} /></i>{v.word}</span></Title>
    {ways.filter(isBusy).map((o) => <Progress key={o.id} option={o} onCancel={() => onCancel(o)} />)}
    {ways.some(isBusy) && <QueueState />}
    {shown.old_core && <p className="bad">Kết quả này từ phiên bản mô phỏng cũ, chỉ để tham khảo.</p>}
    {shown.stale && <p className="bad">Mặt bằng đã đổi từ lúc chạy, kết quả này chỉ để đối chiếu.</p>}
    {ways.length > 1 && <div className="ways" role="group" aria-label="Chiếu cách nào">{ways.map((o) => <button key={o.id} type="button" aria-pressed={o === shown} onClick={() => whole.setWay(wayOf(o))}><strong>{wayShort[wayOf(o)]}</strong><small>{doneOf(o) ? clock(slowest(o)) : 'đang chạy'}</small></button>)}</div>}
    {ways.length > 1 && pairs.length > 0 && <p>{pairs.length < NEEDED ? `Mới so được ${pairs.length} cặp lượt, cần ${NEEDED} cặp để nói cách này có nhanh hơn tự đi không.` : least > 0 ? `${wayShort[wayOf(ways[1])]} thì ra sớm hơn tự đi ở cả ${pairs.length} cặp lượt.` : `${wayShort[wayOf(ways[1])]} chưa nhanh hơn tự đi ở mọi cặp lượt, nên chưa nói được là nhanh hơn.`}</p>}
    {met.length > 0 && <p>{hit + cut + turned === 0 ? `Lúc có ${hazardWord(shown)} khán giả đã gần ra hết nên không ai bị ảnh hưởng.`
      : `${met.length > 1 ? 'Trung bình mỗi lượt có' : 'Lượt này có'} ${[hit && `${mean1(hit)} người ở đúng chỗ ${hazardWord(shown)}`, cut && `${mean1(cut)} người hết đường ra`, turned && `${mean1(turned)} người phải đổi lối`].filter(Boolean).join(', ')}.`}</p>}
    {rows.length > 0 && <ul className="zones-out" aria-label="Từng khu ra hết lúc nào">{rows.map(({ a, r }) => <li key={a.id}>
      <div><strong>{titleOf(a)}</strong> <small>{vi(r.people)} người</small></div><span>{clock(r.last_out)}</span>
      <i className="gauge" aria-hidden="true"><b className={r.remaining > 0 || (r.limit && r.last_max > r.limit) ? 'bad' : ''} style={{ width: place(r.last_out) }} />
        {r.last_max > r.last_min && <u style={{ left: place(r.last_min), width: `calc(${place(r.last_max)} - ${place(r.last_min)})` }} />}
        {r.limit && <s style={{ left: place(r.limit) }} />}</i>
      {(r.to_other > 0 || r.remaining > 0 || r.door) && <small>{[r.door && `tới chân cầu thang lúc ${clock(r.door)}, phần đi tiếp tới hành lang ngoài là ước tính`, r.remaining > 0 && `trung bình mỗi lượt ${mean1(r.remaining)} người không ra được`, r.to_other > 0 && `${vi(r.to_other)} người ra bằng lối khu khác`].filter(Boolean).join(', ')}</small>}
    </li>)}</ul>}
    {rows.length > 0 && <p className="note">Giờ là lúc người cuối cùng ra được{doneOf(shown) > 1 && ', trung bình các lượt'}.{limits.length > 0 && ' Vạch đứng là mốc.'}</p>}
    {waiting > 0 && <p>{waiting} xe lăn ở lại khoang chờ nhân viên vì lối không bậc bị đóng.</p>}
    {paper && <SheetState paper={paper} onSend={onSend} />}
    {doneOf(shown) > 0 && <ul className="onward">
      <li><a className="more" href={`#/ca-tang/${shown.id}`}><span>Vì sao có kết luận này{shown.verdict.notes.length > 0 && <small>{shown.verdict.notes.length} việc cần xem lại, chỗ nghẽn, số người từng lối</small>}</span><Icon name="into" /></a></li>
      {paper && <li><a className="more" href={paper.href}>Phiếu cho nhân viên<Icon name="into" /></a></li>}
    </ul>}
  </>
}
