"""Interface de chat Gradio (M5). Lancer : python -m src.app.main

L'interface appelle l'API par HTTP (API_URL, défaut http://127.0.0.1:8000). Gradio écoute sur
127.0.0.1:7860 ; GRADIO_SERVER_NAME et GRADIO_SERVER_PORT changent l'adresse.
"""

from __future__ import annotations

import logging

import gradio as gr

from src.app import logic
from src.app.i18n import LANGUAGES, t

logger = logging.getLogger(__name__)
LINKS = logic.DocumentLinks()  # documents que l'API peut ouvrir ; relue tant qu'elle échoue


def new_state() -> dict:
    """Texte brut de la conversation (envoyé à l'API) et contexte de chaque réponse (feedback)."""
    return {"turns": [], "records": {}}


def header(language: str) -> str:
    return logic.wrap(f"# {t(language, 'title')}\n\n{t(language, 'subtitle')}", language)


def respond(question: str, language: str, shown: list, state: dict):
    question = (question or "").strip()
    if not question:
        yield "", shown, state
        return
    shown = [*shown, {"role": "user", "content": logic.wrap(question, language)}]
    yield "", shown, state  # la question s'affiche pendant l'attente de l'API
    try:
        answer = logic.ask(question, language, state["turns"])
    except logic.ApiError as err:
        logger.warning("appel à l'API échoué : %s", err.kind)
        error = {"role": "assistant", "content": logic.render_error(err.kind, language)}
        # Une erreur n'entre pas dans l'historique. gr.skip() : ne pas effacer ce que l'utilisateur
        # a déjà commencé à taper pendant l'attente.
        yield gr.skip(), [*shown, error], state
        return
    shown = [*shown, {"role": "assistant", "content": logic.render_answer(answer, LINKS.ids())}]
    state = {
        "turns": logic.add_exchange(state["turns"], question, answer.answer),
        "records": {**state["records"], len(shown) - 1: logic.feedback_record(question, answer)},
    }
    yield gr.skip(), shown, state


def on_like(state: dict, language: str, event: gr.LikeData) -> None:
    rating = logic.rating_from(event.liked)
    record = state["records"].get(event.index)
    # Pas de note sur un message d'erreur ; confirmation seulement si l'API a enregistré.
    if rating is not None and record is not None and logic.send_feedback(record, rating):
        gr.Info(t(language, "feedback_saved"))


def switch_language(language: str):
    return (
        header(language),
        gr.update(label=t(language, "language")),
        gr.update(placeholder=t(language, "placeholder"), rtl=language == "ar"),
        gr.update(value=t(language, "send")),
        gr.update(value=t(language, "clear")),
    )


def build_ui() -> gr.Blocks:
    with gr.Blocks(title="Student Life Assistant", analytics_enabled=False) as demo:
        title = gr.Markdown(header("fr"))
        language = gr.Radio(LANGUAGES, value="fr", label=t("fr", "language"))
        chatbot = gr.Chatbot(height=480, show_label=False)
        with gr.Row():
            box = gr.Textbox(show_label=False, placeholder=t("fr", "placeholder"), scale=5,
                             max_length=logic.MAX_QUESTION_CHARS)
            send = gr.Button(t("fr", "send"), scale=1)
        clear = gr.Button(t("fr", "clear"))
        state = gr.State(new_state)

        ask_inputs, ask_outputs = [box, language, chatbot, state], [box, chatbot, state]
        box.submit(respond, ask_inputs, ask_outputs)
        send.click(respond, ask_inputs, ask_outputs)
        clear.click(lambda: ("", [], new_state()), None, ask_outputs)
        chatbot.like(on_like, [state, language])
        language.change(switch_language, language, [title, language, box, send, clear])
    return demo


def main() -> None:
    logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("src.app").setLevel(logging.INFO)
    if not LINKS.ids():  # lecture au démarrage ; si elle échoue, retentée à la prochaine réponse
        logger.warning("liste des documents indisponible ou vide : sources sans lien de document")
    build_ui().launch()


if __name__ == "__main__":
    main()
