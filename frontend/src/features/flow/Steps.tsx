/** Phần bên cạnh khán đài ở từng bước của luồng chính.
 * Nhận: dữ liệu của bước, bản nháp. Trả: lựa chọn mới của người dùng. */
import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { call, clock, glue, hour, isActive, isFire, mixOf, MODES, mean1, modesOf, passed, tone, verdictText, vi, WORDS } from '../../lib/api'
import type { Headcount, Intake, Layout, Mode, Option, Place, Product, ScenarioPage, ScenarioRow, WholeTier } from '../../lib/api'
import { chosen, wordOf } from '../results/chosen'
import { already, incidentOf, isPlacing, KINDS, kindsOf, situationText } from './draft'
import type { Draft, Kind } from './draft'
import { hasResult, isCounted, isUsable, originOf } from '../../lib/ready'
import { isSendable, paperOf } from '../results/sheet'
import type { Paper } from '../results/sheet'
import { still, tween } from '../../lib/tween'
import { Choose, Groups } from '../audience/Audience'
import { Running } from '../results/Scenario'
import { barEnd, exitColor } from '../../lib/scale'
import { doorsOf, seatsOf, WHOLE } from '../../lib/whole'
import { HazardList } from '../incidents/Hazards'
import { Arrived } from '../audience/Arrived'
import { Icon } from '../../components/Icon'
import type { IconName } from '../../components/Icon'
import type { usePlacing } from '../../lib/placing'

export function Title({ children, text }: { children: ReactNode; text: ReactNode }) {
  return <header className="ask"><h1 tabIndex={-1}>{children}</h1><p>{text}</p></header>
}

/** Một lựa chọn trong danh sách, chọn rồi thì đậm lên. */
export function Choice({ on, title, note, busy, icon, picture, onPick }: { on: boolean; title: string; note?: ReactNode; busy?: boolean; icon?: IconName; picture?: ReactNode; onPick: () => void }) {
  return <button type="button" className="choice" aria-pressed={on} disabled={busy} onClick={onPick}>
    {icon && <i className="tile"><Icon name={icon} /></i>}{picture}
    <span><strong>{title}</strong>{note && <small>{note}</small>}</span></button>
}

/** Hình thu nhỏ của một khu, vẽ từ đúng mặt bằng của nó: nền, lối bậc, màu từng lối ra. */
function Thumb({ layout }: { layout: Layout }) {
  const [x0, y0, x1, y1] = layout.bounds
  const path = (p: [number, number][]) => 'M' + p.map(([x, y]) => `${x - x0} ${y1 - y}`).join('L') + 'Z'
  return <svg className="thumb" viewBox={`-1 -1 ${x1 - x0 + 2} ${y1 - y0 + 2}`} aria-hidden="true">
    <path className="floor" d={path(layout.outline)} />
    {layout.aisles.map((a, i) => <path key={i} className="stair" d={path(a)} />)}
    {Object.entries(layout.exits).map(([d, ring]) => {
      const [xs, ys] = [ring.map((p) => p[0]), ring.map((p) => p[1])]
      return <rect key={d} x={Math.min(...xs) - x0 - 0.4} width={Math.max(...xs) - Math.min(...xs) + 0.8} y={y1 - Math.max(...ys) - 0.8} height={2.2} rx={0.6} style={{ fill: `var(${exitColor(d)})` }} />
    })}</svg>
}

/** Số chạy lên tới giá trị mới, để thấy số vừa đổi. Đích đến luôn là số thật. */
export function Rolling({ value }: { value: number }) {
  const [shown, setShown] = useState(value)
  const from = useRef(value)
  useEffect(() => {
    const start = from.current
    from.current = value
    if (start === value || still()) return setShown(value)
    return tween(600, (part) => setShown(Math.round(start + (value - start) * (1 - (1 - part) ** 3))))
  }, [value])
  return <>{vi(shown)}</>
}

