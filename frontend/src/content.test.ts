import { describe, expect, it } from 'vitest'
import { fetchClubs, fetchProcedures, parseClubs, parseDocRef, parseProcedures } from './content'
import { TEXTS } from './i18n'

const ok = (body: unknown) => (async () => new Response(JSON.stringify(body), { status: 200 })) as unknown as typeof fetch

describe('GET /api/procedures', () => {
  it('garde les étapes, leurs sources et le contact', () => {
    const [p] = parseProcedures({
      procedures: [{
        id: 'PROC001', title: 'Demander un stage', scope: 'Stage d’été', pieces: ['Fiche', 3],
        steps: [{ order: 1, action: 'Remplir', source: { doc_id: 'DOC002', page: 3, title: 'Stage' } }, 'bad'],
        contact: { service: 'Administration', email: null, note: 'à confirmer' }, unknown: ['Délai'],
      }],
    })
    expect(p.pieces).toEqual(['Fiche'])
    expect(p.steps).toEqual([{ order: 1, action: 'Remplir', source: { doc_id: 'DOC002', page: 3, title: 'Stage' } }])
    expect(p.contact).toEqual({ service: 'Administration', email: null, note: 'à confirmer' })
  })

  it('réponse hors contrat → liste vide ; API injoignable → null', async () => {
    expect(parseProcedures(null)).toEqual([])
    expect(parseProcedures({ procedures: 'x' })).toEqual([])
    const down = (async () => { throw new TypeError('network') }) as unknown as typeof fetch
    expect(await fetchProcedures(down)).toBeNull()
    expect(await fetchProcedures(ok({ procedures: [] }))).toEqual([])
  })
})

describe('GET /api/clubs', () => {
  it('clubs et événements passés avec leur source', async () => {
    const data = await fetchClubs(ok({
      clubs: [{ id: 'CLUB003', name: 'IEEE', period: '2025-2026', source: { doc_id: 'DOC008', page: 1, title: 'Clubs' } }],
      events: [{ id: 'EVT001', title: 'Hackathon', date_as_printed: '2025-11-29', warning: 'Historique.', upcoming: false }],
    }))
    expect(data?.clubs[0]).toEqual({ id: 'CLUB003', name: 'IEEE', period: '2025-2026', source: { doc_id: 'DOC008', page: 1, title: 'Clubs' } })
    expect(data?.events[0]).toMatchObject({ title: 'Hackathon', date: '2025-11-29', source: null })
    expect(parseClubs(undefined)).toEqual({ clubs: [], events: [] })
  })

  it('source sans doc_id ignorée, titre par défaut = doc_id', () => {
    expect(parseDocRef({ page: 2 })).toBeNull()
    expect(parseDocRef({ doc_id: 'DOC008' })).toEqual({ doc_id: 'DOC008', page: null, title: 'DOC008' })
  })
})

describe('textes des onglets', () => {
  it('présents dans les trois langues', () => {
    for (const lang of ['fr', 'en', 'ar'] as const) {
      const t = TEXTS[lang]
      for (const v of [t.navChat, t.navProcedures, t.navClubs, t.proceduresTitle, t.clubsTitle, t.steps, t.contentNote]) {
        expect(v.length).toBeGreaterThan(0)
      }
    }
    expect(TEXTS.ar.navProcedures).toBe('الإجراءات')
  })
})
