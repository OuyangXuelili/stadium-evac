/** Trang mặt bằng của khu đang chọn.
 * Nhận: mặt bằng, nguồn, mốc. Trả: bản 2D và 3D, nút xác nhận mặt bằng. */
import { useState } from 'react'
import { chooseStand, clock, vi } from '../lib/api'
import type { Me, Product, ScenarioRow } from '../lib/api'
import { Lazy3D } from '../components/Lazy3D'
import { StandMap } from '../components/StandMap'
import { Load } from '../lib/Load'
import { Import } from './Import'
import { Board } from './Scenarios'

export function StandPage({ data, me, reload }: { data: Product; me: Me; reload: () => void }) {
  const { venue, stand, facts, layout, rows, blocks } = data
  const [changing, setChanging] = useState(false)
  const [flat, setFlat] = useState(false)
  const exits = Object.keys(layout.exits)
  const inBlock = (b: number) => Object.entries(layout.zones).reduce((n, [z, k]) => n + (z.startsWith(`${b}-`) ? k : 0), 0)
  return <>
    <section className="hero">
      <div className="title">
        <h1>{stand.name}<small>{venue}</small></h1>
        {data.stands.length > 1 && <label className="pick"><span>Khu</span><select value={stand.id} onChange={(e) => {
          chooseStand(e.target.value)
          reload()
        }}>{data.stands.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>}
        <div className="tabs" role="group" aria-label="Cách xem">
          <button type="button" aria-pressed={!flat} onClick={() => setFlat(false)}>3D</button>
          <button type="button" aria-pressed={flat} onClick={() => setFlat(true)}>Mặt bằng</button>
        </div>
      </div>
      {flat ? <div className="stage tall flat"><StandMap layout={layout} blocked={[]} plan={layout.usual} label={`Mặt bằng ${stand.name}`} /></div>
        : <Lazy3D className="tall" allSeats layout={layout} blocked={[]} slope={facts.slope ?? 0} plan={layout.usual} label={`Mô hình 3D ${stand.name}`} />}
      <dl className="facts">
        <div><dt>Ghế trong mô phỏng</dt><dd>{vi(layout.seats.length)}{facts.design_seats && <small>thiết kế ghi {vi(facts.design_seats)}</small>}</dd></div>
        <div><dt>Hàng ghế</dt><dd>{rows}<small>{layout.wells.length ? 'hàng 1 sát sân' : (facts.slope ?? 0) < 0 ? 'hàng 1 cao nhất, sát lối ra' : 'hàng 1 gần lối ra nhất'}</small></dd></div>
        {facts.limit && <div><dt>{layout.wells.length ? 'Phải ra xong trong' : 'Phải ra tới hành lang trong'}</dt><dd>{clock(facts.limit)}<small>{facts.limit_source}</small></dd></div>}
        <div><dt>Khối ghế và lối ra</dt><dd className="list">{Array.from({ length: blocks }, (_, i) => <span key={i}>Khối {i + 1}: {vi(inBlock(i + 1))} ghế{blocks === exits.length && `, ra lối ${exits[i]}`}</span>)}</dd></div>
      </dl>
    </section>
    <p className="note">Màu ghế là lối ra của khối đó. Kéo để xoay, giữ Ctrl và lăn chuột để phóng to, bấm vào một ghế để nhìn từ ghế đó.{facts.slope ? ` Độ dốc ${Math.abs(facts.slope)} độ đo trên bản vẽ mặt cắt, chỉ để hiển thị, chưa tính vào thời gian.` : ''}</p>
    {layout.wells.length > 0 && <p>Khu này ra bằng cầu thang riêng nằm giữa hàng ghế, đi xuống tầng dưới. Độ dốc cầu thang trong hình là giả định 30 độ.</p>}
    {blocks === exits.length && !layout.wells.length && <p>Mỗi khối có đường hầm riêng. Lối ra của khối bị chặn thì khán giả phải đi ngang theo hàng ghế sang khối bên cạnh.</p>}

    <div className="bar"><h2>Kết quả các kịch bản</h2><a href="#/kich-ban">Mở trang kịch bản</a></div>
    <Load<ScenarioRow[]> key={stand.id} path="/scenarios">{(items) => items.length
      ? <Board items={items.filter((s) => !s.stale)} limit={facts.limit} />
      : <p className="note">Chưa có kịch bản. {me.role === 'engineer' && <>Bắt đầu bằng việc <a href="#/khan-gia">chốt số khán giả</a>.</>}</p>}</Load>

    {(facts.notes?.length || facts.source) && <>
      <h2>Các điểm chưa xác định của mặt bằng</h2>
      <ul className="notes">{facts.notes?.map((n) => <li key={n}>{n}</li>)}</ul>
      {facts.source && <p className="note">Nguồn: {facts.url ? <a href={facts.url} target="_blank" rel="noreferrer">{facts.source}</a> : facts.source}</p>}
    </>}
    {me.role === 'engineer' && <details open={changing} onToggle={(e) => setChanging(e.currentTarget.open)}>
      <summary>Đổi mặt bằng</summary>
      {changing && <Import standId={stand.id} onSaved={() => {
        setChanging(false)
        reload()
      }} />}
    </details>}
  </>
}