/** Phiếu đang ở đâu trên đường tới tay nhân viên. */
export function SheetState({ paper, onSend }: { paper: Paper; onSend?: () => void }) {
  const { status, reason } = paper.approval
  const at = { draft: 0, returned: 0, pending: 1, approved: 2 }[status]
  // chưa gửi thì chưa có gì để theo dõi: chỉ nói khi còn thiếu lượt, hoặc khi chưa đạt mà vẫn muốn gửi xem
  if (status === 'draft') return isSendable(paper) && !onSend ? null : <div className="sheet-state">
    {!isSendable(paper) && <p>Gửi duyệt được khi chạy đủ {paper.verdict.needed} lượt và lượt nào cũng ra hết.</p>}
    {onSend && <p>Chưa nên phát phiếu này. <button type="button" className="link" onClick={onSend}>Vẫn gửi trưởng ban an toàn xem</button></p>}</div>
  return <div className="sheet-state"><strong>{status === 'returned' ? 'Phiếu bị trả lại để sửa' : at === 1 ? 'Phiếu đang chờ trưởng ban an toàn duyệt' : 'Phiếu đã được duyệt'}</strong>
    <ol aria-hidden="true">{['Soạn', 'Duyệt', 'Phát phiếu'].map((name, i) => <li key={name} data-done={i < at || at === 2 || undefined} data-now={i === at || undefined}>{name}</li>)}</ol>
    {status === 'returned' && reason && <p><b>Cần sửa:</b> {reason}</p>}
    {onSend && <button type="button" className="link" onClick={onSend}>Gửi lại cho trưởng ban an toàn xem</button>}</div>
}

/** Kết quả đã chạy, mở lại được ngay mà không phải chọn lại từng bước. */
export function Past({ items }: { items: { id: string; name: string; note: string; open: () => void }[] }) {
  const [all, setAll] = useState(false)
  if (!items.length) return null
  return <details className="past-runs"><summary>Mở lại một trong {items.length} kết quả đã có</summary>
    <ul>{items.slice(0, all ? 30 : 3).map((o) => <li key={o.id}><button type="button" className="more" onClick={o.open}><strong>{o.name}</strong><small>{o.note}</small></button></li>)}</ul>
    {items.length > 3 && !all && <button type="button" className="link" onClick={() => setAll(true)}>Xem cả {items.length} kết quả</button>}
  </details>
}

/** Máy chủ ghi chú gì về lần chốt thì hiện nguyên câu, ví dụ chỗ ngồi là giả định vì chỉ có camera. */
export function Remarks({ heads }: { heads: Headcount[] }) {
  const notes = [...new Set(heads.flatMap((h) => h.notes))]
  return notes.length ? <ul className="notes">{notes.slice(0, 3).map((n) => <li key={n}>{n}</li>)}</ul> : null
}

/** "Đạt, ra hết sau 3 phút": kết luận của kịch bản lấy cách đi đạt nếu tự đi không đạt. */
function wordsOf(s: ScenarioRow) {
  const [self, ...others] = modesOf(s.incident).flatMap((m) => (s.results[m] ? [s.results[m]] : []))
  const o = self && !passed(self.verdict) ? others.find((x) => passed(x.verdict)) ?? self : self
  return o ? `${wordOf(o.verdict)}${o.stats?.total_time ? `, ra hết sau ${clock(o.stats.total_time.mean)}` : ''}` : ''
}

/** wanted: khu đang chọn, hoặc WHOLE. */
export function StandStep({ product, tier, waiting, wanted, onPick }: { product: Product; tier?: WholeTier; waiting?: boolean; wanted: string; onPick: (id: string) => void }) {
  const layoutOf = (id: string) => (id === product.stand.id ? product.layout : tier?.areas.find((a) => a.id === id)?.layout)
  const joined = tier && tier.areas.length > 1 ? tier.areas : null
  // khu ghép được thành khán đài đứng trước, khu thử và phương án khác gấp lại cho đỡ rối
  const main = joined ? product.stands.filter((s) => joined.some((a) => a.id === s.id)) : waiting ? product.stands.filter((s) => s.id === product.stand.id) : product.stands
  const rest = waiting ? [] : product.stands.filter((s) => !main.includes(s))
  const row = (s: Product['stands'][number]) => {
    const l = layoutOf(s.id)
    return <Choice key={s.id} on={wanted === s.id} title={s.name} note={l && `${vi(l.seats.length)} ghế, ${Object.keys(l.exits).length} lối ra`} picture={l && <Thumb layout={l} />} onPick={() => onPick(s.id)} />
  }
  return <>
    <Title text={product.stands.length > 1 ? `${product.venue}. Bấm vào khu trên hình hoặc trong danh sách.` : product.venue}>Thử sơ tán ở đâu?</Title>
    <div className="choices">{joined && <Choice on={wanted === WHOLE} icon="whole" title="Cả khán đài" note={`${joined.length} khu nối liền, ${vi(seatsOf(joined))} ghế, ${doorsOf(joined).length} lối ra`} onPick={() => onPick(WHOLE)} />}
      {main.map(row)}</div>
    {waiting && <p className="note" role="status">Đang tải các khu khác…</p>}
    {rest.length > 0 && <details open={rest.some((s) => s.id === wanted) || undefined}><summary>Khu thử và phương án khác ({rest.length})</summary><div className="choices">{rest.map(row)}</div></details>}
  </>
}

