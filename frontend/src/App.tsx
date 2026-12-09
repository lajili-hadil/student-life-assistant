import { useEffect, useRef, useState } from 'react'
import { ApiError, ask, type Turn } from './api'
import { Chat, type Exchange } from './components/Chat'
import { Composer } from './components/Composer'
import { Header } from './components/Header'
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
  const [theme, setTheme] = useState<Theme>(() => (document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light'))
  const conversation = useRef(0) // change à « Nouvelle conversation » : la réponse tardive de l'ancienne est ignorée

  // Textes de l'interface : langue de la dernière réponse, sinon celle du navigateur
  const lastAnswer = [...exchanges].reverse().find((x) => x.answer)?.answer
  const language = pickLanguage(navigator.languages, lastAnswer?.language)
  const t = TEXTS[language]
  const busy = exchanges.some((x) => !x.answer && !x.error)

  useEffect(() => {
    document.documentElement.lang = language
    document.documentElement.dir = language === 'ar' ? 'rtl' : 'ltr'
  }, [language])

  async function send(text: string) {
    const question = text.trim()
    if (!question || busy) return
    const id = conversation.current
    const index = exchanges.length
    const history = toHistory(exchanges)
    const update = (change: Partial<Exchange>) => {
      if (conversation.current === id) setExchanges((all) => all.map((x, i) => (i === index ? { ...x, ...change } : x)))
    }
    setExchanges([...exchanges, { question }])
    try {
      update({ answer: await ask(question, history) })
    } catch (error) {
      update({ error: error instanceof ApiError ? error.kind : 'server' })
    }
  }

  function newChat() {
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
      <Header t={t} theme={theme} canReset={exchanges.length > 0} onToggleTheme={toggleTheme} onNewChat={newChat} />
      <main className="main">
        <Chat exchanges={exchanges} t={t} onPick={send} />
      </main>
      <Composer t={t} busy={busy} onSend={send} />
      <footer className="footer">{t.footer}</footer>
    </div>
  )
}
