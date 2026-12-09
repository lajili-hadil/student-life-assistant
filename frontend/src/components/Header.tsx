import type { Texts } from '../i18n'

interface Props {
  t: Texts
  theme: 'light' | 'dark'
  canReset: boolean
  onToggleTheme: () => void
  onNewChat: () => void
}

export function Header({ t, theme, canReset, onToggleTheme, onNewChat }: Props) {
  const label = theme === 'dark' ? t.toLight : t.toDark
  return (
    <header className="header">
      <div className="brand">
        <img className="logo" src="/logo-esprim.jpg" alt="ESPRIM" />
        <h1>Esprimo</h1>
      </div>
      <div className="actions">
        <button type="button" className="icon-btn" onClick={onToggleTheme} aria-label={label} title={label}>
          <span aria-hidden="true">{theme === 'dark' ? '☀' : '☾'}</span>
        </button>
        <button type="button" className="btn" onClick={onNewChat} disabled={!canReset}>
          {t.newChat}
        </button>
      </div>
    </header>
  )
}
