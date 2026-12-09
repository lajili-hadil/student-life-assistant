export type Lang = 'fr' | 'en' | 'ar'
export interface Turn { role: 'user' | 'assistant'; content: string }
export interface Answer { answer: string; language: Lang; refused: boolean }
export type ErrorKind = 'unreachable' | 'loading' | 'timeout' | 'invalid' | 'server'

// Limites de validation de l'API (src/api/main.py)
export const MAX_QUESTION_CHARS = 1000
const MAX_HISTORY_TURNS = 10
const MAX_TURN_CHARS = 4000

export class ApiError extends Error {
  kind: ErrorKind
  constructor(kind: ErrorKind) {
    super(kind)
    this.kind = kind
  }
}

const kindOf = (status: number): ErrorKind =>
  status === 503 ? 'loading' : status === 504 ? 'timeout' : status === 422 ? 'invalid' : 'server'

export const buildHistory = (turns: Turn[]): Turn[] =>
  turns.slice(-MAX_HISTORY_TURNS).map(({ role, content }) => ({ role, content: content.slice(0, MAX_TURN_CHARS) }))

/** POST /api/chat. Pas de `language` : l'API détecte la langue (Answer.language). Ne lève que ApiError. */
export async function ask(question: string, history: Turn[], fetchFn: typeof fetch = fetch): Promise<Answer> {
  let res: Response
  try {
    res = await fetchFn('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, history: buildHistory(history) }),
    })
  } catch {
    throw new ApiError('unreachable')
  }
  if (!res.ok) throw new ApiError(kindOf(res.status))
  const body = await res.json().catch(() => null)
  if (typeof body?.answer !== 'string' || !['fr', 'en', 'ar'].includes(body.language)) throw new ApiError('server')
  return { answer: body.answer, language: body.language, refused: body.refused === true }
}