/** Bốn loại tình huống. Chọn rồi thì thu gọn lại, nhường chỗ cho phần đang phải làm. */
export function Kinds({ kinds, kind, placed, onKind }: { kinds: Kind[]; kind: Kind; placed: (k: Kind) => number; onKind: (k: Kind) => void }) {
  const small = kind !== 'open'
  return <div className={small ? 'choices pairs small' : 'choices pairs'}>{kinds.map((k) => <Choice key={k} icon={k} on={kind === k} title={KINDS[k][0]} note={placed(k) ? `Đã đặt ${placed(k)} chỗ` : small ? undefined : KINDS[k][1]} onPick={() => onKind(k)} />)}</div>
}

/** Chạy bao nhiêu lần: hai mức, câu bên dưới nói mức đang chọn được gì. ways: so mấy cách đi. */
export function Repeats({ value, ways, onPick }: { value: number; ways: number; onPick: (n: number) => void }) {
  return <>
    <div className="ways" role="group" aria-label="Chạy bao nhiêu lần">{([[1, 'Xem nhanh', 'quick'], [10, 'Đủ để kết luận', 'sure']] as const).map(([n, name, icon]) =>
      <button key={n} type="button" aria-pressed={value === n} onClick={() => onPick(n)}><strong><Icon name={icon} />{name}</strong><small>{n * ways} lượt{ways > 1 && `, ${n} mỗi cách`}</small></button>)}</div>
    <p className="note">{value === 1 ? 'Đủ để xem khán giả đi ra sao. Muốn kết luận đạt hay không thì chạy tiếp cho đủ 10.' : 'Mỗi lần khán giả phản ứng một khác, nên cần 10 lần mới kết luận đạt hay không.'}</p>
  </>
}

/** form: mã của biểu mẫu, để nút đi tiếp kiểm các ô số trước khi sang bước sau. */
export function SituationStep({ product, draft, form, onKind, onDoor, placing, onItems, onNext, past, onOpen }: {
  /** Kịch bản đã có kết quả của khu này */
  past: ScenarioRow[]; onOpen: (s: ScenarioRow) => void
  product: Product; draft: Draft; form: string; onKind: (k: Kind) => void; onDoor: (door: string) => void; placing: ReturnType<typeof usePlacing>; onItems: (items: Place[]) => void; onNext: () => void
}) {
  const { layout } = product
  const { items, kind, blocked } = draft
  // đang ở nhóm cháy và vật rơi thì ghi đã đặt mấy chỗ mỗi loại, vì hai loại nằm chung một tình huống
  const placed = (k: Kind) => (isPlacing(draft) && (k === 'fire' || k === 'fallen') ? items.filter((h) => isFire(h) === (k === 'fire')).length : 0)
  const doors = <div role="group" aria-label="Lối ra bị chặn" className="doors">{Object.keys(layout.exits).map((d) =>
      <button key={d} type="button" aria-pressed={blocked.includes(d)} onClick={() => onDoor(d)}><i className="dot" style={{ background: `var(${exitColor(d)})` }} />Lối {d}{blocked.includes(d) && ': chặn'}</button>)}</div>
  return <form id={form} onSubmit={(e) => {
    e.preventDefault()
    onNext()
  }}>
    <Title text={kind === 'fire' ? 'Bấm lên khán đài chỗ nào thì chỗ đó cháy, đặt được nhiều vùng.' : kind === 'fallen' ? 'Bấm gần lối bậc nào thì vật rơi chặn lối đó, đặt được nhiều chỗ.' : kind === 'open' ? 'Chọn một tình huống, hoặc bấm vào lối ra trên hình để chặn.' : 'Bấm vào lối ra trên hình để chặn hoặc mở lại.'}>Chuyện gì xảy ra?</Title>
    <Kinds kinds={kindsOf(product)} kind={kind} placed={placed} onKind={onKind} />
    {kind === 'shut' && doors}
    {isPlacing(draft) && <HazardList layout={layout} items={items} placing={placing} tool={kind === 'fallen' ? 'fallen' : 'fire'} onItems={onItems} />}
    {isPlacing(draft) && <details open={blocked.length > 0 || undefined}><summary>Chặn thêm lối ra</summary>{doors}</details>}
    {kind === 'open' && <Past items={past.map((s) => ({ id: s.id, name: s.name, note: wordsOf(s), open: () => onOpen(s) }))} />}
  </form>
}

