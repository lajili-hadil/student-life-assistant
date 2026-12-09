import { useEffect, useRef, useState } from 'react'
import { ApiError, ask, fetchServable, type Turn } from './api'
import { Chat, type Exchange } from './components/Chat'
import { Composer } from './components/Composer'
import { Clubs } from './components/Clubs'
import { Header, type View } from './components/Header'
import { Procedures } from './components/Procedures'
import { pickLanguage, TEXTS } from './i18n'
import type { Theme } from './logo'

/** Historique envoyé à l'API : les échanges réussis seulement, en texte brut. */
const toHistory = (exchanges: Exchange[]): Turn[] =>
  exchanges.flatMap((x) =>
    x.answer
      ? [{ role: 'user' as const, content: x.question }, { role: 'assistant' as const, content: x.answer.answer }]
      : [],
  )

export default function App() {
  const [exchanges, setExchanges] = useState<Exchange[]>([])
  const [view, setView] = useState<View>('chat')
  const [theme, setTheme] = useState<Theme>(() => (document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light'))
  const [servable, setServable] = useState<ReadonlySet<string>>(new Set()) // GET /api/documents : doc_id servis par l'API
  const conversation = useRef(0) // change à « Nouvelle conversation » : la réponse tardive de l'ancienne est ignorée
  const pending = useRef<AbortController | null>(null) // requête en attente, pour le bouton « Annuler »

  // Textes de l'interface : langue de la dernière réponse, sinon celle du navigateur
  const lastAnswer = [...exchanges].reverse().find((x) => x.answer)?.answer
  const language = pickLanguage(navigator.languages, lastAnswer?.language)
  const t = TEXTS[language]
  const busy = exchanges.some((x) => !x.answer && !x.error && !x.cancelled)

  useEffect(() => {
    document.documentElement.lang = language
    document.documentElement.dir = language === 'ar' ? 'rtl' : 'ltr'
  }, [language])

  useEffect(() => {
    void fetchServable().then(setServable) // sans `return` : une valeur renvoyée serait prise pour un nettoyage
  }, [])

  async function send(text: string) {
    const question = text.trim()
    if (!question || busy) return
    const id = conversation.current
    const index = exchanges.length
    const history = toHistory(exchanges)
    const update = (change: Partial<Exchange>) => {
      if (conversation.current === id) setExchanges((all) => all.map((x, i) => (i === index ? { ...x, ...change } : x)))
    }
    const request = new AbortController()
    pending.current = request
    setExchanges([...exchanges, { question }])
    try {
      update({ answer: await ask(question, history, fetch, request.signal) })
    } catch (error) {
      if (request.signal.aborted) update({ cancelled: true })
      else update({ error: error instanceof ApiError ? error.kind : 'server' })
    }
  }

  function newChat() {
    pending.current?.abort()
    conversation.current += 1
    setExchanges([])
  }

  function toggleTheme() {
    const next: Theme = theme === 'dark' ? 'light' : 'dark'
    document.documentElement.dataset.theme = next
    try {
      localStorage.setItem('theme', next)
    } catch {
      // stockage indisponible : le choix vaut pour cette visite seulement
    }
    setTheme(next)
  }

  return (
    <div className="app">
      <Header t={t} view={view} onView={setView} theme={theme} canReset={exchanges.length > 0}
        onToggleTheme={toggleTheme} onNewChat={newChat} />
      <main className="main">
        {view === 'chat' && <Chat exchanges={exchanges} t={t} servable={servable} onPick={send} />}
        {view === 'procedures' && <Procedures t={t} servable={servable} />}
        {view === 'clubs' && <Clubs t={t} servable={servable} />}
      </main>
      {view === 'chat' && <Composer t={t} busy={busy} onSend={send} onCancel={() => pending.current?.abort()} />}
      <footer className="footer">{t.footer}</footer>
    </div>
  )
}
