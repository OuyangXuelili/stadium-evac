/** Phần bên cạnh khán đài ở từng bước của luồng chính.
 * Nhận: dữ liệu của bước, bản nháp. Trả: lựa chọn mới của người dùng. */
import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { call, clock, isActive, isFire, mixOf, MODES, modesOf, tone, verdictText, vi, WORDS } from '../../lib/api'
import type { Headcount, Intake, Mode, Option, Place, Product, ScenarioPage, ScenarioRow, WholeTier } from '../../lib/api'
import { chosen, wordOf } from '../results/chosen'
import { already, incidentOf, isPlacing, kindsOf, situationText } from './draft'
import type { Draft, Kind } from './draft'
import { hasResult, isUsable } from '../../lib/ready'
import { Choose, Groups } from '../audience/Audience'
import { Running } from '../results/Scenario'
import { HazardList } from '../incidents/Hazards'
import type { usePlacing } from '../../lib/placing'

export function Title({ children, text }: { children: ReactNode; text: ReactNode }) {
  return <header className="ask"><h1 tabIndex={-1}>{children}</h1><p>{text}</p></header>
}

/** Một lựa chọn trong danh sách, chọn rồi thì đậm lên. */
export function Choice({ on, title, note, busy, onPick }: { on: boolean; title: string; note?: ReactNode; busy?: boolean; onPick: () => void }) {
  return <button type="button" className="choice" aria-pressed={on} disabled={busy} onClick={onPick}><strong>{title}</strong>{note && <span>{note}</span>}</button>
}

export function StandStep({ product, tier, wanted, onPick }: { product: Product; tier?: WholeTier; wanted: string; onPick: (id: string) => void }) {
  const seats = (id: string) => (id === product.stand.id ? product.layout.seats.length : tier?.areas.find((a) => a.id === id)?.layout.seats.length)
  return <>
    <Title text={product.stands.length > 1 ? `${product.venue}. Bấm vào khu trên hình hoặc trong danh sách.` : product.venue}>Thử sơ tán khu nào?</Title>
    <div className="choices">{product.stands.map((s) => {
      const n = seats(s.id)
      return <Choice key={s.id} on={wanted === s.id} title={s.name} note={n ? `${vi(n)} ghế` : undefined} onPick={() => onPick(s.id)} />
    })}</div>
  </>
}

const KINDS: Record<Kind, [string, string]> = {
  open: ['Mở hết lối ra', 'Trận bình thường, để làm mốc so sánh'],
  shut: ['Chặn lối ra', 'Một hay nhiều lối không dùng được'],
  fire: ['Có cháy', 'Một hay nhiều vùng ghế không đi qua được'],
  fallen: ['Vật rơi chặn lối bậc', 'So có và không có đèn LED chỉ đường'],
}

/** form: mã của biểu mẫu, để nút đi tiếp kiểm các ô số trước khi sang bước sau. */
export function SituationStep({ product, draft, form, onKind, onDoor, placing, onItems, onNext }: {
  product: Product; draft: Draft; form: string; onKind: (k: Kind) => void; onDoor: (door: string) => void; placing: ReturnType<typeof usePlacing>; onItems: (items: Place[]) => void; onNext: () => void
}) {
  const { layout } = product
  const { items, kind, blocked } = draft
  // đang ở nhóm cháy và vật rơi thì ghi đã đặt mấy chỗ mỗi loại, vì hai loại nằm chung một tình huống
  const placed = (k: Kind) => (isPlacing(draft) && (k === 'fire' || k === 'fallen') ? items.filter((h) => isFire(h) === (k === 'fire')).length : 0)
  return <form id={form} onSubmit={(e) => {
    e.preventDefault()
    onNext()
  }}>
    <Title text={kind === 'fire' ? 'Bấm lên khán đài chỗ nào thì chỗ đó cháy, đặt được nhiều vùng. Muốn có cả vật rơi thì chọn tiếp Vật rơi.' : kind === 'fallen' ? 'Bấm gần lối bậc nào thì vật rơi chặn lối đó, đặt được nhiều chỗ. Muốn có cả cháy thì chọn tiếp Có cháy.' : kind === 'open' ? 'Chọn một tình huống, hoặc bấm vào lối ra trên hình để chặn.' : 'Bấm vào lối ra trên hình để chặn hoặc mở lại.'}>Chuyện gì xảy ra?</Title>
    <div className="choices">{kindsOf(product).map((k) => <Choice key={k} on={kind === k} title={KINDS[k][0]} note={placed(k) ? `Đã đặt ${placed(k)} chỗ` : KINDS[k][1]} onPick={() => onKind(k)} />)}</div>
    {kind !== 'open' && <div role="group" aria-label="Lối ra bị chặn" className="doors">{Object.keys(layout.exits).map((d) =>
      <button key={d} type="button" aria-pressed={blocked.includes(d)} onClick={() => onDoor(d)}>Lối {d}{blocked.includes(d) && ': chặn'}</button>)}</div>}
    {isPlacing(draft) && <HazardList layout={layout} items={items} placing={placing} tool={kind === 'fallen' ? 'fallen' : 'fire'} onItems={onItems} />}
  </form>
}

