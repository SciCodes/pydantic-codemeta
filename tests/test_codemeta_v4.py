import pytest
from pydantic import ValidationError

from pydantic_codemeta import (
    CODEMETA_V3_CONTEXT,
    CODEMETA_V4_CONTEXT,
    CodeMeta,
    CodeMetaV3,
    CodeMetaV4,
    CreativeWork,
    Organization,
    WebApplication,
)


def test_context_defaults_are_version_specific() -> None:
    assert issubclass(CodeMetaV4, CodeMeta)
    assert CodeMeta().to_jsonld()["@context"] == CODEMETA_V3_CONTEXT
    assert CodeMetaV3().to_jsonld()["@context"] == CODEMETA_V3_CONTEXT
    assert CodeMetaV4().to_jsonld()["@context"] == "https://w3id.org/codemeta/4.0"


@pytest.mark.parametrize(
    "context", [CODEMETA_V3_CONTEXT, [CODEMETA_V4_CONTEXT], {}, None]
)
def test_v4_requires_the_exact_versioned_context(context: object) -> None:
    with pytest.raises(ValidationError, match="@context"):
        CodeMetaV4.from_jsonld({"@context": context})


def test_v4_requires_source_code_type() -> None:
    with pytest.raises(ValidationError, match="@type"):
        CodeMetaV4.from_jsonld({"@type": "SoftwareApplication"})


def test_v3_does_not_parse_a_declared_v4_context() -> None:
    with pytest.raises(ValidationError, match="@context"):
        CodeMetaV3.from_jsonld({"@context": CODEMETA_V4_CONTEXT})


@pytest.mark.parametrize("model_type", [CodeMeta, CodeMetaV4])
def test_tagged_v4_terms_round_trip(model_type: type[CodeMeta]) -> None:
    # Compact names follow codemeta/codemeta's 4.0 tag (codemeta.jsonld).
    grant = {
        "@type": "schema:Grant",
        "identifier": "award-42",
        "funder": {"@type": "Organization", "name": "Example Foundation"},
        "ex:note": None,
    }
    status = {
        "@type": "DefinedTerm",
        "@id": "https://www.repostatus.org/#active",
        "name": "Active",
    }
    build_guide = {"@type": "schema:CreativeWork", "name": "Build guide"}
    extras = {
        "alternateName": "Tool",
        "featureList": "Web interface",
        "creditText": "Thanks to the contributors",
        "archivedAt": "https://example.org/archive",
        "documentation": {"@id": "https://example.org/docs", "ex:note": None},
        "citeAsID": "https://example.org/versions/1",
        "citeWith": {"@type": "schema:CreativeWork", "name": "Companion work"},
        "relatedSoftware": {"@type": "SoftwareApplication", "name": "Companion app"},
        "schema:discussionUrl": "https://example.org/discussions",
    }
    record = {
        "@context": CODEMETA_V4_CONTEXT,
        "@type": "SoftwareSourceCode",
        "name": "Example Tool",
        "encodingFormat": ["application/zip", "application/gzip"],
        "funding": [grant, {"@id": "https://example.org/another-grant"}],
        "developmentStatus": status,
        "buildInstructions": [build_guide, "https://example.org/build"],
        "embargoEndDate": "2027-01-02T12:30:00Z",
        "citation": "Example Tool, v1",
        "identifier": "internal-42",
        "maintainer": {"@type": "Organization", "name": "Example Foundation"},
        **extras,
    }
    parsed = model_type.from_jsonld(record)

    assert parsed.funding == record["funding"]
    assert parsed.development_status == status
    assert isinstance(parsed.maintainer, Organization)
    instructions = parsed.build_instructions
    assert isinstance(instructions, list)
    guide, url = instructions
    assert isinstance(guide, CreativeWork)
    assert guide.name == "Build guide"
    assert url == "https://example.org/build"
    assert {key: parsed.model_extra[key] for key in extras} == extras
    if isinstance(parsed, CodeMetaV4):
        assert parsed.encoding_format == record["encodingFormat"]
    else:
        assert parsed.model_extra["encodingFormat"] == record["encodingFormat"]

    serialized = parsed.to_jsonld()
    assert serialized == record
    assert model_type.from_jsonld(serialized).model_dump() == parsed.model_dump()


