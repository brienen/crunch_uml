# CHANGELOG

## v0.8.12 (2026-12-16)

Links to other linked data travel from the EA model into the Linked Data.

- **Link tags.** A tag named after a predicate (`owl:equivalentClass`, `skos:exactMatch`, `skos:closeMatch`, `skos:broadMatch`, `skos:narrowMatch`, `skos:relatedMatch`, `rdfs:subClassOf`, `rdfs:seeAlso`) on an object type or enumeration, with the IRI of the target as value, becomes a triple on that class or enumeration in the LOD export, in the ontology and in every view (submodel) that contains it. Up to 0.8.11 these tags were dropped on import, because there was no column for them: the GGM's 951 `owl:equivalentClass` tags to IMBOR, GWSW and NEN 3610 never reached the Linked Data.
- **More than one value.** An element may carry the same link tag more than once, one tag per target, as EA holds them. The .qea and EA-XMI parsers collect them in the new column `koppelingen` (a JSON list of `[tag name, IRI]`) instead of letting the last one win. Tag names are matched case-insensitively; a value that is not an http(s) IRI is reported and skipped; a duplicate link counts once; a re-import starts empty for the elements it reads.
- **XMI round trip.** The XMI renderer writes the links back as separate tags, not as a `koppelingen` tag. The EA repository updater does not treat the column as a tag.
- The export logs the number of links per tag (`Koppelingen naar andere linked data: owl:equivalentClass 3, skos:exactMatch 1`). It says nothing about the targets themselves, not even a label.
- `test_61` covers the tag names, the .qea import with repeated, invalid and duplicate tags, the XMI round trip, and the triples in the ontology and the views but not in the shapes.

## v0.8.11 (2026-12-16)

Codes stay codes: a value without letters goes to no translation engine.

- **Numbers are no longer written out.** Up to 0.8.10 only the Ollama route kept values without letters as they were; the route through the translators library sent them along, and Microsoft (`bing`) wrote numbers out. In the GGM about 600 codes of enumeration values per language were translated that way (`04` became `Quatre`, `Vierzehn`, `Four`; `2800` became `To tusen åtte hundre`). `lang.translate` now returns such values unchanged before any engine is tried, for every route: codes and numbers without letters (`04`, `2800`, `1.2.3`), lone tags (`<memo>`), EA identifiers, URLs and dates. The log counts them as `ongewijzigd`.
- **Existing i18n files repair themselves.** The i18n renderer gives such values the source text in every language, also when the i18n file already holds a translation for the field, in both the string flow and the `pipeline` backend. A run with `update_i18n` therefore puts written-out numbers back to the code.
- `ollama_translator.should_preserve_unchanged` is the public name of the check (was `_should_preserve_unchanged`).
- `test_60` covers the values that go to no engine, the values that still do, and the repair in the renderer with and without `update_i18n` and in the `pipeline` backend.

## v0.8.10 (2026-12-16)

Local models translate into the language you ask for, names with accents survive, and a stalled connection no longer stops a run.

- **Language names in the prompts.** The Ollama route and the pipeline named the languages only by code (`nb`, `pl`), and the models often answered in English. The prompts now say `from Dutch (nl) to Norwegian Bokmål (nb)`; `crunch_uml/languages.py` holds the names.
- **TranslateGemma gets its own prompt.** A model whose name contains `translategemma` gets the single fixed prompt it was trained on, without a system message. Identifiers go to it as separate words (`aanvang aanwezigheid`) and come back in the style of the source. In a blind test on the GGM (German, French, Polish, Norwegian) this prompt scored better than the general one.
- **Thinking models answer.** Every call to Ollama sends `think: false`. gemma4 and qwen3.x spent their whole answer budget on thinking and returned an empty answer, so the source text was kept; models without a thinking mode ignore the flag.
- **An empty answer counts as failed.** The Ollama route returned the source text when the model answered with nothing, and it counted as a translation. It now raises `EmptyTranslationError`, so the next engine in the chain takes over or `CRUNCH_UML_TRANSLATE_ON_FAIL` applies.
- **Answers for names are trimmed.** For a name or identifier, only the first line and the first of several alternatives count (`wydarzenie publiczne / aktywność publiczna`), and a closing full stop the source does not have is dropped.
- **`reconcile_case` keeps every letter.** Splitting a translation into words used an ASCII-only pattern, so letters outside A-Z disappeared: `Öffentliche Aktivität` became `FfentlicheAktivitT`. The split now works in every script, normalises to NFC first, and the name comparison of the pipeline (`names_agree`) and the check for texts without letters do the same.
- **Language codes per engine.** Google and Alibaba refuse `nb` and only know Norwegian (Bokmål) as `no`; Microsoft (`bing`) only knows `nb`. The chain converts the code for the engine whose turn it is, so `--language nb` works with every engine.
- **Waiting time for online engines.** The translators library waited without limit, and on 16 December 2026 an i18n run stood still for five hours after a network hiccup. `CRUNCH_UML_TRANSLATE_TIMEOUT` / `--translate_timeout` (default 30 seconds, `0` = no limit) applies to each request; a translation that takes more than four times as long counts as failed and the next engine takes over.
- `test_59` covers the language names, both prompts, `think`, the empty answer, the trimming, `reconcile_case` and `names_agree` with accented letters, the codes per engine, the waiting time and the hard limit.

## v0.8.9 (2026-12-15)

Translation falls back along a chain of engines you choose, and the log says which engine did what.

- **Fallback chain.** `CRUNCH_UML_TRANSLATE_CHAIN` / `--translate_chain` sets the engines that `lang.translate` tries in order, for example `google,bing,ollama`: any engine of the translators library (`google`, `bing` = Microsoft, `deepl`, `yandex`, `alibaba`, ...) or `ollama`, optionally with a model (`ollama:mistral-small3.1:24b`). When one fails the next one takes over; when the whole chain fails a new round follows after the wait, as before. Without the setting nothing changes: `alibaba,google`, with Ollama first for `--translate_backend ollama`. The chain applies to the `translators` and `ollama` backends and to the online safety net of the `pipeline`.
- **What happens when the whole chain fails.** `CRUNCH_UML_TRANSLATE_ON_FAIL=skip` / `--translate_on_fail skip` leaves the field out of the i18n output, so a later run with `update_i18n` tries it again. The default `source` keeps the source text, as before; a later run then treats it as translated.
- **The log names the engine.** Each progress line shows the engine that delivered the translation (`[12/19124] (google) Ruiterpad → Equestrian Path`); a failure names the engine and the one tried next; the start line shows the chain and the end a count per engine.
- The default engine of the translators library is `alibaba`, not Bing as the documentation said.
- Code formatted with black 26.12, which CI installs since its release (formatting only).
- `test_58` covers the chain, the fallback order, Ollama with a model, `skip`, the rounds, the renderer, the online layer of the pipeline, the command line and the log lines.

