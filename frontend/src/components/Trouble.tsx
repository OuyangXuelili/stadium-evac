/** Hỏng cái gì và sửa thế nào, dùng chung cho mọi trang.
 * Nhận: câu lỗi, cách tải lại; page: chưa có gì để hiện nên chiếm cả trang. */
import { Icon } from './Icon'

export function Trouble({ text, retry, page = false }: { text: string; retry: () => void; page?: boolean }) {
  const down = text.startsWith('Không kết nối được') || text.startsWith('Máy chủ chưa')
  return <div className={page ? 'trouble page' : 'trouble'} role="alert">
    {page && <h1>{down ? 'Mất kết nối với máy chủ' : 'Chưa mở được trang này'}</h1>}
    <p>{page && down ? 'Kết quả đã chạy vẫn được lưu.' : `${text.replace(/[.]$/, '')}.`}{down && ' Kiểm cửa sổ tên API còn mở không, đã tắt thì mở lại bằng run.cmd.'}</p>
    <button type="button" className={page ? 'primary' : undefined} onClick={retry}><Icon name="again" />Thử lại</button>
  </div>
}
