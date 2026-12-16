"""
Codes zonder letters en andere opake waarden gaan naar geen enkele vertaalmachine (0.8.11).

Tot en met 0.8.10 deed alleen de Ollama-route dat. De route via de translators-library stuurde alles mee, en Microsoft
schreef getallen uit: in het GGM werden zo'n 600 codes van enumeratiewaarden per taal vertaald ('04' -> 'Quatre',
'Vierzehn', 'Four'). Nu houden zulke waarden in elke route de bron, ook als het i18n-bestand al een vertaling heeft.

Alles met mocks: er wordt geen netwerk en geen Ollama aangesproken.
"""

from types import SimpleNamespace
from typing import List

import pytest

import crunch_uml.lang as lang
from crunch_uml.renderers.pandasrenderer import I18nRenderer

ENV_VARS = ("CRUNCH_UML_TRANSLATE_CHAIN", "CRUNCH_UML_TRANSLATE_ON_FAIL", "CRUNCH_UML_TRANSLATE_BACKEND")


@pytest.fixture(autouse=True)
def schone_omgeving(monkeypatch):
    for var in ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    lang.reset_stats()
    yield
    lang.reset_stats()


def _machine(monkeypatch) -> List[str]:
    """Vervang de translators-library; geef de lijst met verstuurde teksten terug."""
    verstuurd: List[str] = []

    def translate_text(value, to_language, from_language, translator=None, **kwargs):
        verstuurd.append(value)
        return f"<{value}>"

    monkeypatch.setattr(lang, "ts", SimpleNamespace(translate_text=translate_text))
    return verstuurd


@pytest.mark.parametrize(
    "waarde",
    [
        "04",
        "2800",
        "1.2.3",
        "12-34 (5)",
        "€ 5,-",
        "2024-05-13",
        "<memo>",
        "EAID_01C1622D_23E7_4a63_9B63_F45CA63E76CA",
        "https://www.gemmaonline.nl/index.php/Begrippen",
    ],
)
def test_opake_waarde_gaat_naar_geen_machine(monkeypatch, waarde):
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_CHAIN", "bing,google")
    verstuurd = _machine(monkeypatch)
    assert lang.translate(waarde, "fr", "nl") == waarde
    assert verstuurd == []
    assert lang.stats() == {lang.UNCHANGED: 1}
    assert lang.last_engine() == lang.UNCHANGED


@pytest.mark.parametrize("waarde", ["B2", "Gemeente", "BW101lhSP03", "é"])
def test_tekst_met_letters_gaat_naar_de_machine(monkeypatch, waarde):
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_CHAIN", "bing")
    verstuurd = _machine(monkeypatch)
    assert lang.translate(waarde, "fr", "nl") == f"<{waarde}>"
    assert verstuurd == [waarde]
    assert lang.stats() == {"bing": 1}


def test_renderer_herstelt_uitgeschreven_getallen_bij_update_i18n(monkeypatch):
    verstuurd = _machine(monkeypatch)
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_CHAIN", "bing")
    data = {
        "enumerationliterals": [
            {"id_1": {"name": "04", "definitie": "Vier wielen"}},
            {"id_2": {"name": "Gemeente"}},
        ]
    }
    # Het i18n-bestand van een eerdere run: '04' als woord, de rest goed.
    original = {
        "fr": {
            "enumerationliterals": [
                {"id_1": {"name": "Quatre", "definitie": "Quatre roues"}},
                {"id_2": {"name": "Commune"}},
            ]
        }
    }
    out = I18nRenderer().translate_data(
        data, to_language="fr", from_language="nl", update_i18n=True, original_i18n=original
    )
    assert out == {
        "enumerationliterals": [
            {"id_1": {"name": "04", "definitie": "Quatre roues"}},
            {"id_2": {"name": "Commune"}},
        ]
    }
    assert verstuurd == []


def test_renderer_zonder_update_i18n_vertaalt_alleen_tekst_met_letters(monkeypatch):
    verstuurd = _machine(monkeypatch)
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_CHAIN", "bing")
    data = {"enumerationliterals": [{"id_1": {"name": "04", "definitie": "Vier wielen"}}]}
    out = I18nRenderer().translate_data(data, to_language="fr", from_language="nl", update_i18n=False)
    assert out == {"enumerationliterals": [{"id_1": {"name": "04", "definitie": "<Vier wielen>"}}]}
    assert verstuurd == ["Vier wielen"]


def test_pijplijn_houdt_codes_zonder_letters_ook_bij_een_oude_vertaling(monkeypatch):
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_BACKEND", "pipeline")
    data = {"enumerationliterals": [{"id_1": {"name": "04", "definitie": "Vier wielen"}}]}
    original = {"de": {"enumerationliterals": [{"id_1": {"name": "Vier", "definitie": "Vier Räder"}}]}}
    # Niets meer te vertalen: de pijplijn start niet (geen preflight, geen Ollama).
    out = I18nRenderer().translate_data(
        data, to_language="de", from_language="nl", update_i18n=True, original_i18n=original
    )
    assert out == {"enumerationliterals": [{"id_1": {"name": "04", "definitie": "Vier Räder"}}]}
