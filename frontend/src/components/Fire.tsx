/** Vùng cháy: ô chọn vùng, kết quả trước và sau khi cháy, hành vi từng nhóm người.
 * Nhận: vùng đang chọn, các phương án có và không có cháy. Trả: vùng mới, các bảng so sánh. */
import { useState } from 'react'
import { call, clock, GROUPS, vi } from '../lib/api'
import { AirFields, ExposureRows } from './Smoke'
import type { FireArea, Group, Option, ScenarioPage } from '../lib/api'

const NO_SMOKE = 'Chỉ tính việc mất lối đi, chưa tính khói và nhiệt vì chưa nhập số liệu đám cháy.'
const WITH_SMOKE = 'Khói, khí độc và nhiệt tính theo số đã nhập. Kết quả không dùng để nói khán đài an toàn hay không.'

export function FireFields({ value, rows, bounds, onChange }: { value: FireArea; rows: number; bounds: [number, number]; onChange: (v: FireArea) => void }) {
  const number = (label: string, v: number, min: number, max: number, step: number, set: (n: number) => FireArea) => <label>{label}
    <input type="number" required min={min} max={max} step={step} value={Number.isFinite(v) ? v : ''} onChange={(e) => onChange(set(e.target.valueAsNumber))} /></label>
  return <>
    <div className="doors">
      {number('từ mét', value.left, bounds[0], value.right - 0.1, 0.1, (left) => ({ ...value, left }))}
      {number('đến mét', value.right, value.left + 0.1, bounds[1], 0.1, (right) => ({ ...value, right }))}
      {number('từ hàng', value.row_from, 1, value.row_to, 1, (row_from) => ({ ...value, row_from }))}
      {number('đến hàng', value.row_to, value.row_from, rows, 1, (row_to) => ({ ...value, row_to }))}
    </div>
    <label><span>Không đi qua được sau hiệu lệnh (giây)</span><input type="number" required min={1} max={1800} value={value.at || ''} onChange={(e) => onChange({ ...value, at: e.target.valueAsNumber || 0 })} /></label>
    <label><span>Tới gần bao nhiêu mét thì biết lối bị chặn</span><input type="number" required min={1} max={50} value={value.see || ''} onChange={(e) => onChange({ ...value, see: e.target.valueAsNumber || 0 })} /></label>
    <p className="note">Bấm lên khán đài để dời vùng cháy. Vùng chạm vào lối bậc nào thì lối đó mất cả bề rộng. Mức 10 m lấy theo tầm nhìn thiết kế cho không gian lớn, không phải số đo hành vi. {!value.air && NO_SMOKE}</p>
    <AirFields value={value.air ?? null} from={value.at} onChange={(air) => onChange({ ...value, air })} />
  </>
}

/** Trước và sau khi cháy, cùng khán giả. before bỏ trống khi tình huống không cháy chưa được chạy. */
export function FireResult({ after, before }: { after?: Option; before?: Option }) {
  const seen = after?.stats?.incident
  if (!after || !seen) return null
  const calm = before?.stats?.total_time
  return <section>
    <h2>Trước và sau khi có cháy</h2>
    <div className="scroll" tabIndex={0} role="region" aria-label="Không cháy và có cháy"><table>
      <thead><tr><th /><th>Không cháy</th><th>Có cháy</th></tr></thead>
      <tbody>
        <tr><th scope="row">Người cuối ra được, trung bình</th><td>{calm ? clock(calm.mean) : 'Chưa có'}</td><td>{clock(seen.last_out)}</td></tr>
        <tr><th scope="row">Người cuối ra được, lâu nhất</th><td>{calm ? clock(calm.max) : 'Chưa có'}</td><td>{clock(seen.last_max)}</td></tr>
        <tr><th scope="row">Còn trong vùng cháy lúc vùng bị chặn</th><td>–</td><td className={seen.hit ? 'bad' : ''}>{vi(seen.hit, 1)} người</td></tr>
        <tr><th scope="row">Hết đường ra, cần cứu hộ</th><td>–</td><td className={seen.cut_off ? 'bad' : ''}>{vi(seen.cut_off, 1)} người</td></tr>
        <tr><th scope="row">Đổi sang lối khác</th><td>–</td><td>{vi(seen.rerouted, 1)} người</td></tr>
        {seen.exposure && <ExposureRows seen={seen.exposure} />}
        <tr><th scope="row">Số lượt</th><td>{before?.stats ? before.stats.count + before.stats.stuck : 0}</td><td>{seen.runs}</td></tr>
      </tbody></table></div>
    {before?.old_core && <p className="note">Lượt không cháy chạy bằng phiên bản mô phỏng cũ, cần chạy lại trước khi so.</p>}
    <p className="note">Người còn trong vùng cháy được đếm riêng, không coi là đã thoát và mô phỏng không kết luận họ ra sao. {seen.exposure ? WITH_SMOKE : NO_SMOKE}</p>
  </section>
}

