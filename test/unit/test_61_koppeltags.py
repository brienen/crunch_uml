"""
Koppeltags (0.8.12): tags met een koppeling naar andere linked data, zoals
``owl:equivalentClass`` en ``skos:exactMatch`` op een objecttype of enumeratie.

* de .qea- en de EA-XMI-import verzamelen ze in de kolom ``koppelingen``, ook als
  dezelfde tag meer dan eens op een element staat (gewone tags: de laatste wint);
* een waarde die geen IRI is wordt overgeslagen, een dubbele koppeling telt één keer,
  en de tagnaam wordt zonder hoofdlettergevoeligheid herkend;
* de XMI-export schrijft ze terug als losse tags, zodat een rondreis ze bewaart;
* de LOD-export zet ze als triples op de klasse of enumeratie, in de ontologie en in
  elke view (deelmodel) met dat element, en niet in de shapes.
"""

import shutil
import sqlite3
import uuid
from pathlib import Path

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, SKOS

import crunch_uml.schema as sch
from crunch_uml import cli, const, db
from crunch_uml.parsers.parser import apply_koppeltag, koppeltag

BOUWACTIVITEIT = "EAID_4AD539EC_A308_43da_B025_17A1647303F3"
TYPE_MONUMENT = "EAID_5C808AC9_CB09_4f4d_813E_821829856BA8"
BASE = "https://voorbeeld.nl/lod/"

BAG_BOUW = "http://example.org/bag#Bouwactiviteit"
STELSEL_BOUW = "https://example.org/stelsel/bouwactiviteit"
WD_BOUW = "http://www.wikidata.org/entity/Q1"
TYPE_IRI = "https://example.org/typemonument"

# Tags op Bouwactiviteit, in volgorde: twee owl:equivalentClass, een skos:exactMatch met
# afwijkende hoofdletters, een waarde zonder IRI en een dubbele koppeling.
TAGS_BOUW = [
    ("owl:equivalentClass", BAG_BOUW),
    ("owl:equivalentClass", STELSEL_BOUW),
    ("SKOS:exactMatch", WD_BOUW),
    ("skos:exactMatch", "geen iri"),
    ("skos:exactMatch", WD_BOUW),
]
VERWACHT_BOUW = [("owl:equivalentClass", BAG_BOUW), ("owl:equivalentClass", STELSEL_BOUW), ("skos:exactMatch", WD_BOUW)]


def ea_guid(eaid):
    return "{" + eaid[5:].replace("_", "-") + "}"


@pytest.fixture(scope="module")
def qea_met_koppeltags(tmp_path_factory):
    """Monumenten.qea met koppeltags op Bouwactiviteit en TypeMonument."""
    path = tmp_path_factory.mktemp("koppeltags") / "Monumenten koppeltags.qea"
    shutil.copyfile("./test/data/Monumenten.qea", path)
    conn = sqlite3.connect(path)
    for eaid, tags in ((BOUWACTIVITEIT, TAGS_BOUW), (TYPE_MONUMENT, [("owl:equivalentClass", TYPE_IRI)])):
        (object_id,) = conn.execute("select Object_ID from t_object where ea_guid=?", (ea_guid(eaid),)).fetchone()
        for name, value in tags:
            conn.execute(
                "insert into t_objectproperties (Object_ID, Property, Value, Notes, ea_guid) values (?,?,?,?,?)",
                (object_id, name, value, None, "{%s}" % str(uuid.uuid4()).upper()),
            )
    conn.commit()
    conn.close()
    return str(path)


@pytest.fixture(scope="module")
def schema_koppeltags(qea_met_koppeltags):
    cli.main(["-sch", "koppeltags", "import", "-f", qea_met_koppeltags, "-t", "qea", "-db_create"])
    return sch.Schema(db.Database(const.DATABASE_URL, db_create=False), "koppeltags")


def test_koppeltag_herkent_namen():
    assert koppeltag("owl:equivalentClass") == "owl:equivalentClass"
    assert koppeltag(" OWL:EQUIVALENTCLASS ") == "owl:equivalentClass"
    assert koppeltag("skos:closematch") == "skos:closeMatch"
    assert koppeltag("Begrip") is None
    assert koppeltag(None) is None