def test_v4_accepts_scalar_funding_and_build_instruction_objects() -> None:
    record = {
        "funding": {"@type": "schema:MonetaryGrant", "identifier": "award-42"},
        "buildInstructions": {"@type": "schema:CreativeWork", "name": "Build guide"},
    }
    parsed = CodeMetaV4.from_jsonld(record)
    assert parsed.funding == record["funding"]
    assert isinstance(parsed.build_instructions, CreativeWork)
    assert parsed.to_jsonld() == {
        "@context": CODEMETA_V4_CONTEXT,
        "@type": "SoftwareSourceCode",
        **record,
    }
    reparsed = CodeMetaV4.from_jsonld(parsed.to_jsonld())
    assert reparsed.model_dump() == parsed.model_dump()


@pytest.mark.parametrize("field", ["targetProduct", "isSourceCodeOf"])
@pytest.mark.parametrize("repeated", [False, True])
def test_v4_accepts_web_applications_in_software_relationships(
    field: str, repeated: bool
) -> None:
    app = {"@type": "WebApplication", "url": "https://example.org/app"}
    value = [app, "https://example.org/other"] if repeated else app
    parsed = CodeMetaV4.from_jsonld({field: value})
    relationship = (
        parsed.target_product if field == "targetProduct" else parsed.is_source_code_of
    )
    application = relationship[0] if isinstance(relationship, list) else relationship

    assert isinstance(application, WebApplication)
    serialized = parsed.to_jsonld()
    assert serialized[field] == value
    assert CodeMetaV4.from_jsonld(serialized).model_dump() == parsed.model_dump()


@pytest.mark.parametrize("datatype", ["schema:DateTime", "https://schema.org/DateTime"])
def test_v4_preserves_explicit_embargo_datetime_values(datatype: str) -> None:
    value = {"@value": "2027-01-02T12:30:00Z", "@type": datatype}
    parsed = CodeMetaV4.from_jsonld({"embargoEndDate": value})
    serialized = parsed.to_jsonld()
    assert serialized["embargoEndDate"] == value
    assert CodeMetaV4.from_jsonld(serialized).model_dump() == parsed.model_dump()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("funding", [[{"@type": "schema:Grant"}]]),
        ("funding", {"amount": float("nan")}),
        ("developmentStatus", {"termCode": object()}),
        ("developmentStatus", 42),
        ("buildInstructions", {"@type": "Person"}),
        ("encodingFormat", 42),
        ("embargoEndDate", {"@value": "2027-01-02"}),
        ("embargoEndDate", {"@value": "2027-01-02", "@type": "schema:Text"}),
    ],
)
def test_v4_rejects_invalid_field_shapes(field: str, value: object) -> None:
    with pytest.raises(ValidationError, match=field):
        CodeMetaV4.from_jsonld({field: value})


@pytest.mark.parametrize("model_type", [CodeMetaV3, CodeMetaV4])
def test_legacy_string_forms_remain_valid(model_type: type[CodeMeta]) -> None:
    fields = {
        "funding": "Award 42",
        "buildInstructions": "https://example.org/build",
        "developmentStatus": "active",
        "fileFormat": "application/zip",
        "softwareSuggestions": "https://example.org/suggestion",
    }
    parsed = model_type.from_jsonld(fields)
    assert parsed.to_jsonld() == {
        "@context": parsed.context,
        "@type": "SoftwareSourceCode",
        **fields,
    }


@pytest.mark.parametrize("as_model", [False, True], ids=["mapping", "open-model"])
@pytest.mark.parametrize("valid", [False, True], ids=["invalid-format", "valid-format"])
def test_nested_explicit_v4_uses_same_binding(as_model: bool, valid: bool) -> None:
    child = {
        "@context": CODEMETA_V4_CONTEXT,
        "encodingFormat": "text/plain" if valid else {"@id": "urn:format"},
    }
    source = {"hasSourceCode": CodeMeta.from_jsonld(child) if as_model else child}
    if not valid:
        with pytest.raises(ValidationError, match="encodingFormat"):
            CodeMetaV3.from_jsonld(source)
        return
    parent = CodeMetaV3.from_jsonld(source)
    assert isinstance(parent.has_source_code, CodeMetaV4)
    assert parent.has_source_code.encoding_format == "text/plain"
    assert CodeMetaV3.from_jsonld(parent.to_jsonld()) == parent
