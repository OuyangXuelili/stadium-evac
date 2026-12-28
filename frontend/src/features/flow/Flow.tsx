/** Luồng chính: chọn khu, tình huống, số người, chạy, xem kết quả, trên cùng một khán đài.
 * Nhận: người dùng, bước đang mở. Trả: kịch bản đã chạy và hình người thoát ra. */
import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react'
import { call, chooseStand, isActive, mixOf, MODES, modesOf, placesOf, vi, WORDS } from '../../lib/api'
import type { Frames, Headcount, Intake, Me, Mode, Option, Place, Product, ScenarioPage, ScenarioRow, WholeTier } from '../../lib/api'
import { usePlacing } from '../../lib/placing'
import { Lazy3D } from '../../components/Lazy3D'
import { LedState } from '../incidents/Leds'
import { PlayerBar } from '../../components/Player'
import { StandMap } from '../../components/StandMap'
import { PeopleStep, ResultStep, RunStep, SituationStep, StandStep } from './Steps'
import { already, blank, incidentOf, filled, keep, recall, situationText } from './draft'
import type { Draft, Kind } from './draft'
import { launch } from './launch'
import { peopleAt } from '../../lib/motion'
import { chosen } from '../results/chosen'
import { usePlayer } from '../../lib/player'
import { hasResult, isUsable } from '../../lib/ready'
import { fallenArea, seated } from '../../lib/scale'
import { scenesOf } from '../../lib/hazard3d'
import { labelsOf, previewOf } from '../../lib/hazards'
import { useLoad } from '../../lib/useLoad'

const Tier3D = lazy(() => import('../../components/Tier3D'))

const STEPS = [['khu', 'Khu'], ['tinh-huong', 'Tình huống'], ['so-nguoi', 'Số người'], ['chay', 'Chạy'], ['ket-qua', 'Kết quả']] as const
const [STAND, SITUATION, PEOPLE, RUN, RESULT] = [0, 1, 2, 3, 4]
const go = (step: number) => { location.hash = `/buoc/${STEPS[step][0]}` }
const polling = (options: Option[]) => (options.some(isActive) ? 3000 : 0)

export function Flow({ me, step: asked }: { me: Me; step?: string }) {
  const { data: product, error, reload } = useLoad<Product>('/product')
  if (!product) return error ? <Problem text={error} retry={reload} /> : <p role="status">Đang tải…</p>
  return <Steps product={product} reloadProduct={reload} failed={error} me={me} asked={asked} />
}

/** Hỏng cái gì và sửa thế nào. */
function Problem({ text, retry }: { text: string; retry: () => void }) {
  const down = text.startsWith('Không kết nối được') || text.startsWith('Máy chủ chưa')
  return <div className="error" role="alert"><p>{text.replace(/[.]$/, '')}.{down && ' Kiểm cửa sổ tên API còn mở không, đã tắt thì mở lại bằng run.cmd.'}</p><button type="button" onClick={retry}>Thử lại</button></div>
}

/** Các khung hình của một lượt. Không đổi được nên tải một lần cho mỗi lượt. */
function useFrames(run?: string) {
  const [got, setGot] = useState<Record<string, Frames>>({})
  const [error, setError] = useState('')
  const have = !!run && run in got
  useEffect(() => {
    if (!run || have) return
    const abort = new AbortController()
    call<Frames>(`/runs/${run}/frames`, undefined, abort.signal).then((f) => {
      setGot((all) => ({ ...all, [run]: f }))
      setError('')
    }).catch((e: Error) => { if (!abort.signal.aborted) setError(e.message) })
    return () => abort.abort()
  }, [run, have])
  return { frames: run ? got[run] : undefined, error }
}