/** Trận nào đã được hỏi số trong lần mở trang này, để không chốt trùng. */
const asked = new Set<string>()
const hour = (at: number) => new Date(at * 1000).toLocaleTimeString('vi', { hour: '2-digit', minute: '2-digit' })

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
  const mine = heads.filter((h) => !h.stale)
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
    <Title text={busy === 'api' ? 'Đang lấy số từ vé, cổng và camera…' : loading ? 'Đang xem khu này đã có số nào chưa…' : !head ? 'Chọn số người lấy từ đâu. Chưa có trận nào thì chọn Kín ghế.' : torn ? head.name : `${head.name}${head.source === 'api' ? ', lấy qua API' : ''}`}>
      {head?.total != null ? `${vi(head.total)} người` : 'Bao nhiêu người?'}</Title>
    {error && <p className="error" role="alert">{error.replace(/[.]$/, '')}. Tạm chọn nguồn khác bên dưới, hoặc bấm lại vào trận đó.</p>}
    {torn && <Choose item={head} reload={reload} />}
    <div className="choices">
      {live && <Choice on={!!got && head === got} busy={!!busy || loading} title={live.name} note={got ? `Số lấy lúc ${hour(got.created)}` : busy === 'api' ? 'Đang lấy số…' : 'Lấy số qua API'} onPick={() => (got ? onPick(got) : fetchMatch(live))} />}
      <Choice on={!!full && head === full} busy={!!busy || loading} title="Kín ghế" note={busy === 'full' ? 'Đang chia nhóm khán giả…' : 'Trường hợp đông nhất'} onPick={fillSeats} />
      {others.map((h) => <Choice key={h.id} on={head === h} busy={!!busy || loading} title={h.name} note={`${vi(h.total!)} người`} onPick={() => onPick(h)} />)}
    </div>
    {live && got && live.last_received_at! > got.created && <p className="note">Trận này vừa gửi thêm dữ liệu lúc {hour(live.last_received_at!)}. <button type="button" className="link" disabled={!!busy} onClick={() => fetchMatch(live)}>Lấy số mới nhất</button></p>}
    {!live && <p className="note">Chưa có trận nào đang gửi vé, cổng, camera qua API cho khu này.</p>}
    {head?.total != null && <details><summary>Gồm những ai</summary><Groups groups={head.groups} total={head.total} /></details>}
    <p><a href="#/khan-gia">Nhập từ file hoặc đặt số từng nhóm</a></p>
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
      <a href="#/buoc/khu"><dt>Khu</dt><dd>{product.stand.name}</dd></a>
      <a href="#/buoc/tinh-huong"><dt>Tình huống</dt><dd>{situationText(draft)}</dd></a>
      <a href="#/buoc/so-nguoi"><dt>Số người</dt><dd>{vi(head.total!)}, {head.name.toLowerCase()}</dd></a>
      <div><dt>{modes.length > 1 ? 'So hai cách' : 'Cách đi'}</dt><dd>{modes.map((m) => MODES[m].name).join(', ')}<small>{MODES[modes[modes.length - 1]].hint}</small></dd></div>
    </dl>
    {!found && <div className="choices" role="group" aria-label="Chạy bao nhiêu lần">
      <Choice on={draft.repeats === 1} title="Xem nhanh" note="Mỗi cách chạy một lần. Xem xong bấm chạy tiếp cho đủ cũng được" onPick={() => onRepeats(1)} />
      <Choice on={draft.repeats === 10} title="Đủ để kết luận" note="Mỗi cách chạy 10 lần, vì mỗi lần khán giả phản ứng một khác" onPick={() => onRepeats(10)} />
    </div>}
    {!found && (head.simulated ?? 0) > 1000 && <p className="note">Khán đài đông chạy lâu, 10 lượt có thể mất hàng giờ. Bạn đóng trang được, miễn là cửa sổ Mo phong còn mở.</p>}
    {head.simulated !== head.total && <p className="note">{vi(head.total! - head.simulated!)} người dùng xe lăn và đi kèm {product.layout.bays.length ? 'được tính riêng: ngồi trong khoang thì ra lối không bậc, hết chỗ thì chờ nhân viên.' : 'chưa mô phỏng được, họ nằm trong phiếu hỗ trợ.'}</p>}
  </>
}

