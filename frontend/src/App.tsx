import { useCallback, useEffect, useState } from 'react'
import { cancelOption, isActive, listOptions, optionName, vi } from './api'
import type { Option } from './api'
import { Compare } from './Compare'
import { Setup } from './Setup'
import './App.css'

function Status({ option }: { option: Option }) {
  const { runs, stats, people } = option
  const of = (status: string) => runs.filter((r) => r.status === status)
  const failed = of('failed')
  const problems = [
    failed.length && `${failed.length} lượt lỗi: ${failed[0].error}`,
    stats?.stuck && `${stats.stuck} lượt còn người kẹt`,
    of('canceled').length && `Đã hủy ${of('canceled').length} lượt`,
  ].filter(Boolean)
  // tiến độ tính theo số người đã ra, gộp mọi lượt
  const out = runs.reduce((n, r) => n + people - r.remaining, 0)
  return (
    <>
      {isActive(option) ? (
        <>
          {of('running').length ? `Xong ${of('done').length}/${runs.length} lượt` : 'Đang chờ đến lượt'}
          <progress aria-label="Tiến độ" max={people * runs.length} value={out} />
        </>
      ) : stats?.total_time ? `Trung bình ${vi(stats.total_time.mean)} giây, ${stats.count} lượt` : null}
      {problems.length > 0 && <small className={failed.length || stats?.stuck ? 'error' : ''}>{problems.join('. ')}</small>}
    </>
  )
}

export default function App() {
  const [options, setOptions] = useState<Option[]>([])
  const [slots, setSlots] = useState<(string | null)[]>([null, null, null])
  const [error, setError] = useState('')

  const refresh = useCallback(
    () => listOptions().then((o) => {
      setOptions(o)
      setError('')
    }).catch((e: Error) => setError(e.message)), [])
  const busy = options.some(isActive)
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
  const created = (fresh: Option[]) => {
    setSlots([0, 1, 2].map((i) => fresh[i]?.id ?? null)) // tự chọn để xem ngay khi xong
    refresh()
  }
  const cancel = (id: string) => cancelOption(id).then(refresh).catch((e: Error) => setError(e.message))
  const chosen = slots.map((id) => options.find((o) => o.id === id) ?? null)

  return (
    <main>
      <header>
        <h1>Mô phỏng sơ tán khán đài</h1>
        <p>Chặn cửa nào, có bao nhiêu người, và nên hướng dẫn họ đi đâu.</p>
      </header>
      <Setup onCreated={created} />
      <section className="runs">
        <h2>Các phương án đã chạy</h2>
        {error && <p className="error" role="alert">{error}</p>}
        {!options.length && !error && <p className="note">Chưa có phương án nào. Chọn tình huống ở trên rồi bấm Chạy.</p>}
        {options.length > 0 && <p className="note">Chọn tối đa 3 phương án để so sánh.</p>}
        <ul>
          {options.map((o) => {
            const picked = slots.includes(o.id)
            return (
              <li key={o.id}>
                <label>
                  <input type="checkbox" checked={picked}
                    disabled={!picked && ((!o.stats && !isActive(o)) || !slots.includes(null))}
                    onChange={() => toggle(o.id)} />
                  <span>{optionName(o)}<small>{vi(o.people)} người, {new Date(o.created).toLocaleString('vi')}</small></span>
                </label>
                <div className="status">
                  <div><Status option={o} /></div>
                  {isActive(o) && <button type="button" onClick={() => cancel(o.id)}>Hủy</button>}
                </div>
              </li>
            )
          })}
        </ul>
      </section>
      {chosen.some((o) => o?.stats) && <Compare slots={chosen} />}
    </main>
  )
}
