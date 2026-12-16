"""
Verbeteringen aan de vertaalroutes in 0.8.10.

Alles met mocks: er wordt geen netwerk en geen Ollama aangesproken.

- Taalnamen in de prompts (``Norwegian Bokmål (nb)`` in plaats van ``nb``), en de eigen prompt voor TranslateGemma.
- ``think: false`` in elke aanroep van Ollama, zodat denkmodellen (gemma4, qwen3.x) een antwoord geven.
- ``reconcile_case`` en de namenvergelijking van de pipeline werken voor letters buiten A-Z (ä, ø, ł, ...).
- Een leeg antwoord van Ollama telt als mislukt: de volgende machine in de keten neemt het over.
- Taalcodes per vertaalmachine (``nb`` wordt ``no`` voor google en alibaba).
- Een wachttijd per verzoek en een harde grens per vertaling, zodat een hangende verbinding de run niet stillegt.
"""

import os
import threading
import unicodedata
from types import SimpleNamespace
from typing import Any, Dict, List

import pytest
import requests

import crunch_uml.lang as lang
import crunch_uml.ollama_translator as ot
from crunch_uml import cli
from crunch_uml.languages import engine_language, language_label, language_name
from crunch_uml.translation import llm
from crunch_uml.translation.config import TranslationConfig
from crunch_uml.translation.llm import Element, names_agree

ENV_VARS = (
    "CRUNCH_UML_TRANSLATE_CHAIN",
    "CRUNCH_UML_TRANSLATE_ON_FAIL",
    "CRUNCH_UML_TRANSLATE_BACKEND",
    "CRUNCH_UML_TRANSLATE_TIMEOUT",
    "CRUNCH_UML_OLLAMA_MODEL",
)


@pytest.fixture(autouse=True)
def schone_omgeving(monkeypatch):
    for var in ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    lang.reset_stats()
    yield
    lang.reset_stats()


class _Antwoord:
    def __init__(self, content: str):
        self._content = content

    def raise_for_status(self):
        pass

    def json(self):
        return {"message": {"content": self._content}}


def _ollama(monkeypatch, content: str) -> List[Dict[str, Any]]:
    """Vervang requests.post in de Ollama-route; geef de verstuurde payloads terug."""
    payloads: List[Dict[str, Any]] = []

    def fake_post(url, json=None, timeout=None, **kwargs):
        payloads.append(json)
        return _Antwoord(content)

    monkeypatch.setattr(ot.requests, "post", fake_post)
    return payloads


# ---------------------------------------------------------------------------
# Taalnamen en taalcodes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "code,naam,label",
    [
        ("nb", "Norwegian Bokmål", "Norwegian Bokmål (nb)"),
        ("nl", "Dutch", "Dutch (nl)"),
        ("PL", "Polish", "Polish (PL)"),
        ("pt-BR", "Portuguese", "Portuguese (pt-BR)"),
        ("pt_BR", "Portuguese", "Portuguese (pt_BR)"),
        ("xx", "xx", "xx"),
        ("auto", "auto", "auto"),
    ],
)
def test_taalnaam_en_label(code, naam, label):
    assert language_name(code) == naam
    assert language_label(code) == label


def test_taalnaam_van_lege_code_blijft_leeg():
    assert language_name("") == ""
    assert language_label("") == ""
    assert engine_language("google", "") == ""


@pytest.mark.parametrize(
    "machine,code,verwacht",
    [
        ("google", "nb", "no"),
        ("alibaba", "nb", "no"),
        ("Google", "NB", "no"),
        ("bing", "nb", "nb"),
        ("google", "de", "de"),
        ("deepl", "nb", "nb"),
    ],
)
def test_taalcode_per_vertaalmachine(machine, code, verwacht):
    assert engine_language(machine, code) == verwacht