function Steps({ product, reloadProduct, failed, me, asked }: { product: Product; reloadProduct: () => void; failed: string; me: Me; asked?: string }) {
  const [saved, setSaved] = useState<Draft>(() => recall(me.member_id) ?? blank(product.stand.id))
  // khu vừa đổi mà máy chủ chưa trả mặt bằng mới thì wanted khác khu đang có
  const [wanted, setWanted] = useState(product.stand.id)
  const draft = saved.stand === product.stand.id ? saved : blank(product.stand.id)
  const change = (part: Partial<Draft>) => setSaved((s) => ({ ...(s.stand === product.stand.id ? s : blank(product.stand.id)), ...part }))
  useEffect(() => keep(me.member_id, saved), [me.member_id, saved])

  const { data: heads, error: noHeads, reload: reloadHeads } = useLoad<Headcount[]>('/headcounts')
  const { data: items, reload: reloadItems } = useLoad<ScenarioRow[]>('/scenarios')
  const { data: tier, error: noTier } = useLoad<WholeTier>('/product/tier')
  const { data: intakes } = useLoad<Intake[]>('/dot-nhan')
  // số vừa lấy chưa kịp có trong danh sách tải lại, giữ nó để không lùi về số khác
  const [taken, setTaken] = useState<Headcount>()
  const usable = [...(taken && draft.head === taken.id && !heads?.some((h) => h.id === taken.id) ? [taken] : []), ...heads ?? []].filter((h) => !h.stale)
  const head = usable.find((h) => h.id === draft.head) ?? usable.find((h) => h.source === 'api' && isUsable(h)) ?? usable.find(isUsable)

  // bước sau cần bước trước: thiếu gì thì dừng ở bước đó
  const allowed = draft.scenario ? RESULT : (draft.kind === 'shut' && !draft.blocked.length) || !filled(draft) ? SITUATION : head && isUsable(head) ? RUN : PEOPLE
  const step = Math.min(allowed, Math.max(0, STEPS.findIndex(([key]) => key === asked)))

  const { data: page, error: noPage, reload: reloadPage } = useLoad<ScenarioPage>(step === RESULT ? `/scenarios/${draft.scenario}` : null)
  const { data: found, error: noOptions, reload: reloadOptions } = useLoad<Option[]>(step === RESULT ? `/scenarios/${draft.scenario}/comparison` : null, polling)
  const options = found ?? []
  // chưa bấm chọn cách đi nào thì chiếu đúng cách đi mà kết luận đang nói tới
  const [mode, setMode] = useState<Mode | null>(null)
  const latest = page ? modesOf(page.scenario.incident).flatMap((m) => options.find((o) => o.request.mode === m && !o.request.priority && o.stats) ?? []) : []
  const shown = latest.find((o) => o.request.mode === mode) ?? chosen(latest).option
  const run = shown?.runs.find((r) => r.summary)
  const { frames, error: noFrames } = useFrames(run?.id)
  const end = Math.max(1, run?.summary?.total_time ?? 1)
  const player = usePlayer(end)
  const { now, setNow, setPlaying } = player
  const over = !!run?.summary && now >= run.summary.total_time - 0.05 && !run.summary.remaining
  // máy bỏ hẳn người bị chặn tại chỗ ra khỏi hình, nên phải đếm riêng, không thì trông như họ đã thoát
  const struck = step === RESULT ? run?.summary?.incident : null
  const lost = !struck ? 0 : 'stages' in struck ? struck.stages.reduce((n, s) => n + (now >= s.at ? s.hit ?? 0 : 0), 0) : now >= struck.at ? struck.hit : 0
  // chưa có lượt nào để chiếu thì khán giả vẫn ngồi đúng ghế của mình
  const waiting = useMemo(() => page && seated(page.layout), [page])
  const people = step !== RESULT ? undefined : !run || !frames ? waiting : over ? [] : peopleAt(frames, now)
  // mở kết quả của kịch bản nào lần đầu thì chiếu luôn, vì người dùng vừa bấm để xem
  const played = useRef('')
  const ready = !!frames && step === RESULT
  useEffect(() => {
    if (!ready || !draft.scenario || played.current === draft.scenario) return
    played.current = draft.scenario
    setNow(0)
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches) setPlaying(true)
  }, [ready, draft.scenario, setNow, setPlaying])
  useEffect(() => { if (step !== RESULT) setPlaying(false) }, [step, setPlaying])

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
  const [busy, setBusy] = useState(false)
  const [fetching, setFetching] = useState(false)
  const [error, setError] = useState('')
  const { layout, facts } = product
  const exits = Object.keys(layout.exits)

  function pickStand(id: string) {
    if (id === wanted) return
    setWanted(id)
    chooseStand(id)
    reloadProduct()
    reloadHeads()
    reloadItems()
  }
  function setKind(kind: Kind) {
    change({ kind, scenario: null, blocked: kind === 'open' ? [] : draft.blocked })
  }
  function toggle(door: string) {
    const next = draft.blocked.includes(door) ? draft.blocked.filter((d) => d !== door) : [...draft.blocked, door].sort()
    if (next.length < exits.length) change({ blocked: next, scenario: null, kind: draft.kind === 'open' ? 'shut' : draft.kind })
  }
  const tool = step === SITUATION && (draft.kind === 'fire' || draft.kind === 'fallen') ? draft.kind : null
  const setItems = (items: Place[]) => change({ items, scenario: null })
  const placing = usePlacing(layout, draft.items, tool, setItems)
  const known = head && isUsable(head) ? already(draft, head, items ?? []) : undefined
  async function start() {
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
  }
  function open(id: string) {
    change({ scenario: id })
    go(RESULT)
  }

  const areas = tier && tier.areas.length > 1 ? tier.areas : null
  const nobody = useMemo(() => areas?.map(() => undefined) ?? [], [areas])
  const preview = useMemo(() => (step >= SITUATION && step <= RUN ? incidentOf(draft) : null), [step, draft])
  const scenes = useMemo(() => (preview ? previewOf(layout, placesOf(preview)) : undefined), [layout, preview])
  const incident = step === RESULT ? run?.summary?.incident ?? undefined : undefined
  const struckNow = scenes ?? scenesOf(incident, now).filter((s) => s.area.length && now >= s.at)
  const scene = step === RESULT && page ? page.layout : layout
  const blocked = step === STAND ? [] : step === RESULT && page ? page.scenario.blocked : draft.blocked
  const label = step === RESULT ? `Người thoát ra, ${shown ? MODES[shown.request.mode].name.toLowerCase() : 'đang chờ kết quả'}` : `Khán đài ${product.stand.name}`

  // after: bấm xong thì chuyện gì xảy ra, hoặc còn thiếu gì mới bấm được
  const next: { text: string; after?: string; off: boolean; form?: string; act: () => void } = [
    { text: wanted !== product.stand.id ? 'Đang mở khu…' : 'Tiếp: chọn tình huống', off: wanted !== product.stand.id, act: () => go(SITUATION) },
    { text: 'Tiếp: số người', off: (draft.kind === 'shut' && !draft.blocked.length) || (!!tool && !draft.items.length),
      after: draft.kind === 'shut' && !draft.blocked.length ? 'Bấm vào ít nhất một lối ra cần chặn thì mới đi tiếp được.' : tool && !draft.items.length ? `Bấm lên khán đài để đặt ít nhất một ${tool === 'fire' ? 'vùng cháy' : 'chỗ vật rơi'}.` : !filled(draft) ? 'Còn ô số chưa điền.'
        : `Đang chọn: ${situationText(draft).toLowerCase()}.${draft.blocked.length === exits.length - 1 ? ' Phải chừa một lối mở nên không chặn thêm được.' : ''}`, form: 'tinh-huong', act: () => {} },
    { text: 'Tiếp: xem lại rồi chạy', after: fetching ? 'Đang lấy số người, xong thì đi tiếp được.' : !head ? 'Chọn số người trước thì mới đi tiếp được.' : !isUsable(head) ? 'Vé và camera đang lệch. Chọn tin số nào rồi bấm Chốt số người.' : 'Chưa chạy gì cả, bước sau cho xem lại trước.', off: fetching || !head || !isUsable(head), act: () => go(RUN) },
    !items ? { text: 'Đang tải…', after: 'Đang xem tình huống này đã chạy lần nào chưa.', off: true, act: () => {} }
      : known ? { text: hasResult(known) ? 'Mở kết quả' : 'Theo dõi lượt đang chạy', after: 'Có kết quả thì hình khán giả thoát ra tự chiếu.', off: false, act: () => open(known.id) } : { text: busy ? 'Đang gửi…' : 'Chạy mô phỏng', after: 'Lần chạy đầu tiên xong thì hình khán giả thoát ra tự chiếu ở đây.', off: busy, act: start },
    { text: 'Thử tình huống khác', after: 'Giữ nguyên khu và số người, kết quả này vẫn được lưu.', off: false, act: () => {
      change({ scenario: null })
      setMode(null)
      reloadItems()
      go(SITUATION)
    } },
  ][step]
  const problem = error || failed || noHeads || (step === RESULT ? noPage || noOptions || noFrames : '')

  return <div className="flow">
    <ol className="steps">{STEPS.map(([key, name], i) => <li key={key}>{i <= allowed
      ? <a href={`#/buoc/${key}`} aria-current={i === step ? 'step' : undefined} className={i < step ? 'past' : ''}>{name}</a>
      : <span>{name}</span>}</li>)}</ol>
    <div className={step === SITUATION ? 'scene pinned' : 'scene'}>
      {step === STAND && !flat && product.stands.length > 1 && !tier && !noTier ? <div className="stage tall"><p className="wait" role="status">Đang dựng 3D…</p></div>
        : step === STAND && areas && !flat ? <Suspense fallback={<div className="stage tall"><p className="wait" role="status">Đang dựng 3D…</p></div>}>
        <Tier3D areas={areas} people={nobody} showBays={false} showSpots={false} showCameras={false} label={`Các khu của ${product.venue}`}
          picked={areas.findIndex((a) => a.id === wanted)} onPick={(i) => pickStand(areas[i].id)} /></Suspense>
        : flat ? <div className="stage tall flat"><StandMap layout={scene} blocked={blocked} people={people} plan={step === STAND ? layout.usual : undefined}
          fallen={preview ? placesOf(preview).flatMap((h) => fallenArea(layout, h)) : struckNow.length ? struckNow.map((s) => s.area) : undefined} names={labelsOf(struckNow)}
          onToggleDoor={step === SITUATION ? toggle : undefined} onPick={placing.press} onDraw={placing.draw} label={label} /></div>
        : <Lazy3D className="tall" layout={scene} blocked={blocked} slope={facts.slope ?? 0} people={people} label={label}
          plan={step === STAND ? layout.usual : undefined} incident={incident} preview={scenes} now={scenes ? Infinity : now} spots={step === RESULT ? shown?.stats?.hotspots?.filter((h) => h.dead) : undefined}
          onDoor={step === SITUATION ? toggle : undefined} onSpot={placing.press} />}
      <div className="under">
        {step === RESULT && run ? <>
          <PlayerBar player={player} end={end} ready={ready} />
          <p className="legend"><span><i className="dot sit" />Còn ngồi</span><span><i className="dot move" />Đang đi</span><span><i className="dot wait" />Đứng chờ</span><span><i className="dot seat" />Ghế trống</span>
            {people && <span className="left">{people.length ? `Còn ${vi(people.length)} người chưa ra` : lost ? 'Những người khác đã ra hết' : 'Mọi người đã ra hết'}</span>}
            {lost > 0 && <span className="bad">{vi(lost)} người {WORDS[mixOf(struck)].hit}</span>}</p>
          {incident && <LedState inc={incident} now={Math.min(now, end)} />}
        </> : <p className="note">{tool ? `Bấm để đặt thêm, bấm lại vào chỗ đã đặt để bỏ.${flat ? ' Kéo để tự vẽ cỡ vừa ý.' : ' Muốn tự vẽ cỡ thì chuyển sang Mặt bằng.'}` : step === SITUATION ? `${flat ? 'Bấm' : 'Kéo để xoay, bấm'} vào lối ra để chặn.` : flat ? '' : 'Kéo để xoay, bấm + và − để phóng to thu nhỏ.'}</p>}
        <div className="tabs" role="group" aria-label="Cách xem">
          <button type="button" aria-pressed={!flat} onClick={() => setFlat(false)}>3D</button>
          <button type="button" aria-pressed={flat} onClick={() => setFlat(true)}>Mặt bằng</button>
        </div>
      </div>
    </div>
    <div className="side" ref={panel}>
      <div className="content" key={step}>
        <p className="where">Bước {step + 1} trong {STEPS.length}</p>
        {step === STAND && <StandStep product={product} tier={tier} wanted={wanted} onPick={pickStand} />}
        {step === SITUATION && <SituationStep product={product} draft={draft} form="tinh-huong" onKind={setKind} onDoor={toggle}
          placing={placing} onItems={setItems} onNext={() => { if (filled(draft)) go(PEOPLE) }} />}
        {step === PEOPLE && <PeopleStep product={product} heads={heads ?? []} loading={!heads && !noHeads} head={head} auto={!draft.head} intakes={intakes} onBusy={setFetching} onPick={(item) => {
          setTaken(item)
          change({ head: item.id, scenario: null })
        }} reload={reloadHeads} />}
        {step === RUN && head && <RunStep product={product} draft={draft} head={head} items={items ?? []} onRepeats={(repeats) => change({ repeats })} />}
        {step === RESULT && (page ? <ResultStep data={page} options={options} shown={shown} onShow={setMode} onMore={busy || !head ? undefined : more} /> : <p role="status">Đang tải kết quả…</p>)}
        {problem && <Problem text={problem} retry={retry} />}
      </div>
      <div className="onto">
        <button className="primary" type={next.form ? 'submit' : 'button'} form={next.form} disabled={next.off} onClick={next.form ? undefined : next.act}>{next.text}</button>
        {next.after && <p className="note" role="status">{next.after}</p>}
        {step === RUN && known && hasResult(known) && <button type="button" className="link" disabled={busy} onClick={start}>Chạy thêm {modesOf(incidentOf(draft)).length * draft.repeats} lượt mới</button>}
        {step > STAND && step < RESULT && <a href={`#/buoc/${STEPS[step - 1][0]}`}>Quay lại</a>}
      </div>
    </div>
  </div>
}
