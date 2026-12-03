from __future__ import annotations

import pytest
from pydantic import ValidationError

from pydantic_codemeta import (
    CodeMeta,
    CodeMetaV3,
    CodeMetaV4,
    ComputerLanguage,
    ContactPoint,
    CreativeWork,
    DataFeed,
    MediaObject,
    Organization,
    Person,
    PostalAddress,
    PropertyValue,
    Review,
    Role,
    ScholarlyArticle,
    SoftwareApplication,
    SoftwareSourceCode,
)


def test_to_jsonld_emits_context_and_nested_type_aliases() -> None:
    model = CodeMeta(
        context="https://w3id.org/codemeta/3.0",
        name="My Tool",
        author=Person(name="Jane Smith", email="jane@example.com"),
    )

    payload = model.to_jsonld()

    assert payload["@context"] == "https://w3id.org/codemeta/3.0"
    assert payload["@type"] == "SoftwareSourceCode"
    assert payload["author"]["@type"] == "Person"


def test_nested_models_parse_from_jsonld() -> None:
    model = CodeMeta.from_jsonld(
        {
            "@context": "https://w3id.org/codemeta/3.0",
            "@type": "SoftwareSourceCode",
            "name": "Toolkit",
            "author": {
                "@type": "Person",
                "name": "Jane Smith",
                "affiliation": {
                    "@type": "Organization",
                    "name": "Example Lab",
                },
                "contactPoint": {
                    "@type": "ContactPoint",
                    "contactType": "support",
                    "email": "jane@example.com",
                },
            },
        }
    )

    assert isinstance(model.author, Person)
    assert isinstance(model.author.affiliation, Organization)
    assert isinstance(model.author.contact_point, ContactPoint)


@pytest.mark.parametrize(
    "affiliation",
    [
        {"@type": "Organization", "name": "Example Lab"},
        "https://example.org/lab",
        [{"@type": "Organization", "name": "Example Lab"}],
        [{"@type": "Organization", "name": "Example Lab"}, "https://example.org/lab"],
    ],
)
def test_person_affiliation_round_trip_preserves_input_shape(
    affiliation: object,
) -> None:
    original = {"@type": "Person", "affiliation": affiliation}
    model = Person.from_jsonld(original)

    payload = model.to_jsonld()
    assert payload == original
    assert Person.from_jsonld(payload) == model


@pytest.mark.parametrize(
    "affiliation", [[{"@type": "Person"}], [["https://example.org/lab"]]]
)
def test_person_affiliation_rejects_invalid_list_items(affiliation: object) -> None:
    with pytest.raises(ValidationError, match="affiliation"):
        Person.from_jsonld({"@type": "Person", "affiliation": affiliation})


def test_jsonld_round_trip_preserves_unknown_fields() -> None:
    model = CodeMeta(
        name="Round Trip Tool",
        softwareRequirements="Python >= 3.10",
    )

    round_tripped = CodeMeta.from_jsonld(model.to_jsonld()).to_jsonld()

    assert round_tripped["softwareRequirements"] == "Python >= 3.10"


def test_property_value_includes_type_alias() -> None:
    identifier = PropertyValue(name="DOI", propertyID="doi", value="10.1234/example")

    assert identifier.to_jsonld()["@type"] == "PropertyValue"


def test_author_rejects_contact_point_type() -> None:
    with pytest.raises(ValidationError):
        CodeMeta(
            author={
                "@type": "ContactPoint",
                "contactType": "support",
            }
        )


def test_property_value_preserves_boolean_and_structured_values() -> None:
    boolean_value = PropertyValue(value=True)
    structured_value = PropertyValue(
        value={"@type": "FutureStructuredValue", "nested": [1, None]}
    )

    assert boolean_value.value is True
    assert boolean_value.to_jsonld()["value"] is True
    assert structured_value.to_jsonld()["value"] == {
        "@type": "FutureStructuredValue",
        "nested": [1, None],
    }


