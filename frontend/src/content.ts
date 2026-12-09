/** GET /api/procedures et GET /api/clubs (src/api/content.py) : contenus de M4, rédigés en français. */

export interface DocRef { doc_id: string; page: number | null; title: string }
export interface Step { order: number; action: string; source: DocRef | null }
export interface Procedure {
  id: string
  title: string
  scope: string
  pieces: string[]
  steps: Step[]
  contact: { service: string | null; email: string | null; note: string | null }
  unknown: string[]
}
export interface Club { id: string; name: string; period: string | null; source: DocRef | null }
export interface ClubEvent { id: string; title: string; date: string | null; warning: string | null; source: DocRef | null }
export interface ClubsData { clubs: Club[]; events: ClubEvent[] }

const isRecord = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)
const str = (v: unknown): string => (typeof v === 'string' ? v : '')
const strOrNull = (v: unknown): string | null => (typeof v === 'string' && v ? v : null)
const strings = (v: unknown): string[] => (Array.isArray(v) ? v.filter((x): x is string => typeof x === 'string') : [])
const records = (v: unknown): Record<string, unknown>[] => (Array.isArray(v) ? v.filter(isRecord) : [])

export function parseDocRef(v: unknown): DocRef | null {
  if (!isRecord(v) || typeof v.doc_id !== 'string' || !v.doc_id) return null
  return { doc_id: v.doc_id, page: typeof v.page === 'number' ? v.page : null, title: str(v.title) || v.doc_id }
}

export function parseProcedures(body: unknown): Procedure[] {
  if (!isRecord(body)) return []
  return records(body.procedures).map((p) => {
    const contact = isRecord(p.contact) ? p.contact : {}
    return {
      id: str(p.id),
      title: str(p.title),
      scope: str(p.scope),
      pieces: strings(p.pieces),
      steps: records(p.steps).map((s, i) => ({
        order: typeof s.order === 'number' ? s.order : i + 1,
        action: str(s.action),
        source: parseDocRef(s.source),
      })),
      contact: { service: strOrNull(contact.service), email: strOrNull(contact.email), note: strOrNull(contact.note) },
      unknown: strings(p.unknown),
    }
  })
}

export function parseClubs(body: unknown): ClubsData {
  if (!isRecord(body)) return { clubs: [], events: [] }
  return {
    clubs: records(body.clubs).map((c) => ({
      id: str(c.id), name: str(c.name), period: strOrNull(c.period), source: parseDocRef(c.source),
    })),
    // seuls les événements historiques sont affichés : un `upcoming: true` n'est jamais présenté comme à venir ici
    events: records(body.events).map((e) => ({
      id: str(e.id), title: str(e.title), date: strOrNull(e.date_as_printed), warning: strOrNull(e.warning),
      source: parseDocRef(e.source),
    })),
  }
}

/** Charge une ressource ; `null` si l'API est injoignable ou répond une erreur. */
async function getJson(url: string, fetchFn: typeof fetch): Promise<unknown | null> {
  try {
    const res = await fetchFn(url)
    return res.ok ? await res.json() : null
  } catch {
    return null
  }
}

export async function fetchProcedures(fetchFn: typeof fetch = fetch): Promise<Procedure[] | null> {
  const body = await getJson('/api/procedures', fetchFn)
  return body === null ? null : parseProcedures(body)
}

export async function fetchClubs(fetchFn: typeof fetch = fetch): Promise<ClubsData | null> {
  const body = await getJson('/api/clubs', fetchFn)
  return body === null ? null : parseClubs(body)
}
