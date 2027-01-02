/** Luồng chính: chọn khu, tình huống, số người, chạy, xem kết quả, trên cùng một khán đài.
 * Nhận: người dùng, bước đang mở. Trả: kịch bản đã chạy và hình người thoát ra. */
import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react'
import { call, chooseStand, clock, doorText, isActive, isFire, mixOf, MODES, modesOf, placesOf, vi, WORDS } from '../../lib/api'
import type { Hazard, Headcount, Incident, Intake, Me, Mode, Option, Place, Product, ScenarioPage, ScenarioRow, TierOption, WholeTier } from '../../lib/api'
import { usePlacing } from '../../lib/placing'
import { Lazy3D } from '../../components/Lazy3D'
import { Icon } from '../../components/Icon'
import { LedState } from '../incidents/Leds'
import { Drawn } from '../incidents/Drawn'
import { PlayerBar } from '../../components/Player'
import { useTierFilm } from '../../lib/useFilm'
import { RunTag } from '../../components/RunTag'
import { StandMap } from '../../components/StandMap'
import { PeopleStep, ResultStep, RunStep, SituationStep, StandStep } from './Steps'
import { Trouble } from '../../components/Trouble'
import { WidePeople, WideResult, WideRun, WideSituation } from './WholeSteps'
import { chosen, wordOf } from '../results/chosen'
import { already, blank, incidentOf, filled, isPlacing, keep, recall, situationText } from './draft'
import type { Draft, Kind } from './draft'
import { launch } from './launch'
import { peopleAt } from '../../lib/motion'
import { usePlayer } from '../../lib/player'
import { hasResult, isCounted, isUsable } from '../../lib/ready'
import { fallenArea, seated } from '../../lib/scale'
import { scenesOf, withAir } from '../../lib/scenes'
import { labelsOf, previewOf } from '../../lib/hazards'
import { isMine, isSendable, paperOf, widePaper } from '../results/sheet'
import { still } from '../../lib/tween'
import { useFrames } from '../../lib/useFrames'
import { useLoad } from '../../lib/useLoad'
import { KEEP_FULL, spreadAt, useWhole } from '../../lib/useWhole'
import { codeOf, doneOf, doorsOf, isBusy, launchWide, NEEDED, seatsOf, titleOf, totalOf, triesOf, wayName, wideVerdict, WHOLE } from '../../lib/whole'

const Tier3D = lazy(() => import('../../components/Tier3D'))

const STEPS = [['khu', 'Khu'], ['tinh-huong', 'Tình huống'], ['so-nguoi', 'Số người'], ['chay', 'Chạy'], ['ket-qua', 'Kết quả']] as const
/** Mỗi bước nhìn từ một phía: chọn lối ra thì từ hành lang; xem khán giả, đặt sự cố, nhìn đèn trên lối bậc thì từ sân cỏ. */
const SHOTS = ['back', 'back', 'pitch', 'pitch', 'pitch'] as const
const [STAND, SITUATION, PEOPLE, RUN, RESULT] = [0, 1, 2, 3, 4]
const visit = (path: string) => { location.hash = path }
const go = (step: number) => visit(`/buoc/${STEPS[step][0]}`)
const polling = (options: Option[]) => (options.some(isActive) ? 3000 : 0)

export function Flow({ me, step: asked }: { me: Me; step?: string }) {
  const { data: product, error, reload } = useLoad<Product>('/product')
  if (!product) return <div className="flow loading">{error ? <Trouble text={error} retry={reload} page /> : <p className="wait" role="status">Đang tải…</p>}</div>
  return <Steps product={product} reloadProduct={reload} failed={error} me={me} asked={asked} />
}

