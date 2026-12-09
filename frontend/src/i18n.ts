import type { ErrorKind, Lang } from './api'

export interface Texts {
  welcome: string
  tagline: string
  placeholder: string
  send: string
  newChat: string
  toLight: string
  toDark: string
  thinking: string
  cancel: string
  cancelled: string
  sources: string
  source: string
  locator: { page: string; sheet: string; web: string; image: string }
  helpful: string
  unhelpful: string
  feedbackSaved: string
  footer: string
  languageLabel: string
  navChat: string
  navProcedures: string
  navClubs: string
  proceduresTitle: string
  clubsTitle: string
  pieces: string
  steps: string
  contact: string
  unknown: string
  pastEvents: string
  pastEventsNote: string
  contentNote: string
  loadingContent: string
  contentError: string
  contentEmpty: string
  errors: Record<ErrorKind, string>
}

export const TEXTS: Record<Lang, Texts> = {
  fr: {
    welcome: 'Posez votre question sur la vie étudiante.',
    tagline: 'ASSISTANT ÉTUDIANT',
    placeholder: 'Votre question…',
    send: 'Envoyer',
    newChat: 'Nouvelle conversation',
    toLight: 'Passer au thème clair',
    toDark: 'Passer au thème sombre',
    thinking: 'Recherche en cours…',
    cancel: 'Annuler',
    cancelled: 'Question annulée.',
    sources: 'Sources',
    source: 'Source',
    locator: { page: 'p.', sheet: 'feuille', web: 'page web', image: 'image' },
    helpful: 'Réponse utile',
    unhelpful: 'Réponse peu utile',
    feedbackSaved: 'Merci pour votre retour !',
    footer: "Projet étudiant ESPRIM, non officiel. Vérifiez toute information auprès de l'administration.",
    languageLabel: 'Langue de l’interface',
    navChat: 'Assistant',
    navProcedures: 'Procédures',
    navClubs: 'Clubs',
    proceduresTitle: 'Procédures administratives',
    clubsTitle: 'Clubs étudiants',
    pieces: 'Pièces à fournir',
    steps: 'Étapes',
    contact: 'Contact',
    unknown: 'Non précisé dans les documents',
    pastEvents: 'Activités passées',
    pastEventsNote: 'Activités relevées dans les documents des clubs : ce n’est pas un agenda à venir.',
    contentNote: 'Contenu tiré des documents officiels (en français), avec la source de chaque information.',
    loadingContent: 'Chargement…',
    contentError: 'Contenu indisponible : l’API ne répond pas.',
    contentEmpty: 'Aucun contenu disponible.',
    errors: {
      unreachable: "Impossible de joindre l'assistant. Vérifiez votre connexion puis réessayez.",
      loading: "L'assistant démarre : réessayez dans un instant.",
      timeout: 'La réponse prend trop de temps. Réessayez.',
      invalid: 'Requête invalide. Reformulez votre question.',
      tooLong: 'Question trop longue (1000 caractères maximum).',
      server: 'Une erreur est survenue. Réessayez.',
    },
  },
  en: {
    welcome: 'Ask your question about student life.',
    tagline: 'STUDENT ASSISTANT',
    placeholder: 'Your question…',
    send: 'Send',
    newChat: 'New conversation',
    toLight: 'Switch to light theme',
    toDark: 'Switch to dark theme',
    thinking: 'Searching…',
    cancel: 'Cancel',
    cancelled: 'Question cancelled.',
    sources: 'Sources',
    source: 'Source',
    locator: { page: 'p.', sheet: 'sheet', web: 'web page', image: 'image' },
    helpful: 'Helpful answer',
    unhelpful: 'Unhelpful answer',
    feedbackSaved: 'Thanks for your feedback!',
    footer: 'ESPRIM student project, unofficial. Please verify all information with the administration.',
    languageLabel: 'Interface language',
    navChat: 'Assistant',
    navProcedures: 'Procedures',
    navClubs: 'Clubs',
    proceduresTitle: 'Administrative procedures',
    clubsTitle: 'Student clubs',
    pieces: 'Documents to provide',
    steps: 'Steps',
    contact: 'Contact',
    unknown: 'Not specified in the documents',
    pastEvents: 'Past activities',
    pastEventsNote: 'Activities found in the club documents: this is not an upcoming schedule.',
    contentNote: 'Content taken from the official documents (in French), with the source of each item.',
    loadingContent: 'Loading…',
    contentError: 'Content unavailable: the API is not responding.',
    contentEmpty: 'No content available.',
    errors: {
      unreachable: 'Cannot reach the assistant. Check your connection and try again.',
      loading: 'The assistant is starting up: try again in a moment.',
      timeout: 'The answer is taking too long. Try again.',
      invalid: 'Invalid request. Please rephrase your question.',
      tooLong: 'Question too long (1,000 characters maximum).',
      server: 'Something went wrong. Try again.',
    },
  },
  ar: {
    welcome: 'اطرح سؤالك حول الحياة الطلابية.',
    tagline: 'المساعد الطلابي',
    placeholder: 'سؤالك…',
    send: 'إرسال',
    newChat: 'محادثة جديدة',
    toLight: 'التبديل إلى المظهر الفاتح',
    toDark: 'التبديل إلى المظهر الداكن',
    thinking: 'جارٍ البحث…',
    cancel: 'إلغاء',
    cancelled: 'تم إلغاء السؤال.',
    sources: 'المصادر',
    source: 'المصدر',
    locator: { page: 'ص', sheet: 'ورقة', web: 'صفحة ويب', image: 'صورة' },
    helpful: 'إجابة مفيدة',
    unhelpful: 'إجابة غير مفيدة',
    feedbackSaved: 'شكراً على ملاحظاتك!',
    footer: 'مشروع طلابي في ESPRIM، غير رسمي. يُرجى التحقق من كل معلومة لدى الإدارة.',
    languageLabel: 'لغة الواجهة',
    navChat: 'المساعد',
    navProcedures: 'الإجراءات',
    navClubs: 'النوادي',
    proceduresTitle: 'الإجراءات الإدارية',
    clubsTitle: 'النوادي الطلابية',
    pieces: 'الوثائق المطلوبة',
    steps: 'الخطوات',
    contact: 'جهة الاتصال',
    unknown: 'غير محدد في الوثائق',
    pastEvents: 'أنشطة سابقة',
    pastEventsNote: 'أنشطة وردت في وثائق النوادي، وليست رزنامة لأنشطة قادمة.',
    contentNote: 'محتوى مأخوذ من الوثائق الرسمية (باللغة الفرنسية)، مع مصدر كل معلومة.',
    loadingContent: 'جارٍ التحميل…',
    contentError: 'المحتوى غير متوفر: الواجهة البرمجية لا تستجيب.',
    contentEmpty: 'لا يوجد محتوى متاح.',
    errors: {
      unreachable: 'تعذّر الاتصال بالمساعد. تحقق من اتصالك ثم أعد المحاولة.',
      loading: 'المساعد قيد التشغيل: أعد المحاولة بعد قليل.',
      timeout: 'الإجابة تستغرق وقتاً طويلاً. أعد المحاولة.',
      invalid: 'طلب غير صالح. أعد صياغة سؤالك.',
      tooLong: 'السؤال طويل جداً (1000 حرف كحد أقصى).',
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

export const LANGUAGES: { lang: Lang; label: string; name: string }[] = [
  { lang: 'fr', label: 'FR', name: 'Français' },
  { lang: 'en', label: 'EN', name: 'English' },
  { lang: 'ar', label: 'ع', name: 'العربية' },
]

export const isLang = (value: unknown): value is Lang => value === 'fr' || value === 'en' || value === 'ar'

/** Langue de l'interface : celle choisie par l'utilisateur (mémorisée), sinon la première langue du navigateur
 *  gérée, sinon fr. Elle ne suit pas la langue des questions : chaque réponse garde la sienne (lang/dir). */
export function pickLanguage(browserLanguages: readonly string[], chosen?: string | null): Lang {
  if (isLang(chosen)) return chosen
  for (const tag of browserLanguages) {
    const base = tag.slice(0, 2).toLowerCase()
    if (isLang(base)) return base
  }
  return 'fr'
}
