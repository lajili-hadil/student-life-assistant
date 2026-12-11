import { useEffect, useState } from 'react'
import { fetchProcedures, type Procedure } from '../content'
import type { Texts } from '../i18n'
import { DocLink } from './DocLink'

interface Props {
  t: Texts
  servable: ReadonlySet<string>
}

/** Parcours des procédures (F04, F07) : étapes, pièces, contact, points non précisés ; chaque étape citée. */
export function Procedures({ t, servable }: Props) {
  const [items, setItems] = useState<Procedure[] | null | undefined>(undefined) // undefined : chargement ; null : erreur

  useEffect(() => {
    void fetchProcedures().then(setItems)
  }, [])

  if (items === undefined) return <p className="panel muted">{t.loadingContent}</p>
  if (items === null) return <p className="panel muted">{t.contentError}</p>
  return (
    <section className="panel" aria-labelledby="procedures-title">
      <h2 id="procedures-title">{t.proceduresTitle}</h2>
      <p className="muted">{t.contentNote}</p>
      {items.length === 0 && <p className="muted">{t.contentEmpty}</p>}
      {items.map((p) => (
        <details key={p.id} className="card" lang="fr" dir="ltr">
          <summary>{p.title}</summary>
          {p.scope && <p className="muted">{p.scope}</p>}
          {p.pieces.length > 0 && (
            <>
              <h3>{t.pieces}</h3>
              <ul>{p.pieces.map((piece) => <li key={piece}>{piece}</li>)}</ul>
            </>
          )}
          <h3>{t.steps}</h3>
          <ol className="steps">
            {p.steps.map((s) => (
              <li key={s.order}>
                {s.action}
                <br />
                <DocLink source={s.source} t={t} servable={servable} />
              </li>
            ))}
          </ol>
          {(p.contact.service || p.contact.email) && (
            <>
              <h3>{t.contact}</h3>
              <p>
                {p.contact.service}
                {p.contact.email && <> — <a href={`mailto:${p.contact.email}`}>{p.contact.email}</a></>}
                {p.contact.note && <><br /><span className="muted">{p.contact.note}</span></>}
              </p>
            </>
          )}
          {p.unknown.length > 0 && (
            <>
              <h3>{t.unknown}</h3>
              <ul className="muted">{p.unknown.map((u) => <li key={u}>{u}</li>)}</ul>
            </>
          )}
        </details>
      ))}
    </section>
  )
}
