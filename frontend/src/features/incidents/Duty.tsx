/** Màn của người trực khi có vật rơi thật: chỉ chỗ, xem đèn sẽ đổi ra sao, xác nhận.
 * Nhận: khu đang trực, lượt mô phỏng làm nền. Trả: lệnh đổi hướng đèn đã được người trực xác nhận. */
import { useEffect, useMemo, useRef, useState } from 'react'
import { call, chooseStand, clock, hour, vi } from '../../lib/api'
import type { Fallen, Frames, Incident, Lamp, Me, Option, Order, Product, ScenarioPage, ScenarioRow } from '../../lib/api'
import { Icon } from '../../components/Icon'
import { FallenFields } from './Leds'
import { Lazy3D } from '../../components/Lazy3D'
import { Title } from '../flow/Steps'
import { Trouble } from '../../components/Trouble'
import { fallenArea } from '../../lib/scale'
import { levelsOf, press } from '../../lib/hazards'
import { peopleAt } from '../../lib/motion'
import { hasResult } from '../../lib/ready'
import { useFrames } from '../../lib/useFrames'
import { useLoad } from '../../lib/useLoad'

/** Đã báo sơ tán được bao lâu, khi chưa có camera nào gửi giờ. */
const SINCE = [[1, 'Vừa báo'], [30, '30 giây'], [60, '1 phút'], [120, '2 phút']] as const
type Reading = { at: number; out: Record<string, number>; age: number } | null

/** Đèn nào đổi sang đâu, gộp theo lối bậc. */
function turnsOf(leds: Lamp[]) {
  const groups = new Map<string, { aisle: Lamp['aisle']; to: Lamp['to']; side: Lamp['side']; count: number }>()
  for (const l of leds.filter((l) => String(l.to) !== String(l.aisle))) {
    const key = [l.aisle, l.to, l.side].join('|')
    const one = groups.get(key) ?? { aisle: l.aisle, to: l.to, side: l.side, count: 0 }
    groups.set(key, { ...one, count: one.count + 1 })
  }
  return [...groups.values()]
}

const SIDES = { trai: ', mép trái', phai: ', mép phải', ham: ', cửa hầm' }
const Turn = ({ aisle, to, side, count }: ReturnType<typeof turnsOf>[number]) =>
  <li><b>{count}</b><span>đèn ở lối bậc {aisle}{SIDES[side]}<strong><Icon name="next" />chỉ sang lối {to}</strong></span></li>

export function Duty({ me }: { me: Me }) {
  const { data: product, error, reload } = useLoad<Product>('/product')
  const { data: items, error: noItems, reload: again } = useLoad<ScenarioRow[]>('/scenarios')
  if (me.role !== 'engineer') return <p className="lone">Tài khoản này không phát lệnh đổi đèn được. Đăng nhập bằng tài khoản Điều phối sơ tán.</p>
  if (!product || !items) return <div className="flow loading">{error || noItems ? <Trouble text={error || noItems} retry={() => { reload(); again() }} page /> : <p className="wait" role="status">Đang tải…</p>}</div>
  return <Desk key={product.stand.id} product={product} items={items} />
}

