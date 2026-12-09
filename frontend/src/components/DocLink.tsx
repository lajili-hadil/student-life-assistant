import type { DocRef } from '../content'
import type { Texts } from '../i18n'
import { documentUrl } from '../sources'

interface Props {
  source: DocRef | null
  t: Texts
  servable: ReadonlySet<string>
}

/** « Source : titre, p. N » ; lien vers le document seulement si l'API le sert (GET /api/documents). */
export function DocLink({ source, t, servable }: Props) {
  if (!source) return null
  // <bdi> : titre français isolé, pour que « titre, p. 3 » reste lisible dans une page en arabe
  const label = (
    <>
      <bdi>{source.title}</bdi>
      {source.page ? <>{t.locator.page === 'ص' ? '، ' : ', '}{t.locator.page} {source.page}</> : null}
    </>
  )
  return (
    <span className="doc-ref">
      {t.source} :{' '}
      {servable.has(source.doc_id) ? (
        <a href={documentUrl(source.doc_id)} target="_blank" rel="noopener noreferrer">{label}</a>
      ) : (
        <span>{label}</span>
      )}
    </span>
  )
}