def test_apply_koppeltag_alleen_op_elementen_met_koppelingen():
    pakket = db.Package(id="EAPK_X", name="X")
    assert apply_koppeltag(pakket, "owl:equivalentClass", BAG_BOUW) is False
    klasse = db.Class(id="EAID_X", name="X")
    assert apply_koppeltag(klasse, "GEMMA url", "https://gemmaonline.nl/x") is False
    assert apply_koppeltag(klasse, "rdfs:seeAlso", "  https://example.org/x  ") is True
    assert apply_koppeltag(klasse, "rdfs:seeAlso", "") is True
    assert klasse.get_koppelingen() == [("rdfs:seeAlso", "https://example.org/x")]


def test_qea_import_verzamelt_koppeltags(schema_koppeltags):
    bouw = schema_koppeltags.get_class(BOUWACTIVITEIT)
    assert bouw.get_koppelingen() == VERWACHT_BOUW
    # Gewone tags blijven werken.
    assert bouw.gemma_type == "business-object"
    assert schema_koppeltags.get_enumeration(TYPE_MONUMENT).get_koppelingen() == [("owl:equivalentClass", TYPE_IRI)]
    # Andere klassen hebben geen koppelingen.
    zonder = [c for c in schema_koppeltags.get_all_classes() if c.id != BOUWACTIVITEIT and c.koppelingen]
    assert zonder == []


def test_xmi_rondreis_bewaart_koppelingen(schema_koppeltags, tmp_path):
    uit = str(tmp_path / "koppeltags.xml")
    cli.main(["-sch", "koppeltags", "export", "-f", uit, "-t", "xmi"])
    tekst = Path(uit).read_text(encoding="utf-8")
    assert tekst.count('name="owl:equivalentClass"') == 3
    assert 'name="koppelingen"' not in tekst
    cli.main(["-sch", "koppeltags_xmi", "import", "-f", uit, "-t", "eaxmi"])
    terug = sch.Schema(db.Database(const.DATABASE_URL, db_create=False), "koppeltags_xmi")
    assert terug.get_class(BOUWACTIVITEIT).get_koppelingen() == VERWACHT_BOUW
    assert terug.get_enumeration(TYPE_MONUMENT).get_koppelingen() == [("owl:equivalentClass", TYPE_IRI)]


def iri_van(graph, eaid):
    return next(graph.subjects(DCTERMS.identifier, Literal(eaid)))


def test_lod_export_zet_koppelingen_in_ontologie_en_views(schema_koppeltags, tmp_path):
    ontologie, shapes, views = tmp_path / "model.ttl", tmp_path / "model-shapes.ttl", tmp_path / "views"
    cli.main([
        "-sch",
        "koppeltags",
        "export",
        "-f",
        str(ontologie),
        "-t",
        "ttl",
        "--linked_data_namespace",
        BASE,
        "--lod_version",
        "v1.0",
        "--lod_shapes_file",
        str(shapes),
        "--lod_views_dir",
        str(views),
    ])
    g = Graph().parse(ontologie, format="turtle")
    bouw = iri_van(g, BOUWACTIVITEIT)
    assert set(g.objects(bouw, OWL.equivalentClass)) == {URIRef(BAG_BOUW), URIRef(STELSEL_BOUW)}
    assert set(g.objects(bouw, SKOS.exactMatch)) == {URIRef(WD_BOUW)}
    assert set(g.objects(iri_van(g, TYPE_MONUMENT), OWL.equivalentClass)) == {URIRef(TYPE_IRI)}
    # Alleen deze vier koppelingen; geen uitspraken over de doelen zelf.
    assert len(list(g.triples((None, OWL.equivalentClass, None)))) == 3
    assert len(list(g.triples((None, SKOS.exactMatch, None)))) == 1
    assert not list(g.predicate_objects(URIRef(WD_BOUW)))

    s = Graph().parse(shapes, format="turtle")
    assert not list(s.triples((None, OWL.equivalentClass, None)))
    assert not list(s.triples((None, SKOS.exactMatch, None)))

    met_bouw = 0
    for path in views.rglob("*.ttl"):
        v = Graph().parse(path, format="turtle")
        if (bouw, None, None) in v:
            met_bouw += 1
            assert set(v.objects(bouw, OWL.equivalentClass)) == {URIRef(BAG_BOUW), URIRef(STELSEL_BOUW)}
            assert set(v.objects(bouw, SKOS.exactMatch)) == {URIRef(WD_BOUW)}
    assert met_bouw >= 1
