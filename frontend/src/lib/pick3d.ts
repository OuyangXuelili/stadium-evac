/** Bấm vào khán đài 3D trúng lối ra nào, chỗ nào trên hàng ghế. Dùng chung cho bản một khu và cả khán đài.
 * Nhận: khán đài đã dựng, tia từ mắt qua con trỏ. Trả: tên lối ra, hoặc tọa độ mét trên mặt bằng của khu. */
import * as THREE from 'three'
import type { Layout } from './api'
import type { standBody } from './stand3d'

/** marks: hình các sự cố đã đặt, để bấm trúng hình là trúng chỗ đó. */
export function picker(layout: Layout, { group, height, steps }: ReturnType<typeof standBody>, marks: THREE.Object3D) {
  // vùng bấm của lối ra cao và rộng hơn cửa, ôm cả nhãn; không vẽ ra
  const unseen = new THREE.MeshBasicMaterial({ visible: false })
  const hits = Object.entries(layout.exits).map(([door, ring]) => {
    const [xs, y] = [ring.map((p) => p[0]), Math.min(...ring.map((p) => p[1]))]
    const [l, r] = [Math.min(...xs), Math.max(...xs)]
    const tall = layout.wells.length ? 7 : 4.5
    const box = new THREE.Mesh(new THREE.BoxGeometry(Math.max(r - l, 4.6), tall, 2), unseen)
    box.position.set((l + r) / 2, height((l + r) / 2, y) + tall / 2, -y)
    box.name = door
    group.add(box)
    return box
  })
  // chỗ bấm trên phần có hàng ghế; hành lang và nhãn thì bỏ qua
  const rows = layout.seats.map((p) => p[1])
  const [low, high] = [rows.reduce((a, b) => Math.min(a, b)) - 0.6, rows.reduce((a, b) => Math.max(a, b)) + 0.6]
  return {
    doorAt: (ray: THREE.Raycaster) => ray.intersectObjects(hits, false)[0]?.object.name ?? null,
    /** quick: rê chuột thì chỉ dò mặt bậc cho nhẹ, bấm mới dò cả ghế và hình sự cố. far: cách mắt bao xa, để so khu nào ở trước. */
    spotAt(ray: THREE.Raycaster, quick = false): { at: [number, number]; far: number } | null {
      const hit = (quick ? ray.intersectObject(steps) : [...ray.intersectObject(marks), ...ray.intersectObject(group)]).find((h) => h.object instanceof THREE.Mesh && !hits.includes(h.object as (typeof hits)[number]))
      if (!hit) return null
      const p = group.worldToLocal(hit.point.clone())
      return -p.z >= low && -p.z <= high ? { at: [p.x, -p.z], far: hit.distance } : null
    },
  }
}
