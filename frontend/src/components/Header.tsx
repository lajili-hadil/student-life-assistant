import type { Texts } from '../i18n'
import { logoSrc, type Theme } from '../logo'

export type View = 'chat' | 'procedures' | 'clubs'

interface Props {
  t: Texts
  view: View
  onView: (view: View) => void
  theme: Theme
  canReset: boolean
  onToggleTheme: () => void
  onNewChat: () => void
}

export function Header({ t, view, onView, theme, canReset, onToggleTheme, onNewChat }: Props) {
  const label = theme === 'dark' ? t.toLight : t.toDark
  const tabs: [View, string][] = [['chat', t.navChat], ['procedures', t.navProcedures], ['clubs', t.navClubs]]
  return (
    <header className="header">
      {/* Le logo contient déjà le nom : il tient lieu de titre de page */}
      <h1 className="brand">
        <img className="logo" src={logoSrc(theme)} alt="Esprimo" />
      </h1>
      <nav className="tabs">
        {tabs.map(([key, text]) => (
          <button key={key} type="button" className="tab" aria-current={view === key ? 'page' : undefined} onClick={() => onView(key)}>
            {text}
          </button>
        ))}
      </nav>
      <div className="actions">
        <button type="button" className="icon-btn" onClick={onToggleTheme} aria-label={label} title={label}>
          <span aria-hidden="true">{theme === 'dark' ? '☀' : '☾'}</span>
        </button>
        {view === 'chat' && (
          <button type="button" className="btn" onClick={onNewChat} disabled={!canReset}>
            {t.newChat}
          </button>
        )}
      </div>
    </header>
  )
}
