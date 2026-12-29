/** Trang chốt số người từ vé, cổng, camera, sự kiện ở ghế.
 * Nhận: các lần chốt đã có. Trả: lần chốt mới, danh sách dòng sai. */
import { useState } from 'react'
import { call, GROUPS, vi } from '../../lib/api'
import type { AtRow, Group, Headcount, Issue, Me, Product } from '../../lib/api'
import { Next, RoleNote, StandPicker } from '../../components/Guide'
import { isUsable } from '../../lib/ready'
import { Form } from '../../lib/Load'

const SOURCES = { full: 'Kín ghế', files: 'Từ vé và camera', mix: 'Đặt số từng nhóm', sample: 'Dữ liệu giả lập' }
/** Nguồn của một lần chốt, gồm cả hai nguồn không tạo được từ trang này. */
const ORIGINS: Record<Headcount['source'], string> = { ...SOURCES, events: 'Danh sách theo giờ', api: 'Nhận qua API' }
const clock = (m: number) => `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`
const DAY = 24 * 60
const PLACES = { trong_ghe: 'Ở ghế', roi_ghe: 'Đã rời ghế', da_vao: 'Vào sân, chưa ngồi', chua_vao: 'Chưa vào' }
const FILES: [string, string, string, boolean][] = [
  ['tickets', 'File vé', 'Ghế, loại vé, cần hỗ trợ gì', true],
  ['gate', 'File quét cổng', 'Ai đã vào sân', false],
  ['camera', 'File camera', 'Số người vào, ra ở từng lối', false],
  ['events', 'File sự kiện', 'Giờ quét vé, quét mặt, vào ghế, rời ghế', false],
]

/** Kiểm file trước khi chốt: hiện mọi dòng sai để sửa một lần. */
function Issues({ items }: { items: Issue[] }) {
  const names = Object.fromEntries(FILES.map(([key, name]) => [key, name]))
  return <><p className="bad" role="alert">Có {vi(items.length)} dòng sai, chưa lưu gì. Sửa file rồi chọn lại.</p>
    <div className="scroll" tabIndex={0} role="region" aria-label="Các dòng sai"><table>
      <thead><tr><th>File</th><th className="num">Dòng</th><th>Sai ở đâu</th></tr></thead>
      <tbody>{items.map((i, k) => <tr key={k}><td>{names[i.file]}</td><td className="num">{i.line}</td><td>{i.message}</td></tr>)}</tbody></table></div></>
}

export function Groups({ groups, total }: { groups: Headcount['groups']; total: number }) {
  return <table className="groups"><tbody>{(Object.keys(GROUPS) as Group[]).filter((g) => groups?.[g]).map((g) => {
    const n = groups![g]!
    return <tr key={g}><th scope="row">{GROUPS[g]}</th><td className="num">{vi(n)}</td>
      <td className="share"><i style={{ width: `${(n / total) * 100}%` }} /></td><td className="num">{vi((n / total) * 100, 1)}%</td></tr>
  })}</tbody></table>
}

export function Choose({ item, reload }: { item: Headcount; reload: () => void }) {
  const inside = item.scanned ?? item.sold ?? 0
  const seen = item.camera ?? 0
  return <div className="choose">
    <p className="bad"><strong>Vé và camera lệch {vi(Math.abs((seen - inside) / inside) * 100, 1)}%, quá ngưỡng 5%.</strong> {seen < inside
      ? 'Có thể khách còn ở hành lang, hoặc camera đếm sót.' : 'Có thể có người ngồi sai khán đài, hoặc camera đếm trùng.'}</p>
    <Form button="Chốt số người" save={async (v) => {
      await call(`/headcounts/${item.id}/choose`, Object.fromEntries(v))
      reload()
    }}>
      <label><span>Dùng số của</span><select name="source"><option value="tickets">Vé: {vi(inside)} người</option><option value="camera">Camera: {vi(seen)} người</option></select></label>
      <label><span>Lý do</span><input type="text" name="reason" required minLength={3} maxLength={500} /></label>
    </Form>
  </div>
}