function Steps({ product, reloadProduct, failed, me, asked }: { product: Product; reloadProduct: () => void; failed: string; me: Me; asked?: string }) {
  const [saved, setSaved] = useState<Draft>(() => recall(me.member_id) ?? { ...blank(product.stand.id), wide: product.stands.length > 1 }) // mở ra là cả khán đài
  // khu vừa đổi mà máy chủ chưa trả mặt bằng mới thì wanted khác khu đang có
  const [wanted, setWanted] = useState(product.stand.id)
  const draft = saved.stand === product.stand.id ? saved : blank(product.stand.id)
  const change = (part: Partial<Draft>) => setSaved((s) => ({ ...(s.stand === product.stand.id ? s : blank(product.stand.id)), ...part }))
  useEffect(() => keep(me.member_id, saved), [me.member_id, saved])

  const { data: heads, error: noHeads, reload: reloadHeads } = useLoad<Headcount[]>('/headcounts')
  const { data: items, reload: reloadItems } = useLoad<ScenarioRow[]>('/scenarios')
  const { data: tier, error: noTier, reload: reloadTier } = useLoad<WholeTier>('/product/tier')
  const { data: intakes } = useLoad<Intake[]>('/intakes', () => (asked === 'so-nguoi' ? 5000 : 0))
  // số vừa lấy chưa kịp có trong danh sách tải lại, giữ nó để không lùi về số khác
  const [taken, setTaken] = useState<Headcount>()
  const usable = [...(taken && draft.head === taken.id && !heads?.some((h) => h.id === taken.id) ? [taken] : []), ...heads ?? []].filter((h) => !h.stale && isCounted(h))
  // trận đang gửi dữ liệu được lấy trước, rồi mới tới số của trận cũ
  const code = product.facts.place?.code ?? product.stand.name
  const live = intakes?.find((i) => !i.closed_at && i.last_received_at && i.areas.includes(code))
  const head = usable.find((h) => h.id === draft.head) ?? (live && usable.find((h) => h.intake_id === live.id && isUsable(h))) ?? usable.find((h) => h.source === 'api' && isUsable(h)) ?? usable.find(isUsable)

  const areas = tier && tier.areas.length > 1 ? tier.areas : null
  // máy chủ không còn hai khu liền nhau thì quay về chạy một khu
  const wide = draft.wide && !!areas
  const placing3 = asked === 'tinh-huong' && (draft.kind === 'fire' || draft.kind === 'fallen') ? draft.kind : null
  const [film, setFilm] = useState('') // lượt người xem tự chọn để chiếu
  const whole = useWhole({ on: wide, areas, draft, change, tool: placing3, showing: asked === 'ket-qua', intakes, film })

  // bước sau cần bước trước: thiếu gì thì dừng ở bước đó
  const allowed = draft.wide && !tier && !noTier ? STAND : wide ? (draft.scenario ? RESULT : !whole.done ? SITUATION : whole.ready ? RUN : PEOPLE) : draft.scenario ? RESULT : (draft.kind === 'shut' && !draft.blocked.length) || !filled(draft) ? SITUATION : head && isUsable(head) ? RUN : PEOPLE
  const step = Math.min(allowed, Math.max(0, STEPS.findIndex(([key]) => key === asked)))

  const { data: page, error: noPage, reload: reloadPage } = useLoad<ScenarioPage>(step === RESULT && !wide ? `/scenarios/${draft.scenario}` : null)
  const { data: found, error: noOptions, reload: reloadOptions } = useLoad<Option[]>(step === RESULT && !wide ? `/scenarios/${draft.scenario}/comparison` : null, polling)
  const options = found ?? []
  // chưa bấm chọn cách đi nào thì chiếu đúng cách đi mà kết luận đang nói tới
  const [mode, setMode] = useState<Mode | null>(null)
  const latest = page ? modesOf(page.scenario.incident).flatMap((m) => options.find((o) => o.request.mode === m && !o.request.priority && o.stats) ?? []) : []
  const shown = latest.find((o) => o.request.mode === mode) ?? chosen(latest).option
  const run = shown?.runs.find((r) => r.id === film && r.summary) ?? shown?.runs.find((r) => r.summary)
  const { frames, error: noFrames } = useFrames(run?.id)
  const end = Math.max(1, (wide ? whole.run?.total_time : run?.summary?.total_time) ?? 1)
  const player = usePlayer(end)
  const { now, setNow, setPlaying } = player
  const over = !!run?.summary && now >= run.summary.total_time - 0.05 && !run.summary.remaining
  // máy bỏ hẳn người bị chặn tại chỗ ra khỏi hình, nên phải đếm riêng, không thì trông như họ đã thoát
  const struck = step === RESULT ? wide ? whole.run?.incident : run?.summary?.incident : null
  const lost = !struck ? 0 : 'stages' in struck ? (struck.stages as { at: number; hit?: number }[]).reduce((n, s) => n + (now >= s.at ? s.hit ?? 0 : 0), 0) : now >= Math.min(...placesOf(struck as Incident).map((h) => h.at)) ? struck.hit : 0
  // chưa có lượt nào để chiếu thì khán giả vẫn ngồi đúng ghế của mình
  const waiting = useMemo(() => page && seated(page.layout), [page])
  // chốt kín ghế thì biết chắc ghế nào cũng có người, nên cho họ ngồi vào; nguồn khác chưa biết ai ngồi đâu thì để ghế trống
  const crowd = useMemo(() => product.layout.seats.map(([x, y]): [number, number, number] => [x, y, 2]), [product])
  const people = step !== RESULT ? step >= PEOPLE && head?.source === 'full' ? crowd : undefined : !run || !frames ? waiting : over ? [] : peopleAt(frames, now)
  const leaving = useMemo(() => frames?.frames.map((f) => f.length), [frames])
  // mở kết quả của kịch bản nào lần đầu thì chiếu luôn, vì người dùng vừa bấm để xem
  const played = useRef('')
  const ready = step === RESULT && !!(wide ? whole.frames : frames)
  const filmed = step === RESULT && !!(wide ? whole.run : run)
  useEffect(() => {
    if (!ready || !draft.scenario || played.current === draft.scenario) return
    played.current = draft.scenario
    setNow(0)
    if (!still()) setPlaying(true)
  }, [ready, draft.scenario, setNow, setPlaying])
  useEffect(() => { if (step !== RESULT) setPlaying(false) }, [step, setPlaying])

  // phần bên trượt theo chiều đi tới hay quay lại
  const [trail, setTrail] = useState([step, step])
  if (trail[1] !== step) setTrail([trail[1], step])

  // sang bước mới thì đưa con trỏ đọc về câu hỏi của bước đó
  const panel = useRef<HTMLDivElement>(null)
  const seen = useRef(step)
  useEffect(() => {
    if (seen.current === step) return
    seen.current = step
    panel.current?.querySelector('h1')?.focus()
    if (step === RUN) reloadItems() // lượt đang chạy có thể đã xong trong lúc xem bước khác
  }, [step, reloadItems])

  const [flat, setFlat] = useState(false)
  const [counting, setCounting] = useState(true)
  const [busy, setBusy] = useState(false)
  const [fetching, setFetching] = useState(false)
  const [error, setError] = useState('')
  const { layout, facts } = product

  function pickStand(id: string) {
    if (id === WHOLE || id === product.stand.id) {
      if (draft.wide !== (id === WHOLE)) setSaved({ ...blank(product.stand.id), wide: id === WHOLE })
      setMode(null)
      if (id === WHOLE || id === wanted) return
    }
    if (id === wanted) return
    setWanted(id)
    chooseStand(id)
    reloadProduct()
    reloadTier()
    reloadHeads()
    reloadItems()
  }
  /** Chỗ của loại kia vừa bỏ khi đổi qua lại giữa cháy và vật rơi, để lấy lại nếu muốn có cả hai. */
  const [dropped, setDropped] = useState<Pick<Draft, 'items' | 'where'> | null>(null)
  function setKind(kind: Kind) {
    const { items, where } = draft
    // đã cố ý đặt cả hai loại thì giữ nguyên, còn chỉ có loại kia thì bỏ
    const swap = isPlacing({ ...draft, kind }) && items.length > 0 && items.every((h) => isFire(h) !== (kind === 'fire'))
    if (kind !== draft.kind) setDropped(swap ? { items, where } : null)
    // sang tình huống khác thì lối đã chặn ở tình huống cũ không đi theo
    change({ ...(swap && { items: [], where: [] }), kind, scenario: null, blocked: kind === draft.kind || (isPlacing({ ...draft, kind }) && isPlacing(draft)) ? draft.blocked : [] })
  }
  const exits = wide ? doorsOf(whole.areas) : Object.keys(layout.exits)
  function toggle(door: string) {
    const next = draft.blocked.includes(door) ? draft.blocked.filter((d) => d !== door) : [...draft.blocked, door].sort()
    if (next.length < exits.length) change({ blocked: next, scenario: null, kind: draft.kind === 'open' ? 'shut' : draft.kind })
  }
  const tool = step === SITUATION && (draft.kind === 'fire' || draft.kind === 'fallen') ? draft.kind : null
  const setItems = (items: Place[]) => change({ items, scenario: null })
  const placing = usePlacing(layout, draft.items, tool, setItems)
  const known = head && isUsable(head) ? already(draft, head, items ?? []) : undefined
  /** Chạy chung cả khán đài: xếp lượt rồi mở phương án đầu tiên ra theo dõi. */
  async function startWide() {
    setBusy(true)
    setError('')
    try {
      const [made] = await launchWide(draft, whole.crowd!, whole.areas, triesOf(draft))
      whole.reload()
      change({ scenario: made.id })
      go(RESULT)
    } catch (e) { setError((e as Error).message) }
    setBusy(false)
  }
  const cancelWide = (o: { id: string }) => call(`/product/tier/options/${o.id}/cancel`, {}).then(whole.reload).catch((e: Error) => setError(e.message))
  async function start() {
    if (wide) return startWide()
    setBusy(true)
    setError('')
    try {
      const { id, run: queue } = await launch(product, draft, head!, known?.id)
      try {
        await queue()
      } finally {
        // kịch bản đã tạo rồi thì vẫn mở nó ra, để thấy lượt nào đã vào hàng đợi
        change({ scenario: id })
        reloadItems()
        go(RESULT)
      }
    } catch (e) { setError((e as Error).message) }
    setBusy(false)
  }
  /** Xem nhanh xong muốn kết luận: chạy đủ lượt trên đúng kịch bản đang xem. */
  async function more() {
    setBusy(true)
    setError('')
    try {
      await (await launch(product, { ...draft, repeats: 10 }, head!, draft.scenario!)).run()
      reloadOptions()
    } catch (e) { setError((e as Error).message) }
    setBusy(false)
  }
  const retry = () => {
    setError('')
    reloadProduct()
    reloadHeads()
    reloadItems()
    reloadPage()
    reloadOptions()
    whole.reload()
  }
  function open(id: string, part: Partial<Draft> = {}) {
    change({ ...part, scenario: id })
    go(RESULT)
  }
  /** Mở kết quả cũ thì các bước trước ghi đúng tình huống của kết quả đó, để bấm quay lại là sửa tiếp được. */
  const kindOf = (incident: Hazard | null, shut: string[]): Kind => (incident ? mixOf(incident) === 'fire' ? 'fire' : 'fallen' : shut.length ? 'shut' : 'open')
  const openRow = (s: ScenarioRow) => open(s.id, { kind: kindOf(s.incident, s.blocked), blocked: s.blocked, items: placesOf(s.incident), head: usable.find((h) => isUsable(h) && h.simulated === s.people)?.id ?? draft.head })
  const openWide = (o: TierOption) => {
    const items = placesOf(o.incident)
    open(o.id, { kind: kindOf(o.incident, o.shut), blocked: o.shut, items, where: Array.isArray(o.where) ? o.where : items.map(() => o.where as string), head: o.people >= seatsOf(whole.areas) ? KEEP_FULL : null })
  }

  const nobody = useMemo(() => whole.areas.map(() => undefined), [whole.areas])
  const crowds = useMemo(() => whole.areas.map((a) => a.layout.seats.map(([x, y]): [number, number, number] => [x, y, 2])), [whole.areas])
  const spread = useMemo(() => (wide && step === RESULT ? spreadAt(whole.areas, whole.run, whole.frames, now) : undefined), [wide, step, whole.areas, whole.run, whole.frames, now])
  const preview = useMemo(() => (step >= SITUATION && step <= RUN ? incidentOf(draft) : null), [step, draft])
  const scenes = useMemo(() => (preview ? previewOf(layout, placesOf(preview)) : undefined), [layout, preview])
  const incident = step === RESULT ? withAir(run?.summary?.incident, page?.scenario.incident) : undefined
  const struckNow = scenes ?? scenesOf(incident, now).filter((s) => s.area.length && now >= s.at)
  const scene = step === RESULT && page ? page.layout : layout
  const blocked = step === STAND ? [] : step === RESULT && page ? page.scenario.blocked : draft.blocked
  const label = step === RESULT ? `Người thoát ra, ${shown ? MODES[shown.request.mode].name.toLowerCase() : 'đang chờ kết quả'}` : `Khán đài ${product.stand.name}`

  // after: bấm xong thì chuyện gì xảy ra, hoặc còn thiếu gì mới bấm được
  const sheet = options.find((o) => o.request.mode === 'plan' && !o.request.priority && o.approval && (o.stats || o.approval.status !== 'draft'))
  // một khu hay cả khán đài thì phiếu và việc kế tiếp đi cùng một đường
  const paper = step !== RESULT ? undefined : wide ? whole.shown?.can_sheet && whole.shown.runs.some((r) => r.status === 'done') ? widePaper(whole.shown) : undefined : sheet && paperOf(sheet)
  const sheetState = paper?.approval.status
  const renew = wide ? whole.reload : reloadOptions
  // đã gửi mà trạng thái mới chưa về thì vẫn coi là đang gửi, kẻo nút sáng lại và bấm thêm lần nữa
  const turn = paper && paper.id + sheetState + paper.approval.reason
  const [sent, setSent] = useState<string>()
  const sending = !!sent && sent === turn
  async function submitSheet() {
    setSent(turn)
    setError('')
    try {
      await call(`/options/${paper!.id}/submit`, {})
      renew()
    } catch (e) {
      setError((e as Error).message)
      setSent(undefined)
    }
  }
  /** Sát mốc nên số lượt đang có chưa đủ để kết luận: chạy thêm đúng số lượt máy chủ tính. */
  async function extend() {
    setBusy(true)
    setError('')
    try {
      for (const o of unsure) await call(`/options/${o.id}/extend`, {})
      renew()
    } catch (e) { setError((e as Error).message) }
    setBusy(false)
  }
  const told = step !== RESULT ? undefined : wide ? whole.ways.some(isBusy) ? undefined : whole.shown : options.some(isActive) ? undefined : chosen(latest).option
  const usableStill = !!told && !told.stale && !told.old_core
  const short = usableStill && told.verdict.state === 'few'
  const unsure = usableStill && (told.verdict.state === 'unsure' || (wide && short)) ? (wide ? whole.ways : latest).filter((o) => o.verdict.state === told.verdict.state && (!o.approval || o.approval.status === 'draft' || o.approval.status === 'returned')) : []
  const missing = Math.max(0, ...unsure.map((o) => (o.verdict.fit?.runs_needed ?? o.verdict.needed) - o.runs.length))
  type Next = { text: string; after?: string; off: boolean; form?: string; act: () => void }
  const again = () => {
    change({ scenario: null })
    setMode(null)
    whole.setWay(null)
    reloadItems()
    go(SITUATION)
  }
  const [mine] = whole.found
  const fit = !!paper && isSendable(paper) && isMine(paper, me.id)
  // xem kết quả xong thì nút chính là việc kế tiếp của chính kết quả này
  const after: Next = sending ? { text: 'Đang gửi…', after: 'Đang gửi phiếu cho trưởng ban an toàn, chờ vài giây.', off: true, act: () => {} }
    : sheetState === 'approved' ? { text: 'Mở phiếu để in', after: 'Trưởng ban an toàn đã duyệt, in ra phát cho nhân viên được.', off: false, act: () => visit(paper!.href.slice(1)) }
    : short && !wide && head ? { text: busy ? 'Đang gửi…' : `Chạy đủ ${NEEDED} lượt để kết luận`, after: 'Xem nhanh mới có một lượt mỗi cách, chưa đủ để nói đạt hay không.', off: busy, act: more }
    : missing > 0 ? { text: busy ? 'Đang gửi…' : `Chạy thêm ${missing} lượt để kết luận`, after: short ? 'Mới xem nhanh, chưa đủ lượt để nói đạt hay không.' : 'Thời gian ra hết nằm sát mốc nên cần thêm lượt mới nói chắc được.', off: busy, act: extend }
    : paper && fit && paper.verdict.state !== 'over' ? { text: 'Gửi duyệt', after: sheetState === 'returned' ? 'Phiếu bị trả lại. Sửa xong thì gửi lại.' : 'Phiếu cho nhân viên đã soạn xong. Trưởng ban an toàn duyệt rồi mới phát được.', off: false, act: submitSheet }
    : { text: 'Thử tình huống khác', after: `Giữ nguyên ${wide ? 'khán đài' : 'khu'} và số người, kết quả này vẫn được lưu.`, off: false, act: again }
  const next: Next = (wide ? [
    { text: 'Tiếp: chọn tình huống', off: false, act: () => go(SITUATION) },
    { text: 'Tiếp: số người', off: !whole.done && !(tool && draft.items.length), form: 'tinh-huong', act: () => {},
      after: draft.kind === 'shut' && !draft.blocked.length ? 'Bấm vào ít nhất một lối ra cần chặn thì mới đi tiếp được.' : tool && !draft.items.length ? `Bấm lên khán đài để đặt ít nhất một ${tool === 'fire' ? 'vùng cháy' : 'chỗ vật rơi'}.` : !whole.done ? 'Còn ô số chưa điền.' : `Đang chọn: ${whole.text.replace(/^./, (c) => c.toLowerCase())}.` },
    { text: 'Tiếp: xem lại rồi chạy', off: fetching || !whole.ready, act: () => go(RUN),
      after: fetching || !whole.crowd ? 'Đang lấy số người, xong thì đi tiếp được.' : whole.torn.length ? 'Vé và camera đang lệch. Chọn tin số nào rồi bấm Chốt số người.' : whole.empty.length ? 'Số người còn thiếu khu.' : 'Chưa chạy gì cả, bước sau cho xem lại trước.' },
    !whole.options ? { text: 'Đang tải…', after: 'Đang xem tình huống này đã chạy lần nào chưa.', off: true, act: () => {} }
      : mine ? { text: doneOf(mine) ? 'Mở kết quả' : 'Theo dõi lượt đang chạy', after: 'Có kết quả thì hình khán giả thoát ra tự chiếu.', off: false, act: () => open(mine.id) }
        : { text: busy ? 'Đang gửi…' : 'Chạy cả khán đài', after: busy ? 'Đang dựng khán đài và tìm đường đi để kiểm tra trước. Có lối bị chặn thì mất khoảng nửa phút, đừng đóng trang.' : 'Lượt đầu tiên xong thì hình khán giả thoát ra tự chiếu ở đây.', off: busy || !whole.crowd, act: start },
    after,
  ] : [
    { text: wanted !== product.stand.id ? 'Đang mở khu…' : 'Tiếp: chọn tình huống', off: wanted !== product.stand.id, act: () => go(SITUATION) },
    { text: 'Tiếp: số người', off: (draft.kind === 'shut' && !draft.blocked.length) || (!!tool && !draft.items.length),
      after: draft.kind === 'shut' && !draft.blocked.length ? 'Bấm vào ít nhất một lối ra cần chặn thì mới đi tiếp được.' : tool && !draft.items.length ? `Bấm lên khán đài để đặt ít nhất một ${tool === 'fire' ? 'vùng cháy' : 'chỗ vật rơi'}.` : !filled(draft) ? 'Còn ô số chưa điền.'
        : `Đang chọn: ${situationText(draft).toLowerCase()}.${draft.blocked.length === exits.length - 1 ? ' Phải chừa một lối mở nên không chặn thêm được.' : ''}`, form: 'tinh-huong', act: () => {} },
    { text: 'Tiếp: xem lại rồi chạy', after: fetching ? 'Đang lấy số người, xong thì đi tiếp được.' : !head ? 'Chọn số người trước thì mới đi tiếp được.' : !isUsable(head) ? 'Vé và camera đang lệch. Chọn tin số nào rồi bấm Chốt số người.' : 'Chưa chạy gì cả, bước sau cho xem lại trước.', off: fetching || !head || !isUsable(head), act: () => go(RUN) },
    !items ? { text: 'Đang tải…', after: 'Đang xem tình huống này đã chạy lần nào chưa.', off: true, act: () => {} }
      : known ? { text: hasResult(known) ? 'Mở kết quả' : 'Theo dõi lượt đang chạy', after: 'Có kết quả thì hình khán giả thoát ra tự chiếu.', off: false, act: () => open(known.id) } : { text: busy ? 'Đang gửi…' : 'Chạy mô phỏng', after: 'Lần chạy đầu tiên xong thì hình khán giả thoát ra tự chiếu ở đây.', off: busy, act: start },
    after,
  ])[step]
  const other = step === RESULT && next.act !== again
  // còn thiếu lượt để kết luận, hoặc không đạt, mà vẫn muốn trưởng ban xem
  const early = fit && !busy && !sending && (missing > 0 || paper?.verdict.state === 'over') ? submitSheet : undefined
  const gone = wide && step === RESULT && whole.options && !whole.option ? 'Không tìm thấy kết quả này, có thể mặt bằng đã đổi. Bấm Thử tình huống khác để chọn lại' : ''
  const problem = error || failed || (wide ? whole.error || gone : '') || (wide ? '' : noHeads) || (step === RESULT ? noPage || noOptions || noFrames : '')

  const hint = wide ? step === RESULT ? '' : tool ? 'Bấm lại vào chỗ đã đặt để bỏ.' : step === SITUATION ? 'Kéo để xoay, bấm vào lối ra để chặn.' : 'Kéo để xoay khán đài.'
    : tool ? flat ? 'Kéo để vẽ cỡ vừa ý, bấm lại để bỏ.' : 'Bấm để đặt thêm, bấm lại để bỏ.'
    : step === SITUATION ? `${flat ? 'Bấm' : 'Kéo để xoay, bấm'} vào lối ra để chặn.` : flat || step === RESULT ? '' : 'Kéo để xoay khán đài.'
  // bước đã qua ghi luôn điều vừa chọn, để không phải quay lại mới nhớ
  const word = step === RESULT ? chosen(latest).option : undefined
  // bao nhiêu người thật sự đi sang khu khác trong các lượt đã chạy
  const moved = Math.round(Object.values(whole.shown?.areas ?? {}).reduce((n, r) => n + r.to_other, 0))
  const shut = shown?.request.blocked ?? []
  const jammed = wide ? Object.values(whole.hotspots ?? {}).some((all) => all.some((h) => h.dead)) : shown?.stats?.hotspots?.some((h) => h.dead)
  const verdict = whole.shown && wideVerdict(whole.shown, whole.areas).word
  // xem kết quả thì ghi đúng số lượt đã chạy, chưa chạy thì ghi mức đang chọn
  const ranText = (done?: number) => (done ? `${done} lượt` : draft.repeats > 1 ? `${draft.repeats} lượt` : 'Xem nhanh')
  const picked = wide ? ['Cả khán đài', whole.text, whole.option ? `${vi(whole.option.people)} người` : whole.crowd ? `${vi(totalOf(whole.crowd, whole.areas))} người` : '', ranText(whole.option && doneOf(whole.shown ?? whole.option)), verdict ?? ''] : [product.stand.name, situationText(draft), head?.total != null ? `${vi(head.total)} người` : '', ranText(step === RESULT ? shown?.stats?.count : undefined), word ? wordOf(word.verdict) : '']
  const limits = wide ? [...new Set(whole.areas.flatMap((a) => a.facts.limit ?? []))] : page?.facts.limit ? [page.facts.limit] : []
  const struckAt = wide ? placesOf(whole.option?.incident) : !incident ? [] : placesOf('stages' in incident ? { kind: 'several', items: incident.items } : incident)
  // các khu mốc khác nhau thì không vẽ chung một vạch được
  const marks = [...(limits.length === 1 ? [{ at: limits[0], text: `Mốc ${clock(limits[0])}` }] : []),
    ...struckAt.map((h) => ({ at: h.at, text: `${'kind' in h ? 'Cháy' : 'Vật rơi'} ${clock(h.at)}`, tone: 'bad' }))]
    .filter((m, i, all) => all.findIndex((o) => o.text === m.text) === i)
  // số camera giả lập: cộng dồn, báo mỗi step giây, nên hình cũng nhảy theo nhịp đó
  const eyes = step === RESULT ? run?.summary?.cameras : undefined
  const counts = eyes && Object.fromEntries(Object.entries(eyes.seen).map(([d, xs]) => [d, xs[Math.min(xs.length, Math.floor(now / eyes.step)) - 1] ?? 0]))
  const waitStage = <div className="stage tall"><p className="wait" role="status">Đang dựng 3D…</p></div>

  // cả khán đài chỉ có bản 3D; muốn nhìn như mặt bằng thì có góc Từ trên
  const plane = flat && !wide
  const left = !wide ? people?.length : spread && spread.reduce((n, p) => n + (p?.length ?? 0), 0)

  const { tour, film: filming } = useTierFilm({ player, end, option: whole.shown, run: wide && step === RESULT ? whole.run : undefined, left: left ?? 0, limit: limits.length ? Math.max(...limits) : undefined, ready })

  return <div className={['flow', filmed && 'playing', wide && 'wide'].filter(Boolean).join(' ')}>
    <ol className="steps" style={{ '--done': step / (STEPS.length - 1) } as React.CSSProperties}>{STEPS.map(([key, name], i) => {
      const inside = <><i>{i < step ? <Icon name="check" /> : i + 1}</i><span><b>{name}</b>{i < step && picked[i] && <small title={picked[i]}>{picked[i]}</small>}</span></>
      return <li key={key}>{i <= allowed
        ? <a href={`#/buoc/${key}`} aria-current={i === step ? 'step' : undefined} className={i < step ? 'past' : ''}>{inside}</a>
        : <span>{inside}</span>}</li>
    })}</ol>
    <section className="scene" aria-label="Khán đài">
      {(step === STAND || draft.wide) && !plane && product.stands.length > 1 && !tier && !noTier ? waitStage
        : (step === STAND || wide) && areas && !plane ? <Suspense fallback={waitStage}>
        <Tier3D areas={whole.areas} label={wide && step === RESULT ? 'Người thoát ra, cả khán đài' : `Các khu của ${product.venue}`}
          people={step === STAND || step === SITUATION ? nobody : step === RESULT ? spread ?? crowds : whole.crowd && !whole.crowd.heads ? crowds : nobody}
          picked={step === STAND ? wide ? -1 : whole.areas.findIndex((a) => a.id === wanted) : -1} onPick={step === STAND ? (i) => pickStand(whole.areas[i].id) : undefined}
          onDoor={step === SITUATION ? (i, d) => toggle(`${codeOf(whole.areas[i])}-${d}`) : undefined} onSpot={step === SITUATION ? whole.spot : undefined}
          shut={step === STAND ? undefined : step === RESULT ? whole.shut : draft.blocked} preview={step >= SITUATION && step <= RUN && isPlacing(draft) ? whole.placed : undefined}
          incidents={step === RESULT ? whole.incidents : undefined} now={now} hotspots={whole.hotspots} showSpots={step === RESULT && !!whole.run} tour={tour}
          shot={tool ? 'pitch' : SHOTS[step]} docked={filmed} fill={step === PEOPLE || step === RUN} quiet /></Suspense>
        : plane ? <div className="stage tall flat"><StandMap layout={scene} blocked={blocked} people={people}
          fallen={preview ? placesOf(preview).flatMap((h) => fallenArea(layout, h)) : struckNow.length ? struckNow.map((s) => s.area) : undefined} names={labelsOf(struckNow)}
          onToggleDoor={step === SITUATION ? toggle : undefined} onPick={placing.press} onDraw={placing.draw} label={label} /></div>
        : <Lazy3D className="tall" layout={scene} blocked={blocked} slope={facts.slope ?? 0} people={people} label={label} shot={tool ? 'pitch' : SHOTS[step]} docked={step === RESULT && !!run} fill={step === PEOPLE || step === RUN}
          incident={incident} preview={scenes} now={scenes ? Infinity : now} spots={step === RESULT ? shown?.stats?.hotspots?.filter((h) => h.dead) : undefined}
          onDoor={step === SITUATION ? toggle : undefined} onSpot={placing.press}
          cameras={counting && counts ? page?.cameras : undefined} counts={counting ? counts : undefined} watching={false} quiet={step === RESULT} />}
      <div className="over">
        {!wide && <div className="tabs" role="group" aria-label="Cách xem">
          <button type="button" aria-pressed={!flat} onClick={() => setFlat(false)}>3D</button>
          <button type="button" aria-pressed={flat} onClick={() => setFlat(true)}>Mặt bằng</button>
        </div>}
        {hint && <p className="hint" key={hint}>{hint}</p>}
        {wide && filmed && (whole.struck.length > 0 || (whole.shown?.shut.length ?? 0) > 0) && <div className="happening">
          {!whole.struck.length && <p><strong className="bad">Lối {whole.shown!.shut.map(doorText).join(', ')} bị chặn từ đầu.</strong> {moved ? `Người của lối đó ${whole.shown!.plan ? 'đi theo phiếu' : 'sang lối gần nhất'}, ${vi(moved)} người phải sang lối của khu bên.` : `Người của lối đó ${whole.shown!.plan ? 'đi theo phiếu' : 'sang lối gần nhất'} trong cùng khu.`}</p>}
          {whole.struck.map(({ inc, area }) => <div key={area.id}>{whole.struck.length > 1 && <h2>{titleOf(area)}</h2>}<LedState inc={inc} now={Math.min(now, end)} /></div>)}
          <Drawn scenes={whole.struck.flatMap(({ inc }) => scenesOf(inc, now)).filter((o) => o.area.length && now >= o.at)} now={now} /></div>}
        {!wide && step === RESULT && run && (incident || shut.length > 0) && <div className="happening">
          {!incident && <p><strong className="bad">Lối {shut.join(', ')} bị chặn từ đầu.</strong> {shown!.request.mode === 'plan' ? 'Người của lối đó đi theo phiếu phân luồng.' : 'Người của lối đó sang lối gần nhất.'}</p>}
          {incident && <LedState inc={incident} now={Math.min(now, end)} />}
          {!plane && <Drawn scenes={struckNow} now={now} counting={counting && !!counts} />}</div>}
      </div>
      {filmed && <div className="dock">
        <PlayerBar player={player} end={end} ready={ready} left={wide ? whole.left : leaving} marks={marks} />
        <div className="legend">
          {left != null && <strong className="left">{left ? `Còn ${vi(left)} người chưa ra` : lost ? 'Những người khác đã ra hết' : 'Mọi người đã ra hết'}</strong>}
          {lost > 0 && <strong className="bad">{vi(lost)} người {WORDS[mixOf(struck as Incident)].hit}</strong>}
          <span><i className="dot sit" />Còn ngồi</span><span><i className="dot move" />Đang đi</span><span><i className="dot wait" />Đứng chờ</span>
          {jammed && !plane && <span><b className="spot">1</b>Nghẽn lâu</span>}
          {!wide && counts && !plane && <label className="eyes"><input type="checkbox" checked={counting} onChange={() => setCounting(!counting)} />Camera mô phỏng đếm {vi(Object.values(counts).reduce((n, v) => n + v, 0))} người</label>}</div>
        {wide ? whole.shown && whole.run && <RunTag name={whole.shown.name} mode={wayName(whole.shown)} shown={whole.run.id} onPick={setFilm} film={filming}
          runs={whole.shown.runs.flatMap((r) => (r.status === 'done' ? [{ ...r, time: r.total_time! }] : []))} />
          : page && shown && run && <RunTag name={page.scenario.name} mode={MODES[shown.request.mode].name} shown={run.id} onPick={setFilm}
            runs={shown.runs.flatMap((r) => (r.summary ? [{ ...r, time: r.summary.total_time }] : []))} />}
      </div>}
    </section>
    <aside className="side" ref={panel}>
      <div className="content" key={step} data-way={step < trail[0] ? 'back' : 'next'}>
        <p className="where">Bước {step + 1} trong {STEPS.length}</p>
        {step === STAND && <StandStep product={product} tier={tier ?? undefined} waiting={!tier && !noTier && product.stands.length > 1} wanted={draft.wide ? WHOLE : wanted} onPick={pickStand} />}
        {wide && step === SITUATION && <WideSituation whole={whole} draft={draft} form="tinh-huong" tool={tool} onKind={setKind} onDoor={toggle} onNext={() => { if (whole.done) go(PEOPLE) }} onOpen={openWide} />}
        {wide && step === PEOPLE && <WidePeople whole={whole} draft={draft} onBusy={setFetching} onPick={(head) => change({ head, scenario: null })} />}
        {wide && step === RUN && <WideRun whole={whole} draft={draft} onRepeats={(repeats) => change({ repeats })} />}
        {wide && step === RESULT && (whole.option ? <WideResult whole={whole} onCancel={cancelWide} paper={paper} onSend={early} /> : !gone && <p className="wait" role="status">Đang tải kết quả…</p>)}
        {!wide && step === SITUATION && <SituationStep product={product} draft={draft} form="tinh-huong" onKind={setKind} onDoor={toggle}
          placing={placing} onItems={setItems} onNext={() => { if (filled(draft)) go(PEOPLE) }} past={(items ?? []).filter((s) => !s.stale && hasResult(s)).filter((s, i, all) => i === all.findIndex((x) => x.name === s.name && x.people === s.people))} onOpen={openRow} />}
        {!wide && step === PEOPLE && <PeopleStep product={product} heads={heads ?? []} loading={!heads && !noHeads} head={head} auto={!draft.head} intakes={intakes} onBusy={setFetching} onPick={(item) => {
          setTaken(item)
          change({ head: item.id, scenario: null })
        }} reload={reloadHeads} />}
        {!wide && step === RUN && head && <RunStep product={product} draft={draft} head={head} items={items ?? []} onRepeats={(repeats) => change({ repeats })} />}
        {!wide && step === RESULT && (page ? <ResultStep data={page} options={options} shown={shown} onShow={setMode} sheet={sheet} onSend={early} /> : <p className="wait" role="status">Đang tải kết quả…</p>)}
        {step === SITUATION && tool && dropped && <p className="note" role="status">Đã bỏ {dropped.items.length} chỗ {tool === 'fire' ? 'vật rơi' : 'cháy'}. <button type="button" className="link" onClick={() => {
          change({ items: [...dropped.items, ...draft.items], where: [...dropped.where, ...draft.where], scenario: null })
          setDropped(null)
        }}>Giữ cả hai</button></p>}
        {problem && <Trouble text={problem} retry={retry} />}
      </div>
      <div className="onto">
        {next.after && <p className="note" role="status">{next.after}</p>}
        <div>
          {step > STAND && step < RESULT && <a className="button" href={`#/buoc/${STEPS[step - 1][0]}`}><Icon name="back" />Quay lại</a>}
          {other && <button type="button" onClick={again}>Tình huống khác</button>}
          <button className="primary" type={next.form ? 'submit' : 'button'} form={next.form} disabled={next.off} aria-busy={busy || undefined} onClick={next.form ? undefined : next.act}>{next.text}{!busy && <Icon name={step === RUN || short || missing > 0 ? 'play' : step === RESULT && !other ? 'again' : 'next'} />}</button>
        </div>
        {!wide && step === RUN && known && hasResult(known) && <button type="button" className="link" disabled={busy} onClick={start}>Chạy thêm {modesOf(incidentOf(draft)).length * draft.repeats} lượt mới</button>}
      </div>
    </aside>
  </div>
}