function Desk({ product, items }: { product: Product; items: ScenarioRow[] }) {
  const { layout, facts } = product
  // làm nền: lượt mở hết lối, đông người nhất, vì chưa biết hôm nay ai ngồi đâu thì tính cho lúc đông nhất
  const base = items.filter((s) => !s.stale && hasResult(s) && !s.incident && !s.narrowed.length && !s.blocked.length).sort((a, b) => b.people - a.people)[0]
  const { data: page } = useLoad<ScenarioPage>(base ? `/scenarios/${base.id}` : null)
  const { data: options, error: noOptions } = useLoad<Option[]>(base ? `/scenarios/${base.id}/comparison` : null)
  const { data: reading } = useLoad<Reading>(base ? `/scenarios/${base.id}/live` : null, () => 3000)
  const run = options?.find((o) => o.request.mode === 'nearest')?.runs.find((r) => r.summary)
  const { frames, error: noFrames } = useFrames<Frames>(run?.id)
  const [since, setSince] = useState<number>(1)
  const live = reading && reading.age < 30 ? reading : null
  const [place, setPlace] = useState<Omit<Fallen, 'at'> | null>(null)
  const [order, setOrder] = useState<Order & { sent?: number } | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const rows = levelsOf(layout).length
  // giờ của lệnh giữ nguyên từ lúc tính, để hình không trôi khỏi lúc người trực đang xem
  const at = order?.at ?? Math.round(live?.at ?? since)
  const people = useMemo(() => frames && peopleAt(frames, at), [frames, at])
  const incident = useMemo((): Incident | undefined => (order ? { ...order, led: true, lit: order.status === 'confirmed' ? order.at : null } as Incident
    : place ? { ...place, at, area: fallenArea(layout, place)[0], leds: [], lit: null, led: false, power: null } as Incident : undefined), [order, place, at, layout])
  const turn = useRef(0)
  async function propose(next: Omit<Fallen, 'at'>, moment = Math.round(live?.at ?? since)) {
    setPlace(next)
    setOrder(null)
    setError('')
    if (!run) return
    setBusy(true)
    const mine = ++turn.current
    try {
      const made = await call<Order>(`/scenarios/${base.id}/leds`, { aisle: next.aisle, row_from: next.row_from, row_to: next.row_to, side: next.side ?? '', run_id: run.id, at: moment })
      // bấm chỗ khác trong lúc đang tính thì bỏ kết quả cũ
      if (mine === turn.current) setOrder(made)
    } catch (e) { if (mine === turn.current) setError((e as Error).message) }
    if (mine === turn.current) setBusy(false)
  }
  async function confirm() {
    setBusy(true)
    setError('')
    try { setOrder({ ...await call<Order & { sent?: number }>(`/scenarios/${base.id}/leds/confirm`, {}) }) } catch (e) { setError((e as Error).message) }
    setBusy(false)
  }
  // bấm trước khi lượt mô phỏng tải xong thì chờ có là tính ngay, không để người trực phải bấm lại
  useEffect(() => {
    if (!run || !place || order || busy || error) return
    const id = setTimeout(() => propose(place))
    return () => clearTimeout(id)
    // chỉ khi vừa có lượt để tính
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [run?.id])
  const reset = () => {
    turn.current++
    setPlace(null)
    setOrder(null)
    setError('')
    setBusy(false)
  }
  const pick = (x: number, y: number) => {
    const [found] = press(layout, [], 'fallen', x, y).items
    if (found && 'aisle' in found) propose({ aisle: found.aisle, row_from: found.row_from, row_to: found.row_to, side: '' })
  }
  const pickAisle = (aisle: number) => propose({ aisle, row_from: Math.ceil(rows / 2) - 1, row_to: Math.min(rows, Math.ceil(rows / 2) + 1), side: '' })
  const panel = useRef<HTMLDivElement>(null)
  const stage = order?.status === 'confirmed' ? 2 : place ? 1 : 0
  useEffect(() => { if (stage) panel.current?.querySelector('h1')?.focus() }, [stage])
  const turns = order ? turnsOf(order.leds) : []
  const turned = turns.reduce((n, t) => n + t.count, 0)
  const able = layout.tunnels && !!base
  const problem = error || noOptions || noFrames
  return <div className="flow duty">
    <section className="scene" aria-label="Khán đài">
      <Lazy3D className="tall" layout={layout} blocked={[]} slope={facts.slope ?? 0} people={people} label={`Khán đài ${product.stand.name}`} shot="pitch" incident={incident} now={at}
        cameras={page?.cameras} counts={live?.out} watching={false} onSpot={able && stage < 2 ? pick : undefined} quiet />
      <div className="over">{stage === 0 && able && <p className="hint">Bấm lên lối bậc đang bị chặn.</p>}</div>
    </section>
    <aside className="side" ref={panel}>
      <div className="content" key={stage}>
        <p className="where">Trực vận hành, {product.stand.name}</p>
        {!able ? <><Title text={!layout.tunnels ? 'Khu này không có hầm hay cầu thang riêng cho từng lối bậc nên chưa tính hướng đèn được.' : 'Cần ít nhất một lượt mô phỏng mở hết lối để biết khán giả đang ở đâu mà chỉ đường.'}>Chưa dùng được ở {product.stand.name}</Title>
          {layout.tunnels && <a className="button primary" href="#/buoc/khu">Chạy lượt đầu tiên</a>}</>
          : stage === 0 ? <><Title text="Bấm vào chỗ đó trên hình, máy tính ngay đèn nào nên chỉ sang lối khác. Đèn chưa đổi cho tới khi bạn xác nhận.">Vật rơi ở đâu?</Title>
            <div className="doors" role="group" aria-label="Hoặc chọn lối bậc"><span className="note">Hoặc chọn lối bậc</span>{layout.aisles.map((_, i) => <button key={i} type="button" onClick={() => pickAisle(i + 1)}>Lối bậc {i + 1}</button>)}</div>
            {live ? <p className="note">Theo camera, đã báo sơ tán được {clock(live.at)}.</p>
              : <fieldset className="since"><legend>Đã báo sơ tán được bao lâu?</legend><div className="tabs">{SINCE.map(([s, name]) => <button key={s} type="button" aria-pressed={since === s} onClick={() => setSince(s)}>{name}</button>)}</div>
                <small>Chưa có camera nào gửi giờ nên phải chọn. Máy lấy chỗ khán giả đang đứng theo lượt mô phỏng ở lúc đó.</small></fieldset>}</>
          : stage === 1 ? <><Title text={busy || (!run && !noOptions) ? 'Đang tính hướng đèn…' : `Lối bậc ${place!.aisle}, hàng ${place!.row_from} đến ${place!.row_to}, ${clock(at)} sau khi báo sơ tán.`}>{busy || !order ? `Lối bậc ${place!.aisle} bị chặn` : turned ? `Đổi hướng ${turned} đèn?` : 'Không cần đổi đèn nào'}</Title>
            {order && turned > 0 && <ul className="turns">{turns.map((t) => <Turn key={[t.aisle, t.to, t.side].join()} {...t} />)}</ul>}
            {order && !turned && <p>Khán giả ở phía trên chỗ chặn vẫn có đường xuống, nên giữ nguyên hướng đèn là nhanh nhất.</p>}
            {order && <p className="note">Tính cho {vi(order.people)} người còn trong khu, theo lượt mô phỏng {base.name.toLowerCase()}.</p>}
            <details><summary>Chỉnh lại hàng bị chặn</summary><FallenFields value={place!} layout={layout} rows={rows} onChange={(v) => propose(v)} /></details></>
          : <><Title text={`Lối bậc ${order!.aisle}, ${turned ? `${turned} đèn chỉ sang lối khác` : 'mọi đèn giữ nguyên hướng'}. Bạn xác nhận lúc ${order!.sent ? hour(order!.sent) : 'vừa xong'}.`}><span className="verdict good"><i><Icon name="check" /></i>Đã xác nhận lệnh</span></Title>
            {turned > 0 && <ul className="turns">{turns.map((t) => <Turn key={[t.aisle, t.to, t.side].join()} {...t} />)}</ul>}
            <p className="note">Bản này chưa nối đèn thật. Lệnh nằm chờ sẵn cho bộ điều khiển đèn đọc.</p></>}
        {problem && <div className="error box" role="alert"><p>{problem.replace(/[.]$/, '')}.</p>{place && !order && <button type="button" onClick={() => propose(place)}>Tính lại</button>}</div>}
      </div>
      <div className="onto">
        {stage === 1 && <p className="note" role="status">{order ? 'Bấm xác nhận thì đèn mới đổi.' : ''}</p>}
        <div>
          {stage === 0 && product.stands.length > 1 && <label className="pick stand"><span>Đang trực</span><select value={product.stand.id} onChange={(e) => chooseStand(e.target.value)}>{product.stands.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>}
          {stage === 1 && <><button type="button" onClick={reset}>Chọn lại chỗ</button><button type="button" className="primary" disabled={busy || !order} onClick={confirm}>{turned || !order ? 'Xác nhận, đổi đèn' : 'Xác nhận, giữ nguyên'}</button></>}
          {stage === 2 && <button type="button" className="primary" onClick={reset}>Báo chỗ khác</button>}
        </div>
      </div>
    </aside>
  </div>
}
