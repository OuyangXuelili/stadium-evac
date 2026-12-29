/** Danh sách các vùng cháy và chỗ vật rơi đã đặt, sửa nhanh ngay trên từng dòng.
 * Nhận: mặt bằng, các chỗ đã đặt. Trả: các chỗ sau khi sửa. */
import { isFire, vi } from '../../lib/api'
import type { Layout, Place } from '../../lib/api'
import { FALLEN_SIZES, FIRE_SIZES, levelsOf, MOST, namesOf, resize, sidesOf, sizeOf } from '../../lib/hazards'
import type { Tool } from '../../lib/hazards'
import type { usePlacing } from '../../lib/placing'
import { FireFields } from './Fire'
import { FallenFields } from './Leds'

export function HazardList({ layout, items, placing, tool, onItems }: { layout: Layout; items: Place[]; placing: ReturnType<typeof usePlacing>; tool: Tool | null; onItems: (items: Place[]) => void }) {
  const [names, rows] = [namesOf(items), levelsOf(layout).length]
  const set = (i: number, h: Place) => onItems(items.map((o, k) => (k === i ? h : o)))
  return <div className="hazards">
    {items.length > 0 && <ul>{items.map((h, i) => <li key={names[i]}>
      <div className="line">
        <strong>{names[i]}</strong>
        <span className="note">{h.row_from === h.row_to ? `hàng ${h.row_from}` : `hàng ${h.row_from} đến ${h.row_to}`}{isFire(h) ? `, mét ${vi(h.left, 1)} đến ${vi(h.right, 1)}` : `, lối bậc ${h.aisle}`}</span>
        <button type="button" className="link" aria-label={`Bỏ ${names[i]}`} onClick={() => placing.drop(i)}>Bỏ</button>
      </div>
      <div className="line">
        <label>Lúc <input type="number" required min={1} max={1800} value={h.at || ''} aria-label={`${names[i]} xảy ra sau hiệu lệnh bao nhiêu giây`} onChange={(e) => set(i, { ...h, at: e.target.valueAsNumber || 0 })} /> giây</label>
        <label><select value={sizeOf(h)} aria-label={`Cỡ của ${names[i]}`} onChange={(e) => set(i, resize(layout, h, +e.target.value))}>
          {sizeOf(h) < 0 && <option value={-1} disabled>tự chỉnh</option>}
          {isFire(h) ? FIRE_SIZES.map(([w, n], k) => <option key={k} value={k}>{w} m, {n} hàng</option>) : FALLEN_SIZES.map((n, k) => <option key={k} value={k}>{n} hàng</option>)}</select></label>
      </div>
      <details onInvalidCapture={(e) => { e.currentTarget.open = true }}><summary aria-label={`Chi tiết ${names[i]}`}>Chi tiết</summary>
        {isFire(h) ? <div className="fire"><FireFields value={h} rows={rows} bounds={sidesOf(layout)} onChange={(v) => set(i, v)} /></div>
          : <FallenFields value={h} layout={layout} rows={rows} onChange={(v) => set(i, v)} />}</details>
    </li>)}</ul>}
    {placing.undo && <p className="note" role="status">Đã bỏ {placing.undo.name}. <button type="button" className="link" onClick={placing.undo.act}>Đặt lại</button></p>}
    {items.length >= MOST ? <p className="note">Đã đủ {MOST} chỗ, bỏ bớt thì mới đặt thêm được.</p>
      : tool && <button type="button" onClick={() => placing.add(tool)}>{tool === 'fire' ? 'Thêm vùng cháy' : 'Thêm chỗ vật rơi'}</button>}
  </div>
}

/** Đang đặt loại nào khi bấm lên hình. */
export function ToolPicker({ tool, onTool }: { tool: Tool | null; onTool: (t: Tool | null) => void }) {
  return <div className="tabs" role="group" aria-label="Bấm lên hình để đặt gì">{([[null, 'Không đặt'], ['fire', 'Đặt vùng cháy'], ['fallen', 'Đặt vật rơi']] as const).map(([key, name]) =>
    <button key={name} type="button" aria-pressed={tool === key} onClick={() => onTool(key)}>{name}</button>)}</div>
}