/** Trận nào đã được hỏi số trong lần mở trang này, để không chốt trùng. */
const asked = new Set<string>()

/** Số người: có trận đang gửi dữ liệu qua API thì tự lấy, không thì kín ghế hoặc một lần chốt cũ. */
export function PeopleStep({ product, heads, loading, head, auto, intakes, onBusy, onPick, reload }: {
  /** Báo đang hỏi máy chủ, để chưa cho đi tiếp với số cũ */
  onBusy: (on: boolean) => void
  loading: boolean
  /** Chưa ai chọn nguồn nào thì được tự lấy số */
  auto: boolean
  product: Product; heads: Headcount[]; head?: Headcount; intakes?: Intake[]; onPick: (item: Headcount) => void; reload: () => void
}) {
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const code = product.facts.place?.code ?? product.stand.name
  const live = intakes?.find((i) => !i.closed_at && i.last_received_at && i.areas.includes(code))
  const mine = heads.filter((h) => !h.stale && isCounted(h))
  const waiting = !live && intakes?.find((i) => !i.closed_at && i.areas.includes(code))
  const got = live && mine.find((h) => h.intake_id === live.id)
  const full = mine.find((h) => h.source === 'full' && isUsable(h))
  const others = mine.filter((h) => h !== got && h !== full && isUsable(h) && !(live && h.intake_id === live.id))
    .filter((h, i, all) => i === all.findIndex((o) => o.name === h.name && o.total === h.total)).slice(0, 3) // chốt lại nhiều lần ra cùng số thì hiện một

  async function work(what: string, ask: () => Promise<Headcount>) {
    setBusy(what)
    onBusy(true)
    setError('')
    try {
      onPick(await ask())
      reload()
    } catch (e) { setError((e as Error).message) }
    setBusy('')
    onBusy(false)
  }
  const fetchMatch = (i: Intake) => work('api', async () => {
    const { headcounts } = await call<{ headcounts: ({ area: string } & Headcount)[] }>(`/intakes/${i.id}/headcounts`, { name: i.name.slice(0, 100) })
    const here = headcounts.find((h) => h.area === code)
    if (!here) throw new Error(`Trận ${i.name} chưa có ai ở khu này`)
    return here
  })
  const fillSeats = () => (full ? onPick(full) : work('full', async () => {
    const form = new FormData()
    form.set('name', 'Kín ghế')
    form.set('source', 'full')
    return call<Headcount>('/headcounts', form)
  }))
  const first = auto && !loading && live && !got ? live.id : ''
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

  const torn = head && head.total == null // vé và camera lệch, phải chọn một nguồn
  return <>
    <Title text={busy === 'api' ? 'Đang lấy số từ vé, cổng và camera…' : loading ? 'Đang xem khu này đã có số nào chưa…' : !head ? 'Số người đếm từ vé hoặc camera. Chưa có thì thử với Kín ghế.' : torn ? head.name : <>{head.name}. <b className="origin">Nguồn: {originOf(head)}{head.source === 'api' && ', lấy qua API'}.</b></>}>
      {head?.total != null ? <><Rolling value={head.total} /> người</> : 'Bao nhiêu người?'}</Title>
    {error && <p className="error" role="alert">{error.replace(/[.]$/, '')}. Tạm chọn nguồn khác bên dưới, hoặc bấm lại vào trận đó.</p>}
    {torn && <Choose item={head} reload={reload} />}
    <div className="choices">
      {live && <Choice on={!!got && head === got} busy={!!busy || loading} icon="live" title={live.name} note={got ? `Gửi qua API, lấy lúc ${hour(got.created)}` : busy === 'api' ? 'Đang lấy số…' : 'Lấy số từ vé và camera qua API'} onPick={() => (got ? onPick(got) : fetchMatch(live))} />}
      <Choice on={!!full && head === full} busy={!!busy || loading} icon="full" title="Kín ghế" note={busy === 'full' ? 'Đang chia nhóm khán giả…' : `Đông nhất: đủ ${vi(product.layout.seats.length)} ghế trên mặt bằng`} onPick={fillSeats} />
      {others.map((h) => <Choice key={h.id} on={head === h} busy={!!busy || loading} icon="file" title={h.name} note={`${vi(h.total!)} người, ${originOf(h)}`} onPick={() => onPick(h)} />)}
    </div>
    {live && got && live.last_received_at! > got.created && <p className="note">Trận này vừa gửi thêm dữ liệu lúc {hour(live.last_received_at!)}. <button type="button" className="link" disabled={!!busy} onClick={() => fetchMatch(live)}>Lấy số mới nhất</button></p>}
    {live && <Arrived item={live} area={code} />}
    {head && head.source !== 'full' && <Remarks heads={[head]} />}
    {!live && <div className="connect"><Icon name="live" /><p>{waiting ? `Đợt ${waiting.name} đang mở, chưa có vé hay camera nào gửi số tới.` : 'Chưa có trận nào gửi số từ vé, cổng, camera.'}</p>
      <a className="button" href="#/khan-gia">{waiting ? 'Xem đợt nhận' : 'Mở đợt nhận'}</a></div>}
    {head?.total != null && <details><summary>Gồm những ai</summary><Groups groups={head.groups} total={head.total} /></details>}
    {live && <a className="more" href="#/khan-gia">Xem đợt nhận dữ liệu<Icon name="into" /></a>}
  </>
}

