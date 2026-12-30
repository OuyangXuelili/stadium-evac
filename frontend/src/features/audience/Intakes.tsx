/** Đợt nhận dữ liệu của một trận: hệ thống vé, máy quét cổng và camera tự gửi số qua API, không ai gõ số.
 * Nhận: các đợt đã mở, người dùng. Trả: đợt mới kèm khóa hiện một lần, lần chốt mới, đợt đã đóng. */
import { useState } from 'react'
import { call, hour, vi } from '../../lib/api'
import type { Headcount, Intake, Me } from '../../lib/api'
import { Form } from '../../lib/Load'
import { originOf } from '../../lib/ready'
import { useLoad } from '../../lib/useLoad'
import { Arrived } from './Arrived'
import { Icon } from '../../components/Icon'

type Keys = { id: string; name: string; write_key?: string; read_key?: string }
type Settled = { headcounts: ({ area: string } & Headcount)[]; empty_areas: string[] }
const moment = (at: number) => { const d = new Date(at * 1000); return `${hour(at)} ngày ${d.getDate()}/${d.getMonth() + 1}` }
const today = () => new Date().toLocaleDateString('sv')
/** Địa chỉ để máy khác gọi vào. base_url: phần đầu địa chỉ trong mạng, null khi máy chưa vào mạng nào. note: phải làm gì thì máy khác mới gọi được */
type Address = { address: string | null; base_url: string | null; ready: boolean; note: string | null }

/** Một dòng chữ kèm nút chép. */
function Copy({ name, text, secret = false }: { name: string; text: string; secret?: boolean }) {
  const [said, setSaid] = useState('')
  return <div className="copy"><dt>{name}</dt><dd><code className={secret ? 'secret' : ''}>{text}</code>
    <button type="button" onClick={() => navigator.clipboard.writeText(text).then(() => setSaid('Đã chép'), () => setSaid('Chưa chép được, bôi đen rồi chép tay'))}>Chép<span className="unseen"> {name.toLowerCase()}</span></button>
    <small role="status">{said}</small></dd></div>
}

/** Khóa vừa cấp. Chỉ nằm trên màn hình này, đóng lại hay tải lại trang là mất. */
function Fresh({ keys, address, onDone }: { keys: Keys; address?: Address; onDone: () => void }) {
  return <div className="fresh" role="status">
    <h3>{keys.write_key && keys.read_key ? `Đã mở đợt ${keys.name}` : `Khóa mới của đợt ${keys.name}`}</h3>
    <p><strong>Khóa chỉ hiện lần này.</strong> Web không lưu lại ở đâu, chép xong hãy bấm nút bên dưới. Gửi riêng cho người phụ trách, đừng đưa vào nhóm chat hay Git.</p>
    <dl>
      <Copy name="Địa chỉ API" text={`${address?.base_url ?? `${location.origin}/api/v1/intakes`}/${keys.id}`} />
      <Copy name="Mã đợt" text={keys.id} />
      {keys.write_key && <Copy secret name="Khóa ghi" text={keys.write_key} />}
      {keys.read_key && <Copy secret name="Khóa đọc" text={keys.read_key} />}
    </dl>
    <p className="note">Khóa ghi cho hệ thống vé, máy quét cổng, camera gửi số. Khóa đọc cho bên chỉ xem.{address?.note ? ` ${address.note}` : !address?.base_url && /^(localhost|127\.)/.test(location.hostname) && ' Máy khác gọi vào thì thay phần đầu địa chỉ bằng địa chỉ của máy này trong mạng.'}</p>
    <button type="button" className="primary" onClick={onDone}>Tôi đã chép khóa</button>
  </div>
}

