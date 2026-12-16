# Recordtype constants for use in EARepoUpdater and other modules
RECORDTYPE_CLASS = "class"
RECORDTYPE_ATTRIBUTE = "attribute"
RECORDTYPE_LITERAL = "literal"
RECORDTYPE_ENUMERATION = "enumeration"
RECORDTYPE_PACKAGE = "package"
RECORDTYPE_ASSOCIATION = "association"
RECORDTYPE_GENERALIZATION = "generalization"
RECORDTYPE_DIAGRAM = "diagram"
DATABASE_URL = "sqlite:///crunch_uml.db"
NS_XMI = "http://www.omg.org/spec/XMI/20110701"
NS_UML = "http://www.omg.org/spec/UML/20110701"

TEMPLATE_DIR = "./crunch_uml/templates"
ENCODING = "utf-8"

CMD_IMPORT = "import"
CMD_EXPORT = "export"
CMD_TRANSFORM = "transform"
CMD_PACK = "pack"
CMD_DETECT = "detect"

# Policy when the database's stored datamodel version does not match this
# build's DATAMODEL_VERSION. 'auto' resolves to 'recreate' for the local
# default database and to 'fail' for any explicitly provided db_url.
VERSION_MISMATCH_AUTO = "auto"
VERSION_MISMATCH_FAIL = "fail"
VERSION_MISMATCH_RECREATE = "recreate"
# CMD_CHECK = 'check'
# CMD_FIX = 'fix'

DEFAULT_LOD_NS = "http://example.org/myns/"
# Packagenaam-patronen (fnmatch, hoofdletterongevoelig) die de LOD-renderers
# standaard met hun subpackages weglaten: EA-diagramhulpmiddelen, geen model.
LOD_EXCLUDE_PACKAGE_NAMES = "Diagram,Diagrammen intern gebruik,Tekenwijze,View*"
# Naampatronen (fnmatch, hoofdletterongevoelig) van diagrammen en van de
# packages daarboven die de LOD-renderers standaard niet als view (deelmodel)
# exporteren. Het patroon 'Diagram' ontbreekt bewust: de diagrammen staan in
# EA-modellen juist in packages met die naam.
LOD_VIEWS_EXCLUDE_NAMES = "Diagrammen intern gebruik,Tekenwijze,View*"
DEFAULT_SCHEMA = "default"

ORPHAN_CLASS = "<Orphan Class>"
VERSION_STEP_MINOR = "minor"
VERSION_STEP_MAJOR = "major"
VERSION_STEP_NONE = "none"
DEFAULT_DATE_TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
DEFAULT_DATE_TIME_EXPORT_FORMAT = "%d%m%Y-%H:%M:%S"

DESCRIPTION = (
    "Crunch_uml reads UML Class model from multiple formats (including XMI, Enterprise Architect XMI, Excel, Json, and"
    " others), can perform transformations and renders them to other formats (including Markdown, json, json schema and"
    " many others)."
)

EA_REPO_MAPPER = {
    "id": "ea_guid",
    "name": "Name",
    "definitie": "Note",
    "alias": "Alias",
    "author": "Author",
    "version": "Version",
    "stereotype": "Stereotype",
    "created": "CreatedDate",
    "modified": "ModifiedDate",
}


EA_REPO_MAPPER_ATTRIBUTES = EA_REPO_MAPPER.copy()
EA_REPO_MAPPER_ATTRIBUTES["definitie"] = "Notes"
EA_REPO_MAPPER_ATTRIBUTES["primitive"] = "Type"
EA_REPO_MAPPER_ATTRIBUTES["authentiek"] = "Authentiek"
EA_REPO_MAPPER_ATTRIBUTES["ind_formele_historie"] = "Indicatie formele historie"
EA_REPO_MAPPER_ATTRIBUTES["ind_in_onderzoek"] = "Indicatie in onderzoek"
EA_REPO_MAPPER_ATTRIBUTES["ind_materiele_historie"] = "Indicatie materiële historie"

EA_REPO_MAPPER_LITERALS = EA_REPO_MAPPER_ATTRIBUTES.copy()
EA_REPO_MAPPER_LITERALS["type"] = "Type"

EA_REPO_MAPPER_ASSOCIATION = EA_REPO_MAPPER.copy()
EA_REPO_MAPPER_ASSOCIATION["definitie"] = "Notes"

EA_REPO_MAPPER_GENERALIZATION = EA_REPO_MAPPER.copy()
EA_REPO_MAPPER_GENERALIZATION["definitie"] = "Notes"

EA_REPO_MAPPER_LITERAL = EA_REPO_MAPPER.copy()
EA_REPO_MAPPER_LITERAL["definitie"] = "Notes"

TAG_STRATEGY_UPDATE = "update"
TAG_STRATEGY_UPSERT = "upsert"
TAG_STRATEGY_REPLACE = "replace"

RECORD_TYPE_RECORD = "record"
RECORD_TYPE_INDEXED = "indexed"

DEFAULT_LANGUAGE = "nl"
LANGUAGE_TRANSLATE_FIELDS = [
    "name",
    "definitie",
    "toelichting",
    "alias",
    "type",
    "synoniemen",
    "src_documentation",
    "dst_documentation",
]

COLUMN_DOMEIN_IV3 = 'domein_iv3'
COLUMN_DOMEIN_GGM_UML_TYPE = 'ggm_uml_type'
COLUMN_DOMEIN_DATUM_TIJD_EXPORT = 'Datum-tijd-export'

TAG_PROFILE = {
    'class': {'table': 't_object', 'properties': 't_objectproperties', 'stereotype': 'ObjectType'},
    'attribute': {'table': 't_attribute', 'properties': 't_attributeproperties', 'stereotype': 'AttributeType'},
    'association': {'table': 't_association', 'properties': 't_associationproperties', 'stereotype': 'AssociationType'},
}

# Koppeltags: tags met een koppeling van een klasse of enumeratie naar andere linked data.
# De tagnaam is de CURIE van het predicaat, de waarde de IRI van het doel; een element mag
# dezelfde koppeltag meer dan eens hebben. De import bewaart ze in de kolom ``koppelingen``,
# de LOD-export maakt er triples van. Tagnamen worden zonder hoofdlettergevoeligheid
# herkend, zoals EA ze vergelijkt.
KOPPEL_TAGS = {
    "owl:equivalentClass": "http://www.w3.org/2002/07/owl#equivalentClass",
    "skos:exactMatch": "http://www.w3.org/2004/02/skos/core#exactMatch",
    "skos:closeMatch": "http://www.w3.org/2004/02/skos/core#closeMatch",
    "skos:broadMatch": "http://www.w3.org/2004/02/skos/core#broadMatch",
    "skos:narrowMatch": "http://www.w3.org/2004/02/skos/core#narrowMatch",
    "skos:relatedMatch": "http://www.w3.org/2004/02/skos/core#relatedMatch",
    "rdfs:subClassOf": "http://www.w3.org/2000/01/rdf-schema#subClassOf",
    "rdfs:seeAlso": "http://www.w3.org/2000/01/rdf-schema#seeAlso",
}
