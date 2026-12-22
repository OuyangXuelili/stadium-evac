import { useEffect, useState } from 'react'
import { call, getLayout, isDrawing, MODES, ServerDown, zoneName } from '../lib/api'
import type { AnySpec, Layout, Mode, Option, Plan, Spec, Scenario, Version, Item } from '../lib/api'
import { StandMap } from '../components/StandMap'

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

type Props = {
  standId?: string
  initial?: AnySpec
  version?: Version
  scenario?: Scenario
  onSaved?: (id: string) => void
  onCreated?: (options: Option[]) => void
}

export function Setup({ standId, initial, version, scenario, onSaved, onCreated }: Props) {
  const [name, setName] = useState('')
  const [spec, setSpec] = useState<AnySpec>(version?.spec ?? (initial && !isDrawing(initial) ? initial : START))
  const [blocked, setBlocked] = useState<string[]>(scenario?.blocked ?? [])
  const [people, setPeople] = useState(scenario ? String(scenario.people) : '')
  const [repeats, setRepeats] = useState(10)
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
    setSpec({ ...(spec as Spec), [key]: value })
    if (key === 'doors') setBlocked(blocked.filter((d) => +d <= value))
  }
  const toggleDoor = (door: string) => {
    const next = blocked.includes(door) ? blocked.filter((d) => d !== door) : [...blocked, door]
    if (layout && next.length === Object.keys(layout.exits).length) return setError('Phải còn ít nhất một cửa mở')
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
      if (standId) {
        const saved = version
          ? await call<Version>(`/stand-versions/${version.id}`, spec, undefined, 'PATCH')
          : await call<Version>(`/stands/${standId}/versions`, spec)
        onSaved?.(saved.id)
      } else if (!scenario && version) {
        const saved = await call<Item>(`/stand-versions/${version.id}/scenarios`, { name, blocked, people: count })
        onSaved?.(saved.id)
      } else if (scenario) {
        for (const mode of modes) {
          created.push(await call<Option>(`/scenarios/${scenario.id}/runs`, {
            mode, plan: mode === 'plan' ? plan : null, repeats,
          }))
        }
      }
    } catch (e) {
      setError((e as Error).message)
    }
    if (created.length) onCreated?.(created)
    setSending(false)
  }

  return (
    <form className={standId ? 'setup' : 'setup wide'} onSubmit={submit}>
      {standId && !isDrawing(spec) && <fieldset>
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
      </fieldset>}

      <div className="situation">
        <h2>{standId ? 'Mặt bằng' : 'Tình huống'}</h2>
        {!standId && !scenario && <>
        <label>Tên kịch bản <input type="text" required maxLength={120} value={name} onChange={e => setName(e.target.value)} /></label>
        <p className="note">Bấm vào một cửa trên mặt bằng để chặn hoặc mở lại.</p></>}
        {layoutError && <p className="error" role="alert">{layoutError}</p>}
        {layout ? (
          <StandMap layout={layout} blocked={blocked} onToggleDoor={!standId && !scenario ? toggleDoor : undefined} label="Mặt bằng khán đài" />
        ) : (
          !layoutError && <p className="note">Đang dựng mặt bằng…</p>
        )}
        {!standId && !scenario && layout && <div className="actions" role="group" aria-label="Chọn cửa bị chặn">
          {Object.keys(layout.exits).map(door => <button key={door} type="button" aria-pressed={blocked.includes(door)}
            onClick={() => toggleDoor(door)}>Cửa {door} · {blocked.includes(door) ? 'Chặn' : 'Mở'}</button>)}
        </div>}
        {!standId && <div className="choices">
          <label className="field people">
            <span>Số khán giả</span>
            <input
              type="number" min={1} max={seats || undefined} placeholder={`${seats} (kín ghế)`} value={people} readOnly={!!scenario}
              onChange={(e) => setPeople(e.target.value)}
            />
            <span className="unit">người</span>
          </label>
          {scenario && <>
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
          </>}
        </div>}
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary" disabled={!layout || !!layoutError || sending || !modes.length || badCount}>
          {sending ? 'Đang gửi…' : standId ? 'Lưu bản nháp' : !scenario ? 'Tạo kịch bản' : `Chạy ${modes.length} phương án, ${modes.length * repeats} lượt`}
        </button>
        {scenario && (count ?? seats) > 1000 && (
          <p className="note">Trên 1.000 người, mỗi lượt có thể mất hơn 10 phút. Bạn có thể đóng trang rồi quay lại xem.</p>
        )}
      </div>

      {scenario && layout && modes.includes('plan') && (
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