/** Việc cần hỏi lại trước khi làm vì không quay lại được. */
function Sure({ name, ask, yes, act }: { name: string; ask: string; yes: string; act: () => Promise<void> }) {
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  if (!open) return <button type="button" onClick={() => setOpen(true)}>{name}</button>
  return <div className="sure" role="group" aria-label={name}>
    <p>{ask}</p>
    <button type="button" className="danger" disabled={busy} onClick={async () => {
      setBusy(true)
      setError('')
      try {
        await act()
        setOpen(false)
      } catch (e) { setError((e as Error).message) }
      setBusy(false)
    }}>{busy ? 'Đang làm…' : yes}</button>
    <button type="button" disabled={busy} onClick={() => setOpen(false)}>Thôi</button>
    {error && <p className="error" role="alert">{error}</p>}
  </div>
}

function Match({ item, me, canOpen, reload, onKeys }: { item: Intake; me: Me; canOpen: boolean; reload: () => void; onKeys: (k: Keys) => void }) {
  const { data: heads, reload: again } = useLoad<Settled['headcounts']>(`/intakes/${item.id}/headcounts`)
  const [empty, setEmpty] = useState<string[]>([])
  const open = !item.closed_at
  // mỗi khu lấy lần chốt mới nhất
  const last = item.areas.map((area) => ({ area, head: heads?.findLast((h) => h.area === area) }))
  const renew = (kind: 'write' | 'read') => async () => { onKeys({ id: item.id, name: item.name, ...await call<Partial<Keys>>(`/intakes/${item.id}/keys/${kind}`, {}) }) }
  return <article className="match">
    <div className="bar"><h3>{item.name}</h3><span className={open ? item.last_received_at ? 'state good' : 'state' : 'state off'}>{!open ? `Đã đóng lúc ${moment(item.closed_at!)}` : item.last_received_at ? `Đang nhận, dữ liệu mới nhất lúc ${moment(item.last_received_at)}` : 'Đang chờ, chưa có dữ liệu nào gửi tới'}</span></div>
    <p className="note">Trận ngày {new Date(`${item.match_date}T00:00`).toLocaleDateString('vi')}, nhận cho {item.areas.map((k) => `khu ${k}`).join(', ')}. Mở lúc {moment(item.opened_at)}.</p>
    <ul className="areas">{last.map(({ area, head }) => <li key={area}><strong>Khu {area}</strong>{!head ? empty.includes(area) ? 'Chưa có vé nào quét vào' : 'Chưa chốt số' : head.total == null ? 'Vé và camera lệch quá 5%, chọn nguồn ở mục bên dưới'
      : `${vi(head.total)} người, ${originOf(head)}, chốt lúc ${moment(head.created)}`}</li>)}</ul>
    {me.role === 'engineer' && open && item.last_received_at && <Arrived item={item} />}
    {me.role === 'engineer' && open && <div className="acts">
      <Form button={heads?.length ? 'Chốt lại số mới nhất' : 'Chốt số người'} disabled={!item.last_received_at} save={async () => {
        const found = await call<Settled>(`/intakes/${item.id}/headcounts`, { name: item.name })
        setEmpty(found.empty_areas)
        again()
        reload()
      }} />
      <Sure name="Cấp lại khóa ghi" ask="Khóa ghi cũ hết dùng được ngay. Hệ thống vé, cổng, camera phải đổi sang khóa mới mới gửi tiếp được." yes="Cấp khóa mới" act={renew('write')} />
      <Sure name="Cấp lại khóa đọc" ask="Khóa đọc cũ hết dùng được ngay." yes="Cấp khóa mới" act={renew('read')} />
      <Sure name="Đóng đợt" ask={`${canOpen ? 'Đóng rồi thì không nhận thêm số, cần thì mở lại được.' : 'Đóng rồi thì không nhận thêm số và không mở lại được.'} Số đã chốt vẫn giữ. Đóng đợt ${item.name}?`} yes="Đóng đợt" act={async () => {
        await call(`/intakes/${item.id}/close`, {})
        reload()
      }} />
    </div>}
    {me.role === 'engineer' && !open && canOpen && <div className="acts"><Form button="Mở lại đợt" save={async () => {
      await call(`/intakes/${item.id}/reopen`, {})
      reload()
    }} /></div>}
  </article>
}

