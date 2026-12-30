/** Trang danh sách kịch bản và ô tạo kịch bản mới.
 * Nhận: các kịch bản, các lần chốt số người. Trả: kịch bản mới, bảng so với mốc. */
import { useState } from 'react'
import { blockedText, call, clock, fallenText, hazardOf, isFire, MODES, modesOf, narrowText, placesOf, tone, verdictText, vi } from '../../lib/api'
import type { Headcount, Me, Narrowed, Place, Product, ScenarioPage, ScenarioRow } from '../../lib/api'
import { Icon } from '../../components/Icon'
import { Next, RoleNote, StandPicker } from '../../components/Guide'
import { HazardList, ToolPicker } from '../incidents/Hazards'
import { usePlacing } from '../../lib/placing'
import { StandMap } from '../../components/StandMap'
import { TimeBar } from '../../components/TimeBar'
import { placesText } from '../flow/draft'
import { fitting, labelsOf, previewOf } from '../../lib/hazards'
import type { Tool } from '../../lib/hazards'
import { barEnd, fallenArea } from '../../lib/scale'
import { Form } from '../../lib/Load'
import { hasResult, isUsable } from '../../lib/ready'

const describe = (s: ScenarioRow) => `${blockedText(s.blocked)}${narrowText(s.narrowed)}${fallenText(s.incident)}${s.stale ? '. Mặt bằng cũ' : ''}`

/** Kịch bản chưa có lượt nào xong thì đang ở đâu. */
function waiting(s: ScenarioRow) {
  const [o] = Object.values(s.results)
  return !o ? 'Chưa chạy' : o.verdict.state === 'running' ? 'Đang chạy, chưa xong lượt nào' : verdictText(o.verdict, o.stats)
}

/** Bảng kết quả: mỗi kịch bản hai thanh thời gian, cùng thang, có vạch mốc. */
export function Board({ items, limit }: { items: ScenarioRow[]; limit?: number }) {
  const end = barEnd(items.flatMap((s) => Object.values(s.results)), limit)
  return <div className="board">
    {limit && <p className="note">Vạch đứng là mốc {clock(limit)}. Thanh màu là khoảng từ lượt nhanh nhất đến lượt lâu nhất, qua khỏi vạch là chậm hơn mốc.</p>}
    {items.map((s) => <a key={s.id} href={`#/kich-ban/${s.id}`} className="scenario">
      <span className="name"><strong>{s.name}</strong><small>{vi(s.people)} người. {describe(s)}</small></span>
      <span className="lanes">{modesOf(s.incident).map((m) => {
        const o = s.results[m]
        return <span key={m} className="lane"><span>{MODES[m].name}</span><TimeBar outcome={o} limit={limit} end={end} />
          <small className={o && tone(o.verdict)}>{o ? verdictText(o.verdict, o.stats) : 'Chưa chạy'}</small></span>
      })}</span>
    </a>)}
  </div>
}

/** Danh sách kịch bản, cái đã có kết quả đứng trước. */
export function Scenarios({ items, heads, product, me, making, from }: { items: ScenarioRow[]; heads: Headcount[]; product: Product; me: Me; making: boolean; from?: ScenarioPage }) {
  const engineer = me.role === 'engineer'
  const usable = heads.filter(isUsable)
  if (making && engineer && usable.length) return <Create heads={usable} product={product} from={from} />
  const done = items.filter(hasResult)
  const rest = items.filter((s) => !hasResult(s))
  return <>
    <div className="head">
      <h1>Kịch bản<small>Mỗi kịch bản là một tình huống: bao nhiêu người ngồi, lối nào bị chặn, có cháy hay không. Bấm vào một kịch bản để chạy hoặc xem lại.</small></h1>
      <StandPicker product={product} />
      {engineer && usable.length > 0 && <a className="button primary" href="#/buoc/tinh-huong">Tạo kịch bản</a>}
    </div>
    <RoleNote me={me} />
    {engineer && usable.length > 0 && <p><a href="#/kich-ban/tao">Tạo kịch bản có cửa chỉ mở một phần</a></p>}
    {engineer && !usable.length && <Next text="Chưa có số khán giả dùng được cho khu này, nên chưa tạo được kịch bản." href="#/buoc/khu" button="Bắt đầu mô phỏng" />}
    {done.length > 0 && <><h2>Đã có kết quả</h2><Board items={done} limit={product.facts.limit} /></>}
    {rest.length > 0 && <><h2>Chưa có kết quả</h2><ul className="waiting">{rest.map((s) => <li key={s.id}>
      <a href={`#/kich-ban/${s.id}`}><strong>{s.name}</strong><small>{vi(s.people)} người. {describe(s)}</small></a>
      <span className="note">{waiting(s)}</span></li>)}</ul></>}
    {!items.length && !from && <p className="note">Khu này chưa có kịch bản nào.</p>}
  </>
}

