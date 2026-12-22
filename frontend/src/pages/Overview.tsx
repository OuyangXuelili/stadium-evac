import { useEffect, useState } from 'react'
import { describe, getLayout, isActive, optionName, vi } from '../lib/api'
import type { AnySpec, Layout, Me, Overview as Data } from '../lib/api'
import { StandMap } from '../components/StandMap'

/** Mặt bằng chỉ để xem. */
export function Plan({ spec, label }: { spec: AnySpec; label: string }) {
  const [layout, setLayout] = useState<Layout | null>(null)
  useEffect(() => {
    const abort = new AbortController()
    getLayout(spec, [], abort.signal).then(setLayout).catch(() => {})
    return () => abort.abort()
  }, [spec])
  return layout ? <StandMap layout={layout} blocked={[]} label={label} /> : <div className="blank" />
}

export function Overview({ data, me }: { data: Data; me: Me }) {
  const tiles: [string, number, string][] = [
    ['Khán đài', data.stands, '#/venues'], ['Kịch bản', data.scenarios, '#/venues'],
    ['Phiếu chờ duyệt', data.pending, '#/approvals'], ['Phiếu đã duyệt', data.approved, '#/approvals'],
  ]
  return <>
    <h1>Tổng quan</h1>
    <div className="tiles">{tiles.map(([name, n, href]) =>
      <a key={name} href={href} className="card tile"><strong>{vi(n)}</strong>{name}</a>)}</div>
    <h2>Khán đài</h2>
    {!data.stand_list.length && <p className="note">Chưa có khán đài. {me.role === 'engineer'
      ? <a href="#/venues">Thêm sân và khán đài đầu tiên</a> : 'Kỹ sư cần thêm sân và khán đài trước.'}</p>}
    <div className="cards">{data.stand_list.map((s) => <a key={s.id} href={`#/stands/${s.id}`} className="card">
      {s.spec ? <Plan spec={s.spec} label={`Mặt bằng ${s.name}`} /> : <div className="blank">Chưa có mặt bằng</div>}
      <strong>{s.name}</strong><small>{s.venue}{s.spec && ` · ${describe(s.spec)}`}</small>
    </a>)}</div>
    <h2>Kết quả gần đây</h2>
    {data.recent.length ? <ul className="recent">{data.recent.map((o) => <li key={o.id}><a href={`#/scenarios/${o.scenario_id}`}>
      <span>{optionName(o)}<small>{o.context} · {vi(o.people)} người</small></span>
      <strong>{isActive(o) ? 'Đang chạy' : o.stats?.total_time ? `${vi(o.stats.total_time.mean)} giây` : 'Chưa có kết quả'}</strong>
    </a></li>)}</ul> : <p className="note">Chưa chạy phương án nào.</p>}
  </>
}
