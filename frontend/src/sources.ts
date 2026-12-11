import type { Source } from './api'
import type { Texts } from './i18n'

/** Lien externe : http(s) seulement, jamais javascript:, data:, etc. */
export function safeUrl(url: string): string | null {
  try {
    const parsed = new URL(url.trim())
    return parsed.protocol === 'http:' || parsed.protocol === 'https:' ? parsed.href : null
  } catch {
    return null
  }
}

export const documentUrl = (docId: string) => `/api/documents/${encodeURIComponent(docId)}`

/** source_url si http(s) ; sinon le fichier servi par l'API, seulement si son doc_id figure dans GET /api/documents ; sinon rien. */
export function sourceHref(source: Source, servable: ReadonlySet<string>): string | null {
  return safeUrl(source.source_url) ?? (servable.has(source.doc_id) ? documentUrl(source.doc_id) : null)
}

/** Emplacement dans le document. Pour Excel, `page` n'est que l'ordinal de feuille : on affiche la feuille et la plage. */
export function locatorLabel(source: Source, t: Texts['locator']): string {
  const loc = source.locator ?? {}
  switch (source.locator_kind) {
    case null:
    case 'pdf_page':
      return `${t.page} ${loc.page ?? source.page}`
    case 'xlsx_sheet_ordinal':
      return [loc.sheet ? `${t.sheet} ${loc.sheet}` : '', loc.range].filter(Boolean).join(' · ')
    case 'web_text_snapshot':
      return loc.captured_on ? `${t.web} (${loc.captured_on})` : t.web
    case 'image':
      return loc.image ? `${t.image} ${loc.image}` : t.image
    default:
      return '' // type inconnu : on n'invente pas de page
  }
}
