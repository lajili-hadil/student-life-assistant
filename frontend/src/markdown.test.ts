import { describe, expect, it } from 'vitest'
import { parseBlocks, parseInline } from './markdown'

describe('marqueurs [n]', () => {
  it('relient [1], [2] aux sources dans l’ordre, côte à côte ou séparés', () => {
    expect(parseInline('Fait [1][2], autre [2].', 2)).toEqual([
      { kind: 'text', text: 'Fait ' }, { kind: 'marker', n: 1 }, { kind: 'marker', n: 2 },
      { kind: 'text', text: ', autre ' }, { kind: 'marker', n: 2 }, { kind: 'text', text: '.' },
    ])
  })
  it('sans source correspondante, le marqueur reste du texte', () => {
    expect(parseInline('Voir [3] et [0].', 2)).toEqual([{ kind: 'text', text: 'Voir [3] et [0].' }])
    expect(parseInline('Voir [1].', 0)).toEqual([{ kind: 'text', text: 'Voir [1].' }])
  })
})

describe('Markdown en ligne', () => {
  it('gras, italique, code', () => {
    expect(parseInline('**a** *b* `c`', 0)).toEqual([
      { kind: 'strong', text: 'a' }, { kind: 'text', text: ' ' }, { kind: 'em', text: 'b' },
      { kind: 'text', text: ' ' }, { kind: 'code', text: 'c' },
    ])
  })
  it('une étoile isolée n’est pas de l’italique', () => {
    expect(parseInline('2 * 3 * 4', 0)).toEqual([{ kind: 'text', text: '2 * 3 * 4' }])
  })
  it('HTML brut : reste du texte, jamais interprété', () => {
    const html = '<img src=x onerror=alert(1)> <script>alert(1)</script>'
    expect(parseInline(html, 0)).toEqual([{ kind: 'text', text: html }])
    expect(parseInline('[lien](javascript:alert(1))', 0)).toEqual([{ kind: 'text', text: '[lien](javascript:alert(1))' }])
  })
})

describe('blocs', () => {
  it('paragraphes séparés par une ligne blanche, retours à la ligne conservés', () => {
    expect(parseBlocks('a\nb\n\nc')).toEqual([{ kind: 'p', text: 'a\nb' }, { kind: 'p', text: 'c' }])
  })
  it('listes à puces et numérotées', () => {
    expect(parseBlocks('Pièces :\n- CV\n* Lettre\n\n1. Un\n2) Deux')).toEqual([
      { kind: 'p', text: 'Pièces :' }, { kind: 'ul', items: ['CV', 'Lettre'] }, { kind: 'ol', items: ['Un', 'Deux'] },
    ])
  })
  it('titre : ligne en gras ; **gras** en début de ligne n’est pas une liste', () => {
    expect(parseBlocks('## Étapes')).toEqual([{ kind: 'p', text: '**Étapes**' }])
    expect(parseBlocks('**Note** : x')).toEqual([{ kind: 'p', text: '**Note** : x' }])
  })
  it('texte vide → aucun bloc', () => {
    expect(parseBlocks('')).toEqual([])
  })
})
