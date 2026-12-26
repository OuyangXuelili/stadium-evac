/** Thao tác đặt và bỏ các chỗ cháy, vật rơi, dùng chung ở luồng chính, trang tạo kịch bản và trang cả tầng.
 * Nhận: mặt bằng, các chỗ đã đặt, đang đặt loại nào. Trả: hàm bấm, kéo, thêm, bỏ, đặt lại. */
import { useState } from 'react'
import type { Layout, Place, Point } from './api'
import { add, draw, namesOf, press } from './hazards'
import type { Tool } from './hazards'

/** Bỏ nhầm thì đặt lại được. */
export function usePlacing(layout: Layout, items: Place[], tool: Tool | null, onItems: (items: Place[]) => void) {
  const [undo, setUndo] = useState<{ name: string; before: Place[]; after: Place[] } | null>(null)
  const drop = (i: number) => {
    const after = items.filter((_, k) => k !== i)
    setUndo({ name: namesOf(items)[i], before: items, after })
    onItems(after)
  }
  return {
    drop,
    /** Còn đúng như lúc vừa bỏ thì mới cho đặt lại, để không đè lên chỗ đặt sau đó */
    undo: undo && JSON.stringify(undo.after) === JSON.stringify(items) ? { name: undo.name, act: () => onItems(undo.before) } : null,
    press: tool ? (x: number, y: number) => {
      const next = press(layout, items, tool, x, y)
      if (next.gone != null) drop(next.gone)
      else onItems(next.items)
    } : undefined,
    draw: tool ? (a: Point, b: Point) => onItems(draw(layout, items, tool, a, b)) : undefined,
    add: (kind: Tool) => onItems(add(layout, items, kind)),
  }
}
