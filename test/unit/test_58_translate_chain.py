"""
Terugvalketen van vertaalmachines in ``lang.translate`` (0.8.9).

Alles met mocks: er wordt geen netwerk en geen Ollama aangesproken. De keten komt uit
``CRUNCH_UML_TRANSLATE_CHAIN`` (bijvoorbeeld ``google,bing,ollama``); zonder die variabele blijft het gedrag van
eerdere versies (``alibaba,google``, met Ollama vooraan bij de backend ``ollama``). ``CRUNCH_UML_TRANSLATE_ON_FAIL``
bepaalt wat er gebeurt als de hele keten faalt.
"""

from types import SimpleNamespace
from typing import Any, List

import pytest

import crunch_uml.lang as lang
from crunch_uml import cli
from crunch_uml.renderers.pandasrenderer import I18nRenderer
from crunch_uml.translation.pipeline import TranslationPipeline

ENV_VARS = ("CRUNCH_UML_TRANSLATE_CHAIN", "CRUNCH_UML_TRANSLATE_ON_FAIL", "CRUNCH_UML_TRANSLATE_BACKEND")


@pytest.fixture(autouse=True)
def schone_omgeving(monkeypatch):
    for var in ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    lang.reset_stats()
    yield
    lang.reset_stats()


def _vertalers(monkeypatch, fails=(), ollama_fails=False) -> List[Any]:
    """Vervang de translators-library en Ollama; geef de lijst met aanroepen in volgorde terug."""
    calls: List[Any] = []

    def translate_text(value, to_language, from_language, translator=None, **kwargs):
        calls.append(translator)
        if translator in fails:
            raise RuntimeError(f"{translator} onbereikbaar")
        return f"{translator}:{value}"

    def ollama_translate(value, to_language, from_language, *, context=None, model=None):
        calls.append(("ollama", model))
        if ollama_fails:
            raise RuntimeError("ollama onbereikbaar")
        return f"ollama[{model}]:{value}"

    monkeypatch.setattr(lang, "ts", SimpleNamespace(translate_text=translate_text))
    monkeypatch.setattr(lang, "ollama_translator", SimpleNamespace(translate=ollama_translate))
    return calls


# ---------------------------------------------------------------------------
# De keten lezen
# ---------------------------------------------------------------------------


def test_parse_chain_leest_machines_en_ollama_modellen():
    raw = " Google, bing ,, ollama:mistral-small3.1:24b, ollama "
    assert lang.parse_chain(raw) == [
        ("google", None),
        ("bing", None),
        ("ollama", "mistral-small3.1:24b"),
        ("ollama", None),
    ]


def test_parse_chain_negeert_model_bij_andere_machine(caplog):
    assert lang.parse_chain("google:iets") == [("google", None)]
    assert "alleen ollama" in caplog.text


def test_standaardketen_zonder_instelling():
    assert lang.translation_chain() == [("alibaba", None), ("google", None)]


def test_standaardketen_bij_backend_ollama(monkeypatch):
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_BACKEND", "ollama")
    assert lang.translation_chain() == [("ollama", None), ("alibaba", None), ("google", None)]


def test_lege_keten_valt_terug_op_standaard(monkeypatch, caplog):
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_CHAIN", " , ")
    assert lang.translation_chain() == [("alibaba", None), ("google", None)]
    assert "geen vertaalmachine" in caplog.text


def test_chain_label():
    assert lang.chain_label([("google", None), ("ollama", "m:1")]) == "google -> ollama:m:1"


# ---------------------------------------------------------------------------
# Vertalen met terugval
# ---------------------------------------------------------------------------


def test_keten_probeert_in_volgorde_tot_het_lukt(monkeypatch):
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_CHAIN", "google,bing,ollama")
    calls = _vertalers(monkeypatch, fails=("google",))
    assert lang.translate("hallo", "en", "nl", max_retries=1) == "bing:hallo"
    assert calls == ["google", "bing"]
    assert lang.stats() == {"bing": 1}


def test_eerste_machine_die_slaagt_wint(monkeypatch):
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_CHAIN", "google,bing")
    calls = _vertalers(monkeypatch)
    assert lang.translate("hallo", "en", "nl", max_retries=1) == "google:hallo"
    assert calls == ["google"]


def test_ollama_met_model_als_laatste_terugval(monkeypatch):
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_CHAIN", "google,bing,ollama:mistral-small3.1:24b")
    calls = _vertalers(monkeypatch, fails=("google", "bing"))
    result = lang.translate("hallo", "en", "nl", context={"section": "classes"}, max_retries=1)
    assert result == "ollama[mistral-small3.1:24b]:hallo"
    assert calls == ["google", "bing", ("ollama", "mistral-small3.1:24b")]
    assert lang.stats() == {"ollama:mistral-small3.1:24b": 1}


def test_ollama_zonder_model_krijgt_geen_model_argument(monkeypatch):
    """Zonder model roept de keten Ollama aan zoals eerdere versies (zonder ``model=``)."""
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_CHAIN", "ollama")
    seen: List[Any] = []

    def ollama_translate(value, to_language, from_language, *, context=None):
        seen.append(value)
        return "OK"

    monkeypatch.setattr(lang, "ollama_translator", SimpleNamespace(translate=ollama_translate))
    assert lang.translate("hallo", "en", "nl", max_retries=1) == "OK"
    assert seen == ["hallo"]