/** Phần của kịch bản cũ còn dùng được trên mặt bằng đang có, và những thứ phải bỏ vì mặt bằng hoặc số khán giả đã đổi. */
function carried(from: ScenarioPage | undefined, heads: Headcount[], { layout }: Product) {
  if (!from) return { head: heads[0]?.id ?? '', blocked: [], items: [], narrowed: null, lost: [] }
  const { scenario, headcount } = from
  const known = (door: string) => door in layout.exits
  const [doors, partly] = [scenario.blocked.filter(known), (scenario.narrowed ?? []).filter((n) => known(n.door))]
  const blocked = doors.length < Object.keys(layout.exits).length ? doors : []
  const places = placesOf(scenario.incident)
  const items = layout.tunnels ? places.filter((h) => fitting(layout, h)) : []
  const same = heads.some((h) => h.id === headcount?.id)
  const lost = [!same && 'số khán giả', blocked.length < scenario.blocked.length && 'lối bị chặn', items.length < places.length && 'chỗ cháy hoặc vật rơi',
    partly.length < (scenario.narrowed ?? []).length && 'cửa mở một phần'].filter((t) => typeof t === 'string')
  return { head: same ? headcount!.id : heads[0]?.id ?? '', blocked, items, narrowed: partly[0] ?? null, lost }
}