def test_property_value_rejects_non_json_structured_value() -> None:
    with pytest.raises(ValidationError):
        PropertyValue(value={"unexpected": object()})


def test_role_serializes_type_fields_and_dates() -> None:
    role = Role(
        roleName="maintainer",
        author=Person(name="Alex Doe"),
        startDate="2023-01-01",
        endDate="2024-06-01",
    )

    payload = role.to_jsonld()

    assert payload["@type"] == "Role"
    assert payload["roleName"] == "maintainer"
    assert payload["author"]["@type"] == "Person"
    assert payload["startDate"] == "2023-01-01"


@pytest.mark.parametrize("model", [CodeMetaV3, CodeMetaV4])
@pytest.mark.parametrize("key", ["schema:author", "author"])
@pytest.mark.parametrize("actor_type", [None, "Person", "Organization"])
def test_role_author_link_preserves_submitted_spelling(model, key, actor_type):
    reference = {"@id": "urn:actor:1"}
    if actor_type is not None:
        reference["@type"] = actor_type
    source = {"@type": "Role", key: reference}
    document = model.from_jsonld({"author": [source]})
    for _ in range(2):
        role = document.author[0]
        assert role.author_link == "urn:actor:1"
        dumped = document.to_jsonld()
        assert dumped["author"][0] == source
        document = model.from_jsonld(dumped)


def test_role_author_link_reconciles_equivalent_references():
    source = {
        "@type": "Role",
        "author": "urn:person:1",
        "schema:author": {"@id": "urn:person:1"},
    }
    role = Role.from_jsonld(source)
    assert role.author_link == "urn:person:1"
    assert role.to_jsonld() == source
    inline = {"@type": "Organization", "name": "Lab"}
    assert Role.from_jsonld({"schema:author": inline}).author_link == Organization(
        name="Lab"
    )
    assert Role.from_jsonld({"@id": "urn:role"}).author_link is None


@pytest.mark.parametrize("value", [None, [], "urn:person:2"])
def test_role_author_link_reports_bad_links_without_rewriting_source(value):
    source = {"@type": "Role", "author": "urn:person:1", "schema:author": value}
    role = Role.from_jsonld(source)
    with pytest.raises(ValueError):
        _ = role.author_link
    assert role.to_jsonld() == source


def test_author_parses_role_with_nested_person() -> None:
    model = CodeMeta.from_jsonld(
        {
            "@context": "https://w3id.org/codemeta/3.0",
            "@type": "SoftwareSourceCode",
            "name": "Tool with Role author",
            "author": {
                "@type": "Role",
                "roleName": "maintainer",
                "author": {
                    "@type": "Person",
                    "name": "Alex Doe",
                },
                "startDate": "2023-01-01",
            },
        }
    )

    assert isinstance(model.author, Role)
    assert model.author.role_name == "maintainer"
    assert isinstance(model.author.author, Person)
    assert model.author.author.name == "Alex Doe"


def test_creative_work_serializes_fixed_type() -> None:
    work = CreativeWork(name="A Paper")

    payload = work.to_jsonld()

    assert payload["@type"] == "CreativeWork"
    assert payload["name"] == "A Paper"


def test_scholarly_article_serializes_fixed_type() -> None:
    article = ScholarlyArticle(
        name="Smith et al. 2024. Research Toolkit.",
        url="https://doi.org/10.1000/example-paper",
    )

    payload = article.to_jsonld()

    assert payload["@type"] == "ScholarlyArticle"
    assert payload["url"] == "https://doi.org/10.1000/example-paper"


def test_unknown_creative_work_subtype_round_trips_as_generic_work() -> None:
    work = CreativeWork.model_validate(
        {"@type": "WebApplication", "name": "Example application"}
    )

    assert type(work) is CreativeWork
    assert work.to_jsonld()["@type"] == "WebApplication"


