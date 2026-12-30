/** Tải dữ liệu của một đường dẫn, có sẵn thì hiện ngay rồi mới hỏi lại máy chủ.
 * Nhận: đường dẫn, khoảng tự tải lại. Trả: dữ liệu, câu báo lỗi, hàm tải lại. */
import { useCallback, useEffect, useState } from 'react'
import { call, loaded } from './api'

/** path: null là chưa cần tải. every: tự tải lại sau bấy nhiêu mili giây, 0 là không. */
export function useLoad<T>(path: string | null, every?: (data: T) => number) {
  const [got, setGot] = useState<{ path: string; data: T } | null>(null)
  // đổi đường dẫn thì không hiện dữ liệu của đường dẫn cũ
  const data = got && got.path === path ? got.data : path ? loaded.get(path) as T | undefined : undefined
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)
  const reload = useCallback(() => setRevision((r) => r + 1), [])
  const wait = data && every ? every(data) : 0
  const [last, setLast] = useState<{ took: number } | null>(null) // lần hỏi gần nhất mất bao lâu
  useEffect(() => {
    if (!path) return
    const abort = new AbortController()
    const began = performance.now()
    call<T>(path, undefined, abort.signal).then((value) => {
      // nội dung không đổi thì giữ vật cũ, để bản 3D không phải dựng lại
      const known = loaded.get(path)
      const same = known !== undefined && JSON.stringify(known) === JSON.stringify(value)
      if (!same) loaded.set(path, value)
      setGot({ path, data: same ? known as T : value })
      setError('')
    }).catch((e) => { if (!abort.signal.aborted) setError(e.message) })
      .finally(() => { if (!abort.signal.aborted) setLast({ took: performance.now() - began }) })
    return () => abort.abort()
  }, [path, revision])
  useEffect(() => {
    // máy chủ trả lời xong mới hẹn lần sau, đang chậm thì hỏi thưa ra, để câu hỏi không dồn lại
    if (!wait || !last) return
    const timer = setTimeout(reload, Math.max(wait, last.took * 3))
    return () => clearTimeout(timer)
  }, [wait, last, reload])
  return { data, error, reload }
}
