import type { ErrorKind, Lang } from './api'

export interface Texts {
  welcome: string
  tryThese: string
  placeholder: string
  send: string
  newChat: string
  toLight: string
  toDark: string
  thinking: string
  footer: string
  errors: Record<ErrorKind, string>
}

export const TEXTS: Record<Lang, Texts> = {
  fr: {
    welcome: 'Posez votre question sur la vie universitaire.',
    tryThese: 'Essayez par exemple :',
    placeholder: 'Votre question…',
    send: 'Envoyer',
    newChat: 'Nouvelle conversation',
    toLight: 'Passer au thème clair',
    toDark: 'Passer au thème sombre',
    thinking: 'Recherche en cours…',
    footer: "Projet étudiant ESPRIM, non officiel. Vérifiez toute information auprès de l'administration.",
    errors: {
      unreachable: "Impossible de joindre l'assistant. Vérifiez votre connexion puis réessayez.",
      loading: "L'assistant démarre : réessayez dans un instant.",
      timeout: 'La réponse prend trop de temps. Réessayez.',
      invalid: 'Question trop longue ou invalide. Reformulez-la.',
      server: 'Une erreur est survenue. Réessayez.',
    },
  },
  en: {
    welcome: 'Ask your question about university life.',
    tryThese: 'Try for example:',
    placeholder: 'Your question…',
    send: 'Send',
    newChat: 'New conversation',
    toLight: 'Switch to light theme',
    toDark: 'Switch to dark theme',
    thinking: 'Searching…',
    footer: 'ESPRIM student project, unofficial. Please verify all information with the administration.',
    errors: {
      unreachable: 'Cannot reach the assistant. Check your connection and try again.',
      loading: 'The assistant is starting up: try again in a moment.',
      timeout: 'The answer is taking too long. Try again.',
      invalid: 'Question too long or invalid. Please rephrase it.',
      server: 'Something went wrong. Try again.',
    },
  },
  ar: {
    welcome: 'اطرح سؤالك حول الحياة الجامعية.',
    tryThese: 'جرّب مثلاً:',
    placeholder: 'سؤالك…',
    send: 'إرسال',
    newChat: 'محادثة جديدة',
    toLight: 'التبديل إلى المظهر الفاتح',
    toDark: 'التبديل إلى المظهر الداكن',
    thinking: 'جارٍ البحث…',
    footer: 'مشروع طلابي في ESPRIM، غير رسمي. يُرجى التحقق من كل معلومة لدى الإدارة.',
    errors: {
      unreachable: 'تعذّر الاتصال بالمساعد. تحقق من اتصالك ثم أعد المحاولة.',
      loading: 'المساعد قيد التشغيل: أعد المحاولة بعد قليل.',
      timeout: 'الإجابة تستغرق وقتاً طويلاً. أعد المحاولة.',
      invalid: 'السؤال طويل جداً أو غير صالح. أعد صياغته.',
      server: 'حدث خطأ. أعد المحاولة.',
    },
  },
}

// Questions auxquelles le système répond (jeux M4 : DEV002, DEV011, DEV014, CAL-AR-011), dans leur langue.
export const SUGGESTIONS: { lang: Lang; text: string }[] = [
  { lang: 'fr', text: 'Quels documents présenter à l’entreprise pour demander un stage ?' },
  { lang: 'fr', text: 'Quelles informations la fiche de proposition de sujet PFE demande-t-elle sur le projet ?' },
  { lang: 'en', text: 'What must I submit to the administration after the internship?' },
  { lang: 'ar', text: 'ما أول خطوة يجب أن أقوم بها في وثيقة الموافقة على التربص الصيفي قبل إرسالها إلى المؤسسة؟' },
]

const isLang = (value: string): value is Lang => value === 'fr' || value === 'en' || value === 'ar'

/** Langue de l'interface : celle de la dernière réponse, sinon la première langue du navigateur gérée, sinon fr. */
export function pickLanguage(browserLanguages: readonly string[], lastAnswer?: Lang): Lang {
  if (lastAnswer) return lastAnswer
  for (const tag of browserLanguages) {
    const base = tag.slice(0, 2).toLowerCase()
    if (isLang(base)) return base
  }
  return 'fr'
}
