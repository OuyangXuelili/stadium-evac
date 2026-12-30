/** Đóng các hình H.264 đã nén thành một file mp4, mọi hình cách đều nhau.
 * Nhận: các hình đã nén, phần mô tả bộ giải mã, khổ hình, số hình mỗi giây. Trả: file mp4 mở được bằng trình xem thường. */
export type Shot = { data: Uint8Array<ArrayBuffer>; key: boolean }

const bytes = (size: number, ...values: number[]) => values.flatMap((v) => Array.from({ length: size }, (_, i) => Math.floor(v / 256 ** (size - 1 - i)) % 256))
const u32 = (...v: number[]) => bytes(4, ...v)
const u16 = (...v: number[]) => bytes(2, ...v)
const text = (s: string) => [...s].map((c) => c.charCodeAt(0))
const box = (name: string, ...inside: number[][]) => {
  const all = inside.flat()
  return [...u32(all.length + 8), ...text(name), ...all]
}
const full = (name: string, flags: number, ...inside: number[][]) => box(name, u32(flags), ...inside)
const MATRIX = u32(0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000)

export function toMp4(shots: Shot[], avcC: Uint8Array, wide: number, high: number, fps: number) {
  // mỗi giây hình là một cụm, để kéo tới đoạn nào cũng nhanh
  const groups = Array.from({ length: Math.ceil(shots.length / fps) }, (_, i) => shots.slice(i * fps, (i + 1) * fps))
  const [scale, each] = [fps * 1000, 1000]
  const long = shots.length * each
  const entry = box('avc1', u32(0), u16(0, 1), u32(0, 0, 0, 0), u16(wide, high), u32(0x480000, 0x480000, 0), u16(1), Array<number>(32).fill(0), u16(24, 0xffff), box('avcC', [...avcC]))
  const tail = shots.length % fps
  const spread = [...(groups.length > (tail ? 1 : 0) ? u32(1, fps, 1) : []), ...(tail ? u32(groups.length, tail, 1) : [])]
  const keys = shots.flatMap((s, i) => (s.key ? [i + 1] : []))
  const moov = (starts: number[]) => box('moov',
    full('mvhd', 0, u32(0, 0, scale, long, 0x10000), u16(0x100, 0), u32(0, 0), MATRIX, u32(0, 0, 0, 0, 0, 0, 2)),
    box('trak', full('tkhd', 3, u32(0, 0, 1, 0, long, 0, 0), u16(0, 0, 0, 0), MATRIX, u32(wide * 65536, high * 65536)),
      box('mdia', full('mdhd', 0, u32(0, 0, scale, long), u16(0x55c4, 0)), full('hdlr', 0, u32(0), text('vide'), u32(0, 0, 0), [0]),
        box('minf', full('vmhd', 1, u32(0, 0)), box('dinf', full('dref', 0, u32(1), full('url ', 1))),
          box('stbl', full('stsd', 0, u32(1), entry), full('stts', 0, u32(1, shots.length, each)), full('stss', 0, u32(keys.length, ...keys)),
            full('stsc', 0, u32(spread.length / 12), spread), full('stsz', 0, u32(0, shots.length, ...shots.map((s) => s.data.length))), full('stco', 0, u32(starts.length, ...starts)))))))
  const head = box('ftyp', text('isom'), u32(512), text('isomavc1mp41'))
  let at = head.length + moov(groups.map(() => 0)).length + 8
  const starts = groups.map((g) => {
    const start = at
    at += g.reduce((n, s) => n + s.data.length, 0)
    return start
  })
  const size = shots.reduce((n, s) => n + s.data.length, 8)
  return new Blob([new Uint8Array([...head, ...moov(starts), ...u32(size), ...text('mdat')]), ...shots.map((s) => s.data)], { type: 'video/mp4' })
}
