import { describe, expect, it } from 'vitest'
import type { Source } from './api'
import { TEXTS } from './i18n'
import { documentUrl, locatorLabel, safeUrl, sourceHref } from './sources'

const source = (over: Partial<Source> = {}): Source => ({
  doc_id: 'DOC001', title: 'Guide', page: 3, source_url: '', locator_kind: 'pdf_page', locator: { page: 3 }, ...over,
})

describe('safeUrl', () => {
  it('accepte http et https seulement', () => {
    expect(safeUrl(' https://esprim.tn/guide ')).toBe('https://esprim.tn/guide')
    expect(safeUrl('http://esprim.tn')).toBe('http://esprim.tn/')
    for (const bad of ['javascript:alert(1)', 'data:text/html,x', 'file:///etc/passwd', '/api/documents/DOC001', 'esprim.tn', '', 'https://'])
      expect(safeUrl(bad)).toBeNull()
  })
})

describe('sourceHref', () => {
  const servable = new Set(['DOC001'])
  it('source_url http(s) d’abord, même si le document est servi', () => {
    expect(sourceHref(source({ source_url: 'https://esprim.tn/g' }), servable)).toBe('https://esprim.tn/g')
  })
  it('sinon /api/documents/{doc_id}, seulement si le doc_id figure dans GET /api/documents', () => {
    expect(sourceHref(source(), servable)).toBe('/api/documents/DOC001')
    expect(sourceHref(source({ source_url: 'javascript:alert(1)' }), servable)).toBe('/api/documents/DOC001')
    expect(sourceHref(source({ doc_id: 'DOC999' }), servable)).toBeNull()
    expect(sourceHref(source(), new Set())).toBeNull()
  })
  it('encode le doc_id dans l’URL', () => {
    expect(documentUrl('a b/../c')).toBe('/api/documents/a%20b%2F..%2Fc')
  })
})

describe('locatorLabel', () => {
  const t = TEXTS.fr.locator
  it('PDF (ou type absent) : page', () => {
    expect(locatorLabel(source(), t)).toBe('p. 3')
    expect(locatorLabel(source({ locator_kind: null, locator: null, page: 7 }), t)).toBe('p. 7')
  })
  it('Excel : feuille et plage, jamais « page »', () => {
    const xlsx = source({ locator_kind: 'xlsx_sheet_ordinal', page: 2, locator: { sheet: '3A', range: 'A1:H26' } })
    expect(locatorLabel(xlsx, t)).toBe('feuille 3A · A1:H26')
    expect(locatorLabel({ ...xlsx, locator: { range: 'A1:B2' } }, TEXTS.en.locator)).toBe('A1:B2')
  })
  it('web, image, type inconnu', () => {
    expect(locatorLabel(source({ locator_kind: 'web_text_snapshot', locator: { captured_on: '2026-11-02' } }), TEXTS.en.locator)).toBe('web page (2026-11-02)')
    expect(locatorLabel(source({ locator_kind: 'image', locator: { image: 'plan.png' } }), t)).toBe('image plan.png')
    expect(locatorLabel(source({ locator_kind: 'autre' }), t)).toBe('')
  })
})
