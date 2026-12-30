/** Khói, khí độc và nhiệt của đám cháy: ô nhập số theo mốc thời gian, và số người bị ảnh hưởng.
 * Không điền sẵn số nào: người dùng phải lấy từ phần mềm cháy hoặc kỹ sư phòng cháy và ghi rõ nguồn.
 * Nhận: số đã nhập, kết quả các lượt. Trả: số mới, các dòng kết quả. */
import { many, vi } from '../../lib/api'
import type { Air, AirLevel, Exposure } from '../../lib/api'

const FIELDS: { key: Exclude<keyof AirLevel, 'at'>; name: string; unit: string; max: number }[] = [
  { key: 'power', name: 'Công suất cháy', unit: 'kW', max: 1_000_000 },
  { key: 'reach', name: 'Khói lan tới', unit: 'm', max: 500 },
  { key: 'smoke', name: 'Độ dày khói', unit: '1/m', max: 100 },
  { key: 'co', name: 'CO', unit: 'ppm', max: 100_000 },
  { key: 'co2', name: 'CO₂', unit: '%', max: 100 },
  { key: 'o2', name: 'O₂', unit: '%', max: 21 },
]
const empty = (at: number): AirLevel => ({ at, power: null, reach: null, smoke: null, co: null, co2: null, o2: null })

export function AirFields({ value, from, onChange }: { value: Air | null; from: number; onChange: (v: Air | null) => void }) {
  const change = (i: number, part: Partial<AirLevel>) => value && onChange({ ...value, levels: value.levels.map((v, k) => (k === i ? { ...v, ...part } : v)) })
  const cell = (n: number) => (Number.isFinite(n) ? n : null)
  return <>
    <label className="check"><input type="checkbox" checked={!!value} onChange={() => onChange(value ? null : { source: '', radiative: null, levels: [empty(from || 0)] })} />Tính thêm khói, khí độc và nhiệt</label>
    {value && <>
      <label><span>Số liệu lấy từ đâu</span><input type="text" required minLength={3} maxLength={300} placeholder="Ví dụ: tên bài chạy FDS, người cung cấp" value={value.source} onChange={(e) => onChange({ ...value, source: e.target.value })} /></label>
      {value.levels.map((v, i) => <fieldset key={i} className="level">
        <legend>Mốc {i + 1}</legend>
        <label>Từ giây<input type="number" required min={i ? value.levels[i - 1].at + 1 : 0} max={1800} value={Number.isFinite(v.at) ? v.at : ''} onChange={(e) => change(i, { at: e.target.valueAsNumber })} /></label>
        {FIELDS.map((f) => <label key={f.key}>{f.name} ({f.unit})<input type="number" min={0} max={f.max} step="any" value={v[f.key] ?? ''} onChange={(e) => change(i, { [f.key]: cell(e.target.valueAsNumber) })} /></label>)}
        {value.levels.length > 1 && <button type="button" onClick={() => onChange({ ...value, levels: value.levels.filter((_, k) => k !== i) })}>Bỏ mốc {i + 1}</button>}
      </fieldset>)}
      <p><button type="button" onClick={() => onChange({ ...value, levels: [...value.levels, empty((value.levels.at(-1)?.at || 0) + 30)] })}>Thêm mốc</button></p>
      <label><span>Phần công suất thành bức xạ (0 đến 1)</span><input type="number" min={0.01} max={1} step="any" required={value.levels.some((v) => v.power)} value={value.radiative ?? ''} onChange={(e) => onChange({ ...value, radiative: cell(e.target.valueAsNumber) })} /></label>
      <p className="note">Mỗi mốc giữ nguyên tới mốc sau. Ô nào chưa có số thì để trống, phần đó không được tính. Khói coi như đều nhau trong khoảng đã nhập quanh vùng cháy, chưa tính gió và khói bay lên cao.</p>
    </>}
  </>
}

const ROWS: [keyof Exposure, string][] = [
  ['in_smoke', 'Có lúc đi trong khói'],
  ['dim', 'Có lúc chỉ thấy dưới 10 m'],
  ['hot', 'Có lúc chịu nhiệt trên 2,5 kW/m²'],
  ['down', 'Không tự đi được nữa vì khí độc'],
]

/** Các dòng trong bảng trước và sau khi cháy. */
export function ExposureRows({ seen }: { seen: Exposure }) {
  return <>{ROWS.map(([key, name]) => <tr key={key}><th scope="row">{name}</th><td>–</td><td className={key === 'down' && seen.down ? 'bad' : ''}>{many(seen[key])} người</td></tr>)}</>
}

/** Cùng số đó, viết thành câu cho trang cả tầng. */
export function ExposureText({ runs, digits }: { runs: Exposure[]; digits: number }) {
  const mean = (key: keyof Exposure) => runs.reduce((n, r) => n + r[key], 0) / runs.length
  return <p>{ROWS.map(([key, name]) => `${name}: ${vi(mean(key), digits)} người`).join('. ')}.</p>
}
