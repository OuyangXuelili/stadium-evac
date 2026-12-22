import { useState } from 'react'
import { blockedText, call, clock, MODES, tone, verdictText, vi } from '../lib/api'
import type { Headcount, Me, Mode, Product, ScenarioRow } from '../lib/api'
import { StandMap } from '../components/StandMap'
import { TimeBar } from '../components/TimeBar'
import { barEnd } from '../lib/scale'
import { Form } from '../lib/Load'

/** Bảng kết quả: mỗi kịch bản hai thanh thời gian, cùng thang, có vạch mốc. */
export function Board({ items, limit }: { items: ScenarioRow[]; limit?: number }) {
  const end = barEnd(items.flatMap((s) => Object.values(s.results)), limit)
  return <div className="board">
    {limit && <p className="note">Vạch đứng là mốc {clock(limit)}. Thanh màu là khoảng từ lượt nhanh nhất đến lượt lâu nhất.</p>}
    {items.map((s) => <a key={s.id} href={`#/kich-ban/${s.id}`} className="scenario">
      <span className="name"><strong>{s.name}</strong><small>{vi(s.people)} người. {blockedText(s.blocked)}{s.stale && '. Mặt bằng cũ'}</small></span>
      <span className="lanes">{(Object.keys(MODES) as Mode[]).map((m) => {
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
  const exits = Object.keys(product.layout.exits)
  const auto = [usable.find((h) => h.id === head)?.name, blockedText(blocked).toLowerCase()].filter(Boolean).join(', ')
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
          <StandMap layout={product.layout} blocked={blocked} onToggleDoor={toggle} label="Chọn lối ra bị chặn" />
        </div>
        <Form className="stack" button="Tạo kịch bản" save={async () => {
          const made = await call<{ id: string }>(`/stand-versions/${product.version_id}/scenarios`, { name: name ?? auto, blocked, headcount_id: head })
          location.hash = '/kich-ban/' + made.id
        }}>
          <label><span>Khán giả</span><select value={head} onChange={(e) => setHead(e.target.value)}>
            {usable.map((h) => <option key={h.id} value={h.id}>{h.name}, {vi(h.total!)} người</option>)}</select></label>
          <div role="group" aria-label="Lối ra bị chặn" className="doors">{exits.map((d) => <button key={d} type="button" aria-pressed={blocked.includes(d)}
            onClick={() => toggle(d)}>Lối {d}: {blocked.includes(d) ? 'chặn' : 'mở'}</button>)}</div>
          <label><span>Tên kịch bản</span><input type="text" required maxLength={120} value={name ?? auto} onChange={(e) => setName(e.target.value)} /></label>
        </Form>
      </div>
    </section> : <p>Cần <a href="#/khan-gia">chốt số khán giả</a> trước khi lập kịch bản.</p>)}
    {!items.length && me.role !== 'engineer' && <p className="note">Chưa có kịch bản nào.</p>}
  </>
}
