"""Taalnamen en taalcodes voor de vertaalroutes.

Een taalmodel dat alleen een code als doeltaal krijgt (``nb``, ``pl``), antwoordt vaak in het Engels. Met de naam
erbij (``Norwegian Bokmål (nb)``) vertaalt het naar de bedoelde taal; daarom zetten de prompts van de Ollama-route
en van de pipeline :func:`language_label` in plaats van de kale code.

Daarnaast gebruiken niet alle vertaalmachines van de translators-library dezelfde codes als crunch_uml: Google en
Alibaba kennen Noors (Bokmål) alleen als ``no``, Microsoft (``bing``) alleen als ``nb``. :func:`engine_language`
zet de code om voor de machine die aan de beurt is.
"""

from __future__ import annotations

from typing import Dict

# Engelse namen, want de prompts zijn Engels. Codes volgens ISO 639-1 (en 639-3 waar geen 639-1-code bestaat).
LANGUAGE_NAMES: Dict[str, str] = {
    "ar": "Arabic",
    "bg": "Bulgarian",
    "ca": "Catalan",
    "cs": "Czech",
    "cy": "Welsh",
    "da": "Danish",
    "de": "German",
    "el": "Greek",
    "en": "English",
    "es": "Spanish",
    "et": "Estonian",
    "eu": "Basque",
    "fi": "Finnish",
    "fr": "French",
    "fy": "West Frisian",
    "ga": "Irish",
    "gl": "Galician",
    "hr": "Croatian",
    "hu": "Hungarian",
    "is": "Icelandic",
    "it": "Italian",
    "ja": "Japanese",
    "ko": "Korean",
    "lb": "Luxembourgish",
    "li": "Limburgish",
    "lt": "Lithuanian",
    "lv": "Latvian",
    "mt": "Maltese",
    "nb": "Norwegian Bokmål",
    "nl": "Dutch",
    "nn": "Norwegian Nynorsk",
    "no": "Norwegian",
    "pap": "Papiamento",
    "pl": "Polish",
    "pt": "Portuguese",
    "ro": "Romanian",
    "ru": "Russian",
    "sk": "Slovak",
    "sl": "Slovenian",
    "sr": "Serbian",
    "sv": "Swedish",
    "tr": "Turkish",
    "uk": "Ukrainian",
    "zh": "Chinese",
}

# Afwijkende codes per vertaalmachine van de translators-library: crunch_uml-code -> code van die machine.
# Gemeten op 16 december 2026 met translators 5.9.9: google en alibaba weigeren 'nb' en vertalen 'no' naar Bokmål;
# bing (Microsoft) weigert 'no' en kent 'nb'.
ENGINE_LANGUAGE_CODES: Dict[str, Dict[str, str]] = {
    "google": {"nb": "no"},
    "alibaba": {"nb": "no"},
}


def _key(code: str) -> str:
    return code.strip().lower().replace("_", "-")


def language_name(code: str) -> str:
    """De Engelse naam van een taalcode (``nb`` -> ``Norwegian Bokmål``); een onbekende code komt ongewijzigd terug.

    Een regiocode telt niet mee als de taal zelf bekend is: ``pt-BR`` geeft ``Portuguese``.
    """
    if not code:
        return code
    key = _key(code)
    return LANGUAGE_NAMES.get(key) or LANGUAGE_NAMES.get(key.split("-")[0]) or code


def language_label(code: str) -> str:
    """Naam met code voor een prompt: ``Norwegian Bokmål (nb)``; een onbekende code blijft de kale code."""
    name = language_name(code)
    return f"{name} ({code})" if name != code else code


def engine_language(engine: str, code: str) -> str:
    """De taalcode zoals vertaalmachine ``engine`` die kent (``google``, ``nb`` -> ``no``)."""
    if not code:
        return code
    return ENGINE_LANGUAGE_CODES.get(engine.lower(), {}).get(_key(code), code)