@pytest.mark.parametrize(
    "field", ["hasPart", "isPartOf", "license", "citation", "softwareHelp"]
)
@pytest.mark.parametrize("repeated", [False, True])
def test_creative_work_relationship_preserves_subclass_fields(
    field: str, repeated: bool
) -> None:
    content_url = "https://example.org/media"
    media = MediaObject(content_url=content_url)
    model = CodeMeta(**{field: [media] if repeated else media})

    payload = model.to_jsonld()
    expected = {"@type": "MediaObject", "contentUrl": content_url}
    assert payload[field] == ([expected] if repeated else expected)
    assert CodeMeta.from_jsonld(payload).to_jsonld() == payload


def test_scholarly_article_remains_known_citation_subtype() -> None:
    model = CodeMeta.from_jsonld(
        {
            "@context": "https://w3id.org/codemeta/3.0",
            "@type": "SoftwareSourceCode",
            "citation": {
                "@type": "ScholarlyArticle",
                "name": "A paper",
            },
        }
    )

    assert isinstance(model.citation, ScholarlyArticle)


def test_scholarly_article_remains_known_subtype_in_repeated_citation() -> None:
    model = CodeMeta.from_jsonld(
        {
            "@type": "SoftwareSourceCode",
            "citation": [
                {"@type": "ScholarlyArticle", "name": "A paper"},
                {"@type": "Dataset", "name": "Supporting data"},
            ],
        }
    )

    assert isinstance(model.citation, list)
    assert isinstance(model.citation[0], ScholarlyArticle)
    assert type(model.citation[1]) is CreativeWork


@pytest.mark.parametrize("field", ["citation", "license"])
@pytest.mark.parametrize("type_key", ["@type", "type"])
@pytest.mark.parametrize(
    "type_name",
    [
        "Thing",
        "Person",
        "Organization",
        "Role",
        "ContactPoint",
        "PostalAddress",
        "PropertyValue",
        "ComputerLanguage",
    ],
)
def test_known_non_creative_work_relationship_is_rejected(
    field: str, type_key: str, type_name: str
) -> None:
    with pytest.raises(ValidationError):
        SoftwareSourceCode(**{field: {type_key: type_name, "name": "Invalid"}})


@pytest.mark.parametrize(
    "type_name",
    [
        "Thing",
        "Person",
        "Organization",
        "Role",
        "ContactPoint",
        "PostalAddress",
        "PropertyValue",
        "ComputerLanguage",
    ],
)
def test_creative_work_rejects_known_incompatible_type(type_name: str) -> None:
    with pytest.raises(ValidationError):
        CreativeWork.model_validate({"@type": type_name})


@pytest.mark.parametrize("field", ["citation", "license"])
def test_known_non_creative_work_in_list_is_rejected(field: str) -> None:
    with pytest.raises(ValidationError):
        SoftwareSourceCode(**{field: [{"@type": "Thing", "name": "Invalid"}]})


def test_unknown_creative_work_subtype_remains_generic_in_citation() -> None:
    model = SoftwareSourceCode(citation={"@type": "WebApplication", "name": "Web app"})

    assert type(model.citation) is CreativeWork
    assert model.to_jsonld()["citation"]["@type"] == "WebApplication"


def test_software_application_is_valid_creative_work_citation() -> None:
    model = SoftwareSourceCode(
        citation={"@type": "SoftwareApplication", "name": "Desktop app"}
    )

    assert type(model.citation) is CreativeWork
    assert model.to_jsonld()["citation"]["@type"] == "SoftwareApplication"


