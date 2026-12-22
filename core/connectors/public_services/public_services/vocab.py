"""IRIs from CPSV-AP (EU) and CPSV-AP-NO used by the public service connector."""

RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
RDFS_SEE_ALSO = "http://www.w3.org/2000/01/rdf-schema#seeAlso"
RDFS_LABEL = "http://www.w3.org/2000/01/rdf-schema#label"

CPSV = "http://purl.org/vocab/cpsv#"
CV = "http://data.europa.eu/m8g/"
DCT = "http://purl.org/dc/terms/"
DCAT = "http://www.w3.org/ns/dcat#"
ELI = "http://data.europa.eu/eli/ontology#"
SKOS = "http://www.w3.org/2004/02/skos/core#"
FOAF = "http://xmlns.com/foaf/0.1/"
ROV = "http://www.w3.org/ns/regorg#"
ORG = "http://www.w3.org/ns/org#"
CPSVNO = "https://data.norge.no/vocabulary/cpsvno#"

CPSV_PUBLIC_SERVICE = CPSV + "PublicService"
CPSVNO_SERVICE = CPSVNO + "Service"
CPSV_RULE = CPSV + "Rule"
CPSV_FOLLOWS = CPSV + "follows"
CPSV_IMPLEMENTS = CPSV + "implements"
ELI_LEGAL_RESOURCE = ELI + "LegalResource"

DCT_TITLE = DCT + "title"
DCT_DESCRIPTION = DCT + "description"
DCT_IDENTIFIER = DCT + "identifier"
DCT_KEYWORD = DCT + "keyword"  # used by FDK; the standard property is dcat:keyword
DCAT_KEYWORD = DCAT + "keyword"
DCT_AUDIENCE = DCT + "audience"
DCT_SPATIAL = DCT + "spatial"
DCT_LOCATION = DCT + "Location"

CV_COMPETENT_AUTHORITY = CV + "hasCompetentAuthority"
CV_OWNED_BY = CV + "ownedBy"  # CPSV-AP-NO: owner of a service that is not a public service
CV_RELATED_SERVICE = CV + "relatedService"
DCT_RELATION = DCT + "relation"
CV_CONTACT_POINT = CV + "contactPoint"
CV_CONTACT_POINT_CLASS = CV + "ContactPoint"
CV_EMAIL = CV + "email"
CV_TELEPHONE = CV + "telephone"
CV_CONTACT_PAGE = CV + "contactPage"
CV_HAS_LEGAL_RESOURCE = CV + "hasLegalResource"
CV_IS_GROUPED_BY = CV + "isGroupedBy"
CV_IS_GROUPED_BY_NO = CV + "IsGroupedBy"  # spelling used in the CPSV-AP-NO SHACL file
CV_THEMATIC_AREA = CV + "thematicArea"
CV_IS_CLASSIFIED_BY = CV + "isClassifiedBy"
CV_LIFE_EVENT = CV + "LifeEvent"
CV_BUSINESS_EVENT = CV + "BusinessEvent"
CPSVNO_MAY_TRIGGER_NEED_FOR = CPSVNO + "mayTriggerNeedFor"
# An event may point at its services, instead of the service pointing at the event.
EVENT_TO_SERVICE_PREDICATES = (CPSVNO_MAY_TRIGGER_NEED_FOR, CV_RELATED_SERVICE)
EVENT_KINDS = {CV_LIFE_EVENT: "life_event", CV_BUSINESS_EVENT: "business_event"}
CV_EVENT = CV + "Event"

SKOS_CONCEPT = SKOS + "Concept"
SKOS_PREF_LABEL = SKOS + "prefLabel"
FOAF_NAME = FOAF + "name"
ROV_LEGAL_NAME = ROV + "legalName"
ROV_ORG_TYPE = ROV + "orgType"
ORG_ORGANIZATION = ORG + "Organization"

# Predicates that lead from a service to a record the connector also reads.
LINK_PREDICATES = (
    CV_COMPETENT_AUTHORITY,
    CV_OWNED_BY,
    CV_CONTACT_POINT,
    CPSV_FOLLOWS,
    CV_HAS_LEGAL_RESOURCE,
    CV_IS_GROUPED_BY,
    CV_IS_GROUPED_BY_NO,
    DCT_AUDIENCE,
    CV_THEMATIC_AREA,
    CV_IS_CLASSIFIED_BY,
    DCT_SPATIAL,
)

LABEL_PREDICATES = (SKOS_PREF_LABEL, DCT_TITLE, FOAF_NAME, ROV_LEGAL_NAME, RDFS_LABEL)

MODELLED_PREDICATES = frozenset(
    (RDF_TYPE, DCT_TITLE, DCT_DESCRIPTION, DCT_IDENTIFIER, DCT_KEYWORD, DCAT_KEYWORD) + LINK_PREDICATES
)
