/** Tải dữ liệu và gửi biểu mẫu, có dòng chờ và dòng lỗi.
 * Nhận: đường dẫn API hoặc hàm lưu. Trả: nội dung trang khi đã có dữ liệu. */
import { useCallback, useEffect, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { call } from './api'

/** Tải dữ liệu một trang. every: tự tải lại sau bấy nhiêu mili giây, 0 là không. */
export function Load<T>({ path, every, children }: {
  path: string; every?: (data: T) => number; children: (data: T, reload: () => void) => ReactNode
}) {
  const [data, setData] = useState<T>()
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)
  const reload = useCallback(() => setRevision((r) => r + 1), [])
  const wait = data && every ? every(data) : 0
  useEffect(() => {
    const abort = new AbortController()
    call<T>(path, undefined, abort.signal).then((value) => {
      setData(value)
      setError('')
    }).catch((e) => { if (!abort.signal.aborted) setError(e.message) })
    return () => abort.abort()
  }, [path, revision])
  useEffect(() => {
    if (!wait) return
    const timer = setInterval(reload, wait)
    return () => clearInterval(timer)
  }, [wait, reload])
  return <>
    {error && <p role="alert" className="error">{error} <button onClick={reload}>Thử lại</button></p>}
    {data ? children(data, reload) : !error && <p role="status">Đang tải…</p>}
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
