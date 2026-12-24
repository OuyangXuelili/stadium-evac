/** Trang danh sách kịch bản và ô tạo kịch bản mới.
 * Nhận: các kịch bản, các lần chốt số người. Trả: kịch bản mới, bảng so với mốc. */
import { useMemo, useState } from 'react'
import { blockedText, call, clock, fallenText, MODES, modesOf, narrowText, tone, verdictText, vi } from '../lib/api'
import type { Fallen, FireArea, Headcount, Me, Narrowed, Product, ScenarioRow } from '../lib/api'
import { FireFields } from '../components/Fire'
import { FallenFields } from '../components/Leds'
import { StandMap } from '../components/StandMap'
import { TimeBar } from '../components/TimeBar'
import { barEnd, fallenArea, fireAround } from '../lib/scale'
import { Form } from '../lib/Load'

/** Bảng kết quả: mỗi kịch bản hai thanh thời gian, cùng thang, có vạch mốc. */
export function Board({ items, limit }: { items: ScenarioRow[]; limit?: number }) {
  const end = barEnd(items.flatMap((s) => Object.values(s.results)), limit)
  return <div className="board">
    {limit && <p className="note">Vạch đứng là mốc {clock(limit)}. Thanh màu là khoảng từ lượt nhanh nhất đến lượt lâu nhất.</p>}
    {items.map((s) => <a key={s.id} href={`#/kich-ban/${s.id}`} className="scenario">
      <span className="name"><strong>{s.name}</strong><small>{vi(s.people)} người. {blockedText(s.blocked)}{narrowText(s.narrowed)}{fallenText(s.incident)}{s.stale && '. Mặt bằng cũ'}</small></span>
      <span className="lanes">{modesOf(s.incident).map((m) => {
        const o = s.results[m]
        return <span key={m} className="lane"><span>{MODES[m].name}</span><TimeBar outcome={o} limit={limit} end={end} />
          <small className={o && tone(o.verdict)}>{o ? verdictText(o.verdict, o.stats) : 'Chưa chạy'}</small></span>
      })}</span>
    </a>)}
  </div>
}

