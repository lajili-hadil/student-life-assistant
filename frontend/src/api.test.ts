import { describe, expect, it } from 'vitest'
import { ApiError, ask, buildHistory, feedbackPayload, fetchServable, sendFeedback, type Answer, type Turn } from './api'

function fakeFetch(status: number, body: unknown) {
  const sent: unknown[] = []
  const fetchFn = (async (_url: string, init: RequestInit) => {
    sent.push(JSON.parse(String(init.body)))
    return new Response(JSON.stringify(body), { status })
  }) as unknown as typeof fetch
  return { fetchFn, sent }
}

describe('ask', () => {
  it("envoie la question et l'historique, sans language (l'API détecte la langue)", async () => {
    const { fetchFn, sent } = fakeFetch(200, { answer: 'ok', language: 'en', refused: true })
    const history: Turn[] = [{ role: 'user', content: 'Hi' }]
    expect(await ask('Library?', history, fetchFn)).toEqual({ answer: 'ok', language: 'en', refused: true, sources: [] })
    expect(sent).toStrictEqual([{ question: 'Library?', history }])
  })

  it.each([[503, 'loading'], [504, 'timeout'], [422, 'invalid'], [500, 'server']])('HTTP %i → %s', async (status, kind) => {
    await expect(ask('q', [], fakeFetch(status, { detail: 'x' }).fetchFn)).rejects.toMatchObject({ kind })
  })

  it('lit les sources dans leur ordre, valeurs manquantes comprises', async () => {
    const sources = [
      { doc_id: 'D1', title: 'Guide', page: 2, source_url: 'https://esprim.tn', locator_kind: 'pdf_page', locator: { page: 2 } },
      { doc_id: 'D2', page: 1, source_url: 7 },
    ]
    const { sources: read } = await ask('q', [], fakeFetch(200, { answer: 'a [1] [2]', language: 'fr', sources }).fetchFn)
    expect(read.map((s) => s.doc_id)).toEqual(['D1', 'D2'])
    expect(read[1]).toEqual({ doc_id: 'D2', title: 'D2', page: 1, source_url: '', locator_kind: null, locator: null })
  })

  it('422 « string_too_long » sur la question → tooLong ; autre 422 → invalid', async () => {
    const tooLong = { detail: [{ type: 'string_too_long', loc: ['body', 'question'], msg: 'x' }] }
    await expect(ask('q', [], fakeFetch(422, tooLong).fetchFn)).rejects.toMatchObject({ kind: 'tooLong' })
    const other = { detail: [{ type: 'value_error', loc: ['body', 'history'], msg: 'x' }] }
    await expect(ask('q', [], fakeFetch(422, other).fetchFn)).rejects.toMatchObject({ kind: 'invalid' })
  })

  it('API injoignable → unreachable', async () => {
    const down = (async () => { throw new TypeError('Failed to fetch') }) as unknown as typeof fetch
    await expect(ask('q', [], down)).rejects.toEqual(new ApiError('unreachable'))
  })

  it('réponse hors contrat → server', async () => {
    await expect(ask('q', [], fakeFetch(200, { answer: 'ok', language: 'de' }).fetchFn)).rejects.toMatchObject({ kind: 'server' })
  })
})

it("l'historique garde les 10 derniers tours, tronqués à 4000 caractères", () => {
  const turns: Turn[] = Array.from({ length: 12 }, (_, i) => ({ role: 'user', content: `${i}`.padEnd(5000, 'x') }))
  const built = buildHistory(turns)
  expect(built).toHaveLength(10)
  expect(built[0].content.startsWith('2x')).toBe(true)
  expect(built.every((turn) => turn.content.length === 4000)).toBe(true)
})

describe('GET /api/documents', () => {
  it('doc_id servis', async () => {
    expect(await fetchServable((async () => Response.json({ documents: ['A', 'B', 3] })) as unknown as typeof fetch)).toEqual(new Set(['A', 'B']))
  })
  it('échec ou réponse hors contrat → ensemble vide (aucun lien /api/documents)', async () => {
    expect((await fetchServable((async () => new Response('x', { status: 500 })) as unknown as typeof fetch)).size).toBe(0)
    expect((await fetchServable((async () => { throw new TypeError('down') }) as unknown as typeof fetch)).size).toBe(0)
    expect((await fetchServable((async () => Response.json({ documents: 'A' })) as unknown as typeof fetch)).size).toBe(0)
  })
})

describe('feedback', () => {
  const cite = (doc_id: string) => ({ doc_id, title: doc_id, page: 1, source_url: '', locator_kind: null, locator: null })
  const answer: Answer = { answer: 'Réponse [1]', language: 'ar', refused: false, sources: [cite('D1'), cite('D1'), cite('D2')] }

  it('payload de l’API : doc_id uniques, langue de la réponse, note +1 / -1', () => {
    expect(feedbackPayload('Question ?', answer, -1)).toStrictEqual({
      question: 'Question ?', language: 'ar', answer: 'Réponse [1]', sources: ['D1', 'D2'], refused: false, rating: -1,
    })
    expect(feedbackPayload('q', { ...answer, refused: true, sources: [] }, 1)).toMatchObject({ refused: true, sources: [], rating: 1 })
  })

  it('respecte les limites de l’API (question 1000, réponse 10 000, 20 sources de 100)', () => {
    const big = { ...answer, answer: 'x'.repeat(12_000), sources: Array.from({ length: 25 }, (_, i) => cite(`${i}`.padEnd(150, 'd'))) }
    const payload = feedbackPayload('q'.repeat(1500), big, 1)
    expect([payload.question.length, payload.answer.length, payload.sources.length]).toEqual([1000, 10_000, 20])
    expect(payload.sources.every((s) => s.length === 100)).toBe(true)
  })

  it('envoie POST /api/feedback ; vrai seulement pour 201', async () => {
    const calls: { url: string; init: RequestInit }[] = []
    const reply = (status: number) => (async (url: string, init: RequestInit) => { calls.push({ url, init }); return new Response('{}', { status }) }) as unknown as typeof fetch
    const payload = feedbackPayload('q', answer, 1)
    expect(await sendFeedback(payload, reply(201))).toBe(true)
    expect(calls[0].url).toBe('/api/feedback')
    expect(calls[0].init.method).toBe('POST')
    expect(JSON.parse(String(calls[0].init.body))).toEqual(payload)
    for (const status of [200, 422, 503]) expect(await sendFeedback(payload, reply(status))).toBe(false)
  })

  it('réseau coupé → faux, sans exception', async () => {
    expect(await sendFeedback(feedbackPayload('q', answer, 1), (async () => { throw new TypeError('down') }) as unknown as typeof fetch)).toBe(false)
  })
})
