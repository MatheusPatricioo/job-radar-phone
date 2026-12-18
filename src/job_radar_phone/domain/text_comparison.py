"""Compares text the way people read it: without accents or letter case."""

import unicodedata


def text_without_accents_in_lower_case(text: str) -> str:
    decomposed_text = unicodedata.normalize("NFKD", text)
    return "".join(
        character for character in decomposed_text if not unicodedata.combining(character)
    ).lower()