# ---------------------------------------------------------------------------
# reconcile_case voor alle alfabetten
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bron,vertaling,verwacht",
    [
        # De fout uit 0.8.9: 'Öffentliche Aktivität' werd 'FfentlicheAktivitT'.
        ("OpenbareActiviteit", "Öffentliche Aktivität", "ÖffentlicheAktivität"),
        ("Bouwactiviteit", "działalność budowlana", "DziałalnośćBudowlana"),
        ("aanvangAanwezigheid", "début présence", "débutPrésence"),
        ("aanvangAanwezigheid", "start oppmøte", "startOppmøte"),
        ("datum_opname", "dato for måling", "dato_for_måling"),
        ("gemma-type", "gemma typ", "gemma-typ"),
        ("BAG", "bäg", "BÄG"),
        ("Straße", "Straße", "Straße"),
    ],
)
def test_reconcile_case_houdt_letters_buiten_a_tot_z(bron, vertaling, verwacht):
    assert ot.reconcile_case(bron, vertaling) == verwacht


def test_reconcile_case_normaliseert_losse_accenttekens():
    # 'Größe' met een losse trema (NFD): het accent mag het woord niet splitsen.
    vertaling = unicodedata.normalize("NFD", "größe einheit")
    assert ot.reconcile_case("Grootte", vertaling) == "GrößeEinheit"


@pytest.mark.parametrize(
    "tekst,woorden",
    [
        ("ÖffentlicheAktivität", ["Öffentliche", "Aktivität"]),
        ("startAttendance", ["start", "Attendance"]),
        ("XMLParser", ["XML", "Parser"]),
        ("adres2regel", ["adres", "2", "regel"]),
        ("d'adresse", ["d", "adresse"]),
        ("łódźWoj", ["łódź", "Woj"]),
    ],
)
def test_woorden_splitsen_in_elk_schrift(tekst, woorden):
    assert ot._split_words(tekst) == woorden


def test_tekst_met_alleen_letters_buiten_a_tot_z_gaat_naar_het_model(monkeypatch):
    payloads = _ollama(monkeypatch, "ö")
    assert ot.translate("é", to_language="de", from_language="nl") == "ö"
    assert len(payloads) == 1


def test_tekst_zonder_letters_gaat_niet_naar_het_model(monkeypatch):
    payloads = _ollama(monkeypatch, "fout")
    assert ot.translate("12-34 (5)", to_language="de", from_language="nl") == "12-34 (5)"
    assert payloads == []


def test_names_agree_met_poolse_en_noorse_letters():
    assert names_agree("DziałalnośćBudowlana", "działalność budowlana")
    assert names_agree("startOppmøte", "Start oppmøte")
    # Tot 0.8.9 vielen ł en ż weg en waren deze twee 'gelijk'.
    assert not names_agree("Łąka", "Żąka")


# ---------------------------------------------------------------------------
# Prompts: taalnamen, TranslateGemma, think
# ---------------------------------------------------------------------------


def test_prompt_noemt_de_talen_bij_naam(monkeypatch):
    payloads = _ollama(monkeypatch, "Kommune")
    ot.translate("Gemeente", to_language="nb", from_language="nl", model="mistral-small3.1:24b")
    system = payloads[0]["messages"][0]["content"]
    assert "from Dutch (nl) to Norwegian Bokmål (nb)" in system
    assert "ONLY the Norwegian Bokmål translation" in system


def test_elke_ollama_aanroep_zet_think_uit(monkeypatch):
    payloads = _ollama(monkeypatch, "Kommune")
    ot.translate("Gemeente", to_language="nb", from_language="nl", model="gemma4:31b")
    assert payloads[0]["think"] is False


def test_translategemma_krijgt_eigen_prompt_zonder_systeembericht(monkeypatch):
    payloads = _ollama(monkeypatch, "start oppmøte")
    uit = ot.translate("aanvangAanwezigheid", to_language="nb", from_language="nl", model="translategemma:27b-it-q8_0")
    berichten = payloads[0]["messages"]
    assert [b["role"] for b in berichten] == ["user"]
    prompt = berichten[0]["content"]
    assert prompt.startswith("You are a professional Dutch (nl) to Norwegian Bokmål (nb) translator.")
    # De identifier gaat als losse woorden naar het model en komt in camelCase terug.
    assert prompt.endswith("into Norwegian Bokmål:\n\n\naanvang aanwezigheid")
    assert uit == "startOppmøte"
    assert payloads[0]["think"] is False


