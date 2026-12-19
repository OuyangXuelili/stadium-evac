import { useCallback, useEffect, useState } from 'react'
import { listRuns, runName } from './api'
import type { Run } from './api'
import { Compare } from './Compare'
import { Setup } from './Setup'
import './App.css'

const active = (r: Run) => r.status === 'queued' || r.status === 'running'

function status(run: Run) {
  if (run.status === 'queued') return 'Đang chờ đến lượt'
  if (run.status === 'failed') return `Lỗi: ${run.error}`
  if (run.status === 'running') {
    if (run.remaining === 0) return 'Đang phân tích kết quả'
    return `Giây ${Math.round(run.sim_time)}: đã ra ${run.people - run.remaining}/${run.people} người`
  }
  const s = run.summary!
  return s.remaining ? `Còn kẹt ${s.remaining} người` : `Thoát hết sau ${Math.round(s.total_time)} giây`
}

export default function App() {
  const [runs, setRuns] = useState<Run[]>([])
  const [slots, setSlots] = useState<(string | null)[]>([null, null, null])
  const [error, setError] = useState('')

  const refresh = useCallback(
    () => listRuns().then((r) => {
      setRuns(r)
      setError('')
    }).catch((e: Error) => setError(e.message)), [])
  const busy = runs.some(active)
  useEffect(() => {
    refresh()
    const timer = setInterval(refresh, busy || error ? 2000 : 15000)
    return () => clearInterval(timer)
  }, [refresh, busy, error])

  const toggle = (id: string) => setSlots((s) => {
    if (s.includes(id)) return s.map((x) => (x === id ? null : x))
    const free = s.indexOf(null)
    return free < 0 ? s : s.map((x, i) => (i === free ? id : x))
  })
  const created = (fresh: Run[]) => {
    setSlots([0, 1, 2].map((i) => fresh[i]?.id ?? null)) // tự chọn để xem ngay khi xong
    refresh()
  }
  const chosen = slots.map((id) => runs.find((r) => r.id === id) ?? null)

  return (
    <main>
      <header>
        <h1>Mô phỏng sơ tán khán đài</h1>
        <p>Chặn cửa nào, có bao nhiêu người, và nên hướng dẫn họ đi đâu.</p>
      </header>
      <Setup onCreated={created} />
      <section className="runs">
        <h2>Các lượt chạy</h2>
        {error && <p className="error" role="alert">{error}</p>}
        {!runs.length && !error && <p className="note">Chưa có lượt nào. Chọn tình huống ở trên rồi bấm Chạy.</p>}
        {runs.length > 0 && <p className="note">Chọn tối đa 3 lượt để so sánh.</p>}
        <ul>
          {runs.map((r) => (
            <li key={r.id}>
              <label>
                <input type="checkbox" checked={slots.includes(r.id)}
                  disabled={r.status === 'failed' || (!slots.includes(r.id) && !slots.includes(null))}
                  onChange={() => toggle(r.id)} />
                <span>{runName(r)}<small>{r.people.toLocaleString('vi')} người, {new Date(r.created).toLocaleString('vi')}</small></span>
              </label>
              <span className={`status ${r.status}`}>
                {status(r)}
                {r.status === 'running' && <progress max={r.people} value={r.people - r.remaining} />}
              </span>
            </li>
          ))}
        </ul>
      </section>
      {chosen.some((r) => r?.status === 'done') && <Compare slots={chosen} />}
    </main>
  )
}
