import { lazy, Suspense } from 'react'
import type { ComponentProps } from 'react'

const Stand3D = lazy(() => import('./Stand3D'))

/** Thư viện 3D nặng nên chỉ tải khi cần. */
export function Lazy3D(props: ComponentProps<typeof Stand3D>) {
  return <Suspense fallback={<div className={`stage ${props.className ?? ''}`}><p className="wait" role="status">Đang dựng 3D…</p></div>}><Stand3D {...props} /></Suspense>
}
