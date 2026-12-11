import { existsSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { ICON_SRC, logoSrc } from './logo'

describe('logos', () => {
  it.each([
    [logoSrc('light'), '/esprimo-logo.png'],
    [logoSrc('dark'), '/esprimo-logo-dark.png'],
  ])('%s', (path, expected) => {
    expect(path).toBe(expected)
    expect(existsSync(`public${path}`)).toBe(true) // le fichier existe dans frontend/public
  })

  it("l'icône et les favicons existent", () => {
    for (const path of [ICON_SRC, '/favicon-32.png', '/apple-touch-icon.png']) expect(existsSync(`public${path}`)).toBe(true)
  })

  it('les logos à slogan ne sont plus utilisés : leurs fichiers ont été supprimés', () => {
    for (const name of ['esprimo-logo-slogan.png', 'esprimo-logo-slogan-dark.png']) expect(existsSync(`public/${name}`)).toBe(false)
  })
})