/** Màn tạo kịch bản. heads: các lần chốt còn dùng được, mới nhất trước. from: kịch bản lấy làm gốc để sửa. */
function Create({ heads: usable, product, from }: { heads: Headcount[]; product: Product; from?: ScenarioPage }) {
  const [start] = useState(() => carried(from, usable, product))
  const [head, setHead] = useState(start.head)
  const [blocked, setBlocked] = useState<string[]>(start.blocked)
  const [name, setName] = useState<string | null>(null)
  const [items, setItems] = useState<Place[]>(start.items)
  const [tool, setTool] = useState<Tool | null>(null)
  const placing = usePlacing(product.layout, items, tool, setItems)
  const [narrowed, setNarrowed] = useState<Narrowed | null>(start.narrowed)
  const exits = Object.keys(product.layout.exits)
  const wide = (door: string) => {
    const xs = product.layout.exits[door].map((p) => p[0])
    return Math.max(...xs) - Math.min(...xs)
  }
  const partly = narrowed && !blocked.includes(narrowed.door) ? narrowed : null
  const auto = [usable.find((h) => h.id === head)?.name, blockedText(blocked).toLowerCase(), partly && `cửa ${partly.door} mở một phần`, items.length > 0 && placesText(items).toLowerCase()].filter(Boolean).join(', ').slice(0, 120)
  const toggle = (door: string) => {
    const next = blocked.includes(door) ? blocked.filter((d) => d !== door) : [...blocked, door].sort()
    if (next.length < exits.length) setBlocked(next)
  }
  return <>
    <a className="up" href="#/kich-ban"><Icon name="back" />Mọi kịch bản</a>
    <h1>{from ? 'Sửa thành kịch bản mới' : 'Tạo kịch bản'}<small>{product.stand.name}. {from ? `Lấy từ "${from.scenario.name}". Kịch bản cũ và kết quả của nó giữ nguyên.` : 'Chọn tình huống muốn thử, màn sau sẽ chạy mô phỏng.'}</small></h1>
    {start.lost.length > 0 && <p className="bad" role="status">Không còn khớp với mặt bằng hoặc danh sách khán giả hiện tại nên phải chọn lại: {start.lost.join(', ')}.</p>}
    <section className="panel">
      <div className="split">
        <div>
          <p>{tool ? `Bấm lên khán đài để đặt ${tool === 'fire' ? 'vùng cháy' : 'chỗ vật rơi'}, kéo để tự vẽ cỡ, bấm lại vào chỗ đã đặt để bỏ. Bấm vào lối ra để chặn.` : 'Bấm vào lối ra trên hình để chặn hoặc mở lại. Phải còn ít nhất một lối mở.'}</p>
          <StandMap layout={product.layout} blocked={blocked} fallen={items.flatMap((h) => fallenArea(product.layout, h))} names={labelsOf(previewOf(product.layout, items))} onToggleDoor={toggle}
            onPick={placing.press} onDraw={placing.draw} label="Chọn lối ra bị chặn" />
        </div>
        <Form className="stack" button="Tạo kịch bản" save={async () => {
          const made = await call<{ id: string }>(`/stand-versions/${product.version_id}/scenarios`, { name: name ?? auto, blocked, headcount_id: head, incident: hazardOf(items), narrowed: partly ? [partly] : [] })
          location.hash = '/kich-ban/' + made.id
        }}>
          <label><span>Ai ngồi ở khu này</span><select value={head} onChange={(e) => setHead(e.target.value)}>
            {usable.map((h) => <option key={h.id} value={h.id}>{h.name}, {vi(h.total!)} người</option>)}</select></label>
          <fieldset><legend>Lối ra nào bị chặn</legend>
            <div className="doors">{exits.map((d) => <button key={d} type="button" aria-pressed={blocked.includes(d)}
              onClick={() => toggle(d)}>Lối {d}: {blocked.includes(d) ? 'chặn' : 'mở'}</button>)}</div>
            {blocked.length === exits.length - 1 && exits.length > 1 && <p className="note">Lối còn lại phải mở, nên không chặn thêm được.</p>}
          </fieldset>
          <fieldset><legend>Có cháy hoặc vật rơi không</legend>
            {!product.layout.tunnels ? <p className="note">Cháy và vật rơi chỉ thử được ở khán đài mà mỗi lối bậc có hầm hoặc cầu thang riêng.</p> : <>
              <ToolPicker tool={tool} onTool={setTool} />
              <HazardList layout={product.layout} items={items} placing={placing} tool={tool} onItems={setItems} />
              {items.some((h) => !isFire(h)) && <p className="note">Có vật rơi nên khi chạy, trang so hai cách: có LED và không có LED.</p>}</>}
          </fieldset>
          <details open={!!partly || undefined}><summary>Cửa chỉ mở một phần</summary>
            <label><span>Cửa nào</span><select value={partly?.door ?? ''} onChange={(e) => setNarrowed(e.target.value ? { door: e.target.value, width: Math.max(0.8, Math.floor(wide(e.target.value) * 50) / 100), side: 'trai' } : null)}>
              <option value="">Không có</option>{exits.filter((d) => !blocked.includes(d)).map((d) => <option key={d} value={d}>Lối {d}, rộng {vi(wide(d), 2)} m</option>)}</select></label>
            {partly && <div className="doors">
              <label>còn mở (m) <input type="number" min={0.8} max={Math.floor(wide(partly.door) * 100 - 1) / 100} step={0.01} required value={partly.width || ''} onChange={(e) => setNarrowed({ ...partly, width: e.target.valueAsNumber || 0 })} /></label>
              <label>phía mở <select value={partly.side} onChange={(e) => setNarrowed({ ...partly, side: e.target.value as Narrowed['side'] })}><option value="trai">trái</option><option value="phai">phải</option></select></label>
            </div>}
          </details>
          <label><span>Tên kịch bản, tự đặt theo lựa chọn ở trên</span><input type="text" required maxLength={120} value={name ?? auto} onChange={(e) => setName(e.target.value)} /></label>
        </Form>
      </div>
    </section>
  </>
}