## v0.8.8 (2026-11-26)

Everything crunch_uml produces says which crunch_uml made it.

- **`crunch_uml --version`.** The command line had no way to show its version. `-V`/`--version` prints `crunch_uml 0.8.8`, followed by the git commit when run from a source checkout; `-h` starts with the version, and the first log line of every `import`, `transform` and `export` names it.
- **The exports carry the version.** Linked Data (`ttl`, `rdf`, `json-ld`) gets `pav:createdWith <https://github.com/brienen/crunch_uml/releases/tag/v0.8.8>` on the `owl:Ontology` that describes the file (the ontology, the shapes file and each view), and Turtle and RDF/XML also a comment line at the top. `xmi` gets an XML comment ahead of the root element (the `exporter` attributes keep naming Enterprise Architect, or EA refuses the file), `xlsx` the document properties, `json` a top-level `_generator` entry that the import skips, `json_schema` a `$comment`, and the text formats a comment on the first line: `ggm_md`, `model_stats_md` and `diff_md` in HTML, `sqla`, `shex` and `profile` with `#`, `uml_mmd` with `%%`. Your own Jinja2 templates can use `{{ generated_by }}`, `{{ crunch_uml_version }}` and `{{ crunch_uml_url }}`. Only the version is written, never a build or a timestamp: the same model exported twice by the same release still gives the same bytes. `csv` and `i18n` are left as they are: CSV has no place for it, and in an i18n file every top-level key is a language.
- **The database knows who wrote it.** `crunch_uml_meta` gets `crunch_version_created` (set when the tables are created) and `crunch_version_last_write` (set by every import and transform), next to the version per import that `crunch_uml_runs` already kept. A database from before 0.8.8 gets no invented creator.
- **An export warns when the schema was imported by another version.** A new crunch_uml exporting from a database filled by an older one still carries what the old import stored, which is how a fix can seem to have no effect; the export now says `Schema 'default' was imported with crunch_uml 0.8.6, this is crunch_uml 0.8.8` and that the model has to be imported again.
- **`shex`, `uml_mmd` and `model_stats_md` work again.** They stopped with `'Attribute' object has no attribute 'datatype'` or `'Enumeratie' object has no attribute 'values'` on any model with attributes or enumerations.
- `test_57` covers the command line, the database, the warning and every export format.

## v0.8.7 (2026-11-24)

Nothing is invented for what the source does not say: a model without the *mogelijk geen waarde* tag gets its `sh:minCount` back.

- **`sh:minCount` was missing for every model without the tag *mogelijk geen waarde*.** The column `mogelijk_geen_waarde` of attributes and relations had the default `Ja`, so anything imported without that tag (any non-MIM model, and a MIM model that leaves the tag empty) counted as *mogelijk geen waarde* and the Linked Data export dropped `sh:minCount` per MIM 6.4.9.18 while still writing `sh:maxCount` and `mim:mogelijkGeenWaarde true` (Monumenten XMI 2.1: 32 attributes with `1..1`, 32 `sh:maxCount`, no `sh:minCount`). The column has no default any more; the export falls back to the MIM default (Nee), so `sh:minCount` is only dropped when the model says Ja. The invented `Ja` also no longer reaches the JSON, Excel and CSV exports or the tags written by `export -t earepo`/`-t eamimrepo`. **Re-import the model**: a database filled by an earlier version still holds the `Ja` and cannot tell it from a real one.
- **A missing relation multiplicity is NULL.** The `xmi`/`eaxmi` parsers stored the text `None` for an association end without `lowerValue`/`upperValue`; it showed up as such in the JSON, Excel and CSV exports.
- **Foreign keys in the SQLAlchemy export.** `export -t sqla` derived `nullable` and `Optional[int]` from the lower bound at the wrong end of the relation, so a key was mandatory or optional by coincidence (Zaak `0..*` → Behandelaar `0..1` gave a mandatory key). The key now follows the end it points to: mandatory when that end has a lower bound of at least 1.
- **`plain_text` keeps the text after a `<br/>`.** Some combinations of Python and BeautifulSoup (Python 3.11.15 with beautifulsoup4 4.12.3) parse `<br/>text` as a `<br>` that contains the text, and the text disappeared with the tag: `regel 1<br>regel 2<br/>regel 3` came out as two lines.
- `Association.isGelimiteerdMeervoudig(dst=False)` looked at the lower instead of the upper bound of the source end.
- `test_56` covers the missing tag on the Monumenten XMI with both parsers, the NULL multiplicity, the upper bound and the foreign keys.

## v0.8.6 (2026-10-29)

Memo tags round-trip correctly between an EA repository and the database.

- **The `qea` parser reads memo texts.** EA stores a memo-typed tagged value as `<memo>` in `Value` with the text in `Notes`; the parser read only `Value`, so every memo text came through as the placeholder and was missing from documentation and Linked Data (GGM v3.0.0: 148 element tags, 1,586 attribute tags such as Toelichting, Regels, Patroon and Waardenverzameling, 160 relation tags). The parser now passes `<memo>#NOTES#text`, the form of the EA-XMI export, so `mim.clean_value` treats both sources alike and the text is kept. The XMI export itself leaves memo texts out, so the `.qea` is the only source that has them.
- **The EA repository updater never writes `#NOTES#` into a repository.** `export -t earepo`/`-t eamimrepo` wrote a database value such as `BRP#NOTES#Description: ...` or `<memo>#NOTES#text` verbatim into the `Value` column; every later XMI export appended the notes again, and the GGM repository ended up with 1,960 tag values carrying the separator and memo texts repeated up to thirteen times. The updater now writes the value before the separator into `Value` and, for a memo, the text (each distinct part once, tag-definition notes dropped) into `Notes`, and compares both columns before deciding that a tag changed (`mim.split_tag_value`). Rewriting the same database twice changes nothing.
- `test_55` covers the round trip on the Monumenten fixture, `test_19` the memo texts of the GGM 2.4.0 repository, `test_48` the split.

