/** Trang nhập bản vẽ DXF.
 * Nhận: file DXF. Trả: bản nháp mặt bằng. */
import { useEffect, useState } from 'react'
import { call, vi } from '../../lib/api'
import type { Imported, Layout, Part } from '../../lib/api'
import { StandMap } from '../../components/StandMap'

const PARTS: [Part, string][] = [
  ['concourse', 'Hành lang'], ['aisles', 'Lối đi, cầu thang'], ['seats', 'Ghế'], ['doors', 'Cửa'], ['obstacles', 'Cột, vật cản (nếu có)'],
]
const UNITS = { mm: 'Milimét', cm: 'Xăng-ti-mét', m: 'Mét', inch: 'Inch', ft: 'Feet' }

/** Nhập bản vẽ DXF: đoán layer, cho sửa lại, xem trước rồi lưu thành bản nháp. */
export function Import({ standId, onSaved }: { standId: string; onSaved: () => void }) {
  const [file, setFile] = useState<File | null>(null)
  const [data, setData] = useState<Imported | null>(null)
  const [layout, setLayout] = useState<Layout | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const drawing = data?.drawing

  async function send(f: File, mapping?: Imported['mapping'], unit?: string | null) {
    const form = new FormData()
    form.append('file', f)
    if (mapping) form.append('mapping', JSON.stringify(mapping))
    if (unit) form.append('unit', unit)
    setBusy(true)
    setError('')
    setLayout(null)
    try {
      setData(await call<Imported>('/drawings', form))
    } catch (e) {
      setError((e as Error).message)
    } finally { setBusy(false) }
  }
  function choose(f?: File) {
    if (!f || busy) return
    setFile(f)
    setData(null)
    send(f)
  }
  async function save() {
    setBusy(true)
    try {
      const version = await call<{ id: string }>(`/stands/${standId}/versions`, drawing)
      await call(`/stand-versions/${version.id}/confirm`, {})
      onSaved()
    } catch (e) {
      setError((e as Error).message)
      setBusy(false)
    }
  }

  useEffect(() => {
    if (!drawing) return
    const abort = new AbortController()
    call<Layout>('/layout', { spec: drawing, blocked: [] }, abort.signal).then(setLayout).catch((e: Error) => { if (!abort.signal.aborted) setError(e.message) })
    return () => abort.abort()
  }, [drawing])

  return <div className="import">
    <label className="drop" onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); choose(e.dataTransfer.files[0]) }}>
      <input type="file" accept=".dxf" disabled={busy} onChange={(e) => { choose(e.target.files?.[0]); e.target.value = '' }} />
      <strong>{file ? file.name : 'Chọn file DXF hoặc kéo thả vào đây'}</strong>
      <small>{busy ? 'Đang xử lý…' : 'Khán đài thẳng, một tầng, tối đa 50 MB. File DWG cần lưu lại thành DXF trước.'}</small>
    </label>
    {error && <p className="error" role="alert">{error}</p>}
    {data && file && <div className="mapping">
      <div>
        <h3>Gán layer của bản vẽ</h3>
        <p className="note">Hệ thống đoán theo tên layer. Sửa lại nếu chưa đúng.</p>
        {PARTS.map(([part, name]) => <label key={part} className="pick">{name}
          <select value={data.mapping[part] ?? ''} disabled={busy}
            onChange={(e) => send(file, { ...data.mapping, [part]: e.target.value || null }, data.unit)}>
            <option value="">{part === 'obstacles' ? 'Không có' : 'Chưa chọn'}</option>
            {data.layers.map((l) => <option key={l.name} value={l.name}>{l.name} ({l.count})</option>)}
          </select></label>)}
        <label className="pick">Đơn vị
          <select value={data.unit ?? ''} disabled={busy} onChange={(e) => send(file, data.mapping, e.target.value)}>
            {!data.unit && <option value="">Chưa chọn</option>}
            {Object.entries(UNITS).map(([k, n]) => <option key={k} value={k}>{n}</option>)}
          </select></label>
      </div>
      <div>
        <h3>Xem trước</h3>
        {data.error && <p className="error" role="alert">{data.error}</p>}
        {drawing && layout && <>
          <p className="note">{drawing.aisles.length} lối bậc, {drawing.doors.length} lối ra, {vi(drawing.seats.length)} ghế, dài {Math.round(layout.bounds[2] - layout.bounds[0])} m. Hãy đối chiếu với bản vẽ.</p>
          <StandMap layout={layout} blocked={[]} label="Mặt bằng đọc từ bản vẽ" />
          <button className="primary" disabled={busy} onClick={save}>Dùng mặt bằng này</button>
          <p className="note">Số khán giả, kịch bản và phiếu làm trên mặt bằng cũ sẽ hết hiệu lực.</p>
        </>}
      </div>
    </div>}
  </div>
}
