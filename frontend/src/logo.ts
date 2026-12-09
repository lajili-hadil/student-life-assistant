export type Theme = 'light' | 'dark'

/** Logo Esprimo de l'en-tête : texte noir (thème clair) ou blanc (thème sombre). */
export const logoSrc = (theme: Theme) => `/esprimo-logo${theme === 'dark' ? '-dark' : ''}.png`

/** Icône carrée : avatar des réponses et accueil. */
export const ICON_SRC = '/esprimo-icon.png'