def test_software_relations_accept_structured_and_string_references() -> None:
    model = SoftwareSourceCode(
        softwareRequirements=[
            {"@type": "SoftwareSourceCode", "name": "Desktop app"},
            "https://example.org/runtime",
        ],
        softwareSuggestions={"@type": "SoftwareSourceCode", "name": "Suggested app"},
        hasSourceCode=[
            {"@type": "SoftwareSourceCode", "name": "Source tree"},
            "https://example.org/source",
        ],
        isSourceCodeOf=[
            {"@type": "SoftwareApplication", "name": "Application"},
            "https://example.org/project",
        ],
    )

    assert isinstance(model.software_requirements[0], SoftwareSourceCode)
    assert model.software_requirements[1] == "https://example.org/runtime"
    assert isinstance(model.software_suggestions, SoftwareSourceCode)
    assert isinstance(model.has_source_code[0], SoftwareSourceCode)
    assert model.has_source_code[1] == "https://example.org/source"
    assert isinstance(model.is_source_code_of[0], SoftwareApplication)
    assert model.is_source_code_of[1] == "https://example.org/project"

    payload = model.to_jsonld()
    assert payload["softwareRequirements"][0]["@type"] == "SoftwareSourceCode"
    assert payload["softwareSuggestions"]["@type"] == "SoftwareSourceCode"
    assert payload["hasSourceCode"][0]["@type"] == "SoftwareSourceCode"
    assert payload["isSourceCodeOf"][0]["@type"] == "SoftwareApplication"


def test_software_relation_strings_remain_supported() -> None:
    model = SoftwareSourceCode(
        softwareRequirements="Python",
        softwareSuggestions=["R"],
        hasSourceCode="https://example.org/source",
        isSourceCodeOf=["https://example.org/project"],
    )

    assert model.software_requirements == "Python"
    assert model.software_suggestions == ["R"]
    assert model.has_source_code == "https://example.org/source"
    assert model.is_source_code_of == ["https://example.org/project"]


@pytest.mark.parametrize(
    "field,value",
    [
        ("softwareRequirements", {"@type": "SoftwareApplication"}),
        ("softwareSuggestions", {"@type": "SoftwareApplication"}),
        ("hasSourceCode", {"@type": "CreativeWork"}),
        ("isSourceCodeOf", {"@type": "SoftwareSourceCode"}),
        ("isSourceCodeOf", {"@type": "CreativeWork"}),
    ],
)
def test_software_relations_reject_out_of_range_structured_values(
    field: str, value: dict[str, str]
) -> None:
    with pytest.raises(ValidationError):
        SoftwareSourceCode(**{field: value})


def test_citation_union_classifies_known_and_unknown_creative_work_types() -> None:
    generic = SoftwareSourceCode(
        citation={"@type": "WebApplication", "name": "Web app"}
    )
    scholarly = SoftwareSourceCode(
        citation={"@type": "ScholarlyArticle", "name": "Paper"}
    )

    assert type(generic.citation) is CreativeWork
    assert isinstance(scholarly.citation, ScholarlyArticle)
    assert generic.to_jsonld()["citation"]["@type"] == "WebApplication"
    assert scholarly.to_jsonld()["citation"]["@type"] == "ScholarlyArticle"


def test_review_serializes_fixed_type_and_fields() -> None:
    review = Review(
        reviewBody="Well-documented and reproducible.",
        reviewAspect="Documentation",
    )

    payload = review.to_jsonld()

    assert payload["@type"] == "Review"
    assert payload["reviewBody"] == "Well-documented and reproducible."
    assert payload["reviewAspect"] == "Documentation"


def test_postal_address_serializes_fixed_type_and_fields() -> None:
    address = PostalAddress(
        streetAddress="123 Main St",
        addressLocality="Anytown",
        addressRegion="CA",
        postalCode="90210",
        addressCountry="US",
    )

    payload = address.to_jsonld()

    assert payload["@type"] == "PostalAddress"
    assert payload["streetAddress"] == "123 Main St"
    assert payload["addressCountry"] == "US"


def test_computer_language_serializes_fixed_type() -> None:
    lang = ComputerLanguage(name="Python")

    payload = lang.to_jsonld()

    assert payload["@type"] == "ComputerLanguage"
    assert payload["name"] == "Python"


def test_data_feed_elements_preserve_structured_nodes_without_inference() -> None:
    elements = [
        {
            "@type": "DataFeedItem",
            "item": {"@type": "Person", "name": "Ada"},
        },
        "summary",
    ]
    feed = DataFeed(dataFeedElement=elements)

    assert isinstance(feed.data_feed_element, list)
    assert type(feed.data_feed_element[0]) is dict
    assert DataFeed.from_jsonld(feed.to_jsonld()).model_dump(
        mode="python"
    ) == feed.model_dump(mode="python")