## v0.8.5 (2026-10-29)

Cleaner text in the Linked Data and the documentation, after a review of the GGM LOD site.

- **Repeated memo text in EA tag values.** EA appends the text of a memo tag again behind a `#NOTES#` separator every time the profile is synchronised; GGM v3.0.0 has 681 such values, up to thirteen copies of one sentence (`mim:populatie` of Wijk and Buurt). `mim.clean_value` only cut at the first separator, so the LOD carried the repetitions. It now splits at every separator, drops the tag-definition notes (`Description: ...`) and keeps each distinct text once, in order; the Markdown/HTML/DOT renderers apply the same cleaning through `fix_and_format` (13 GGM pages showed raw `#NOTES#` text).
- **HTML in LOD literals.** EA stores notes as HTML; the documentation renderers converted it, the LOD renderers wrote it as is (GGM ontology: 676 `<font>`, 216 `<ul>`/`<li>`, 164 `<b>`/`<i>`, 114 entities such as `&#233;`). Every language-tagged literal now goes through `mim.plain_text`: formatting tags disappear, entities become characters, `<br>` and block elements become line breaks, list items become `- ` lines (numbered for `<ol>`). Only text with a known HTML tag or entity is touched, so a name such as `bijstandsnorm 1 pnr < 21 jr` stays as it is.
- **Unusable cardinalities are named.** An association whose multiplicity cannot be read (EA: `1..` without upper bound; GGM: 13 relations, among them *Woonplaats ligt in Gemeente*) got no `mim:kardinaliteit` and only a count in the log. The export summary now lists them by name, source and target, so they can be corrected in the model.

## v0.8.4 (2026-10-29)

A model is now a package with at least one class *or enumeration*, and the Linked Data export is byte-for-byte reproducible.

- **Packages holding only enumerations are models.** `getModels()` selected packages by their classes, so a package with only enumerations (the GGM has three `Enumeratiesoort` packages next to the RSGB, RGBZ and IMBOR models and five `Datatypes` packages) was neither documented nor given a place in the Linked Data: its enumerations got the catch-all IRI `{namespace}enumeraties/{name}` instead of `kern/rsgbplus/rsgb/enumeratiesoort/boolean`, and the Markdown renderers wrote no page for it. Until 0.8.3 the copy transformer hid this by copying those enumerations into every model that used them. Every renderer that works per model (`jinja2`, `ggm_md`, `html`, `dot`, `model_overview_md`, `openapi`, `ttl`/`rdf`/`json-ld`, SQLAlchemy) now includes such packages; in the LOD they become an `owl:Ontology` in the package hierarchy like any other model.
- **Same-named packages no longer overwrite each other's documentation.** The per-model Markdown, HTML and DOT renderers wrote `{output}_{package name}` and the last package of a name won. A name that occurs more than once now gets the parent package appended, `Datatypes (Reden aanvraag)`, and a further level when needed (`Datatypes (Inkomen > Reden aanvraag)`); a unique name stays as it was, so existing file names do not change. Templates receive the name as `model_name`.
- **Deterministic SHACL output.** The property shapes, `sh:in` lists and measurement-unit nodes were blank nodes with a random label; rdflib sorts the objects of a predicate on that label, so the order of the property shapes in the shapes file changed with every export (GGM: over 28,000 moved lines per run, with nothing changed). Blank nodes now carry a label derived from shape and path (`mim.bnode`), so two exports of the same model give identical files. `test_52` checks this, and `test_54` the file names of same-named packages.

## v0.8.3 (2026-10-29)

The copy transformer (`transform -ttp copy`) now yields the same copy on every run.

- **Copies keep the id of their source.** Every attribute whose enumeration lay outside the package of its own class got a fresh copy of that enumeration, with all its values, under a random uuid4 id, on every run, also when the enumeration lay inside the copied package tree and came along anyway. GGM v3.0.0 has 2 `Boolean` enumerations; its copy had 21, and 210 enumerations and 1,905 values carried a new id per run, so every documentation, LOD and `diff` run differed from the previous one on ids alone (73 of 135 LOD views, 75 of 76 enumerations in the diff). Now an enumeration inside the copied package comes along with the tree under its own id and is simply referenced; one outside it is copied exactly once, under the source id, and attributes and diagrams share that copy (as the diagram copy already did). The only ids the transformer still mints are those of attributes materialized from a superclass with `--materialize_generalizations`, since the superclass keeps its own attribute in the same schema: `EAID_inherited_` plus a hash of source attribute and subclass (`ea_ids.materialized_attribute_id`), the same on every run. `test_53` checks that two runs give identical copies, with and without materialization.

## v0.8.2 (2026-10-29)