/** Mỗi nhóm đi thế nào: tốc độ, lúc đứng dậy, đổi lối, đi cùng cặp. runs: tên và phương án, theo thứ tự trước, sau. */
export function GroupBehaviour({ runs, picked, onPick }: { runs: { name: string; option: Option }[]; picked: Group | null; onPick: (g: Group | null) => void }) {
  const groups = (Object.keys(GROUPS) as Group[]).filter((g) => runs.some((r) => r.option.stats?.groups[g]))
  if (!runs.some((r) => groups.some((g) => r.option.stats?.groups[g]?.speed != null))) return null
  const shown = picked ? [picked] : groups
  const chairs = runs.map((r) => r.option.stats?.chairs).find(Boolean)
  return <section>
    <h2>Hành vi từng nhóm người</h2>
    <div role="group" aria-label="Nhóm người" className="doors groups">
      <button type="button" aria-pressed={!picked} onClick={() => onPick(null)}>Mọi nhóm</button>
      {groups.map((g) => <button key={g} type="button" aria-pressed={picked === g} onClick={() => onPick(picked === g ? null : g)}>{GROUPS[g]}</button>)}
      {!groups.includes('wheelchair') && <button type="button" disabled>{GROUPS.wheelchair}: {chairs?.waiting ? `${chairs.waiting} chờ nhân viên tại khoang` : 'khu này chưa có khoang'}</button>}
    </div>
    <div className="scroll" tabIndex={0} role="region" aria-label="Hành vi từng nhóm"><table>
      <thead><tr><th>Nhóm</th><th>Tình huống</th><th>Số người</th><th>Tốc độ</th><th>Một nửa đứng dậy trước</th><th>Đổi lối</th><th>Cách người đi cùng quá 5 m</th><th>Người cuối ra</th></tr></thead>
      <tbody>{shown.flatMap((g) => runs.map(({ name, option }) => {
        const s = option.stats?.groups[g]
        return <tr key={g + option.id}><th scope="row">{GROUPS[g]}</th><td>{name}</td>
          {s ? <><td>{vi(s.people)}{!!s.remaining && <small className="bad">{vi(s.remaining, 1)} không ra được</small>}</td>
            <td>{s.speed == null ? '–' : `${vi(s.speed, 2)} m/s`}</td><td>{s.start == null ? '–' : clock(s.start)}</td><td>{s.switched == null ? '–' : `${vi(s.switched, 1)} người`}</td>
            <td>{!s.paired ? 'Đi một mình' : `${vi(s.apart ?? 0, 1)} trong ${vi(s.paired)} người có cặp`}</td><td>{clock(s.total_time.mean)}</td></>
            : <td colSpan={6}>Chưa có số</td>}</tr>
      }))}</tbody></table></div>
    <p className="note">Tốc độ là tốc độ trên đường phẳng khi không ai cản; hai người đi cùng thì theo người chậm hơn. Nguồn từng số ở docs/doi-tuong.md. {chairs ? `Xe lăn và người đi cùng tính là một khối, đi lối phẳng riêng, nhân viên cho vào lối cách nhau 3 giây. Vị trí khoang là đề xuất, chưa phải hiện trạng của sân.${chairs.waiting ? ` ${chairs.waiting} xe ở lại khoang chờ nhân viên vì lối không bậc bị đóng, không tính là đã ra.` : ''}` : 'Khu này chưa có khoang xe lăn nên người dùng xe lăn chưa được mô phỏng, xem phiếu hỗ trợ.'}</p>
  </section>
}

/** Tạo và chạy đúng tình huống này khi không có cháy, để có số so sánh. */
export function RunBefore({ data, repeats }: { data: ScenarioPage; repeats: number }) {
  const [state, setState] = useState<'idle' | 'busy' | 'sent'>('idle')
  const [error, setError] = useState('')
  const { scenario, headcount, version } = data
  if (!headcount) return null
  if (state === 'sent') return <p className="note" role="status">Đã xếp {repeats} lượt không cháy vào hàng đợi. Chạy xong thì mở lại trang này để so.</p>
  return <p><button type="button" disabled={state === 'busy'} onClick={async () => {
    setState('busy')
    setError('')
    try {
      const name = `${scenario.name.slice(0, 100)}, không cháy`
      const made = await call<{ id: string }>(`/stand-versions/${version.id}/scenarios`, { name, blocked: scenario.blocked, headcount_id: headcount.id, narrowed: scenario.narrowed ?? [] })
      await call(`/scenarios/${made.id}/runs`, { mode: 'nearest', repeats, plan: null })
      setState('sent')
    } catch (e) {
      setError((e as Error).message)
      setState('idle')
    }
  }}>Chạy tình huống không cháy để so</button>{error && <span className="error" role="alert">{error}</span>}</p>
}