/** Đổi giờ sự cố thì danh sách khách đổi theo. */
function AtTime({ item, me, reload }: { item: Headcount; me: Me; reload: () => void }) {
  const [first, last] = item.events as [number, number]
  const [at, setAt] = useState(clock(last % DAY))
  // trận qua nửa đêm: 00:05 nằm trước giờ đầu tiên có dữ liệu thì hiểu là của ngày hôm sau
  const moment = (text: string) => {
    const [h, m] = text.split(':').map(Number)
    const found = h * 60 + m
    return clock(found < first && found + DAY <= last ? found + DAY : found)
  }
  const [found, setFound] = useState<{ at: string; rows: AtRow[] } | null>(null)
  const states = Object.keys(PLACES) as (keyof typeof PLACES)[]
  const count = (area: string, state: string) => found!.rows.filter((r) => (!area || r.area === area) && r.status === state).reduce((n, r) => n + r.people, 0)
  const areas = found ? [...new Set(found.rows.map((r) => r.area))] : []
  return <div className="choose">
    <Form button="Xem lúc này" save={async (v) => setFound(await call(`/headcounts/${item.id}/at/${moment(String(v.get('at')))}`))}>
      <label><span>Giờ xảy ra sự cố</span><input type="time" name="at" required value={at} onChange={(e) => {
        setAt(e.target.value)
        setFound(null)
      }} /><small>Có dữ liệu từ {clock(first)} đến {clock(last % DAY)}{last >= DAY && ' hôm sau'}</small></label>
    </Form>
    {found && <>
      <div className="scroll" tabIndex={0} role="region" aria-label={`Khán giả lúc ${found.at}`}><table>
        <thead><tr><th>Khu</th>{states.map((s) => <th key={s} className="num">{PLACES[s]}</th>)}</tr></thead>
        <tbody>{[...areas, ...(areas.length > 1 ? [''] : [])].map((a) => <tr key={a}><td>{a === 'chung' ? 'Cả khu' : a || 'Cộng'}</td>{states.map((s) => <td key={s} className="num">{vi(count(a, s))}</td>)}</tr>)}</tbody></table></div>
      {me.role === 'engineer' && count('', 'trong_ghe') > 0 && <Form button={`Dùng ${vi(count('', 'trong_ghe'))} người ở ghế cho kịch bản`} save={async () => {
        await call(`/headcounts/${item.id}/snapshot`, { at: found.at, name: `${item.name}, lúc ${found.at}`.slice(0, 120) })
        reload()
      }}>{null}</Form>}
    </>}
  </div>
}