Three gaps in the `qea` parser, found by comparing the GGM v3.0.0 read as `.qea` with the same model read as EA-XMI (preparation for the GGM pipeline's switch to the `.qea`):

- **Type name of every attribute.** `primitive` (the type name, `t_attribute.Type`) is now always filled, also when the classifier is known and `type_class_id`/`enumeration_id` is set. Before, an attribute typed through its classifier had no type name at all, so a consumer whose scope does not contain the type class — the GGM copies the model to its root package, which leaves the MIM11, GGM Datatypes and GML3 datatype classes behind — saw no type: 3,623 of 4,542 GGM attributes had an empty type column in the generated documentation and were missing from the Linked Data (846 instead of 4,303 `mim:Attribuutsoort`). EA-XMI always carried the type name; both formats now agree.
- **Codes of enumeration values.** The code of an enumeration value lives in `t_attribute.Style` (EA-XMI exports it as `<style value="...">`, which the `eaxmi` parser already read into `alias`); the `qea` parser now reads it too, so `skos:notation`/`mim:code` no longer disappear in a `.qea`-based LOD export (GGM: 780 codes).
- **Role names of associations.** `t_connector.SourceRole`/`DestRole` are now read into `src_role`/`dst_role`, as the `eaxmi` parser does from `<source>/<target><role>`; nameless associations get their role-based IRI and label again (GGM: 43 roles).

`test_40` (cross-format parity) checks all three on the InkomenMIM and GGM 2.4.0 fixture pairs.

## v0.8.1 (2026-10-29)

The Linked Data export can now be split into an RDFS/OWL ontology and a separate SHACL file, and can write one view (submodel) per EA diagram as a subgraph of the ontology, for publication as named graphs. Built for the GGM v3.0.0 LOD pipeline, where the views replace a hand-maintained generator.

- **Separate SHACL shapes.** New export option `--lod_shapes_file` for the `ttl`/`rdf`/`json-ld` renderers: the SHACL layer — the NodeShapes under `{namespace}shapes/`, the PropertyShapes (blank nodes) with their `sh:in` lists, every `sh:` predicate and the `a sh:NodeShape` typing of structured and custom primitive datatypes — goes to that file, the output file keeps only the RDFS/OWL ontology with the MIM metadata. The shapes file is an `owl:Ontology` at `{namespace}shapes/` that `owl:imports` the ontology; the ontology points to it with `rdfs:seeAlso`. Both files together are triple for triple the unsplit export. `tools/validate_mim_lod.py` accepts several files, so ontology and shapes validate together.
- **Views per diagram.** New export option `--lod_views_dir` writes, for every diagram, a subgraph of the ontology with the same IRIs and without SHACL: the classes and enumerations on the diagram with everything the ontology says about them, all their attributes and values, the associations with both ends on the diagram and the generalizations between diagram classes (connectors hidden on the diagram and `rdfs:subClassOf` to classes outside it are left out; references such as `rdfs:range` to elements outside the diagram stay). Files follow the EA package tree, `{dir}/{domain}/{model}/{diagram}.{ext}` (`kern/bag/onderzoek`): root package, a package named like the root (EA's model node) and the package *Diagram* give no segment. The graph IRI is `{namespace}[{version}/]{path}` — with `--lod_version` the views sit under the `owl:versionIRI` and never collide with term IRIs — and is written as a `# graph: <...>` first line in Turtle. Each view describes itself as `owl:Ontology` with label, the diagram's EA GUID (`dcterms:identifier`), `dcterms:isPartOf` the information model and `owl:versionInfo`. `--lod_views_exclude` (name patterns of diagrams and of the packages above them, default `Diagrammen intern gebruik,Tekenwijze,View*`) leaves diagrams out; diagrams without ontology content are skipped and same-named diagrams in one package are reported. The three LOD renderers now share one `writeToFile` driven by `rdf_format`/`extension`, and write UTF-8 explicitly.
- **LOD fixes found by comparing the views with the GGM's previous generator.** (1) An attribute typed through its EA classifier to a DataType element named after a primitive datatype — the MIM11 primitives `CharacterString`, `Date`, `Integer`, `Boolean`, `DateTime`, `Decimal`, datatypes such as `Bedrag` and `GUID`, GML geometries such as `GM_Point`/`GM_Surface` — became an `owl:ObjectProperty` with a structured datatype as range (the `.qea` parser carries the classifier; GGM v3.0.0: 3,515 of 4,542 attributes), so the LOD browser listed them as relations; the XSD/GeoSPARQL mapping now wins and they are `owl:DatatypeProperty`. (2) Enumeration values sharing a slug (`A`, `A+`, `A++` of an energy label) collapsed into one IRI; they now get a sequence number (`a`, `a-2`, `a-3`) with a warning, consistently in the ontology, the `sh:in` lists and the views. (3) Leading and trailing whitespace of names and definitions no longer ends up in the literals (EA keeps `woonplaats ingetrokken ` with a space). (4) Technical EA elements are skipped on their EA object type (`object_type`: `boundary`, `proxyconnector`, `text`) when the source gives it, so a class the modeller gave no stereotype (GGM: Aantal, Rol, Belangtype, Gebruikerrol, Historische Rol) stays a class; without an object type the stereotype rule still applies. Views: a connector hidden on the diagram in EA now counts (the view follows the elements, not the drawing), and the enumerations that type an attribute of a diagram class are included with their values even when not drawn.
- **IRIs follow the package tree (LOD).** The namespace of a model is now the base URI plus the full package path, not just the model name: `{base}kern/bag/pand` for *99 Kern › Model BAG › Pand*, `{base}veiligheid-en-vergunningen/vth/producttype`; every intermediate package is a `mim:Domein` at `{base}{path}/` (`kern/`) instead of under a flat `domein/` namespace, the root package stays the base URI, a package named like the root (EA's model node) and the package *Diagram* give no segment, a package named like its classless parent (`BAG › Model BAG`, also chained) merges into that parent (one segment `bag/`), and same-named packages only need a sequence number when they are siblings. Term IRIs and the view paths now share one segment scheme. Ordering numbers that sort packages in EA are dropped from model and domain segments (`99 Kern` → `domein/kern`, `3 Economie` → `economie/` instead of `3-economie/`). `owl:versionIRI` keeps the version as given (`{namespace}v3.0.0/` instead of `v3-0-0/`), so views and version IRI share one segment. The root package no longer takes part in the uniqueness of domain slugs: a package with the same name as the root (the GGM's *Delfts Gemeentelijk Gegevensmodel* under EA's model node of that name) got `domein/delfts-gemeentelijk-gegevensmodel-delfts-gemeentelijk-gegevensmodel`, now `domein/delfts-gemeentelijk-gegevensmodel`.

## v0.8.0 (2026-10-23)

The Linked Data export (`ttl`/`rdf`/`json-ld`) was audited against GGM v3.0.0 and rebuilt in two layers: stable, collision-free IRIs with generalizations in the right direction, and the normative MIM 1.2 transformation (metaclasses, metadata, cardinalities, language tags) on top, with a SHACL validation tool. Existing LOD IRIs change for models with spaces in their names and for colliding properties.

- **LOD renderer fixes (GGM v3.0.0 audit).** The `ttl`/`rdf`/`json-ld` renderers now write generalizations in the right direction (`sub rdfs:subClassOf super`; previously every superclass got `X rdfs:subClassOf X` and all real generalizations were lost), slugify the model segment of every IRI (`kern-rgbz/` instead of `kern%20rgbz/`) and keep the path of the base namespace, strip only the standalone word `Model` from a model package name (the package `Model` no longer produces IRIs without a model segment), and give every attribute and association a unique, deterministic IRI within its class: same-named associations get the target class as suffix (`project/heeft-projectlocatie`), nameless ones become `{role or relatie}-{target}`, same-named attributes get their datatype or target as suffix — each property keeps exactly one `rdfs:range` and its own `dcterms:identifier`. Classes without a stereotype are skipped (datatype classes stay), technical EA packages are excluded by name via the new export option `-xpn/--output_exclude_package_names` (fnmatch patterns, applied with their subpackages; LOD default `Diagram,Diagrammen intern gebruik,Tekenwijze,View*`, `""` disables), model and domain packages sharing a name get the parent package as namespace prefix with a warning, and empty or non-EA identifiers are reported. Note: these changes alter existing LOD IRIs for models with spaces in their names and for colliding properties.
- **MIM 1.2 layer in the LOD export.** The `ttl`/`rdf`/`json-ld` renderers now follow the normative transformation of MIM 1.2 (annex 6.4, *Transformatie MIM – RDFS/OWL/SHACL*): every resource carries the MIM metaclass next to its OWL/SHACL typing (`a owl:Class, mim:Objecttype`; `mim:Attribuutsoort`, `mim:Relatiesoort`, `mim:Gegevensgroep`/`mim:Gegevensgroeptype` for package *Groepattribuutsoort*, `mim:GestructureerdDatatype` for datatype classes — a `sh:NodeShape` without `owl:Class`, with `mim:DataElement` attributes and `sh:node` references — `mim:Relatieklasse` as `rdfs:subClassOf rdf:Statement`, `mim:Referentielijst`/`mim:Codelijst`, `mim:Enumeratie` with `mim:Enumeratiewaarde` values whose code becomes `skos:notation`) and the MIM metadata from the EA tags (`mim:herkomst`, `mim:herkomstDefinitie`, `mim:datumOpname` as `xsd:date`, `mim:toelichting`, `mim:alias`, `mim:begrip`/`dct:subject`, `mim:populatie`, `mim:kwaliteit`, `mim:authentiek`, `mim:lengte` with `sh:minLength`/`sh:maxLength`, `mim:patroon`, `mim:formeelPatroon` with `sh:pattern`, the history indications, `mim:indicatieClassificerend`, `mim:mogelijkGeenWaarde`, `mim:eenheid`, value ranges as `sh:minInclusive` etc.). EA tag values are cleaned of the `#NOTES#` tag-definition notes and `<memo>` placeholders. Cardinalities now come from the model: the new `Attribute.mult_start`/`mult_end` columns (read by the `eaxmi`, `xmi` and `qea` parsers, written back by the `xmi` renderer) and the association multiplicities become `mim:kardinaliteit` plus `sh:minCount`/`sh:maxCount` per MIM 6.4.9.15 (`sh:minCount` is dropped when *mogelijk geen waarde* is Ja, 6.4.9.18) instead of the fixed 0/1; relations are also `sh:property` of the source class NodeShape. The root package becomes `owl:Ontology` + `mim:Informatiemodel` on the base URI with `mim:mimversie "1.2"`, `mim:informatiemodeltype`, `mim:relatiemodelleringstype`, `owl:versionInfo`/`owl:versionIRI` and `dcterms:title/modified/publisher/license` from the new export options `--lod_version`, `--lod_title`, `--lod_publisher`, `--lod_license`, `--lod_informatiedomein` and `--lod_informatiemodeltype`; all other packages are `owl:Ontology` + `mim:Domein` (the self-declared `Domein` class is gone), with `owl:imports` from parent to child. Labels, definitions and explanations carry the language tag from `--lod_language` (default `nl`; `""` for plain literals). Nothing is invented: only MIM defaults (indications `false`, cardinality `1..1`, `mim:unidirectioneel true`, `mim:aggregatietype mim:Geen`) are written, and the renderer logs which mandatory MIM metadata the source lacks. New `tools/validate_mim_lod.py` validates an export against the vendored `test/data/mim/mim-shapes.ttl` with pyshacl (new dev dependency) and summarises the findings per shape, path and constraint. `Database` now clears its session on `-db_create`, so a re-import in the same process after an export no longer fails with "expected to update 1 row(s); 0 were matched".
- **Dependencies.** SQLAlchemy is pinned to the 2.0 series (`>=2.0.20,<2.1`): 2.1 (released 2026-09-24) passes the test suite but changes the column typing so that mypy rejects the existing `Package.id.in_()` filters; moving to 2.1 is a separate task. `pyshacl` is now also part of the `dev` extra, so `pip install '.[dev]'` runs the SHACL validation tests.

## v0.7.0 (2026-09-19)

Both EA parsers now yield the same rows for the same model, the engine is safe on untrusted input, and two new commands turn a model file into a row artifact. Driven by the Semantic Toolkit's self-service import (M4.1, import study 2026-09-17).

**Parsers stop losing content silently**

- **qea: package stereotypes, metadata and tags.** Stereotype, author, status, alias and phase of a package live on its companion `t_object` row (same `ea_guid`), which phase 1 never read; package tagged values were filtered out too. A GGM read via `.qea` had 0 «Domein» packages (via EA-XMI: 60).
- **qea: aggregations.** `Connector_Type = 'Aggregation'` is imported as an association, including its tagged values (GGM 2.4.0: 1,019 -> 1,106 associations; InkomenMIM: 10 -> 70). The completeness test `test_19` no longer encodes the loss as expected. Also read: `Phase` of classes and enumerations, and DataType classifiers of attributes (`type_class_id`).
- **eaxmi: members without an id.** EA exports attributes and enumeration values whose `ea_guid` is NULL with `xmi:id=""`; they were stored under the empty primary key and collapsed into one row without a warning (InkomenMIM: 85 instead of 444 attributes). Both parsers now mint the same deterministic id, `EAID_syn_` + `sha1(owner id|name|duplicate index)`, and log one WARNING per import with the number of minted ids (each id itself at DEBUG, so a model with hundreds of them does not bury every other warning). This replaces the qea-only `EAID_attr_<row id>` (the QEA row number differs from the XMI `ea_localid`, so it never matched across formats).
- **eaxmi: enumeration values without `IsLiteral=1`** are exported as `ownedAttribute` of type `uml:Property`; they are now enumeration literals (InkomenMIM: 0 -> 458).
- **Doubled-brace GUIDs.** An element whose GUID is `{{...}}` got `EAID_X` via qea and `EAID_{X}` via eaxmi (115 enumerations in the GGM). Every braced id and reference is normalized to `EAID_X`.
- **Deterministic placeholders.** `<Orphan Class>` placeholders get a hash of their association and member end instead of a uuid4: two parses of one file give identical rows, and re-importing into the same schema no longer adds placeholders.
- **eaxmi** also reads roles, documentation and tags of aggregation connectors from the EA extension.
- **qea: associations to and from an enumeration** (GGM 2.5.1: 3, GGM 2.4.0: 19, RSGBPlus: 1). Both ends of an association or generalization must exist in `classes` (`fk_src_class`/`fk_dst_class`), but such an end is an `enumerations` row. SQLite stores the dangling reference without complaint, so `pack` worked; **Postgres enforces the key and rejected the whole `import -t qea` of the GGM** (it failed on 0.6.0 as well, earlier, on the package parent key). The end now gets a placeholder class `<Orphan Class>` with the enumeration's id and no package, one per enumeration, with a WARNING per connector: the rule the eaxmi parser already applied to an association end whose type is not a class, so both formats yield the same rows. The enumeration itself is unchanged; its tagged values and the attributes typed by it are routed by object type, never through the placeholder with the same id. Effect on `pack` of the GGM 2.5.1 `.qea`: `classes` 1,011 -> 1,014, every other table identical. Generalizations get the same guard in the qea parser (no model at hand has one); the eaxmi parser still stores a generalization to an element outside the export without a placeholder (InkomenMIM.xml has one), which Postgres would reject.

**Element kind of every class row.** `classes` gains one nullable column, `object_type`: the kind of EA element the row came from, lowercase — `t_object.Object_Type` in a QEA, the `xmi:type` of the EA extension element in an EA-XMI (the `uml:Model` tree exports a Boundary, ProxyConnector or Text as a plain `uml:Class`, and the eaxmi parser reads them as classes: GGM 2.5.1 has 13 Boundary, 8 ProxyConnector and 1 Text). Values: `class`, `datatype`, `boundary`, `proxyconnector`, `text`, …; the placeholder class for an association end on an enumeration says `enumeration` in both formats; a placeholder for an end the export does not hold stays NULL. It is information for the consumer (the Semantic Toolkit skips non-class kinds on it), not a filter: which rows land in `classes` is unchanged, so the qea parser — which reads only Class/DataType/Enumeration — still yields no such rows. Rides on the additive migration, `DATAMODEL_VERSION` stays 1; `pack` writes it like every other column. The xmi renderer writes it back the way EA exports it — `uml:Class` in the model tree, the kind as the extension element's `xmi:type` (`EA_QUIRKS.md`) — so it survives the round-trip. The MiniM4 fixture gains a ProxyConnector next to its Boundary.

**Diagram settings.** `diagrams` gains five nullable columns: `diagram_type`, `hide_attributes`, `hide_operations` (canonical, from `HideAtts`/`HideOps`) and the raw settings strings `ea_style` (QEA `PDATA` / XMI `style1`) and `ea_style_ex` (`StyleEx` / `style2`). Both parsers fill them and the xmi renderer writes them back. They ride on the additive migration; `DATAMODEL_VERSION` stays 1. Per-element overrides (`AttPub=0;...`) stay where they were, in the junction-table `ea_style`.

**Hardening for untrusted input**

- `translators` is imported lazily: its import contacts the network, so `crunch_uml -h` (and every command) failed offline without `translators_default_region`.
- One hardened lxml configuration (`crunch_uml.xmlsafe`): no entity expansion, no network, no DTD loading, bounded trees. EA-XMI with a DOCTYPE is refused. **Behaviour change:** malformed XML now fails instead of being silently recovered (all fixtures parse cleanly without recovery). Termbank TBX reading uses the same options.
- **The DOCTYPE refusal is decided on the bytes, before libxml2 sees them** (`xmlsafe.scan_prolog`): a walk over the prolog — byte-order mark, whitespace, processing instructions, comments — that stops at the root element. It replaces a regular expression over the first 64 KiB, which missed a declaration behind a longer leading comment; the parsed tree was then the only net left, and that net has a hole: libxml2 refuses a DOCTYPE whose internal subset holds a recursive entity with an `XMLSyntaxError` of its own ("Detected an entity reference loop"), so the tree to inspect never exists and the file came back as malformed XML instead of forbidden XML. Which of the two you got depended on the libxml2 build — measured on 2.13.8 (lxml 5.4.0) and 2.14.6 (lxml 6.1.3) — and consumers turn `xml_forbidden` and `xml_malformed` into different messages. A DTD construct that libxml2 still refuses first is now translated back to `XMLForbiddenError`. The walk also stops crying wolf: the text `<!DOCTYPE` inside a comment or a CDATA section of the document is content, not a declaration. No measurable cost (GGM 2.5.1 XMI parse: 0.29 s before and after, minimum of 3).
- chardet reads at most 64 KiB (a declaration without `encoding` made one GGM parse 5.5x slower).
- `.qea` files are opened read-only and immutable (no journal/WAL/SHM side files, no locks).
- The "table started empty" insert fast path is decided per schema instead of per table, so a second schema in a shared database is as fast as the first (0.6.0: merge path, 1.5-2.2x slower).

**New commands**

- `crunch_uml detect -f <file>` classifies a file by content (at most 64 KiB from the head, plus 64 KiB from the tail of an XML file; an XML prolog that has not ended within that head is followed, and nothing else, up to 1 MiB, so a DOCTYPE behind a very long comment is still seen) and prints one JSON line: `verdict`, `format` (`eaxmi`, `qea`, `artifact`, `unknown`), `accepted`, `code`. Accepted: EA-XMI 2.1 from Enterprise Architect with an extension block; a QEA with the ten `t_*` tables, rollback journal, no views or triggers; a row artifact. Refusal codes: `file_type_unknown`, `xmi_not_ea`, `xml_malformed`, `xml_forbidden`, `qea_unreadable`. Standard library only.
- `crunch_uml pack -f <file> [-t eaxmi|qea] -o <out.cua.gz>` runs detect, parses into a fresh temporary SQLite and writes a row artifact with a standard-library-only streaming writer: gzip JSON with a header (`format` `semtk-crunch-artifact`, `format_version` 1, `datamodel_version`, `producer`, `source` without the file name, `capabilities`, `run`) and every model table with rows sorted by primary key. One JSON line on stdout; exit 0, or 2 with a code (also `model_empty` for a model without classes), or 1 with `parse_failed`.

**Version metadata.** `crunch_uml/_version.py` is the single source (`crunch_uml.__version__`); `setup.py` reads it and the import-run marker reports it (it used `importlib.metadata`, which in an editable install kept saying 0.4.11).

**Tests and fixtures.** Cross-format parity on MonumentenMIM (`test_18`: package stereotypes, diagram settings), InkomenMIM (444 attributes, 458 values, identical synthetic ids, 70 associations) and GGM 2.4.0 (slow: 60 «Domein» in both formats, 1,106 associations via qea, identical enumeration ids, identical diagram settings); these fail on 0.6.0. New `MiniM4.qea`/`MiniM4.xml` fixture pair (< 35 KB each, generated by `tools/make_mini_m4_fixture.py`) with every quirk above, including associations to and from an enumeration and a Boundary plus a ProxyConnector on a diagram; `object_type` is pinned per format on the fixture, in the `pack` artifact, and (slow) on GGM 2.5.1 in both formats. Every QEA fixture import is checked with `PRAGMA foreign_key_check` (`test_46`), and a slow test imports the GGM 2.5.1 `.qea` into Postgres (`CRUNCH_UML_TEST_POSTGRES_URL`, default the local semantic-toolkit staging database; skipped when unreachable; its rows are removed afterwards). `detect` is tested against the 51-fixture golden list of the import study, `pack` row for row against a normal import.

**Measured** (GGM 2.5.1, Apple M4 Max, fresh SQLite, minimum of 3 runs interleaved with 0.6.0): EA-XMI 6.25 s with 946-972 MiB peak RSS (0.6.0: 6.20 s, 962-974 MiB); a second schema in the same SQLite 6.26 s (0.6.0: 9.27 s); QEA 2.62 s with 257-262 MiB (0.6.0: 2.57 s, 270-279 MiB). `pack`: XMI 6.7 s, artifact 1.2 MB (6.4 MB unpacked); QEA 3.0 s, 1.1 MB (5.7 MB).

**Known, not in this release:** datamodel v2 (generic tags table, attribute upper bound, aggregation kind), `uml:AssociationClass`, `#NOTES#` in XMI tagged values, role names from QEA, filtering EA Boundary/ProxyConnector/Text elements that the eaxmi parser still reads as classes (they now carry their kind in `object_type`; the qea parser never imported them, so the two formats still differ in these rows), association-end pseudo-attributes (`EAID_src*`/`EAID_dst*`) from eaxmi, enriching GUID-less members from the XMI extension (it has no `xmi:idref` for them).

## v0.6.0 (2026-08-03)

- **Faster EA-XMI import** (GGM 2.4.0 XMI: ~48 s -> ~6 s). The encoding is only detected with chardet when the XML declaration names none; attribute type references are indexed once instead of searched per element; `save()` skips the primary-key lookup of `merge()` for rows in a table that started empty.
- **Re-importing a model with diagrams** into a database that already holds it no longer fails on the diagrams primary key: diagrams are saved as insert-or-update, together with their members.
- **CSV:** empty tables stay readable on export and import.

## v0.5.1 (2026-07-15)

- **Import-run markers for shared databases.** Every `import` invocation records a row in a new `crunch_uml_runs` table (outside the ORM model, like `crunch_uml_meta`, so it never leaks into exports): `run_id`, `schema_id`, `started_at`, `crunch_version`, `datamodel_version`, and a `completed_at` that is stamped as the FINAL step after the import committed. A row with `completed_at` NULL marks an in-progress or aborted (torn) run — external readers of a shared crunch database (e.g. an import API) should only consume schemas whose latest run is completed. The markers use their own connection, so they survive a session rollback as evidence, and a database recreate clears them (the data they vouched for is gone).
- **Safe datamodel-version handling for shared databases.** New global flag `-on_version_mismatch {auto,fail,recreate}` controls what happens when a database was written with an incompatible datamodel version. `recreate` keeps the historical behaviour (drop and rebuild, all data discarded); `fail` stops with a clear error without touching the database; the default `auto` recreates only the local default database and fails on any explicitly provided `-db_url` — a mismatched crunch_uml version can no longer accidentally wipe a shared (staging) database.
- **PostgreSQL extra.** `pip install 'crunch_uml[postgres]'` installs the psycopg2 driver for `-db_url postgresql://...` staging workflows; documented in the import manual (NL/EN) together with the run-marker/version-policy contract.

## v0.5.0 (2026-07-14)

- **Datamodel version marker in the database.** Every crunch_uml database now stores a datamodel version in a `crunch_uml_meta` table (kept outside the ORM model so it never leaks into exports). On connect, a database with the same version — or one predating the marker — is migrated additively (missing tables/nullable columns are added, data kept); a database with a different version is incompatible and is recreated from scratch with a clear warning, after which models must be re-imported. The version is only bumped for schema changes the additive migration cannot handle.
- **All formats carry diagram geometry (phase 4).** The generic formats round-trip the four diagram junction tables including the geometry columns: `json`, `xlsx` and `csv` (one file/sheet per junction table); files written before these columns existed keep importing. The `i18n` format deliberately skips the junction tables (no `id` column, nothing translatable). The `earepo`/`eamimrepo` updaters now write diagram layout back to `t_diagramobjects` and `t_diagramlinks` — existing rows are updated, elements newly on a diagram are inserted, and membership that disappeared from the model is deleted, with the same coordinate conversions as the qea parser reversed; rows for element types crunch_uml does not manage (Notes, packages) and for elements unknown to the schema are left alone. A coverage matrix (parser/renderer × membership × geometry) was added to `docs/technisch/datamodel.md`. Version bumped to 0.5.0.
- **New XMI renderer (phase 3).** The new `xmi` renderer writes the complete schema as XMI 2.1 with an Enterprise Architect extension section — the mirror image of what the `eaxmi` parser reads: the strict `uml:Model` tree (packages, classes with attributes, enumerations with literals, associations with ends/cardinalities/roles, generalizations) plus the EA extension with documentation, project metadata, tagged values, connector roles and the diagrams including geometry (node rectangles regenerated with EA's positive-Top/Bottom convention, edge paths reassembled with the y-sign flip, `Hidden` folded back into the style string). The acceptance round-trip `parse → render → parse` yields a semantically identical schema — same entities, same diagram membership, byte-identical geometry — starting from `GGM_Monumenten_EA2.1.xml` (eaxmi), `Monumenten.qea` (qea), `Model Schuldhulpverlening.xml` (eaxmi) and `InkomenMIM.qea` (qea, with datatypes and named/stereotyped generalizations). Generalization connectors are written to (and now also read from) the EA extension so their name/definition/stereotype survive; association stereotypes travel as a tagged value; classes without a (known) package are placed in the first root package instead of being dropped; XML-incompatible control characters are stripped with a warning. EA-specific deviations are documented in `crunch_uml/renderers/EA_QUIRKS.md`; a manual import check in Sparx EA is still pending. The `eaxmi` parser now also reads extension data for `uml:DataType` elements, and the `qea` parser normalizes Windows line endings in Notes/tagged values to LF — the XML spec forces that normalization on attribute values, so both parsers now yield byte-identical text for the same model.
- **Parsers read diagram geometry (phase 2).** The `eaxmi` parser now parses the `geometry` attribute of diagram elements: node positions/sizes from `Left/Top/Right/Bottom`, `seqno` as z-order, edge waypoints from `Path=` (with the EA y-sign flip), the `Hidden` flag from the style string, and the raw EA style/geometry strings losslessly. The `qea` parser gains a new phase that reads `t_diagram`, `t_diagramobjects` and `t_diagramlinks`, adding the previously missing diagram membership for `.qea` imports plus the same canonical geometry (RectTop/RectBottom are negative in the QEA database). Both parsers normalize to one canonical database form, verified by a cross-check test: the same model imported through `eaxmi` and `qea` yields identical geometry rows. Duplicate occurrences of one element on one diagram (rare, allowed by EA) are logged and the first instance wins; Notes, constraints and other unsupported element types are skipped as before. The new `crunch_uml.ea_geometry` module holds all conversions.
- **Diagram geometry in the data model (phase 1).** The four diagram junction tables now carry layout information alongside membership: node-like members (`diagram_class`, `diagram_enumeration`) get nullable `x`, `y`, `width`, `height`, `z_order` and `ea_style` columns; edge-like members (`diagram_association`, `diagram_generalization`) get nullable `waypoints` (JSON), `hidden`, `ea_geometry` and `ea_style` columns. Coordinates are stored in a canonical system (origin top-left, y downwards, all positive); parsers/renderers convert at the edge. `Diagram.get_copy()` now copies the geometry along and also copies association/generalization membership, which was previously omitted; membership is only copied for relations that actually end up in the copy (mirroring the conditions of `Class.get_copy`, evaluated against the owning class's own root scope), so no dangling rows are created. `Package` additionally gains the `get_associations_inscope`/`get_generalizations_inscope` helpers that `Diagram.get_instances` referenced but that never existed. Existing database files from older versions are migrated on connect with a lightweight additive step (missing tables and nullable columns are added, nothing is dropped), and the pandas-based parsers now normalize NaN from empty spreadsheet cells to NULL so typed columns accept them.

## v1.9.1 (2023-05-08)

- Fixes a replacement typo in setup.py for `package_data`
- Bumps all dependencies

## v1.9.0 (2022-11-02)

- Removes the `coveralls` dev dependency and instead updates `pytest-cov` to v4 which now supports `lcov` generation

## v1.8.0 (2022-05-15)

- Overhaul the build process (uses the `build` package instead of the legacy `python setup.py` command)
- Simplifies the GitHub release workflow by using the new Makefile build targets
- Ignores the test directory in the build
- Pins all development dependencies

## v1.7.1 (2022-02-10)

- Update Makefile install target to not symlink to the home directory
- Update Black to use the `preview` flag
- Bump dev dependencies

## v1.7.0 (2021-11-29)

- Adds `mypy` and type hinting via `py.typed`
- Simplifies template module (removes unused class)
- Adds missing `__all__` variable to `__init__.py`
- Simplifies the lint step of the build by only running checks once (previously some checks were getting run twice)
- Tests against Python `3.10`

## v1.6.0 (2021-10-08)

- Adds `Black` and `iSort` as dev dependencies
- Adds a `pyproject.toml` file to configure Python tools
- Completely refactors the `Makefile` to include new tools and better ways of invoking previous ones
- Removes `.github/FUNDING.yml` file in favor of `.github` global files

## v1.5.0 (2021-09-10)

- Drops support for Python 3.6
- Removes the `mock` library in favor of the builtin `unittest.mock` library
- Fix some typos

## v1.4.0 (2021-07-12)

- Clarified various pieces of info
- Unified more text replacements for easier usage of the template when getting started

## v1.3.0 (2021-05-31)

- Pins dependencies and moves them to a constant
- Adds missing lines to code coverage report

## v1.2.0 (2021-01-30)

- Fixed the Coveralls command in GitHub Actions, builds now pass with their new platform requirement flag
- Added a `release.yml` file to automate PyPI releasing via GitHub Actions

## v1.1.1 (2021-01-09)

- Removed all references to Travis-CI and replace with GitHub Actions
- Bumped the year in LICENSE
- Added clarifying statement in README to remove all extra assets

## v1.1.0 (2021-01-05)

- Added GitHub Actions
- Added `conftest.py`
- Updated `README` with much more verbose instructions on changing details of the project to get you started
- Added test coverage
- Correcting lint Makefile target to point to the unit folder

## v1.0.0 (2020-11-19)

- Initial release
- Makefile, README, setup.py, .travis.yml, LICENSE, test suite, module, assets, and more included to save time and energy on your next Python project
