---
title: Vertalingen — i18n export met Ollama LLM
description: >-
  Vertaal UML-modellen automatisch via de externe translators-API of via een
  lokaal draaiend LLM (Mistral via Ollama). Behoudt camelCase, PascalCase en
  snake_case identifiers, en respecteert domeintermen als BAG, BRP en GEMMA.
tags:
  - i18n
  - vertaling
  - ollama
  - mistral
  - llm
  - export
keywords:
  - crunch_uml vertalingen
  - i18n export
  - ollama mistral nederlands
  - UML-model vertalen
  - GEMMA terminologie
  - lokale LLM vertaling
---

# Vertalingen

Het `i18n`-export-formaat kan modelvelden (namen, definities, toelichtingen,
GEMMA-tags) automatisch naar een doeltaal vertalen. Er zijn drie backends:

| Backend | Wanneer kiezen |
| --- | --- |
| `translators` (standaard) | Snelle exports zonder extra setup. Gebruikt externe vertaalmachines: standaard eerst Alibaba, dan Google; de volgorde stel je in met de [terugvalketen](#de-terugvalketen). |
| `ollama` | Hogere kwaliteit, offline, context-bewust. Draait een lokaal LLM (Mistral) via Ollama. |
| `pipeline` | Hoogste kwaliteit én reproduceerbaar: gelaagde pijplijn met officiële termbanken (IATE, EuroVoc, eigen LOD) en lokale LLM's met stemmen. Zie [de pijplijn-sectie](#de-deterministische-vertaalpijplijn) hieronder. |

!!! tip "Casing wordt automatisch behouden"
    Een veel-voorkomende valkuil bij automatisch vertalen: `aanvangAanwezigheid`
    wordt door Google als "start attendance" teruggegeven en breekt zo de
    identifier. Crunch_uml herkent het oorspronkelijke casing-patroon en zet
    het resultaat deterministisch terug in camelCase, PascalCase, snake_case
    of kebab-case. `aanvangAanwezigheid` → `startAttendance`.

## Het simpele pad — externe API

```bash
crunch_uml -sch mijn_model export -t i18n \
    -f mijn_model.i18n.json \
    --language en --translate True --from_language nl
```

Geen extra setup nodig. De vertalingen lopen via externe vertaalmachines (standaard Alibaba, dan Google) en zijn
geparalleliseerd (8 worker threads tegelijk) met deduplicatie van identieke
strings — een GGM-grootte model is doorgaans binnen 1-2 minuten klaar.

## De terugvalketen

Een externe vertaalmachine faalt soms: een time-out, een limiet of een tijdelijke storing. Met de terugvalketen
bepaal je welke machines crunch_uml achter elkaar probeert. Faalt de eerste, dan neemt de volgende het over.

```bash
export CRUNCH_UML_TRANSLATE_CHAIN="google,bing,ollama"
```

Of op de opdrachtregel: `--translate_chain google,bing,ollama`.

- Elke naam is een vertaalmachine van de [translators-library](https://github.com/UlionTse/translators):
  `google`, `bing` (Microsoft), `deepl`, `yandex`, `alibaba` enzovoort.
- `ollama` gebruikt het lokale model uit `CRUNCH_UML_OLLAMA_MODEL`. Met `ollama:<model>` kies je een ander model,
  bijvoorbeeld `ollama:mistral-small3.1:24b`. Je kunt ook meerdere modellen achter elkaar zetten.
- Zonder instelling geldt de keten van eerdere versies: `alibaba,google`, en bij `--translate_backend ollama`
  eerst Ollama: `ollama,alibaba,google`.
- De keten geldt voor de backends `translators` en `ollama`, en voor het online vangnet van de `pipeline`.
- Gebruik overal dezelfde taalcode. Kent een machine de taal onder een andere code, dan zet crunch_uml die om:
  Google en Alibaba kennen Noors (Bokmål) alleen als `no`, Microsoft alleen als `nb`; met `--language nb` werkt
  de hele keten.

**Wachttijd.** Een online machine krijgt per verzoek 30 seconden (`CRUNCH_UML_TRANSLATE_TIMEOUT`, of
`--translate_timeout`); een vertaling die in totaal langer dan vier keer die tijd duurt, geldt als mislukt en de
volgende machine neemt het over. Zonder grens kan een verbinding die na een netwerkhapering niets meer terugstuurt
een run urenlang stilleggen. Met `0` wacht crunch_uml onbeperkt, zoals tot en met 0.8.9.

**Als de hele keten faalt**, blijft standaard de brontekst staan (`source`). Een volgende run met
`--update_i18n True` ziet die dan als vertaald. Met `CRUNCH_UML_TRANSLATE_ON_FAIL=skip` (of
`--translate_on_fail skip`) blijft het veld onvertaald: de export zet het niet in het i18n-bestand en een volgende
run probeert het opnieuw.

**In de log** zie je welke machine een tekst vertaalde, welke faalde en welke daarna aan de beurt was:

```text
Translating 19124 unique strings using 8 worker(s) via google -> bing -> ollama...
[   12/19124] (google) Ruiterpad → Equestrian Path
Vertalen via google mislukt voor 'Taludblok' (...); probeer bing.
[   13/19124] (bing) Taludblok → Slope block
Vertaalmachines gebruikt: google 19050, bing 70, ollama 4.
```

## Het lokale pad — Ollama + Mistral

Geen rate-limits, geen netwerkverkeer naar buiten, en betere kwaliteit op
domeinjargon (`objecttype`, `attribuutsoort`, `BAG`, `RSGB`, …).

### 1. Installeer en pull het model

```bash
# Installeer Ollama — zie https://ollama.com
ollama pull mistral-small3.1:24b   # ~14 GB Q4_K_M — aanbevolen default
ollama serve                       # als de daemon nog niet draait
```

### 2. Activeer de backend

```bash
crunch_uml -sch mijn_model export -t i18n \
    -f mijn_model.i18n.json \
    --language en --translate True --from_language nl \
    --translate_backend ollama
```

Of, als environment variable die voor de hele sessie geldt:

```bash
export CRUNCH_UML_TRANSLATE_BACKEND=ollama
crunch_uml -sch mijn_model export -t i18n -f mijn_model.i18n.json \
    --language en --translate True --from_language nl
```

Als Ollama onverhoopt onbereikbaar is (server uit, model niet gepulld), valt
de renderer transparant terug op de externe API. Een ontbrekende Ollama
breekt nooit een bestaande pijplijn.

## Alle knoppen op een rij

Elke instelling kan zowel als CLI-flag als als environment variable. **CLI
heeft voorrang op env-var, env-var op de default.**

| Instelling | CLI-flag | Env-var | Default |
| --- | --- | --- | --- |
| Backend | `--translate_backend {translators,ollama,pipeline}` | `CRUNCH_UML_TRANSLATE_BACKEND` | `translators` |
| Terugvalketen | `--translate_chain LIJST` | `CRUNCH_UML_TRANSLATE_CHAIN` | `alibaba,google` |
| Als de keten faalt | `--translate_on_fail {source,skip}` | `CRUNCH_UML_TRANSLATE_ON_FAIL` | `source` |
| Wachttijd online machine | `--translate_timeout SEC` | `CRUNCH_UML_TRANSLATE_TIMEOUT` | `30` (`0` = onbeperkt) |
| Model | `--ollama_model TAG` | `CRUNCH_UML_OLLAMA_MODEL` | `mistral-small3.1:24b` |
| Server URL | `--ollama_url URL` | `CRUNCH_UML_OLLAMA_URL` | `http://localhost:11434` |
| Timeout | `--ollama_timeout SEC` | `CRUNCH_UML_OLLAMA_TIMEOUT` | `120` |
| Workers | `--translate_workers N` | `CRUNCH_UML_TRANSLATE_WORKERS` | `8` |
| Context-prompt | `--translate_context` | `CRUNCH_UML_TRANSLATE_CONTEXT=1` | uit |

### One-liner met alleen CLI

```bash
crunch_uml -sch mijn_model export -t i18n -f out.json \
    --language en --translate True --from_language nl \
    --translate_backend ollama \
    --ollama_model mistral-small3.1:24b \
    --translate_workers 8 \
    --translate_context
```

## Welk Mistral-model?

Alle drie passen ruim in een Mac met 32 GB+ unified memory; voor een M4 met
128 GB is `mistral-large` ook prima.

| Tag | Grootte | Snelheid op M4 | Wanneer kiezen |
| --- | --- | --- | --- |
| `mistral-small3.1:24b` ⭐ | ~14 GB | 30-40 tok/s | **Default.** Beste balans. |
| `mistral-nemo:12b` | ~7 GB | 50-70 tok/s | Iteratie / dev-loop. Sterk in NL via de Tekken-tokenizer. |
| `mistral-large:123b` | ~70 GB | 10-15 tok/s | Publicatie-kwaliteit. |

Schakelen kost één environment-variable of CLI-flag:

```bash
crunch_uml … --ollama_model mistral-large:123b
```

## Andere modellen: TranslateGemma en denkmodellen

- **Talen bij naam.** De prompt noemt de talen voluit, `from Dutch (nl) to Norwegian Bokmål (nb)`. Met alleen de
  code antwoordden modellen vaak in het Engels.
- **TranslateGemma** (`ollama pull translategemma:27b-it-q8_0`) is getraind op één vaste prompt, zonder
  systeembericht. Bevat de modelnaam `translategemma`, dan krijgt het model die prompt. Een identifier gaat als
  losse woorden naar het model (`aanvangAanwezigheid` als `aanvang aanwezigheid`) en komt in de stijl van de bron
  terug. Het antwoord op een naam wordt opgeschoond: alleen het eerste van meerdere alternatieven, geen punt aan
  het eind.
- **Denkmodellen** (gemma4, qwen3.x) besteden zonder meer hun hele antwoordruimte aan nadenken en geven dan een
  leeg antwoord. crunch_uml zet het nadenken uit (`think: false`); modellen zonder denkstand negeren dat.
- **Een leeg antwoord** telt als mislukt: de volgende machine in de keten neemt het over (tot en met 0.8.9 bleef de
  brontekst staan).

## Casing wordt behouden

Veel velden in een UML-model zijn identifiers, geen prozaregels. De
Ollama-backend instrueert het model expliciet in zijn system prompt én
herstelt achteraf deterministisch met `reconcile_case`.

| Source (NL) | Output (EN) |
| --- | --- |
| `aanvangAanwezigheid` | `startAttendance` |
| `redenWijzigingAdres` | `reasonAddressChange` |
| `Bouwactiviteit` | `ConstructionActivity` |
| `BeschermdeStatus` | `ProtectedStatus` |
| `MigratieIngeschrevenNatuurlijkPersoon` | `MigrationRegisteredNaturalPerson` |
| `datum_opname` | `recording_date` |
| `indicatie_in_onderzoek` | `under_investigation_indication` |
| `gemma-type` | `gemma-type` |
| `BAG`, `BRP`, `RSGB` | ongewijzigd |
| `Het bouwen van een bouwwerk.` | `The construction of a building.` |

Acroniemen als BAG, BRP en RSGB blijven onveranderd door zowel de prompt-
instructies als de ALL_CAPS-detectie in het vangnet.

Het herstel werkt in elk alfabet: `OpenbareActiviteit` wordt in het Duits `ÖffentlicheAktivität` en in het Pools
`Bouwactiviteit` → `DziałalnośćBudowlana`. Tot en met 0.8.9 vielen letters buiten A-Z weg (`FfentlicheAktivitT`).

## Opake tokens zijn beschermd

Bepaalde waarden hebben geen zinvolle vertaling en zorgden voorheen voor
LLM-hallucinatie (b.v. "expand `<memo>`" → fictieve inhoud) of voor
uitgeschreven getallen (Microsoft maakte van de code `04` "Quatre", "Vier"
of "Four"). Ze gaan naar geen enkele vertaalmachine en houden in elke taal
de brontekst, in alle routes (vanaf 0.8.11; daarvoor alleen in de
Ollama-route):

* XML/HTML-achtige enkelvoudige tags: `<memo>`, `<typing>`, `</br>`, `<UML:Class>`
* EA-identifiers: `EAID_…`, `EAPK_…`, `EAID_syn_…`
* URLs: `http://…`, `https://…`, `www.…`
* ISO-datums en -timestamps: `2024-05-13`, `2024-05-13T10:30:00Z`
* Pure leestekens of cijfers: `04`, `2800`, `1.2.3`

Dat geldt ook als het i18n-bestand al een vertaling voor zo'n veld heeft: een
run met `--update_i18n True` zet een uitgeschreven getal terug op de code. In
de log telt zo'n tekst als `ongewijzigd`.

## Context-bewust vertalen

Met `--translate_context` (of `CRUNCH_UML_TRANSLATE_CONTEXT=1`) krijgt het
LLM per call extra hints over wáár de string vandaan komt — bijvoorbeeld
"the 'definitie' field of a classes entry". Dat verbetert consistentie op
ambigue termen (b.v. "code" als attribuutnaam vs. als enum-waarde).

Belangrijke trade-off: met context aan wordt de dedup-sleutel
`(value, section, field)` in plaats van alleen `value`. Identieke strings
in verschillende contexten worden dus apart vertaald — kleinere dedup,
meer API-calls.

## `update_i18n` — bestaande vertalingen hergebruiken

Standaard (`--update_i18n True`) hergebruikt de renderer al-bestaande
vertalingen uit een vorig run i18n-bestand. Alleen ontbrekende velden
worden opnieuw vertaald. Dit werkt voor beide backends.

```bash
# Eerste run: vertaalt alles.
crunch_uml … export -t i18n -f mijn.i18n.json --language en --translate True

# Tweede run: hergebruikt bestaande EN-vertalingen, vertaalt alleen nieuwe
# of gewijzigde velden.
crunch_uml … export -t i18n -f mijn.i18n.json --language en --translate True --update_i18n True
```

## Voortgang volgen in de log

Tijdens het vertalen logt de renderer **elke voltooide vertaling** op
`INFO`-niveau, zodat een lange batch (zeker met de Ollama-backend) live te
volgen is:

```
[ 1/58] bouwjaarTot → buildYearTo
[ 2/58] Bouwstijl → BuildingStyle
[ 3/58] Het bouwen van een bouwwerk. → The construction of a building.
[ 4/58] OorspronkelijkeFunctie → OriginalFunction
...
```

De volgorde is die van voltooiing, niet van starten — bij parallel
draaiende workers verschijnen de regels door elkaar. De teller `[n/total]`
geeft altijd het aantal *afgeronde* vertalingen weer. Run met `-v` of zet
het logniveau op `INFO` (default in `crunch_uml`) om dit te zien.

## Prestaties — wat te verwachten

Op een Mac M4 met `mistral-small3.1:24b`:

* Korte identifier (≤ 5 woorden): ~0.3 s
* Volledige definitie-zin: ~0.5-1 s
* Spotcheck op 19 GGM-strings: 6.6 s totaal, gemiddeld 0.35 s per call
* `test_16_export_i18n.py` (Monumenten + RSGBPlus): 78 s totaal voor de hele
  pipeline inclusief i18n-export, EA-repo update en validaties

Met de externe `translators`-API zijn korte strings doorgaans iets sneller
(~0.1 s netwerklatentie), maar de kwaliteit op identifiers en domeintermen
is duidelijk lager.

## De deterministische vertaalpijplijn

De backend `pipeline` is de aanbevolen route voor autoritatieve,
reproduceerbare vertalingen: officiële terminologie is de basis, de context
uit het bronmodel bepaalt de betekenis, en dezelfde input plus dezelfde
bronnen geeft altijd dezelfde output. Het volledige ontwerp staat in
[het technisch ontwerp](../technisch/vertaalpijplijn.md); dit is de
gebruikershandleiding.

### Configureren

Alles gaat via omgevingsvariabelen (met CLI-flags als override), zoals
altijd bij crunch:

```bash
export CRUNCH_UML_TRANSLATE_BACKEND=pipeline

# Termbanken: kommagescheiden bestanden of directories; volgorde = prioriteit.
# Formaat wordt automatisch herkend (.ttl/.rdf/.jsonld/... via rdflib, .tbx als IATE).
export CRUNCH_UML_TERMBANKS="resources/gemma_begrippen.ttl,resources/lod/,resources/IATE_export.tbx"

# LLM-rollen: 1e = primair werkpaard (definities), 2e = tweede stem op namen.
export CRUNCH_UML_LLM_WORKHORSES="qwen2.5:14b,mistral-small3.1:24b"
export CRUNCH_UML_LLM_HEAVY="qwen2.5:32b"    # escalatiemodel: het grootste dat je hardware trekt

crunch_uml -sch mijn_model export -t i18n -f mijn_model.i18n.json \
    --language en --translate True --from_language nl
```

Modelnamen zijn **prefixen**: `mistral-small` lost op naar de hoogste
lokaal geïnstalleerde tag, zodat een minor modelupgrade (`ollama pull
mistral-small3.2`) geen configuratiewijziging vraagt. De opgeloste tag,
digest en pull-datum staan in het startoverzicht van elke run.

Overige instellingen: `CRUNCH_UML_TERMBANK_MAX_AGE_DAYS` (waarschuw bij
verouderde bronnen), `CRUNCH_UML_OLLAMA_MIN_VERSION`,
`CRUNCH_UML_NMT_MODEL` (optioneel NMT-vangnet, bv.
`Helsinki-NLP/opus-mt-{from}-{to}`; vereist `pip install transformers
sentencepiece torch`), `CRUNCH_UML_TRANSLATE_ALLOW_ONLINE=1` (sta de
online Google/Bing-route toe als laatste vangnet — niet reproduceerbaar,
default uit) en `CRUNCH_UML_TRANSLATE_SEED` (default 42; temperature staat
vast op 0).

### Hoe de pijplijn vertaalt

1. **Het i18n-bestand is het vertaalgeheugen.** Bestaande vertalingen per
   (sectie, GUID, veld) worden hergebruikt en nooit opnieuw vertaald —
   handmatig gereviewde vertalingen winnen dus altijd.
2. **Termbanken leveren kandidaten** voor namen; een eenduidige treffer
   (na deterministische disambiguatie op domein en brondefinitie) wordt
   zonder model genomen, met de concept-URI in het log.
3. **Per modelelement één LLM-call** met naam, definitie en toelichting
   samen, plus een compacte contextkop (model, pakket, klasse) en het
   bindende glossarium. Twee werkpaarden vertalen onafhankelijk; zijn ze
   het over de naam eens dan is het resultaat geaccepteerd, anders beslist
   het zware model. Definities worden deterministisch op
   glossarium-naleving gecontroleerd.
4. **Hiërarchische volgorde**: eerst pakketten, dan klassen/enumeraties,
   dan attributen — elke laag legt zijn naamvertalingen vast in het
   glossarium van de laag eronder, zodat "Bouwactiviteit" overal dezelfde
   vertaling krijgt.

### Preflight: nette degradatie

Vóór het vertalen controleert de pijplijn wat er beschikbaar is en logt een
compact overzicht. Ontbreekt er iets, dan volgt een waarschuwing en draait
de rest gewoon door:

| Situatie | Gedrag |
| --- | --- |
| Ollama onbereikbaar / geen modellen | LLM-laag uit; termbanktreffers vertalen nog steeds |
| Werkpaard niet geïnstalleerd | Waarschuwing met exact `ollama pull`-commando; overige modellen worden gebruikt |
| Eén werkpaard | Stemlaag uit; escalatie alleen op de glossarium-check |
| Zwaar model ontbreekt | Moeilijke gevallen houden het antwoord van het primaire werkpaard |
| Termbank ontbreekt/onleesbaar | Bron overgeslagen, de rest werkt door |
| Geen enkele termbank | Nadrukkelijke waarschuwing: vertalen zonder autoritatieve grounding |
| Bron ouder dan drempel | Waarschuwing met gevonden versie/datum uit de data zelf |

### Termbanken verkrijgen

* **IATE** — TBX-export van [iate.europa.eu/download-iate](https://iate.europa.eu/download-iate).
* **EuroVoc** — SKOS-distributie van [op.europa.eu](https://op.europa.eu/en/web/eu-vocabularies);
  elke RDF-serialisatie werkt.
* **Eigen begrippenkaders** — elk SKOS/RDFS/OWL-bestand (bv. het
  GEMMA-begrippenkader als Turtle) werkt zonder codewijziging; labels,
  definities en domeinen worden generiek uitgelezen.

## Verder lezen

* [Export-commando](export.md) — volledige opties van het `export`-subcommando.
* [Technisch ontwerp vertaalpijplijn](../technisch/vertaalpijplijn.md) — de
  volledige architectuur van de `pipeline`-backend en de genomen besluiten.
* [Renderers technisch](../technisch/componenten/renderers.md) — hoe de
  i18n-renderer intern werkt (deduplicatie, parallel pool, fallback).
