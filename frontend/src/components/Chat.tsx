import { useEffect, useRef, type ReactNode } from 'react'
import type { Answer, ErrorKind } from '../api'
import { SUGGESTIONS, type Texts } from '../i18n'
import { ICON_SRC } from '../logo'
import { Reply } from './Reply'

/** Une question et son résultat : réponse, erreur, annulation, ou rien tant que l'API travaille. */
export interface Exchange {
  question: string
  answer?: Answer
  error?: ErrorKind
  cancelled?: boolean
}

const dir = (lang: string) => (lang === 'ar' ? 'rtl' : 'ltr')

/** Côté assistant : l'icône Esprimo en avatar, puis le contenu. */
function Turn({ children }: { children: ReactNode }) {
  return (
    <div className="turn">
      <img className="avatar" src={ICON_SRC} alt="" />
      {children}
    </div>
  )
}

interface Props {
  exchanges: Exchange[]
  t: Texts
  servable: ReadonlySet<string>
  onPick: (question: string) => void
}

export function Chat({ exchanges, t, servable, onPick }: Props) {
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => {
    end.current?.scrollIntoView({ block: 'end' }) // sans `return` : une valeur renvoyée serait prise pour un nettoyage
  }, [exchanges])

  if (exchanges.length === 0) {
    return (
      <section className="welcome">
        {/* Décoratif : le logo complet est déjà dans l'en-tête */}
        <img className="welcome-icon" src={ICON_SRC} alt="" />
        <h2>{t.welcome}</h2>
        <p className="tagline">{t.tagline}</p>
        <ul className="suggestions">
          {SUGGESTIONS.map((s) => (
            <li key={s.text}>
              <button type="button" className="suggestion" lang={s.lang} dir={dir(s.lang)} title={s.text} onClick={() => onPick(s.text)}>
                <svg className="suggestion-icon" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" aria-hidden="true">
                  <path d="M4 5h16v11H10l-5 4v-4H4z" />
                </svg>
                <span className="suggestion-text">{s.text}</span>
              </button>
            </li>
          ))}
        </ul>
      </section>
    )
  }
  return (
    <div className="messages" role="log" aria-live="polite">
      {exchanges.map((x, i) => (
        <div key={i} className="exchange">
          <p className="question" dir="auto">{x.question}</p>
          <Turn>
            {x.answer ? (
              <Reply question={x.question} answer={x.answer} t={t} servable={servable} />
            ) : x.error ? (
              <p className="reply error" role="alert">{t.errors[x.error]}</p>
            ) : x.cancelled ? (
              <p className="muted">{t.cancelled}</p>
            ) : (
              <p className="muted">{t.thinking}</p>
            )}
          </Turn>
        </div>
      ))}
      <div ref={end} />
    </div>
  )
}
