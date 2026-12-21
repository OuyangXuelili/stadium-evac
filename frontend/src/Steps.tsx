const STEPS = ['Mặt bằng', 'Kịch bản', 'Chạy mô phỏng', 'So sánh', 'Duyệt phiếu']

/** Cho biết đang ở bước nào. at: vị trí bước hiện tại, tính từ 0. */
export function Steps({ at }: { at: number }) {
  return <ol className="steps">
    {STEPS.map((name, i) => <li key={name} className={i < at ? 'done' : ''} aria-current={i === at ? 'step' : undefined}>
      <span>{i + 1}</span>{name}
    </li>)}
  </ol>
}
