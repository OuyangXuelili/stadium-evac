/** Nút hủy các lượt chưa chạy xong, hỏi lại một lần vì lượt đã hủy phải xếp hàng chạy lại từ đầu.
 * Nhận: chữ trên nút, số lượt sẽ mất, việc cần làm. Trả: nút, hoặc câu hỏi kèm hai nút. */
import { useState } from 'react'

export function Stop({ text, count, onStop, link }: { text: string; count: number; onStop: () => void; link?: boolean }) {
  const [asked, setAsked] = useState(false)
  if (!asked) return <button type="button" className={link ? 'link' : undefined} onClick={() => setAsked(true)}>{text}</button>
  return <span className="sure" role="alertdialog" aria-label="Xác nhận hủy"><span>Hủy {count} lượt chưa xong? Lượt đang chạy dở sẽ mất.</span>
    <button type="button" autoFocus onClick={() => setAsked(false)}>Không, chạy tiếp</button>
    <button type="button" className="danger" onClick={() => {
      setAsked(false)
      onStop()
    }}>Hủy lượt</button></span>
}
