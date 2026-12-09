import { useState, type KeyboardEvent } from 'react'
import { MAX_QUESTION_CHARS } from '../api'
import type { Texts } from '../i18n'

interface Props {
  t: Texts
  busy: boolean
  onSend: (question: string) => void
  onCancel: () => void
}

export function Composer({ t, busy, onSend, onCancel }: Props) {
  const [text, setText] = useState('')
  const canSend = !busy && text.trim() !== ''

  function submit() {
    if (!canSend) return
    onSend(text)
    setText('')
  }
  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault() // Entrée envoie, Maj+Entrée saute une ligne
      submit()
    }
  }

  return (
    <form className="composer" onSubmit={(e) => { e.preventDefault(); submit() }}>
      <textarea
        rows={1}
        dir="auto"
        maxLength={MAX_QUESTION_CHARS}
        value={text}
        placeholder={t.placeholder}
        aria-label={t.placeholder}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={onKeyDown}
      />
      {busy ? (
        <button type="button" className="btn" onClick={onCancel}>{t.cancel}</button>
      ) : (
        <button type="submit" className="btn btn-primary" disabled={!canSend}>{t.send}</button>
      )}
    </form>
  )
}