def test_software_application_does_not_inherit_software_source_code_fields() -> None:
    app = SoftwareApplication(name="My App")

    payload = app.to_jsonld()

    assert payload["@type"] == "SoftwareApplication"
    # codeRepository is a SoftwareSourceCode field, not SoftwareApplication
    assert "codeRepository" not in payload
    assert "programmingLanguage" not in payload


def test_software_source_code_supports_computer_language_in_programming_language() -> (
    None
):
    model = CodeMeta.from_jsonld(
        {
            "@context": "https://w3id.org/codemeta/3.0",
            "@type": "SoftwareSourceCode",
            "name": "Tool",
            "programmingLanguage": [
                {"@type": "ComputerLanguage", "name": "Python"},
                "R",
            ],
        }
    )

    assert isinstance(model.programming_language, list)
    assert isinstance(model.programming_language[0], ComputerLanguage)
    assert model.programming_language[0].name == "Python"
    assert model.programming_language[1] == "R"


def test_software_source_code_supports_creative_work_in_license() -> None:
    model = CodeMeta.from_jsonld(
        {
            "@context": "https://w3id.org/codemeta/3.0",
            "@type": "SoftwareSourceCode",
            "name": "Tool",
            "license": {
                "@type": "CreativeWork",
                "name": "MIT License",
                "url": "https://spdx.org/licenses/MIT.html",
            },
        }
    )

    assert isinstance(model.license, CreativeWork)
    assert model.license.name == "MIT License"


def test_software_source_code_supports_creative_work_in_citation() -> None:
    model = CodeMeta.from_jsonld(
        {
            "@context": "https://w3id.org/codemeta/3.0",
            "@type": "SoftwareSourceCode",
            "name": "Tool",
            "citation": {
                "@type": "ScholarlyArticle",
                "name": "Smith et al. 2024",
                "url": "https://doi.org/10.1000/example",
            },
        }
    )

    assert isinstance(model.citation, ScholarlyArticle)
    assert model.citation.url == "https://doi.org/10.1000/example"


def test_software_source_code_supports_review() -> None:
    model = CodeMeta.from_jsonld(
        {
            "@context": "https://w3id.org/codemeta/3.0",
            "@type": "SoftwareSourceCode",
            "name": "Tool",
            "review": {
                "@type": "Review",
                "reviewBody": "Great software.",
                "reviewAspect": "Quality",
            },
        }
    )

    assert isinstance(model.review, Review)
    assert model.review.review_body == "Great software."


def test_same_as_parses_and_serializes() -> None:
    model = CodeMeta.from_jsonld(
        {
            "@context": "https://w3id.org/codemeta/3.0",
            "@type": "SoftwareSourceCode",
            "name": "Tool",
            "sameAs": "https://example.org/mirror",
        }
    )

    assert model.same_as == "https://example.org/mirror"
    assert model.to_jsonld()["sameAs"] == "https://example.org/mirror"


def test_codemeta_v3_rejects_non_v3_context() -> None:
    with pytest.raises(ValidationError):
        CodeMetaV3.from_jsonld(
            {
                "@context": "https://w3id.org/codemeta/4.0",
                "@type": "SoftwareSourceCode",
                "name": "Tool",
            }
        )


def test_software_source_code_preserves_non_v3_string_context() -> None:
    """SoftwareSourceCode is not version-locked and should preserve any context."""

    model = SoftwareSourceCode.from_jsonld(
        {
            "@context": "https://w3id.org/codemeta/4.0",
            "@type": "SoftwareSourceCode",
            "name": "Tool",
        }
    )

    assert model.context == "https://w3id.org/codemeta/4.0"
    assert model.to_jsonld()["@context"] == "https://w3id.org/codemeta/4.0"