export function RunStep({ product, draft, head, items, onRepeats }: {
  product: Product; draft: Draft; head: Headcount; items: ScenarioRow[]; onRepeats: (n: number) => void
}) {
  const found = already(draft, head, items)
  const modes = modesOf(incidentOf(draft))
  return <>
    <Title text={!found ? 'Xem lại lần cuối. Bấm vào một dòng để sửa.' : hasResult(found) ? 'Tình huống này đã chạy rồi, mở ra xem được ngay.' : 'Tình huống này đang chạy dở, mở ra để theo dõi.'}>{!found ? 'Sẵn sàng chạy' : hasResult(found) ? 'Đã có kết quả' : 'Đang chạy'}</Title>
    <dl className="recap">
      <a href="#/buoc/khu"><Icon name="stand" /><dt>Khu</dt><dd>{product.stand.name}</dd><Icon name="into" /></a>
      <a href="#/buoc/tinh-huong"><Icon name={draft.kind} /><dt>Tình huống</dt><dd>{glue(situationText(draft))}</dd><Icon name="into" /></a>
      <a href="#/buoc/so-nguoi"><Icon name="people" /><dt>Số người</dt><dd>{vi(head.total!)} người<small>{head.source === 'full' ? '' : `${head.name}, `}{originOf(head)}</small></dd><Icon name="into" /></a>
      <div><Icon name="route" /><dt>{modes.length > 1 ? 'So hai cách' : 'Cách đi'}</dt><dd>{modes.map((m) => MODES[m].name).join(', ')}<small>{MODES[modes[modes.length - 1]].hint}</small></dd></div>
    </dl>
    {!found && <Repeats value={draft.repeats} ways={modes.length} onPick={onRepeats} />}
    {!found && (head.simulated ?? 0) > 1000 && <p className="note">Khán đài đông chạy lâu, 10 lượt có thể mất hàng giờ. Bạn đóng trang được, miễn là cửa sổ Mo phong còn mở.</p>}
    {head.simulated !== head.total && <p className="note">{vi(head.total! - head.simulated!)} người dùng xe lăn và đi kèm {product.layout.bays.length ? 'được tính riêng: ngồi trong khoang thì ra lối không bậc, hết chỗ thì chờ nhân viên.' : 'chưa mô phỏng được, họ nằm trong phiếu hỗ trợ.'}</p>}
  </>
}

