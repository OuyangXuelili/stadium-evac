import { useCallback, useEffect, useRef, useState } from 'react'
import { call, cancelOption, isActive, optionName, vi } from '../lib/api'
import type { Me, Option, Scenario, Version } from '../lib/api'
import { Compare } from '../components/Compare'
import { Setup } from './Setup'
import { Steps } from '../components/Steps'


function Status({ option }: { option: Option }) {
  const { runs, stats, people } = option
  const of = (status: string) => runs.filter((r) => r.status === status)
  const failed = of('failed')
  const problems = [
    failed.length && `${failed.length} lượt lỗi. Hãy chạy lại.`,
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

type Props = { me: Me; scenario?: Scenario; version?: Version; stale?: boolean; source: string }

export function Results({ me, scenario, version, stale, source }: Props) {
  const [loaded, setLoaded] = useState(false)
  const started = useRef(false)
  const engineer = me.role === 'engineer'
  const [options, setOptions] = useState<Option[]>([])
  const [slots, setSlots] = useState<(string | null)[]>([null, null, null])
  const [error, setError] = useState('')

  const refresh = useCallback(
    () => call<Option[]>(source).then((o) => {
      if (!started.current && scenario) { // mở kịch bản là thấy ngay kết quả mới nhất của từng cách đi
        setSlots((['nearest', 'plan', 'reroute'] as const).map((m) => o.find((x) => x.request.mode === m && x.stats)?.id ?? null))
      }
      started.current = true
      setLoaded(true)
      setOptions(o)
      setError('')
    }).catch((e: Error) => setError(e.message)), [source, scenario])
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
    <>
      {scenario && <Steps at={options.some((o) => o.approval && o.approval.status !== 'draft') ? 4 : options.some((o) => o.stats) ? 3 : 2} />}
      {engineer && scenario && !stale && loaded && <details className="card" open={!options.length}>
        <summary>{options.length ? 'Chạy thêm phương án' : 'Chọn phương án để chạy'}</summary>
        <Setup scenario={scenario} version={version} onCreated={created} />
      </details>}
      <section className="runs card">
        {scenario && <h2>Các phương án đã chạy</h2>}
        {!loaded && !error && <p role="status">Đang tải…</p>}
        {error && <p className="error" role="alert">{error}</p>}
        {loaded && !options.length && !error && <p className="note">Chưa có dữ liệu.</p>}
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
                  <span>{!scenario && o.context && <small>{o.context}</small>}{optionName(o)}<small>{vi(o.people)} người, {new Date(o.created).toLocaleString('vi')}</small></span>
                </label>
                <div className="status">
                  <div><Status option={o} /></div>
                  {engineer && isActive(o) && <button type="button" onClick={() => cancel(o.id)}>Hủy</button>}
                </div>
                {o.approval && <Decision option={o} me={me} refresh={refresh} inside={!!scenario} />}
              </li>
            )
          })}
        </ul>
      </section>
      {chosen.some((o) => o?.stats) && <Compare slots={chosen} />}
    </>
  )
}
const states = { draft: 'Nháp', pending: 'Chờ duyệt', approved: 'Đã duyệt', returned: 'Trả lại' }

function Decision({ option, me, refresh, inside }: { inside: boolean; option: Option; me: Me; refresh: () => void }) {
  const [reason, setReason] = useState('')
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)
  const sheet = option.approval!
  const own = me.id === sheet.author_id
  const ready = option.runs.length >= 3 && option.stats?.count === option.runs.length
  async function send(action: string) {
    setSending(true)
    setError('')
    try {
      await call(`/options/${option.id}/${action}`, action === 'reject' ? { reason } : {})
      setReason('')
      refresh()
    } catch (e) { setError((e as Error).message) }
    finally { setSending(false) }
  }
  return <div className="decision">
    <strong>{states[sheet.status]}{option.stale && ' · Lỗi thời'}</strong>
    {!inside && option.scenario_id && <a href={`#/scenarios/${option.scenario_id}`}>Xem kịch bản</a>}
    {sheet.reason && <small>Lý do trả lại: {sheet.reason}</small>}
    {!option.stale && own && me.role === 'engineer' && ['draft', 'returned'].includes(sheet.status) &&
      (ready ? <button disabled={sending} onClick={() => send('submit')}>Gửi duyệt</button>
        : <small>Cần ít nhất 3 lượt, tất cả đều thoát hết.</small>)}
    {!option.stale && !own && me.role === 'reviewer' && sheet.status === 'pending' && <>
      <button disabled={sending} onClick={() => send('approve')}>Duyệt</button>
      <input aria-label="Lý do trả lại" type="text" placeholder="Lý do trả lại" maxLength={500}
        value={reason} onChange={e => setReason(e.target.value)} />
      <button disabled={sending || !reason.trim()} onClick={() => send('reject')}>Trả lại</button>
    </>}
    {error && <small role="alert" className="error">{error}</small>}
  </div>
}