export function ResultStep({ data, options, shown, onShow, onMore }: { data: ScenarioPage; options: Option[]; shown?: Option; onShow: (m: Mode) => void; /** Chạy thêm cho đủ lượt để kết luận */ onMore?: () => void }) {
  const { scenario, facts } = data
  const latest = modesOf(scenario.incident).flatMap((m) => options.find((o) => o.request.mode === m && !o.request.priority && o.stats) ?? [])
  const { option, why } = chosen(latest)
  const at = (part: string) => `#/kich-ban/${scenario.id}/${part}`
  const word = option && wordOf(option.verdict)
  const [hazard, met] = [scenario.incident, option?.stats?.incident]
  const digits = (met?.runs ?? 0) > 1 ? 1 : 0
  const short = option?.verdict.state === 'few' // mới xem nhanh, chưa đủ lượt
  const sheet = options.some((o) => o.request.mode === 'plan' && !o.request.priority && o.approval)
  return <>
    <Title text={!option ? scenario.name : `${MODES[option.request.mode].name}. ${short ? `${verdictText(option.verdict, option.stats)}.` : why || `${verdictText(option.verdict, option.stats)}.`}${facts.limit ? ` Mốc là ${clock(facts.limit)}.` : ''}`}>
      {!option ? options.some(isActive) ? 'Đang chạy' : 'Chưa có kết quả' : <span className={tone(option.verdict)}>{word}</span>}</Title>
    <Running options={options} first={!latest.length} />
    {met && hazard && <p>{!met.hit && !met.cut_off && !met.rerouted && !met.exposure?.in_smoke && !met.exposure?.down
      ? <>{'items' in hazard ? `Lúc có ${WORDS[mixOf(hazard)].what}` : `Lúc ${WORDS[mixOf(hazard)].what} (${clock(hazard.at)})`} khán giả đã gần ra hết nên không ai bị ảnh hưởng{latest.length > 1 && ', hai cách cho kết quả như nhau'}. <a href="#/buoc/tinh-huong">Cho xảy ra sớm hơn</a></>
      : `${met.runs > 1 ? 'Trung bình mỗi lượt có' : 'Lượt này có'} ${[met.hit && `${vi(met.hit, digits)} người ${WORDS[mixOf(hazard)].hit}`, met.cut_off && `${vi(met.cut_off, digits)} người hết đường ra`, met.rerouted && `${vi(met.rerouted, digits)} người phải đổi lối`, met.exposure?.in_smoke && `${vi(met.exposure.in_smoke, digits)} người có lúc đi trong khói`, met.exposure?.down && `${vi(met.exposure.down, digits)} người không tự đi được nữa vì khí độc`].filter(Boolean).join(', ')}.`}</p>}
    {latest.length > 1 && <div className="choices">{latest.map((o) => <Choice key={o.id} on={o === shown} title={MODES[o.request.mode].name}
      note={o.stats?.total_time ? `ra hết sau ${clock(o.stats.total_time.mean)}` : verdictText(o.verdict, o.stats)} onPick={() => onShow(o.request.mode)} />)}</div>}
    {short && !options.some(isActive) && onMore && <p><button type="button" onClick={onMore}>Chạy đủ {option.verdict.needed} lượt để kết luận</button></p>}
    {!latest.length && !options.some(isActive) && <p>Chưa lượt nào chạy xong. <a href={at('chay')}>Xem các lượt và chạy lại</a></p>}
    {latest.length > 0 && <ul className="onward">
      <li><a href={at('ket-luan')}>Vì sao có kết luận này</a></li>
      <li><a href={at('so-lieu')}>Chỗ nghẽn và số liệu</a></li>
      {sheet && <li><a href={at('phieu')}>Phiếu cho nhân viên</a></li>}
    </ul>}
  </>
}