def test_translategemma_laat_zinnen_en_afkortingen_heel(monkeypatch):
    payloads = _ollama(monkeypatch, "x")
    ot.translate("Het bouwen van een bouwwerk.", to_language="de", from_language="nl", model="translategemma:4b")
    ot.translate("BAG", to_language="de", from_language="nl", model="translategemma:4b")
    ot.translate("Bouwactiviteit", to_language="de", from_language="nl", model="translategemma:4b")
    teksten = [p["messages"][0]["content"].rsplit("\n\n\n", 1)[1] for p in payloads]
    assert teksten == ["Het bouwen van een bouwwerk.", "BAG", "Bouwactiviteit"]


def test_translategemma_via_omgevingsvariabele(monkeypatch):
    monkeypatch.setenv("CRUNCH_UML_OLLAMA_MODEL", "translategemma:27b-it-q8_0")
    payloads = _ollama(monkeypatch, "Kommune")
    ot.translate("Gemeente", to_language="nb", from_language="nl")
    assert payloads[0]["model"] == "translategemma:27b-it-q8_0"
    assert [b["role"] for b in payloads[0]["messages"]] == ["user"]


def test_pipeline_prompt_noemt_talen_bij_naam_en_zet_think_uit(monkeypatch):
    payloads: List[Dict] = []

    def fake_post(url, json=None, timeout=None):
        payloads.append(json)
        return _Antwoord('{"name": "Byggeaktivitet"}')

    monkeypatch.setattr(requests, "post", fake_post)
    element = Element(section="classes", key="EAID_1", fields={"name": "Bouwactiviteit"})
    config = TranslationConfig(seed=42, ollama_url="http://localhost:11434", ollama_timeout=5)
    uit = llm.translate_element_once(element, "nb", "nl", "gemma4:31b", config)
    assert uit == {"name": "Byggeaktivitet"}
    payload = payloads[0]
    assert payload["think"] is False
    assert "from Dutch (nl) to Norwegian Bokmål (nb)" in payload["messages"][0]["content"]
    assert "from Dutch (nl) to Norwegian Bokmål (nb):" in payload["messages"][1]["content"]


@pytest.mark.parametrize(
    "bron,antwoord,verwacht",
    [
        # Twee alternatieven voor een naam: het eerste telt.
        ("OpenbareActiviteit", "wydarzenie publiczne / aktywność publiczna", "WydarzeniePubliczne"),
        # Een punt achter een naam valt weg.
        ("Verblijfsobject", "Obiekt noclegowy.", "ObiektNoclegowy"),
        ("Gebouw", "Building.", "Building"),
        # Een uitleg op de volgende regel valt weg.
        ("aanvangAanwezigheid", "start attendance\n(literally: beginning presence)", "startAttendance"),
        # Een zin houdt alles.
        ("Het gebouw.", "Der Bau / das Gebäude.", "Der Bau / das Gebäude."),
        ("a/b", "x / y", "x / y"),
    ],
)
def test_antwoord_op_een_naam_wordt_opgeschoond(monkeypatch, bron, antwoord, verwacht):
    _ollama(monkeypatch, antwoord)
    assert ot.translate(bron, to_language="pl", from_language="nl", model="translategemma:27b") == verwacht


# ---------------------------------------------------------------------------
# Leeg antwoord van Ollama
# ---------------------------------------------------------------------------


def test_leeg_antwoord_van_ollama_is_een_fout(monkeypatch):
    _ollama(monkeypatch, "  ")
    with pytest.raises(ot.EmptyTranslationError):
        ot.translate("Gemeente", to_language="nb", from_language="nl", model="gemma4:31b")


def test_leeg_antwoord_van_ollama_laat_de_keten_doorgaan(monkeypatch):
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_CHAIN", "ollama:gemma4:31b,bing")
    _ollama(monkeypatch, "")
    monkeypatch.setattr(
        lang, "ts", SimpleNamespace(translate_text=lambda value, translator=None, **kw: f"{translator}:{value}")
    )
    assert lang.translate("Gemeente", "nb", "nl") == "bing:Gemeente"
    assert lang.stats() == {"bing": 1}


# ---------------------------------------------------------------------------
# Taalcodes en wachttijd in de keten
# ---------------------------------------------------------------------------


