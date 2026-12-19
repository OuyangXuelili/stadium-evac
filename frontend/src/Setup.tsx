import { useEffect, useState } from 'react'
import { createOption, getLayout, MODES, ServerDown, zoneName } from './api'
import type { Layout, Mode, Option, Plan, Spec } from './api'
import { StandMap } from './StandMap'

const FIELDS: { key: keyof Spec; label: string; unit: string; min: number; max: number; step: number }[] = [
  { key: 'rows', label: 'Số hàng ghế', unit: 'hàng', min: 2, max: 40, step: 1 },
  { key: 'aisles', label: 'Số cầu thang', unit: '', min: 1, max: 12, step: 1 },
  { key: 'seats_per_side', label: 'Ghế mỗi bên cầu thang', unit: 'ghế', min: 1, max: 14, step: 1 },
  { key: 'aisle_width', label: 'Rộng cầu thang', unit: 'm', min: 1.2, max: 3, step: 0.1 },
  { key: 'concourse_depth', label: 'Sâu hành lang', unit: 'm', min: 2, max: 20, step: 0.5 },
  { key: 'doors', label: 'Số cửa', unit: 'cửa', min: 1, max: 12, step: 1 },
  { key: 'door_width', label: 'Rộng cửa', unit: 'm', min: 0.9, max: 6, step: 0.1 },
]
const START: Spec = {
  rows: 10, aisles: 4, seats_per_side: 6, aisle_width: 1.2, concourse_depth: 5, doors: 4, door_width: 1.2,
}

export function Setup({ onCreated }: { onCreated: (options: Option[]) => void }) {
  const [spec, setSpec] = useState(START)
  const [blocked, setBlocked] = useState(['1'])
  const [people, setPeople] = useState('')
  const [repeats, setRepeats] = useState(3)
  const [modes, setModes] = useState<Mode[]>(['nearest', 'plan'])
  const [layout, setLayout] = useState<Layout | null>(null)
  const [edits, setEdits] = useState<Plan>({})
  const [layoutError, setLayoutError] = useState('')
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)

  useEffect(() => {
    const abort = new AbortController()
    let timer = setTimeout(function load() {
      getLayout(spec, blocked, abort.signal)
        .then((l) => {
          setLayout(l)
          setEdits({})
          setLayoutError('')
        })
        .catch((e: Error) => {
          if (abort.signal.aborted) return
          setLayoutError(e.message)
          if (e instanceof ServerDown) timer = setTimeout(load, 3000)
        })
    }, 250)
    return () => {
      clearTimeout(timer)
      abort.abort()
    }
  }, [spec, blocked])

  const change = (key: keyof Spec, value: number) => {
    setSpec({ ...spec, [key]: value })
    if (key === 'doors') setBlocked(blocked.filter((d) => +d <= value))
  }
  const toggleDoor = (door: string) => {
    const next = blocked.includes(door) ? blocked.filter((d) => d !== door) : [...blocked, door]
    if (next.length === spec.doors) return setError('Phải còn ít nhất một cửa mở')
    setError('')
    setBlocked(next)
  }

  const open = layout ? Object.keys(layout.exits).filter((d) => !blocked.includes(d)) : []
  const plan = layout ? { ...layout.suggested, ...edits } : {}
  const load = (door: string) =>
    Object.entries(plan).reduce((n, [z, d]) => n + (d === door ? (layout?.zones[z] ?? 0) : 0), 0)
  const seats = layout?.seats.length ?? 0
  const count = people === '' ? null : Number(people)
  const badCount = count !== null && (!Number.isInteger(count) || count < 1 || count > seats)

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setSending(true)
    setError('')
    const created: Option[] = []
    try {
      for (const mode of modes)
        created.push(
          await createOption({ spec, blocked, people: count, mode, plan: mode === 'plan' ? plan : null, repeats }),
        )
    } catch (e) {
      setError((e as Error).message)
    }
    if (created.length) onCreated(created)
    setSending(false)
  }

  return (
    <form className="setup" onSubmit={submit}>
      <fieldset>
        <legend>Khán đài</legend>
        {FIELDS.map((f) => (
          <label key={f.key} className="field">
            <span>{f.label}</span>
            <input
              type="number" required min={f.min} max={f.max} step={f.step} value={spec[f.key] || ''}
              onChange={(e) => change(f.key, e.target.valueAsNumber || 0)}
            />
            <span className="unit">{f.unit}</span>
          </label>
        ))}
      </fieldset>

      <div className="situation">
        <h2>Tình huống</h2>
        <p className="note">Bấm vào một cửa trên mặt bằng để chặn hoặc mở lại.</p>
        {layoutError && <p className="error" role="alert">{layoutError}</p>}
        {layout ? (
          <StandMap layout={layout} blocked={blocked} onToggleDoor={toggleDoor} label="Mặt bằng khán đài" />
        ) : (
          !layoutError && <p className="note">Đang dựng mặt bằng…</p>
        )}
        <div className="choices">
          <label className="field people">
            <span>Số khán giả</span>
            <input
              type="number" min={1} max={seats || undefined} placeholder={`${seats} (kín ghế)`} value={people}
              onChange={(e) => setPeople(e.target.value)}
            />
            <span className="unit">người</span>
          </label>
          <label className="field people">
            <span>Số lượt mỗi phương án</span>
            <input type="number" required min={1} max={20} value={repeats || ''}
              onChange={(e) => setRepeats(e.target.valueAsNumber || 0)} />
            <span className="unit">lượt</span>
          </label>
          <p className="note">Mỗi lượt đổi tốc độ đi và phản ứng của khán giả. Nên chạy 10 lượt trước khi kết luận.</p>
          <div role="group" aria-label="Phương án cần chạy" className="modes">
            {(Object.keys(MODES) as Mode[]).map((m) => (
              <label key={m}>
                <input
                  type="checkbox" checked={modes.includes(m)}
                  onChange={() => setModes(modes.includes(m) ? modes.filter((x) => x !== m) : [...modes, m])}
                />
                <span>{MODES[m].name}<small>{MODES[m].hint}</small></span>
              </label>
            ))}
          </div>
        </div>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary" disabled={!layout || !!layoutError || sending || !modes.length || badCount}>
          {sending ? 'Đang gửi…' : `Chạy ${modes.length} phương án, ${modes.length * repeats} lượt`}
        </button>
        {(count ?? seats) > 1000 && (
          <p className="note">Trên 1.000 người, mỗi lượt có thể mất hơn 10 phút. Bạn có thể đóng trang rồi quay lại xem.</p>
        )}
      </div>

      {layout && modes.includes('plan') && (
        <div className="plan">
          <h2>Phiếu phân luồng</h2>
          <p className="note">Hệ thống đề xuất, bạn sửa được trước khi chạy.</p>
          <table>
            <thead><tr><th>Khu</th><th className="num">Ghế</th><th>Đi cửa</th></tr></thead>
            <tbody>
              {Object.entries(layout.zones).map(([z, n]) => (
                <tr key={z}>
                  <td>{zoneName(z)}</td>
                  <td className="num">{n}</td>
                  <td>
                    <select aria-label={`Cửa cho ${zoneName(z)}`} value={plan[z]}
                      onChange={(e) => setEdits({ ...edits, [z]: e.target.value })}>
                      {open.map((d) => <option key={d}>{d}</option>)}
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="note">{open.map((d) => `Cửa ${d}: ${load(d)} ghế`).join(' · ')}</p>
        </div>
      )}
    </form>
  )
}
