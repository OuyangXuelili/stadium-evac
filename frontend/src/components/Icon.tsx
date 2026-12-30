/** Bộ biểu tượng nét mảnh dùng chung.
 * Nhận: tên hình. Trả: hình SVG lấy màu chữ xung quanh. */
import type { ReactNode } from 'react'

const SHAPES = {
  open: <><path d="M5 20V5a1 1 0 0 1 1-1h7v16" /><path d="M13 4.6 18 6v15l-5-1.4" /><path d="M3 20h10M15.6 13v1" /></>,
  shut: <><path d="M3 10h18v5H3zM6 15v5M18 15v5M6 10V6M18 10V6" /><path d="m7 15 3.4-5M12 15l3.4-5" /></>,
  fire: <path d="M12 3c.6 3.2 5.5 5.3 5.5 10.3A5.5 5.5 0 0 1 12 19a5.5 5.5 0 0 1-5.5-5.7c0-2 1-3.3 2.1-4.4.3 1.5 1 2.2 1.7 2.5C10 8.4 10.4 5.3 12 3Z" />,
  fallen: <><path d="M3 20h18" /><path d="m4 16 13-3.5.8 2.9L4.8 19z" /><path d="M10 3v5.5M7.5 6.3 10 8.8l2.5-2.5" /></>,
  live: <><circle cx="12" cy="12" r="1.8" /><path d="M8.2 15.8a5.4 5.4 0 0 1 0-7.6M15.8 8.2a5.4 5.4 0 0 1 0 7.6M5.5 18.5a9.2 9.2 0 0 1 0-13M18.5 5.5a9.2 9.2 0 0 1 0 13" /></>,
  full: <><path d="M4 5h4v5H4zM10 5h4v5h-4zM16 5h4v5h-4zM4 13h4v5H4zM10 13h4v5h-4zM16 13h4v5h-4z" /></>,
  ticket: <><path d="M3.5 7h17v3.2a1.9 1.9 0 0 0 0 3.6V17h-17v-3.2a1.9 1.9 0 0 0 0-3.6z" /><path d="M14.5 7v2M14.5 11v2M14.5 15v2" /></>,
  file: <><path d="M7 3h7l4 4v14H7z" /><path d="M14 3v4h4M10 12h5M10 16h5" /></>,
  stand: <path d="M3 20h18V6h-4.5v4.5H12V15H7.5v2.5H3z" />,
  whole: <path d="M2 19V8.5L6.5 7 9 8.5V19zM9.5 19V6.5L12 5l2.5 1.5V19zM15 19V8.5L17.5 7 22 8.5V19zM4.2 12h2.6M4.2 15.5h2.6M10.8 10h2.4M10.8 14h2.4M17.2 12h2.6M17.2 15.5h2.6" />,
  people: <><circle cx="9" cy="8" r="3" /><path d="M3.5 19c0-3.3 2.4-5.5 5.5-5.5s5.5 2.2 5.5 5.5M15.5 5.3a3 3 0 0 1 0 5.4M17 13.8c2.2.7 3.5 2.6 3.5 5.2" /></>,
  route: <><circle cx="6" cy="18.5" r="2" /><path d="M8 18.5h7a3.5 3.5 0 0 0 0-7H9a3.5 3.5 0 0 1 0-7h8M14.5 2 17 4.5 14.5 7" /></>,
  quick: <path d="M13 3 5 13.5h6L10.5 21 19 10.5h-6z" />,
  sure: <><path d="M4 20h16M6 16.5v-4M10 16.5V8M14 16.5v-6M18 16.5V5" /></>,
  check: <path d="m5 12.5 4.5 4.5L19 7.5" />,
  cross: <path d="M6.5 6.5l11 11M17.5 6.5l-11 11" />,
  clock: <><circle cx="12" cy="12" r="8.5" /><path d="M12 7v5.3l3.3 2" /></>,
  next: <path d="M5 12h14M13 6l6 6-6 6" />,
  back: <path d="M19 12H5M11 6l-6 6 6 6" />,
  into: <path d="m9 6 6 6-6 6" />,
  down: <path d="m6 9 6 6 6-6" />,
  play: <path d="M8 5.5v13l10.5-6.5z" fill="currentColor" />,
  pause: <path d="M8 5.5v13M16 5.5v13" strokeWidth="3.5" />,
  again: <><path d="M5 12a7 7 0 1 0 2.3-5.2L5 9" /><path d="M5 4v5h5" /></>,
  plus: <path d="M12 5v14M5 12h14" />,
  minus: <path d="M5 12h14" />,
  hall: <><path d="M4 19h16M7 19V8l5-3 5 3v11" /><path d="M10.5 19v-5h3v5" /></>,
  grass: <><path d="M3 6h18v12H3zM12 6v12" /><circle cx="12" cy="12" r="2.5" /></>,
  top: <><path d="M12 3v7M9 7l3 3 3-3" /><path d="m4 15.5 8-3.5 8 3.5-8 4z" /></>,
  fly: <><path d="M12 3v18M3 12h18" /><path d="m9.5 5.5 2.5-2.5 2.5 2.5M9.5 18.5l2.5 2.5 2.5-2.5M5.5 9.5 3 12l2.5 2.5M18.5 9.5 21 12l-2.5 2.5" /></>,
  list: <path d="M4 6h16M4 12h16M4 18h10" />,
} satisfies Record<string, ReactNode>
export type IconName = keyof typeof SHAPES

export function Icon({ name }: { name: IconName }) {
  return <svg className="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{SHAPES[name]}</svg>
}
