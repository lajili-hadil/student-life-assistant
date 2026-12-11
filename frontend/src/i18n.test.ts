import { describe, expect, it } from 'vitest'
import { pickLanguage, SUGGESTIONS, TEXTS } from './i18n'

describe('pied de page', () => {
  it('FR et EN', () => {
    expect(TEXTS.fr.footer).toBe("Projet étudiant ESPRIM, non officiel. Vérifiez toute information auprès de l'administration.")
    expect(TEXTS.en.footer).toBe('ESPRIM student project, unofficial. Please verify all information with the administration.')
  })

  it('AR : texte exact, mot à mot par points de code (le terminal inverse l’arabe)', () => {
    const words = [
      'مشروع', // mchrw3
      'طلابي', // tlabi
      'في', // fi
      'ESPRIM،', // ESPRIM + virgule arabe
      'غير', // ghayr
      'رسمي.', // rasmi
      'يُرجى', // yurja (avec damma)
      'التحقق', // al-tahaqquq
      'من', // min
      'كل', // kull
      'معلومة', // ma3louma
      'لدى', // lada
      'الإدارة.', // al-idara
    ]
    expect(TEXTS.ar.footer).toBe(words.join(' '))
  })
})

describe('accueil : titre et sous-titre', () => {
  it('FR et EN', () => {
    expect(TEXTS.fr.welcome).toBe('Posez votre question sur la vie étudiante.')
    expect([TEXTS.fr.tagline, TEXTS.en.tagline]).toEqual(['ASSISTANT ÉTUDIANT', 'STUDENT ASSISTANT'])
    expect(TEXTS.en.welcome).toBe('Ask your question about student life.')
  })

  it('AR : mot à mot, par points de code', () => {
    expect(TEXTS.ar.tagline).toBe(['المساعد', 'الطلابي'].join(' '))
    expect(TEXTS.ar.welcome).toBe(
      [
        'اطرح', // ordonne : pose
        'سؤالك', // ta question
        'حول', // sur
        'الحياة', // la vie
        'الطلابية.', // étudiante.
      ].join(' '),
    )
  })
})

describe('pickLanguage', () => {
  it('langue choisie par l’utilisateur en premier ; valeur mémorisée invalide ignorée', () => {
    expect(pickLanguage(['fr-FR'], 'ar')).toBe('ar')
    expect(pickLanguage(['en-US'], 'de')).toBe('en')
    expect(pickLanguage(['en-US'], null)).toBe('en')
  })
  it('sinon première langue du navigateur gérée, sinon fr', () => {
    expect(pickLanguage(['de-DE', 'en-GB', 'ar'])).toBe('en')
    expect(pickLanguage(['AR-TN'])).toBe('ar')
    expect(pickLanguage(['de', 'es'])).toBe('fr')
    expect(pickLanguage([])).toBe('fr')
  })
})

it('suggestions : DEV002, DEV011 (fr), DEV014 (en), CAL-AR-011 (ar)', () => {
  expect(SUGGESTIONS.map((s) => s.lang)).toEqual(['fr', 'fr', 'en', 'ar'])
})
