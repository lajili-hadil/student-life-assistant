import type { ReactNode } from 'react'
import { parseBlocks, parseInline } from '../markdown'

interface Props {
  text: string
  sources: number
  markerLabel: (n: number) => string
  onMarker: (n: number) => void
}

/** Affiche le Markdown léger de src/markdown.ts : des éléments React, jamais de HTML injecté. */
export function Markdown({ text, sources, markerLabel, onMarker }: Props) {
  const inline = (s: string): ReactNode[] =>
    parseInline(s, sources).map((part, i) => {
      switch (part.kind) {
        case 'strong': return <strong key={i}>{part.text}</strong>
        case 'em': return <em key={i}>{part.text}</em>
        case 'code': return <code key={i}>{part.text}</code>
        case 'marker':
          return (
            <button key={i} type="button" className="marker" aria-label={markerLabel(part.n)} onClick={() => onMarker(part.n)}>
              {part.n}
            </button>
          )
        default: return part.text
      }
    })

  return (
    <>
      {parseBlocks(text).map((block, i) => {
        if (block.kind === 'p') return <p key={i}>{inline(block.text)}</p>
        const List = block.kind
        return <List key={i}>{block.items.map((item, j) => <li key={j}>{inline(item)}</li>)}</List>
      })}
    </>
  )
}