export function ResultStep({ data, options, shown, onShow, sheet, onSend }: { data: ScenarioPage; options: Option[]; shown?: Option; onShow: (m: Mode) => void; /** Phương án có phiếu cho nhân viên */ sheet?: Option; /** Gửi duyệt khi chưa đủ chắc để kết luận */ onSend?: () => void }) {
  const { scenario, facts } = data
  const latest = modesOf(scenario.incident).flatMap((m) => options.find((o) => o.request.mode === m && !o.request.priority && o.stats) ?? [])
  const { option, why } = chosen(latest)
  const at = (part: string) => `#/kich-ban/${scenario.id}/${part}`
  const word = option && wordOf(option.verdict)
  const [hazard, met] = [scenario.incident, option?.stats?.incident]
  const short = option?.verdict.state === 'few' // mới xem nhanh, chưa đủ lượt
  const good = option && tone(option.verdict)
  const end = barEnd(latest, facts.limit)
  const place = (t: number) => `${Math.min(100, (t / end) * 100)}%`
  const from = data.headcount
  return <>
    <Title text={!option ? scenario.name : `${MODES[option.request.mode].name}. ${short ? `${verdictText(option.verdict, option.stats)}.` : option.verdict.state === 'unsure' ? 'Ra hết sát mốc quá, thêm vài lượt nữa mới nói chắc được.' : why || `${verdictText(option.verdict, option.stats)}.`}${facts.limit ? ` Mốc là ${clock(facts.limit)}.` : ''}`}>
      {!option ? options.some(isActive) ? 'Đang chạy' : 'Chưa có kết quả' : <span className={`verdict ${good}`}><i><Icon name={good === 'good' ? 'check' : good === 'bad' ? 'cross' : 'clock'} /></i>{word}</span>}</Title>
    <Running options={options} first={!latest.length} />
    {from?.total != null && <p className="origin">{vi(from.total)} người, {originOf(from)}.</p>}
    {met && hazard && <p>{!met.hit && !met.cut_off && !met.rerouted && !met.exposure?.in_smoke && !met.exposure?.down
      ? <>{'items' in hazard ? `Lúc có ${WORDS[mixOf(hazard)].what}` : `Lúc ${WORDS[mixOf(hazard)].what} (${clock(hazard.at)})`} khán giả đã gần ra hết nên không ai bị ảnh hưởng{latest.length > 1 && ', hai cách cho kết quả như nhau'}. <a href="#/buoc/tinh-huong">Cho xảy ra sớm hơn</a></>
      : `${met.runs > 1 ? 'Trung bình mỗi lượt có' : 'Lượt này có'} ${[met.hit && `${mean1(met.hit)} người ${WORDS[mixOf(hazard)].hit}`, met.cut_off && `${mean1(met.cut_off)} người hết đường ra`, met.rerouted && `${mean1(met.rerouted)} người phải đổi lối`, met.exposure?.in_smoke && `${mean1(met.exposure.in_smoke)} người có lúc đi trong khói`, met.exposure?.down && `${mean1(met.exposure.down)} người không tự đi được nữa vì khí độc`].filter(Boolean).join(', ')}.`}</p>}
    {latest.length > 0 && <div className="races">{latest.map((o) => {
      const time = o.stats?.total_time
      const inside = <><strong>{MODES[o.request.mode].name}</strong><small>{time ? `ra hết sau ${clock(time.mean)}` : verdictText(o.verdict, o.stats)}</small>
        {time && <i className="gauge" aria-hidden="true"><b className={o.stats?.stuck || (facts.limit && time.mean > facts.limit) ? 'bad' : ''} style={{ width: place(time.mean) }} />
          {time.max > time.min && <u style={{ left: place(time.min), width: `calc(${place(time.max)} - ${place(time.min)})` }} />}
          {facts.limit && <s style={{ left: place(facts.limit) }} />}</i>}</>
      return latest.length > 1 ? <button key={o.id} type="button" className="race" aria-pressed={o === shown} onClick={() => onShow(o.request.mode)}>{inside}</button>
        : <div key={o.id} className="race">{inside}</div>
    })}{(facts.limit || latest.length > 1) && <p className="note">{facts.limit && latest.some((o) => o.stats?.total_time) && `Vạch đứng là mốc ${clock(facts.limit)}. `}{latest.length > 1 && 'Bấm vào một cách đi để chiếu cách đó.'}</p>}</div>}
    {!latest.length && !options.some(isActive) && <p>Chưa lượt nào chạy xong. <a href={at('chay')}>Xem các lượt và chạy lại</a></p>}
    {sheet && <SheetState paper={paperOf(sheet)} onSend={onSend} />}
    {latest.length > 0 && <ul className="onward">
      <li><a className="more" href={at('ket-luan')}><span>Vì sao có kết luận này{option && option.verdict.notes.length > 0 && <small>{option.verdict.notes.length} việc cần xem lại</small>}</span><Icon name="into" /></a></li>
      <li><a className="more" href={at('so-lieu')}>Chỗ nghẽn và số liệu<Icon name="into" /></a></li>
      {sheet && <li><a className="more" href={at('phieu')}>Phiếu cho nhân viên<Icon name="into" /></a></li>}
    </ul>}
  </>
}
