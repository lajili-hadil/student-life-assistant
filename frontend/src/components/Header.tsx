import type { Texts } from '../i18n'
import { logoSrc, type Theme } from '../logo'

interface Props {
  t: Texts
  theme: Theme
  canReset: boolean
  onToggleTheme: () => void
  onNewChat: () => void
}

export function Header({ t, theme, canReset, onToggleTheme, onNewChat }: Props) {
  const label = theme === 'dark' ? t.toLight : t.toDark
  return (
    <header className="header">
      {/* Le logo contient déjà le nom : il tient lieu de titre de page */}
      <h1 className="brand">
        <img className="logo" src={logoSrc(theme)} alt="Esprimo" />
      </h1>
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
