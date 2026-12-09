import { describe, expect, it } from 'vitest'
import { ApiError, ask, buildHistory, type Turn } from './api'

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
    expect(await ask('Library?', history, fetchFn)).toEqual({ answer: 'ok', language: 'en', refused: true })
    expect(sent).toStrictEqual([{ question: 'Library?', history }])
  })

  it.each([[503, 'loading'], [504, 'timeout'], [422, 'invalid'], [500, 'server']])('HTTP %i → %s', async (status, kind) => {
    await expect(ask('q', [], fakeFetch(status, { detail: 'x' }).fetchFn)).rejects.toMatchObject({ kind })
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