def _vertaler(monkeypatch) -> List[Dict[str, Any]]:
    calls: List[Dict[str, Any]] = []

    def translate_text(value, to_language, from_language, translator=None, **kwargs):
        calls.append({"machine": translator, "to": to_language, "from": from_language, **kwargs})
        return f"{translator}:{value}"

    monkeypatch.setattr(lang, "ts", SimpleNamespace(translate_text=translate_text))
    return calls


def test_keten_zet_taalcode_om_per_machine(monkeypatch):
    calls = _vertaler(monkeypatch)
    for machine in ("google", "bing", "alibaba"):
        monkeypatch.setenv("CRUNCH_UML_TRANSLATE_CHAIN", machine)
        lang.translate("Gemeente", "nb", "nl")
    assert [(c["machine"], c["to"], c["from"]) for c in calls] == [
        ("google", "no", "nl"),
        ("bing", "nb", "nl"),
        ("alibaba", "no", "nl"),
    ]


@pytest.mark.parametrize(
    "waarde,verwacht",
    [(None, 30.0), ("12.5", 12.5), ("0", None), ("-1", None), ("veel", 30.0)],
)
def test_wachttijd_uit_de_omgeving(monkeypatch, waarde, verwacht):
    if waarde is not None:
        monkeypatch.setenv("CRUNCH_UML_TRANSLATE_TIMEOUT", waarde)
    assert lang.translate_timeout() == verwacht


def test_keten_geeft_wachttijd_door_aan_translators(monkeypatch):
    calls = _vertaler(monkeypatch)
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_CHAIN", "bing")
    lang.translate("Gemeente", "de", "nl")
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_TIMEOUT", "0")
    lang.translate("Gemeente", "de", "nl")
    assert [c["timeout"] for c in calls] == [30.0, None]


def test_hangende_machine_wordt_opgegeven_en_de_volgende_neemt_het_over(monkeypatch, caplog):
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_CHAIN", "google,bing")
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_TIMEOUT", "0.05")  # grens per vertaling: 0,2 seconde
    los = threading.Event()

    def translate_text(value, to_language, from_language, translator=None, **kwargs):
        if translator == "google":
            los.wait(5)  # een verbinding die niets meer terugstuurt
            return "te laat"
        return f"{translator}:{value}"

    monkeypatch.setattr(lang, "ts", SimpleNamespace(translate_text=translate_text))
    try:
        assert lang.translate("Gemeente", "de", "nl", max_retries=1) == "bing:Gemeente"
    finally:
        los.set()
    assert lang.stats() == {"bing": 1}
    assert "geen antwoord binnen 0.2 seconden" in caplog.text


def test_fout_van_de_machine_komt_door_de_tijdgrens_heen(monkeypatch):
    def boom(*args, **kwargs):
        raise ValueError("kapot")

    with pytest.raises(ValueError, match="kapot"):
        lang._call_with_deadline(boom, 1.0)
    assert lang._call_with_deadline(lambda: "ok", None) == "ok"


def test_opdrachtregel_zet_wachttijd_in_de_omgeving(monkeypatch):
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_TIMEOUT", "-")
    cli._propagate_translate_args_to_env(SimpleNamespace(translate_timeout=12.0))
    assert os.environ["CRUNCH_UML_TRANSLATE_TIMEOUT"] == "12.0"


def test_export_kent_de_optie_translate_timeout():
    import argparse

    from crunch_uml import const, db
    from crunch_uml import schema as sch
    from crunch_uml.parsers import parser as parsers
    from crunch_uml.renderers import renderer as renderers
    from crunch_uml.transformers import transformer as transformers

    p = argparse.ArgumentParser()
    subparsers = p.add_subparsers(dest="command")
    subparser_dict = {
        cmd: subparsers.add_parser(cmd) for cmd in (const.CMD_IMPORT, const.CMD_TRANSFORM, const.CMD_EXPORT)
    }
    for module in (db, sch, parsers, renderers, transformers):
        module.add_args(p, subparser_dict)

    args = p.parse_args(["export", "-f", "out.json", "-t", "i18n", "--translate_timeout", "7.5"])
    assert args.translate_timeout == 7.5
    assert p.parse_args(["export", "-f", "out.json", "-t", "i18n"]).translate_timeout is None
