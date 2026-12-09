import { useEffect, useState } from 'react'
import { fetchClubs, type ClubsData } from '../content'
import type { Texts } from '../i18n'
import { DocLink } from './DocLink'

interface Props {
  t: Texts
  servable: ReadonlySet<string>
}

/** Catalogue des clubs et activités passées (F05, F07), avec leur source ; aucun événement présenté comme à venir. */
export function Clubs({ t, servable }: Props) {
  const [data, setData] = useState<ClubsData | null | undefined>(undefined)

  useEffect(() => {
    void fetchClubs().then(setData)
  }, [])

  if (data === undefined) return <p className="panel muted">{t.loadingContent}</p>
  if (data === null) return <p className="panel muted">{t.contentError}</p>
  return (
    <section className="panel" aria-labelledby="clubs-title">
      <h2 id="clubs-title">{t.clubsTitle}</h2>
      <p className="muted">{t.contentNote}</p>
      {data.clubs.length === 0 && <p className="muted">{t.contentEmpty}</p>}
      <ul className="club-grid">
        {data.clubs.map((c) => (
          <li key={c.id} className="card">
            <bdi><strong>{c.name}</strong>{c.period && <span className="muted"> · {c.period}</span>}</bdi>
            <br />
            <DocLink source={c.source} t={t} servable={servable} />
          </li>
        ))}
      </ul>
      {data.events.length > 0 && (
        <>
          <h2>{t.pastEvents}</h2>
          <p className="muted">{t.pastEventsNote}</p>
          <ul className="events">
            {data.events.map((e) => (
              <li key={e.id}>
                <bdi lang="fr"><strong>{e.title}</strong>{e.date && <span className="muted"> · {e.date}</span>}</bdi>
                <br />
                <DocLink source={e.source} t={t} servable={servable} />
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}
