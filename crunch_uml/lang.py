import importlib
import logging
import os
import threading
import time
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

from crunch_uml import ollama_translator

logger = logging.getLogger()


class _LazyModule:
    """Import a module on first attribute access.

    The ``translators`` package contacts the network while it is imported (it
    looks up the caller's region unless ``translators_default_region`` is set).
    Importing it only when a translation actually runs keeps every other
    command - ``crunch_uml -h``, import, pack, detect - offline and fast.
    Attribute writes are forwarded too. Tests replace ``ts`` as a whole
    (``monkeypatch.setattr(lang, "ts", ...)``) rather than an attribute on it:
    reading an attribute triggers the import, and on a runner without network
    that import fails, which pytest's monkeypatch reports as a missing
    attribute.
    """

    def __init__(self, name):
        object.__setattr__(self, "_name", name)
        object.__setattr__(self, "_module", None)

    def _load(self):
        module = object.__getattribute__(self, "_module")
        if module is None:
            module = importlib.import_module(object.__getattribute__(self, "_name"))
            object.__setattr__(self, "_module", module)
        return module

    def __getattr__(self, attr):
        return getattr(self._load(), attr)

    def __setattr__(self, attr, value):
        setattr(self._load(), attr, value)

    def __delattr__(self, attr):
        delattr(self._load(), attr)


ts = _LazyModule("translators")

# Terugvalketen (vanaf 0.8.9). Zonder CRUNCH_UML_TRANSLATE_CHAIN blijft het gedrag van eerdere versies: eerst de
# standaardvertaler van de translators-library (alibaba), dan google; bij de backend 'ollama' komt Ollama vooraan.
ENV_CHAIN = "CRUNCH_UML_TRANSLATE_CHAIN"
ENV_ON_FAIL = "CRUNCH_UML_TRANSLATE_ON_FAIL"
DEFAULT_TRANSLATORS = ("alibaba", "google")
ON_FAIL_CHOICES = ("source", "skip")
FAILED = "mislukt"

Step = Tuple[str, Optional[str]]

_stats: "Counter[str]" = Counter()
_stats_lock = threading.Lock()
# Per thread de machine van de laatste vertaling, voor de voortgangslog van de renderer.
_local = threading.local()


def parse_chain(raw: Optional[str]) -> List[Step]:
    """Lees een keten als ``google, bing, ollama:mistral-small3.1:24b``.

    Elk element is een vertaalmachine van de translators-library (google, bing = Microsoft, deepl, yandex,
    alibaba, ...) of ``ollama``, eventueel met een model na de eerste dubbele punt. Lege elementen tellen niet.
    """
    steps: List[Step] = []
    for item in (raw or "").split(","):
        item = item.strip()
        if not item:
            continue
        name, _, model = item.partition(":")
        name = name.strip().lower()
        if name == "ollama":
            steps.append(("ollama", model.strip() or None))
        else:
            if model.strip():
                logger.warning(f"Vertaalketen: '{item}' heeft een model, maar alleen ollama gebruikt dat; genegeerd.")
            steps.append((name, None))
    return steps


def translation_chain() -> List[Step]:
    """De keten die nu geldt: uit CRUNCH_UML_TRANSLATE_CHAIN, anders afgeleid van CRUNCH_UML_TRANSLATE_BACKEND."""
    raw = os.environ.get(ENV_CHAIN, "").strip()
    if raw:
        chain = parse_chain(raw)
        if chain:
            return chain
        logger.warning(f"{ENV_CHAIN}='{raw}' bevat geen vertaalmachine; de standaardketen wordt gebruikt.")
    base: List[Step] = [(name, None) for name in DEFAULT_TRANSLATORS]
    backend = os.environ.get("CRUNCH_UML_TRANSLATE_BACKEND", "translators").lower()
    return [("ollama", None)] + base if backend == "ollama" else base


