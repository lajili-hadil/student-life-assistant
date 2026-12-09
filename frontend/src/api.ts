export type Lang = 'fr' | 'en' | 'ar'
export interface Turn { role: 'user' | 'assistant'; content: string }
/** Citation de l'API (src/common/schemas.py). L'ordre de la liste est celui des marqueurs [1], [2]… du texte. */
export interface Source {
  doc_id: string
  title: string
  page: number
  source_url: string
  locator_kind: string | null
  locator: Record<string, unknown> | null
}
export interface Answer { answer: string; language: Lang; refused: boolean; sources: Source[] }
export type ErrorKind = 'unreachable' | 'loading' | 'timeout' | 'invalid' | 'tooLong' | 'server'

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

const isRecord = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)

/** `sources` de la réponse ; hors contrat (absent, pas une liste) → aucune source. */
export function parseSources(raw: unknown): Source[] {
  if (!Array.isArray(raw)) return []
  return raw.filter(isRecord).map((s) => ({
    doc_id: String(s.doc_id ?? ''),
    title: String(s.title || s.doc_id || ''),
    page: typeof s.page === 'number' ? s.page : 0,
    source_url: typeof s.source_url === 'string' ? s.source_url : '',
    locator_kind: typeof s.locator_kind === 'string' ? s.locator_kind : null,
    locator: isRecord(s.locator) ? s.locator : null,
  }))
}

/** 422 de FastAPI sur `question` trop longue : detail[].type === 'string_too_long', loc contenant 'question'. */
async function questionTooLong(res: Response): Promise<boolean> {
  const body = await res.json().catch(() => null)
  const details: unknown[] = Array.isArray(body?.detail) ? body.detail : []
  return details.some((d) => isRecord(d) && d.type === 'string_too_long' && Array.isArray(d.loc) && d.loc.includes('question'))
}

export const buildHistory = (turns: Turn[]): Turn[] =>
  turns.slice(-MAX_HISTORY_TURNS).map(({ role, content }) => ({ role, content: content.slice(0, MAX_TURN_CHARS) }))

/** POST /api/chat. Pas de `language` : l'API détecte la langue (Answer.language). Ne lève que ApiError
 *  (une annulation par `signal` aussi : l'appelant la reconnaît à `signal.aborted`). */
export async function ask(question: string, history: Turn[], fetchFn: typeof fetch = fetch, signal?: AbortSignal): Promise<Answer> {
  let res: Response
  try {
    res = await fetchFn('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, history: buildHistory(history) }),
      signal,
    })
  } catch {
    throw new ApiError('unreachable')
  }
  if (res.status === 422) throw new ApiError((await questionTooLong(res)) ? 'tooLong' : 'invalid')
  if (!res.ok) throw new ApiError(kindOf(res.status))
  const body = await res.json().catch(() => null)
  if (typeof body?.answer !== 'string' || !['fr', 'en', 'ar'].includes(body.language)) throw new ApiError('server')
  return { answer: body.answer, language: body.language, refused: body.refused === true, sources: parseSources(body.sources) }
}

/** GET /api/documents : doc_id des fichiers que l'API sert. Vide si l'appel échoue (alors aucun lien /api/documents). */
export async function fetchServable(fetchFn: typeof fetch = fetch): Promise<Set<string>> {
  try {
    const res = await fetchFn('/api/documents')
    const body = res.ok ? await res.json() : null
    return new Set<string>(Array.isArray(body?.documents) ? body.documents.filter((d: unknown) => typeof d === 'string') : [])
  } catch {
    return new Set()
  }
}

export type Rating = 1 | -1
/** Corps de POST /api/feedback (src/api/feedback.py). */
export interface Feedback { question: string; language: Lang; answer: string; sources: string[]; refused: boolean; rating: Rating }

/** Respecte les limites de l'API : question 1000, réponse 10 000, 20 sources de 100 caractères. */
export function feedbackPayload(question: string, answer: Answer, rating: Rating): Feedback {
  return {
    question: question.slice(0, MAX_QUESTION_CHARS),
    language: answer.language,
    answer: answer.answer.slice(0, 10_000),
    sources: [...new Set(answer.sources.map((s) => s.doc_id.slice(0, 100)))].slice(0, 20),
    refused: answer.refused,
    rating,
  }
}

/** POST /api/feedback. `true` seulement pour 201 ; 503 (pas de base), 422 ou réseau → `false`, sans exception. */
export async function sendFeedback(feedback: Feedback, fetchFn: typeof fetch = fetch): Promise<boolean> {
  try {
    const res = await fetchFn('/api/feedback', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(feedback),
    })
    return res.status === 201
  } catch {
    return false
  }
}