export function Intakes({ me, onSettled }: { me: Me; onSettled: () => void }) {
  const { data, error, reload } = useLoad<Intake[]>('/intakes', (all) => (all.some((i) => !i.closed_at) ? 5000 : 0))
  const [keys, setKeys] = useState<Keys>()
  const engineer = me.role === 'engineer'
  // máy chủ bản cũ chưa có đường này thì dùng địa chỉ đang mở
  const { data: address } = useLoad<Address>(engineer ? '/intakes/address' : null)
  const live = data?.filter((i) => !i.closed_at) ?? []
  const old = data?.filter((i) => i.closed_at) ?? []
  const show = (i: Intake) => <Match key={i.id} item={i} me={me} canOpen={!!address} onKeys={setKeys} reload={() => {
    reload()
    onSettled()
  }} />
  return <section className="panel intakes">
    <h2>Nhận số từ vé, cổng và camera</h2>
    <ol className="chain" aria-label="Số người tới từ đâu">
      <li><Icon name="ticket" /><strong>Hệ thống vé</strong>gửi danh sách vé đã bán</li>
      <li><Icon name="hall" /><strong>Máy quét cổng</strong>gửi từng lượt quét vé</li>
      <li><Icon name="live" /><strong>Camera</strong>gửi số người vào, ra ở từng lối</li>
      <li><Icon name="people" /><strong>Số để mô phỏng</strong>lệch không quá 5% thì lấy số camera, lệch hơn thì bạn chọn nguồn</li>
    </ol>
    {error && <p className="error" role="alert">{error} <button type="button" onClick={reload}>Thử lại</button></p>}
    {keys && <Fresh keys={keys} address={address} onDone={() => setKeys(undefined)} />}
    {live.map(show)}
    {data && !live.length && <p>Chưa có trận nào đang nhận dữ liệu.{engineer && ' Mở một đợt, rồi đưa địa chỉ và khóa cho bên phụ trách vé, cổng, camera.'}</p>}
    {engineer && !keys && <details open={!!data && !live.length} key={live.length ? 'more' : 'first'}><summary>Mở đợt nhận cho một trận{live.length > 0 && ' khác'}</summary>
      <Form button="Mở đợt nhận" save={async (v) => {
        setKeys(await call<Keys>('/intakes', Object.fromEntries(v)))
        reload()
      }}>
        <label><span>Tên trận</span><input type="text" name="name" required maxLength={100} placeholder="Ví dụ: Việt Nam gặp Thái Lan" /></label>
        <label><span>Ngày diễn ra</span><input type="date" name="match_date" required defaultValue={today()} /></label>
      </Form></details>}
    {engineer && <details><summary>Dành cho người nối hệ thống</summary>
      <p>Mỗi lần gọi kèm khóa ghi ở tiêu đề <code>X-API-Key</code>, nội dung dạng <code>{'{"rows": [...]}'}</code>.</p>
      <div className="scroll" tabIndex={0} role="region" aria-label="Các đường gửi dữ liệu"><table><thead><tr><th>Bên gửi</th><th>Gọi vào</th><th>Các cột</th></tr></thead><tbody>
        <tr><th scope="row">Hệ thống vé</th><td><code>PUT …/tickets</code></td><td>Cả danh sách vé: <code>ticket_id, area, block, row, seat_number, age_group</code></td></tr>
        <tr><th scope="row">Máy quét cổng</th><td><code>POST …/events</code></td><td><code>ticket_id, event_type, occurred_at</code></td></tr>
        <tr><th scope="row">Camera</th><td><code>POST …/camera</code></td><td><code>exit_id, start_time, end_time, count_in, count_out</code></td></tr>
      </tbody></table></div>
      <p className="note">Vé đang nằm trong database SQL thì dùng lệnh <code>scripts.send_tables</code> có sẵn: nó đọc các bảng vé rồi tự gửi qua API, cứ vài giây một lần.</p></details>}
    {old.length > 0 && <details><summary>{vi(old.length)} đợt đã đóng</summary>{old.map(show)}</details>}
  </section>
}