export function Scenarios({ items, heads, product, me }: { items: ScenarioRow[]; heads: Headcount[]; product: Product; me: Me }) {
  const usable = heads.filter((h) => h.total != null && !h.stale)
  const [head, setHead] = useState(usable[0]?.id ?? '')
  const [blocked, setBlocked] = useState<string[]>([])
  const [name, setName] = useState<string | null>(null)
  const [fallen, setFallen] = useState<Fallen | null>(null)
  const [fire, setFire] = useState<FireArea | null>(null)
  const [narrowed, setNarrowed] = useState<Narrowed | null>(null)
  const middle = Math.ceil(product.rows / 2)
  const sides = [product.layout.bounds[0], product.layout.bounds[2]].map((x, i) => (i ? Math.floor(x * 10) : Math.ceil(x * 10)) / 10) as [number, number]
  const levels = useMemo(() => [...new Set(product.layout.seats.map((p) => p[1]))].sort((a, b) => a - b).filter((y, i, all) => !i || y - all[i - 1] > 0.2), [product])
  const danger = fire ?? fallen
  const exits = Object.keys(product.layout.exits)
  const wide = (door: string) => {
    const xs = product.layout.exits[door].map((p) => p[0])
    return Math.max(...xs) - Math.min(...xs)
  }
  const partly = narrowed && !blocked.includes(narrowed.door) ? narrowed : null
  const auto = [usable.find((h) => h.id === head)?.name, blockedText(blocked).toLowerCase(), partly && `cửa ${partly.door} mở một phần`, fallen && `cháy, vật rơi xuống lối bậc ${fallen.aisle}`, fire && `cháy ở hàng ${fire.row_from} đến ${fire.row_to}, lúc ${fire.at} giây`].filter(Boolean).join(', ')
  const toggle = (door: string) => {
    const next = blocked.includes(door) ? blocked.filter((d) => d !== door) : [...blocked, door].sort()
    if (next.length < exits.length) setBlocked(next)
  }
  return <>
    <h1>Kịch bản</h1>
    {items.length > 0 && <Board items={items} limit={product.facts.limit} />}
    {me.role === 'engineer' && (usable.length ? <section className="panel">
      <h2>Kịch bản mới</h2>
      <div className="split">
        <div>
          <p>Bấm vào lối ra trên hình để chặn hoặc mở lại. Phải còn ít nhất một lối mở.</p>
          <StandMap layout={product.layout} blocked={blocked} fallen={danger ? fallenArea(product.layout, danger) : undefined} onToggleDoor={toggle}
            onPick={fire ? (x, y) => setFire(fireAround(x, levels.reduce((best, v, i) => (Math.abs(v - y) < Math.abs(levels[best] - y) ? i : best), 0) + 1, fire, sides, product.rows)) : undefined} label="Chọn lối ra bị chặn" />
        </div>
        <Form className="stack" button="Tạo kịch bản" save={async () => {
          const made = await call<{ id: string }>(`/stand-versions/${product.version_id}/scenarios`, { name: name ?? auto, blocked, headcount_id: head, incident: danger, narrowed: partly ? [partly] : [] })
          location.hash = '/kich-ban/' + made.id
        }}>
          <label><span>Khán giả</span><select value={head} onChange={(e) => setHead(e.target.value)}>
            {usable.map((h) => <option key={h.id} value={h.id}>{h.name}, {vi(h.total!)} người</option>)}</select></label>
          <div role="group" aria-label="Lối ra bị chặn" className="doors">{exits.map((d) => <button key={d} type="button" aria-pressed={blocked.includes(d)}
            onClick={() => toggle(d)}>Lối {d}: {blocked.includes(d) ? 'chặn' : 'mở'}</button>)}</div>
          <label><span>Cửa chỉ mở một phần</span><select value={partly?.door ?? ''} onChange={(e) => setNarrowed(e.target.value ? { door: e.target.value, width: Math.max(0.8, Math.floor(wide(e.target.value) * 50) / 100), side: 'trai' } : null)}>
            <option value="">Không có</option>{exits.filter((d) => !blocked.includes(d)).map((d) => <option key={d} value={d}>Lối {d}, rộng {vi(wide(d), 2)} m</option>)}</select></label>
          {partly && <div className="doors">
            <label>còn mở (m) <input type="number" min={0.8} max={Math.floor(wide(partly.door) * 100 - 1) / 100} step={0.01} required value={partly.width || ''} onChange={(e) => setNarrowed({ ...partly, width: e.target.valueAsNumber || 0 })} /></label>
            <label>phía mở <select value={partly.side} onChange={(e) => setNarrowed({ ...partly, side: e.target.value as Narrowed['side'] })}><option value="trai">trái</option><option value="phai">phải</option></select></label>
          </div>}
          {product.layout.tunnels ? <div className="fire">
            <label className="check"><input type="checkbox" checked={!!fire} onChange={() => {
              setFallen(null)
              setFire(fire ? null : fireAround((sides[0] + sides[1]) / 2, middle, { kind: 'fire', left: 0, right: 4, row_from: 1, row_to: 4, at: 60, see: 10 }, sides, product.rows))
            }} />Cháy, chọn vùng trên mặt bằng</label>
            {fire && <FireFields value={fire} rows={product.rows} bounds={sides} onChange={setFire} />}
            {product.layout.wells.length > 0 && <p className="note">Khu này chưa thử được vật rơi có đèn LED, vì cầu thang nằm giữa hàng ghế.</p>}
          </div> : <p className="note">Vùng cháy và vật rơi chỉ thử được ở khán đài mà mỗi lối bậc có hầm hoặc cầu thang riêng.</p>}
          {product.layout.tunnels && !product.layout.wells.length && <div className="fire">
            <label className="check"><input type="checkbox" checked={!!fallen} onChange={() => {
              setFire(null)
              setFallen(fallen ? null : { aisle: 1, row_from: middle, row_to: Math.min(product.rows, middle + 2), at: 120 })
            }} />Cháy, có vật từ trên cao rơi xuống lối bậc</label>
            {fallen && <><FallenFields value={fallen} aisles={product.layout.aisles.length} rows={product.rows} onChange={setFallen} />
              <label><span>Rơi sau hiệu lệnh (giây)</span><input type="number" min={1} max={1800} required value={fallen.at || ''} onChange={(e) => setFallen({ ...fallen, at: e.target.valueAsNumber || 0 })} /></label>
              <p className="note">Vùng đỏ trên hình là chỗ không đi qua được nữa. Khi chạy, trang so hai cách: có LED và không có LED.</p></>}
          </div>}
          <label><span>Tên kịch bản</span><input type="text" required maxLength={120} value={name ?? auto} onChange={(e) => setName(e.target.value)} /></label>
        </Form>
      </div>
    </section> : <p>Cần <a href="#/khan-gia">chốt số khán giả</a> trước khi lập kịch bản.</p>)}
    {!items.length && me.role !== 'engineer' && <p className="note">Chưa có kịch bản nào.</p>}
  </>
}
