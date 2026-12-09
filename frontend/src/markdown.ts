// Markdown léger : paragraphes, listes, **gras**, *italique*, `code` et marqueurs de source [n].
// Le résultat est une structure de données que React affiche comme texte : aucun HTML brut n'est jamais interprété.

export type Inline =
  | { kind: 'text' | 'strong' | 'em' | 'code'; text: string }
  | { kind: 'marker'; n: number }
export type Block = { kind: 'p'; text: string } | { kind: 'ul' | 'ol'; items: string[] }

export function parseBlocks(src: string): Block[] {
  const blocks: Block[] = []
  let open: Block | null = null // bloc auquel la ligne suivante peut s'ajouter (vide après une ligne blanche)
  for (const raw of src.replace(/\r\n?/g, '\n').split('\n')) {
    const line = raw.trim()
    const item = /^(?:([-*•])|\d+[.)])\s+(.+)$/.exec(line)
    if (!line) {
      open = null
    } else if (item) {
      const kind = item[1] ? 'ul' : 'ol'
      if (open && open.kind === kind) open.items.push(item[2])
      else blocks.push((open = { kind, items: [item[2]] }))
    } else {
      const text = line.replace(/^#{1,6}\s+(.+)$/, '**$1**') // titre : simple ligne en gras
      if (open && open.kind === 'p') open.text += '\n' + text
      else blocks.push((open = { kind: 'p', text }))
    }
  }
  return blocks
}

const INLINE = /\*\*(.+?)\*\*|\*([^\s*](?:[^*]*[^\s*])?)\*|`(.+?)`|\[(\d+)\]/g

/** `sources` : nombre de sources de la réponse. [n] n'est un marqueur que pour 1 ≤ n ≤ sources (M3 renumérote
 *  dans l'ordre de la liste) ; sans référent, il reste du texte. Pas d'imbrication : [1] dans un gras reste du texte. */
export function parseInline(text: string, sources: number): Inline[] {
  const out: Inline[] = []
  let last = 0
  for (const m of text.matchAll(INLINE)) {
    const n = Number(m[4])
    if (m[4] !== undefined && !(n >= 1 && n <= sources)) continue
    if (m.index > last) out.push({ kind: 'text', text: text.slice(last, m.index) })
    if (m[4] !== undefined) out.push({ kind: 'marker', n })
    else out.push(m[1] !== undefined ? { kind: 'strong', text: m[1] } : m[2] !== undefined ? { kind: 'em', text: m[2] } : { kind: 'code', text: m[3] })
    last = m.index + m[0].length
  }
  if (last < text.length) out.push({ kind: 'text', text: text.slice(last) })
  return out
}
