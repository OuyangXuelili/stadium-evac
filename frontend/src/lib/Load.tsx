/** Tải dữ liệu và gửi biểu mẫu, có dòng chờ và dòng lỗi.
 * Nhận: đường dẫn API hoặc hàm lưu. Trả: nội dung trang khi đã có dữ liệu. */
import { useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { Trouble } from '../components/Trouble'
import { useLoad } from './useLoad'

/** Tải dữ liệu một trang. every: tự tải lại sau bấy nhiêu mili giây, 0 là không. */
export function Load<T>({ path, every, children }: {
  path: string; every?: (data: T) => number; children: (data: T, reload: () => void) => ReactNode
}) {
  const { data, error, reload } = useLoad<T>(path, every)
  return <>
    {error && <Trouble text={error} retry={reload} page={!data} />}
    {data ? children(data, reload) : !error && <p className="wait" role="status">Đang tải…</p>}
  </>
}

export function Form({ children, button, save, className = 'entry', disabled }: {
  children?: ReactNode; button: string; save: (values: FormData) => Promise<void>; className?: string; disabled?: boolean
}) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = e.currentTarget
    setBusy(true)
    setError('')
    try {
      await save(new FormData(form))
      form.reset()
    } catch (err) { setError((err as Error).message) }
    finally { setBusy(false) }
  }
  return <form className={className} onSubmit={submit}>
    {children}
    <button className="primary" disabled={busy || disabled}>{busy ? 'Đang gửi…' : button}</button>
    {error && <p role="alert" className="error">{error}</p>}
  </form>
}
