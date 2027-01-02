/** Chương trình chạy mô phỏng có đang mở không, còn bao nhiêu lượt chờ. Tự cập nhật 5 giây một lần. */
import { vi } from '../lib/api'
import type { Queue } from '../lib/api'
import { Load } from '../lib/Load'

export function QueueState() {
  return <Load<Queue> path="/queue" every={() => 5000}>{(q) => q.workers === 0
    ? <p className="bad">Chương trình chạy mô phỏng chưa mở. {vi(q.queued)} lượt đang chờ và sẽ tự chạy khi mở lại bằng run.cmd.</p>
    : <p className="note">Cả hàng đợi: {vi(q.running)} lượt đang chạy, {vi(q.queued)} lượt chờ.{!q.same_core && ' Chương trình chạy mô phỏng đang dùng lõi cũ, hãy tắt rồi mở lại.'}</p>}</Load>
}