def on_fail() -> str:
    """Wat er gebeurt als de hele keten faalt: 'source' houdt de brontekst, 'skip' laat het veld onvertaald."""
    value = os.environ.get(ENV_ON_FAIL, "source").strip().lower() or "source"
    if value not in ON_FAIL_CHOICES:
        logger.warning(f"Ongeldige waarde '{value}' voor {ENV_ON_FAIL}; gebruik 'source'.")
        return "source"
    return value


def step_label(step: Step) -> str:
    name, model = step
    return f"{name}:{model}" if model else name


def chain_label(chain: Optional[List[Step]] = None) -> str:
    return " -> ".join(step_label(s) for s in (chain if chain is not None else translation_chain()))


def reset_stats() -> None:
    with _stats_lock:
        _stats.clear()


def stats() -> Dict[str, int]:
    """Aantal vertalingen per vertaalmachine sinds de laatste reset_stats, plus 'mislukt'."""
    with _stats_lock:
        return dict(_stats)


def _count(label: str) -> None:
    with _stats_lock:
        _stats[label] += 1
    _local.engine = label


def last_engine() -> Optional[str]:
    """De machine die in deze thread de laatste vertaling leverde ('mislukt' als de keten faalde), of None."""
    return getattr(_local, "engine", None)


def _short(value: Any, limit: int = 80) -> str:
    text = str(value).replace("\n", " ")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _translate_with(step: Step, value, to_language, from_language, context):
    name, model = step
    if name == "ollama":
        if model:
            return ollama_translator.translate(value, to_language, from_language, context=context, model=model)
        return ollama_translator.translate(value, to_language, from_language, context=context)
    return ts.translate_text(
        value,
        to_language=to_language,
        from_language=from_language,
        translator=name,
        update_session_after_seconds=10,
        if_ignore_limit_of_length=True,
    )


def translate(value, to_language, from_language, *, context=None, max_retries=3, sleep_between_retries=60):
    """Vertaal ``value`` via de terugvalketen van vertaalmachines.

    De keten komt uit ``CRUNCH_UML_TRANSLATE_CHAIN`` (bijvoorbeeld ``google,bing,ollama``); zonder die variabele
    geldt de standaard: ``alibaba,google``, en bij ``CRUNCH_UML_TRANSLATE_BACKEND=ollama`` eerst Ollama. Faalt een
    machine, dan probeert de functie de volgende. Faalt de hele keten, dan volgt na ``sleep_between_retries``
    seconden een nieuwe ronde, tot ``max_retries`` rondes. Daarna geeft de functie de brontekst terug, of ``None``
    als ``CRUNCH_UML_TRANSLATE_ON_FAIL=skip``: dan blijft het veld onvertaald en probeert een volgende run het
    opnieuw.

    De optionele ``context``-dict gebruikt alleen Ollama; voor de externe machines heeft hij geen betekenis.
    """
    chain = translation_chain()
    rounds = max(1, max_retries)
    _local.engine = None
    logger.debug(f"Translating text '{value}' from '{from_language}' to '{to_language}' via {chain_label(chain)}...")
    for attempt in range(1, rounds + 1):
        for i, step in enumerate(chain):
            logger.debug(f"Vertalen via {step_label(step)}: '{_short(value)}'")
            try:
                result = _translate_with(step, value, to_language, from_language, context)
            except Exception as e:
                volgende = f"probeer {step_label(chain[i + 1])}" if i + 1 < len(chain) else "geen machine meer over"
                logger.warning(
                    f"Vertalen via {step_label(step)} mislukt voor '{_short(value)}' ({_short(e, 120) or type(e).__name__}); {volgende}."
                )
                continue
            _count(step_label(step))
            return result
        if attempt < rounds:
            logger.warning(
                f"Hele vertaalketen ({chain_label(chain)}) mislukt voor '{_short(value)}' bij poging {attempt}; "
                f"wacht {sleep_between_retries} seconden..."
            )
            time.sleep(sleep_between_retries)
    _count(FAILED)
    if on_fail() == "skip":
        logger.warning(f"Vertalen mislukt; '{_short(value)}' blijft onvertaald en komt bij een volgende run terug.")
        return None
    logger.warning(f"Vertalen mislukt; de brontekst van '{_short(value)}' blijft staan.")
    return value
