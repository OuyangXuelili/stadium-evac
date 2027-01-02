/** Gửi câu hỏi cho agent và giữ các câu hỏi đáp trước để hỏi nối tiếp.
 * Nhận: câu hỏi, các câu đã hỏi. Trả: câu trả lời kèm nguồn, hoặc câu báo lỗi. */
import { call } from '../../lib/api'

export type Ready = { on: true; model: string } | { on: false; why: string }
export type Answer = {
  answer: string
  /** Mô hình viết sai số nên máy chủ dùng câu ghép sẵn từ số liệu */
  by_rule: boolean
  warnings: string[]
  sources: { tool: string; about: string }[]
  draft: null | { name: string; headcount_id: string; blocked: string[] }
}
/** Một lần hỏi. Chưa có answer và error là đang chờ. */
export type Turn = { id: number; question: string; answer?: Answer; error?: string }

/** Máy chủ nhận nhiều nhất 6 câu cũ, mỗi câu trả lời tối đa 4000 chữ. */
const BEFORE = 6
export const beforeOf = (turns: Turn[]) => turns.flatMap((t) => (t.answer ? [{ question: t.question, answer: t.answer.answer.slice(0, 4000) }] : [])).slice(-BEFORE)

export async function ask(question: string, turns: Turn[], signal?: AbortSignal): Promise<Pick<Turn, 'answer' | 'error'>> {
  try {
    return { answer: await call<Answer>('/questions', { question, before: beforeOf(turns) }, signal) }
  } catch (e) {
    return { error: (e as Error).message }
  }
}

/** Tên các nguồn đã tra, bỏ những lần tra không có số và những tên trùng nhau. */
export const sourcesOf = (a: Answer) => [...new Set(a.sources.map((s) => s.about).filter((s) => s !== 'chưa có'))]
