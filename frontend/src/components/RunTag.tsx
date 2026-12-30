/** Dòng ghi rõ lượt đang chiếu: kịch bản, cách đi, seed, lõi, mã lượt. Mỗi hình trên web là của đúng một lượt, nên phải đọc ra được là lượt nào.
 * Nhận: tên kịch bản, cách đi, các lượt đã xong, lượt đang chiếu. Trả: dòng chữ và ô đổi lượt. */
import { clock, coreOf } from '../lib/api'

export type Filmed = { id: string; seed: number; engine_version?: string; time: number }

export function RunTag({ name, mode, runs, shown, onPick, film }: { name: string; mode: string; runs: Filmed[]; shown: string; onPick: (id: string) => void
  /** Nút quay video, chỉ có ở bản 3D cả khán đài */
  film?: { on: boolean; error: string; toggle: () => void } }) {
  const run = runs.find((r) => r.id === shown)
  if (!run) return null
  return <p className="runtag"><span>Đang chiếu: <strong>{name}</strong>, {mode[0].toLowerCase() + mode.slice(1)}</span>
    {runs.length > 1 ? <label>Lượt <select value={shown} onChange={(e) => onPick(e.target.value)}>
      {runs.toSorted((a, b) => a.seed - b.seed).map((r) => <option key={r.id} value={r.id}>seed {r.seed}, {clock(r.time)}</option>)}
    </select></label> : <span>Seed {run.seed}</span>}
    {run.engine_version && <span>Lõi {coreOf(run.engine_version)}</span>}<span>Mã lượt {run.id.slice(0, 8)}</span>
    {film && <button type="button" className="link" onClick={film.toggle}>{film.on ? 'Dừng và lưu video' : 'Quay video'}</button>}
    {film?.error && <span className="error" role="alert">{film.error}</span>}</p>
}
