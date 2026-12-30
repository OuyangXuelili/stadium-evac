/** Các khung hình của một lượt. Không đổi được nên tải một lần, chỉ giữ vài lượt vì bản ghi nặng.
 * Nhận: mã lượt. Trả: khung hình, câu báo lỗi. */
import { useEffect, useState } from 'react'
import { call } from './api'
import type { Frames } from './api'

const MOST = 4
export function useFrames<T = Frames>(run?: string) {
  const [got, setGot] = useState<Record<string, T>>({})
  const [error, setError] = useState('')
  const have = !!run && run in got
  useEffect(() => {
    if (!run || have) return
    const abort = new AbortController()
    call<T>(`/runs/${run}/frames`, undefined, abort.signal).then((f) => {
      setGot((all) => ({ ...Object.fromEntries(Object.entries(all).slice(1 - MOST)), [run]: f }))
      setError('')
    }).catch((e: Error) => { if (!abort.signal.aborted) setError(e.message) })
    return () => abort.abort()
  }, [run, have])
  return { frames: run ? got[run] : undefined, error }
}
