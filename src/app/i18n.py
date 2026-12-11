"""Textes de l'interface en français, anglais et arabe. Sans dépendance à Gradio."""

from __future__ import annotations

from src.common.schemas import Lang

LANGUAGES: list[tuple[str, Lang]] = [("Français", "fr"), ("English", "en"), ("العربية", "ar")]

TEXTS: dict[Lang, dict[str, str]] = {
    "fr": {
        "title": "Assistant universitaire",
        "subtitle": "Posez une question sur les documents officiels de l'école.",
        "language": "Langue",
        "placeholder": "Votre question…",
        "send": "Envoyer",
        "clear": "Nouvelle conversation",
        "feedback_saved": "Merci pour votre retour !",
        "sources": "Sources",
        "page": "p.",
        "sheet": "feuille",
        "web": "page web",
        "image": "image",
        "err_loading": "L'assistant est en cours de chargement. Réessayez dans quelques instants.",
        "err_timeout": "Délai dépassé : l'assistant n'a pas répondu à temps. Réessayez.",
        "err_invalid": "Requête invalide. Reformulez votre question.",
        "err_too_long": "Question trop longue (1000 caractères maximum).",
        "err_server": "Erreur interne de l'assistant. Réessayez plus tard.",
        "err_unreachable": "Impossible de joindre l'API. Vérifiez qu'elle est démarrée.",
        "err_bad_response": "Réponse inattendue de l'API.",
    },
    "en": {
        "title": "Student assistant",
        "subtitle": "Ask a question about the school's official documents.",
        "language": "Language",
        "placeholder": "Your question…",
        "send": "Send",
        "clear": "New conversation",
        "feedback_saved": "Thanks for your feedback!",
        "sources": "Sources",
        "page": "p.",
        "sheet": "sheet",
        "web": "web page",
        "image": "image",
        "err_loading": "The assistant is still loading. Please try again in a moment.",
        "err_timeout": "Timed out: the assistant did not answer in time. Please try again.",
        "err_invalid": "Invalid request. Please rephrase your question.",
        "err_too_long": "Question too long (1,000 characters maximum).",
        "err_server": "Internal assistant error. Please try again later.",
        "err_unreachable": "Cannot reach the API. Check that it is running.",
        "err_bad_response": "Unexpected response from the API.",
    },
    "ar": {
        "title": "المساعد الجامعي",
        "subtitle": "اطرح سؤالاً حول الوثائق الرسمية للمدرسة.",
        "language": "اللغة",
        "placeholder": "سؤالك…",
        "send": "إرسال",
        "clear": "محادثة جديدة",
        "feedback_saved": "شكراً على ملاحظاتك!",
        "sources": "المصادر",
        "page": "ص",
        "sheet": "ورقة",
        "web": "صفحة ويب",
        "image": "صورة",
        "err_loading": "المساعد قيد التحميل. يرجى إعادة المحاولة بعد قليل.",
        "err_timeout": "انتهت المهلة: لم يرد المساعد في الوقت المناسب. يرجى المحاولة مرة أخرى.",
        "err_invalid": "طلب غير صالح. يرجى إعادة صياغة السؤال.",
        "err_too_long": "السؤال طويل جداً (1000 حرف كحد أقصى).",
        "err_server": "خطأ داخلي في المساعد. يرجى المحاولة لاحقاً.",
        "err_unreachable": "تعذر الاتصال بالواجهة البرمجية. تأكد من أنها قيد التشغيل.",
        "err_bad_response": "استجابة غير متوقعة من الواجهة البرمجية.",
    },
}


def t(language: Lang, key: str) -> str:
    """Texte `key` dans la langue demandée (français si la langue est inconnue)."""
    return TEXTS.get(language, TEXTS["fr"])[key]
