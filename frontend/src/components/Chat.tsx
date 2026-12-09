import { useEffect, useRef } from 'react'
import type { Answer, ErrorKind } from '../api'
import { SUGGESTIONS, type Texts } from '../i18n'

/** Une question et son résultat : réponse, erreur, ou rien tant que l'API travaille. */
export interface Exchange {
  question: string
  answer?: Answer
  error?: ErrorKind
}

const dir = (lang: string) => (lang === 'ar' ? 'rtl' : 'ltr')

interface Props {
  exchanges: Exchange[]
  t: Texts
  onPick: (question: string) => void
}

export function Chat({ exchanges, t, onPick }: Props) {
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => {
    end.current?.scrollIntoView({ block: 'end' }) // sans `return` : une valeur renvoyée serait prise pour un nettoyage
  }, [exchanges])

  if (exchanges.length === 0) {
    return (
      <section className="welcome">
        <h2>{t.welcome}</h2>
        <p className="muted">{t.tryThese}</p>
        <ul>
          {SUGGESTIONS.map((s) => (
            <li key={s.text}>
              <button type="button" className="suggestion" lang={s.lang} dir={dir(s.lang)} onClick={() => onPick(s.text)}>
                {s.text}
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
          {x.answer ? (
            // La direction vient de la langue de la réponse, pas de son premier caractère
            <div className={x.answer.refused ? 'reply refusal' : 'reply'} lang={x.answer.language} dir={dir(x.answer.language)}>
              {x.answer.answer}
            </div>
          ) : x.error ? (
            <p className="reply error" role="alert">{t.errors[x.error]}</p>
          ) : (
            <p className="muted">{t.thinking}</p>
          )}
        </div>
      ))}
      <div ref={end} />
    </div>
  )
}
