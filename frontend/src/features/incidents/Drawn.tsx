/** Dòng nói rõ phần nào của hình 3D là minh họa, bấm vào thì đọc đủ phần nào là số của mô phỏng.
 * Nhận: các chỗ đã xảy ra, giây đang chiếu. Trả: một dòng mở ra được. */
import { isFire, vi } from '../../lib/api'
import type { FireArea, Scene } from '../../lib/api'
import { airAt } from '../../lib/scenes'

export function Drawn({ scenes, now, counting = false }: { scenes: Scene[]; now: number; /** Đang ghi số camera trên hình */ counting?: boolean }) {
  const fires = scenes.flatMap((one) => (isFire(one) ? [one as FireArea] : []))
  const fallen = scenes.length > fires.length
  const air = fires.map((f) => airAt(f.air, now)).find((v) => v?.reach != null)
  // không có cháy hay vật rơi thì dòng đếm ở thanh phát lại đã ghi camera mô phỏng
  if (!scenes.length) return null
  const parts = [fires.length && 'lửa, cột khói', fallen && 'mảnh vỡ, trời tối'].filter(Boolean).join(', ')
  return <details className="drawn"><summary>{parts[0].toUpperCase()}{parts.slice(1)} là hình minh họa</summary>
    {fires.length > 0 && <p>Mô hình không tính lửa lan. Phần không đi qua được đúng bằng viền cam.{air ? ` Lớp khói vẽ theo số đã nhập: lan ${vi(air.reach!)} m${air.smoke ? `, độ dày ${vi(air.smoke, 2)}/m, vẽ nhạt hơn thật để còn thấy người` : ''}.` : ''}</p>}
    {fallen && <p>Phần bị chặn đúng bằng viền đỏ. Cảnh tối đi lúc mất điện để thấy rõ đèn, mô hình không tính người đi chậm vì tối.</p>}
    {counting && <p>Số camera do mô phỏng sinh ra, chưa đếm từ video thật.</p>}
    <p>Đèn LED và camera vẽ to hơn thật. Vị trí đèn, hướng đèn, chỗ đặt camera lấy từ mô phỏng.</p>
  </details>
}