export function Audience({ items, product, me, reload }: { items: Headcount[]; product: Product; me: Me; reload: () => void }) {
  const [source, setSource] = useState<keyof typeof SOURCES>('full')
  const [issues, setIssues] = useState<Issue[]>([])
  const ready = items.find(isUsable)
  return <>
    <div className="head"><h1>Khán giả<small>Cho biết bao nhiêu người ngồi ở khu này. Trận gửi dữ liệu qua API thì số tự có ở bước Số người, trang này để nhập từ file hoặc đặt số từng nhóm.</small></h1><StandPicker product={product} /></div>
    <RoleNote me={me} />
    {ready && me.role === 'engineer' && <Next text={`Số đang dùng được: ${vi(ready.total!)} người (${ready.name}).`} href="#/buoc/so-nguoi" button="Dùng cho mô phỏng" />}
    {me.role === 'engineer' && <section className="panel">
      <h2>{items.length ? 'Chốt thêm một số khác' : 'Số người lấy từ đâu'}</h2>
      <div className="tabs" role="group" aria-label="Nguồn số liệu">{(Object.keys(SOURCES) as (keyof typeof SOURCES)[]).map((s) =>
        <button key={s} type="button" aria-pressed={source === s} onClick={() => {
          setSource(s)
          setIssues([])
        }}>{SOURCES[s]}</button>)}</div>
      <p className="note">{{
        full: 'Mọi ghế có người. Chia nhóm theo tỷ lệ đếm được ở một sân vận động Canada, cộng 1% người cần đi kèm.',
        files: 'Lệch không quá 5% thì hệ thống lấy số camera. Lệch hơn thì bạn chọn nguồn và ghi lý do.',
        mix: 'Tự đặt số người từng nhóm để lập kịch bản. Trẻ em, người cần đi kèm và người dùng xe lăn luôn có một người lớn ngồi cạnh.',
        sample: 'Hệ thống tự sinh bốn file để thử khi chưa có dữ liệu của sân: bán 97% vé, 3% người mua không đến, camera đếm hụt 1%, 8% rời ghế lúc giữa trận rồi quay lại.',
      }[source]}</p>
      <Form key={source} button="Chốt số người" save={async (v) => {
        v.set('source', source)
        for (const [key] of FILES) if (v.get(key) instanceof File && !(v.get(key) as File).size) v.delete(key)
        setIssues([])
        if (source === 'files') {
          const found = await call<{ ok: boolean; issues: Issue[] }>('/headcounts/check', v)
          setIssues(found.issues)
          if (!found.ok) throw new Error('File còn dòng sai')
        }
        if (source === 'mix') {
          v.set('groups', JSON.stringify(Object.fromEntries((Object.keys(GROUPS) as Group[]).flatMap((g) => {
            const n = Number(v.get(g))
            v.delete(g)
            return n ? [[g, n]] : []
          }))))
          v.set('fill', String(v.get('fill') === 'on'))
        }
        await call('/headcounts', v)
        reload()
      }}>
        <label><span>Tên</span><input type="text" name="name" required maxLength={120} defaultValue={source === 'files' ? '' : SOURCES[source]} placeholder="Ví dụ: trận 15/1" /></label>
        {source === 'files' && FILES.map(([key, name, hint, required]) =>
          <label key={key}><span>{name}{!required && ', nếu có'}</span><input type="file" name={key} accept=".csv" required={required} /><small>{hint}</small></label>)}
        {source === 'mix' && <>{(Object.keys(GROUPS) as Group[]).map((g) => <label key={g}><span>{GROUPS[g]}</span><input type="number" name={g} min={0} placeholder="0" /></label>)}
          <label className="check"><input type="checkbox" name="fill" />Các ghế còn lại chia theo tỷ lệ nhóm tuổi</label></>}
      </Form>
      {issues.length > 0 && <Issues items={issues} />}
      {source === 'files' && <p className="note">File mẫu: <a href="/api/v1/headcounts/sample/tickets.csv">vé</a>, <a href="/api/v1/headcounts/sample/gate.csv">quét cổng</a>, <a href="/api/v1/headcounts/sample/camera.csv">camera</a>, <a href="/api/v1/headcounts/sample/camera-wrong.csv">camera cố ý lệch 10%</a>, <a href="/api/v1/headcounts/sample/events.csv">sự kiện</a>.</p>}
    </section>}
    {!items.length && <p className="note">Chưa chốt lần nào.</p>}
    {items.map((h) => <section key={h.id} className="count">
      <div className="bar"><h2>{h.name}</h2><span className="note">{h.source === 'events' ? `Danh sách lúc ${clock(h.at!)}` : ORIGINS[h.source]}, {new Date(h.created * 1000).toLocaleString('vi')}</span></div>
      {h.stale && <p className="bad">Chốt trên mặt bằng cũ, không dùng được nữa.</p>}
      {h.source !== 'full' && h.source !== 'mix' && <dl className="facts row">
        <div><dt>Vé đã bán</dt><dd>{h.sold == null ? '–' : vi(h.sold)}</dd></div>
        <div><dt>Đã quét ở cổng</dt><dd>{h.scanned == null ? 'Không có' : vi(h.scanned)}</dd></div>
        <div><dt>Camera đếm</dt><dd>{h.camera == null ? 'Không có' : vi(h.camera)}</dd></div>
      </dl>}
      {h.total == null ? me.role === 'engineer' ? <Choose item={h} reload={reload} /> : <p className="bad">Vé và camera lệch quá 5%, chờ người điều phối chọn nguồn.</p> : <>
        <p><strong>Chốt {vi(h.total)} người</strong>{h.chosen !== 'full' && `, theo số ${h.chosen === 'camera' ? 'camera' : 'vé'}`}{h.reason && `. Lý do: ${h.reason}`}</p>
        <Groups groups={h.groups} total={h.total} />
        {h.simulated !== h.total && <p className="bad">{vi(h.total - h.simulated!)} người dùng xe lăn và đi kèm chưa mô phỏng được, vì mặt bằng chưa có khu xe lăn và lối không bậc. Họ nằm trong phiếu hỗ trợ.</p>}
      </>}
      {h.events && !h.stale && <AtTime item={h} me={me} reload={reload} />}
      {h.notes.length > 0 && <ul className="notes">{h.notes.map((n) => <li key={n}>{n}</li>)}</ul>}
    </section>)}
  </>
}
