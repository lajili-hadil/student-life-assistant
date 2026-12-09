import { useId, useRef, useState } from 'react'
import { feedbackPayload, sendFeedback, type Answer, type Rating } from '../api'
import type { Texts } from '../i18n'
import { locatorLabel, sourceHref } from '../sources'
import { Markdown } from './Markdown'

interface Props {
  question: string
  answer: Answer
  t: Texts
  servable: ReadonlySet<string>
}

/** Réponse en Markdown, puis ses sources en pastilles repliables, puis 👍/👎. La langue de la réponse fixe lang et dir. */
export function Reply({ question, answer, t, servable }: Props) {
  const id = useId()
  const pills = useRef<(HTMLButtonElement | null)[]>([])
  const [open, setOpen] = useState<number | null>(null) // source dépliée, numérotée à partir de 1 comme les marqueurs
  const [pending, setPending] = useState(false)
  const [saved, setSaved] = useState(false)
  const { sources } = answer
  const current = open === null ? undefined : sources[open - 1]
  const href = current && sourceHref(current, servable)

  function showSource(n: number) {
    setOpen(n)
    pills.current[n - 1]?.focus() // fait aussi défiler jusqu'à la pastille
  }

  async function rate(rating: Rating) {
    setPending(true)
    const ok = await sendFeedback(feedbackPayload(question, answer, rating))
    setPending(false)
    if (ok) setSaved(true) // sinon rien : pas de message d'échec, la note reste possible
  }

  return (
    <div className="answer" lang={answer.language} dir={answer.language === 'ar' ? 'rtl' : 'ltr'}>
      <div className={answer.refused ? 'reply refusal' : 'reply'}>
        <Markdown text={answer.answer} sources={sources.length} markerLabel={(n) => `${t.source} ${n}`} onMarker={showSource} />
      </div>
      {sources.length > 0 && (
        <div className="sources" role="group" aria-label={t.sources}>
          <ul className="pills">
            {sources.map((s, i) => (
              <li key={i}>
                <button
                  type="button"
                  className="pill"
                  ref={(el) => { pills.current[i] = el }}
                  aria-expanded={open === i + 1}
                  aria-controls={`${id}-detail`}
                  onClick={() => setOpen(open === i + 1 ? null : i + 1)}
                >
                  <span className="pill-n">{i + 1}</span>
                  <span className="pill-title" dir="auto">{s.title}</span>
                </button>
              </li>
            ))}
          </ul>
          <div id={`${id}-detail`} className="source-detail">
            {current && (
              <>
                {href ? <a href={href} target="_blank" rel="noopener noreferrer" dir="auto">{current.title}</a> : <span dir="auto">{current.title}</span>}
                {locatorLabel(current, t.locator) && <> — {locatorLabel(current, t.locator)}</>}
              </>
            )}
          </div>
        </div>
      )}
      <div className={saved ? 'feedback done' : 'feedback'} aria-live="polite">
        {saved ? (
          <span className="muted">{t.feedbackSaved}</span>
        ) : (
          <>
            <button type="button" disabled={pending} aria-label={t.helpful} title={t.helpful} onClick={() => rate(1)}>👍</button>
            <button type="button" disabled={pending} aria-label={t.unhelpful} title={t.unhelpful} onClick={() => rate(-1)}>👎</button>
          </>
        )}
      </div>
    </div>
  )
}
