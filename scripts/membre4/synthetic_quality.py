"""Surface checks for synthetic questions; these do not replace semantic review."""

import re
import unicodedata


def fold(text):
    text = unicodedata.normalize("NFKD", text).casefold()
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", text.replace("’", "'")).strip()


def contains_term(text, term):
    return bool(re.search(r"(?<!\w)" + re.escape(fold(term)) + r"(?!\w)", fold(text)))


def latin_letters(text):
    return [char for char in text if "LATIN" in unicodedata.name(char, "")]


def surface_issues(row):
    question = row["question"]
    issues = []
    if re.search(
        r"\b(?:brochure|document|DOC\d+|IMG\d+|CAP\d+)\b|المطوية|الوثيقة|النشرة",
        question,
        re.IGNORECASE,
    ):
        issues.append("document_hint")
    if any(
        contains_term(question, alias)
        for alias in [row["expected_term"], *row["answer_aliases"]]
    ):
        issues.append("answer_named_in_question")
    if row["language"] == "ar" and latin_letters(question):
        issues.append("latin_in_arabic_question")
    if row["language"] == "ar" and latin_letters(row["reference_answer"]):
        issues.append("latin_in_arabic_answer")
    return issues
