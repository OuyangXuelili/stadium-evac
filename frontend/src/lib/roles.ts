/** Tên vai của người dùng, đặt theo việc họ làm ở sân.
 * Nhận: mã vai máy chủ trả về. Trả: tên để hiện, và các vai được chọn khi tạo tài khoản. */
import type { Role } from './api'

/** Bài toán chỉ cần hai vai: người lập phương án và người duyệt phương án. Hai vai còn lại máy chủ vẫn giữ nên vẫn phải có tên. */
export const ROLES: Record<Role, string> = {
  engineer: 'Điều phối sơ tán', reviewer: 'Trưởng ban an toàn', admin: 'Quản lý tài khoản', viewer: 'Chỉ xem',
}
/** Vai cho tài khoản mới. now: vai đang giữ, để đổi vai cho tài khoản cũ không bị mất lựa chọn hiện tại. */
export const pickable = (now?: Role): Role[] => [...new Set<Role>([...(now ? [now] : []), 'engineer', 'reviewer'])]