def test_hele_keten_faalt_houdt_brontekst(monkeypatch):
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_CHAIN", "google,bing")
    _vertalers(monkeypatch, fails=("google", "bing"))
    assert lang.translate("hallo", "en", "nl", max_retries=1) == "hallo"
    assert lang.stats() == {lang.FAILED: 1}


def test_hele_keten_faalt_met_skip_geeft_none(monkeypatch):
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_CHAIN", "google")
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_ON_FAIL", "skip")
    _vertalers(monkeypatch, fails=("google",))
    assert lang.translate("hallo", "en", "nl", max_retries=1) is None


def test_ongeldige_on_fail_valt_terug_op_source(monkeypatch, caplog):
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_ON_FAIL", "weg")
    assert lang.on_fail() == "source"
    assert "Ongeldige waarde" in caplog.text


def test_nieuwe_ronde_na_wachttijd(monkeypatch):
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_CHAIN", "google,bing")
    calls = _vertalers(monkeypatch, fails=("google", "bing"))
    waits: List[float] = []
    monkeypatch.setattr(lang.time, "sleep", lambda s: waits.append(s))
    assert lang.translate("hallo", "en", "nl", max_retries=2, sleep_between_retries=5) == "hallo"
    assert calls == ["google", "bing", "google", "bing"]
    assert waits == [5]


def test_standaardketen_gebruikt_alibaba_dan_google(monkeypatch):
    """Zonder instelling: hetzelfde gedrag als tot 0.8.8."""
    calls = _vertalers(monkeypatch, fails=("alibaba",))
    assert lang.translate("hallo", "en", "nl", max_retries=1) == "google:hallo"
    assert calls == ["alibaba", "google"]


# ---------------------------------------------------------------------------
# Gebruik in renderer, pijplijn en opdrachtregel
# ---------------------------------------------------------------------------


def test_renderer_laat_mislukte_velden_weg_bij_skip(monkeypatch):
    def fake_translate(value, to_language, from_language="auto", **kwargs):
        return None if value == "lukt niet" else f"<{value}>"

    monkeypatch.setattr(lang, "translate", fake_translate)
    data = {"classes": [{"id_1": {"name": "lukt", "definitie": "lukt niet"}}]}
    out = I18nRenderer().translate_data(data, to_language="en", from_language="nl")
    assert out == {"classes": [{"id_1": {"name": "<lukt>"}}]}


def test_pijplijn_online_laag_laat_mislukte_velden_weg(monkeypatch):
    def fake_translate(value, to_language, from_language, **kwargs):
        return None if value == "lukt niet" else f"<{value}>"

    monkeypatch.setattr(lang, "translate", fake_translate)
    pending = {("classes", "id_1"): {"name": "lukt", "definitie": "lukt niet"}}
    out = TranslationPipeline._translate_level_online(SimpleNamespace(), pending, "en", "nl")
    assert out == {("classes", "id_1"): {"name": "<lukt>"}}


def test_opdrachtregel_zet_keten_en_on_fail_in_de_omgeving(monkeypatch):
    import os

    # Eerst via monkeypatch zetten, zodat monkeypatch de variabelen na de test opruimt; de functie schrijft
    # rechtstreeks in os.environ.
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_CHAIN", "-")
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_ON_FAIL", "-")
    args = SimpleNamespace(translate_chain="google,bing,ollama", translate_on_fail="skip")
    cli._propagate_translate_args_to_env(args)
    assert os.environ["CRUNCH_UML_TRANSLATE_CHAIN"] == "google,bing,ollama"
    assert os.environ["CRUNCH_UML_TRANSLATE_ON_FAIL"] == "skip"


# ---------------------------------------------------------------------------
# Logging: welke machine wordt geprobeerd en welke slaagt
# ---------------------------------------------------------------------------


def test_log_noemt_mislukte_en_volgende_machine(monkeypatch, caplog):
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_CHAIN", "google,bing")
    _vertalers(monkeypatch, fails=("google",))
    lang.translate("hallo", "en", "nl", max_retries=1)
    assert "Vertalen via google mislukt voor 'hallo'" in caplog.text
    assert "probeer bing" in caplog.text
    assert lang.last_engine() == "bing"


def test_last_engine_is_mislukt_als_de_keten_faalt(monkeypatch):
    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_CHAIN", "google")
    _vertalers(monkeypatch, fails=("google",))
    lang.translate("hallo", "en", "nl", max_retries=1)
    assert lang.last_engine() == lang.FAILED


def test_voortgangsregel_toont_de_machine(monkeypatch, caplog):
    import logging

    monkeypatch.setenv("CRUNCH_UML_TRANSLATE_CHAIN", "google,bing")
    _vertalers(monkeypatch, fails=("google",))
    with caplog.at_level(logging.INFO):
        I18nRenderer().translate_data({"classes": [{"id_1": {"name": "Ruiterpad"}}]}, to_language="en")
    assert "(bing) Ruiterpad → bing:Ruiterpad" in caplog.text
    assert "via google -> bing" in caplog.text
    assert "Vertaalmachines gebruikt: bing 1." in caplog.text
