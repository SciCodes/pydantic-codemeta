"""Typed schema.org and CodeMeta vocabulary terms used by the package."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime
from typing import TYPE_CHECKING, Annotated, Literal, TypeAlias

from pydantic import (
    BeforeValidator,
    Discriminator,
    Field,
    SerializeAsAny,
    SerializerFunctionWrapHandler,
    StrictBool,
    StrictFloat,
    StrictInt,
    Tag,
    TypeAdapter,
    field_serializer,
    field_validator,
)

from .base import JsonLdContext, PropertyValue, RawJsonObject, Thing

if TYPE_CHECKING:
    from .codemeta import CodeMetaV4


def _parse_iso_date(value: object) -> date | str | None:
    """Parse ISO dates while preserving other strings verbatim."""

    if value is None:
        return None
    if isinstance(value, datetime):
        raise ValueError("datetime values are not accepted for date fields")
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise ValueError("date fields accept only date objects or strings")
    try:
        return date.fromisoformat(value)
    except ValueError:
        return value


_DateOrString: TypeAlias = Annotated[
    date | str | None, BeforeValidator(_parse_iso_date)
]


_NON_CREATIVE_WORK_TYPES = {
    "Thing",
    "Person",
    "Organization",
    "Role",
    "ContactPoint",
    "PostalAddress",
    "ComputerLanguage",
    "PropertyValue",
}


class ContactPoint(Thing):
    """A schema.org contact point."""

    type: Literal["ContactPoint"] = Field("ContactPoint", alias="@type", frozen=True)
    contact_type: str | None = Field(None, alias="contactType")
    email: str | None = None


class PostalAddress(Thing):
    """A schema.org postal address."""

    type: Literal["PostalAddress"] = Field("PostalAddress", alias="@type", frozen=True)
    street_address: str | None = Field(None, alias="streetAddress")
    address_locality: str | None = Field(None, alias="addressLocality")
    address_region: str | None = Field(None, alias="addressRegion")
    postal_code: str | None = Field(None, alias="postalCode")
    address_country: str | None = Field(None, alias="addressCountry")


class Organization(Thing):
    """A schema.org organization."""

    type: Literal["Organization"] = Field("Organization", alias="@type", frozen=True)
    email: str | None = None
    contact_point: ContactPoint | list[ContactPoint] | None = Field(
        None, alias="contactPoint"
    )
    address: PostalAddress | str | None = None


class Person(Thing):
    """A schema.org person."""

    type: Literal["Person"] = Field("Person", alias="@type", frozen=True)
    email: str | None = None
    given_name: str | None = Field(None, alias="givenName")
    family_name: str | None = Field(None, alias="familyName")
    affiliation: Organization | str | list[Organization | str] | None = None
    contact_point: ContactPoint | list[ContactPoint] | None = Field(
        None, alias="contactPoint"
    )
    address: PostalAddress | str | None = None


_RoleAuthor: TypeAlias = Person | Organization | str
_ROLE_AUTHOR = TypeAdapter(_RoleAuthor)


def _role_link(actor: _RoleAuthor | None) -> _RoleAuthor | None:
    if (
        isinstance(actor, (Person, Organization))
        and actor.id is not None
        and actor.model_fields_set <= {"type", "id"}
    ):
        return actor.id
    return actor


class Role(Thing):
    """A schema.org role associating an agent with a contribution."""

    type: Literal["Role"] = Field("Role", alias="@type", frozen=True)
    role_name: str | None = Field(None, alias="roleName")
    start_date: _DateOrString = Field(None, alias="startDate")
    end_date: _DateOrString = Field(None, alias="endDate")
    author: _RoleAuthor | None = None

    @field_serializer("author", mode="wrap", when_used="json")
    def _serialize_author(
        self, actor: _RoleAuthor | None, handler: SerializerFunctionWrapHandler
    ):
        document = handler(actor)
        if (
            isinstance(actor, (Person, Organization))
            and actor.id is not None
            and actor.model_fields_set == {"id"}
        ):
            # The union selected an actor model without a submitted type.
            document.pop("@type", None)
            document.pop("type", None)
        return document

    @property
    def author_link(self) -> _RoleAuthor | None:
        """Read either author spelling without rewriting the submitted JSON-LD."""
        actor = _role_link(self.author)
        extras = self.model_extra or {}
        if "schema:author" not in extras:
            return actor
        linked = _role_link(_ROLE_AUTHOR.validate_python(extras["schema:author"]))
        if actor is not None and actor != linked:
            raise ValueError("Conflicting author and schema:author links")
        return linked


class ComputerLanguage(Thing):
    """A schema.org computer programming language."""

    type: Literal["ComputerLanguage"] = Field(
        "ComputerLanguage", alias="@type", frozen=True
    )


Agent: TypeAlias = Person | Organization | Role | str
AgentField: TypeAlias = Agent | list[Agent]
Party: TypeAlias = Person | Organization | str
PartyField: TypeAlias = Party | list[Party]
_GrantReference: TypeAlias = str | RawJsonObject


class CreativeWork(Thing):
    """Open CreativeWork relation model and base for known concrete subtypes.

    The type remains open so an unfamiliar CreativeWork subtype can retain its
    declared ``@type`` when it appears in a typed relationship field.
    """

    type: str = Field("CreativeWork", alias="@type")
    author: AgentField | None = None
    contributor: AgentField | None = None
    editor: Person | list[Person] | None = None
    publisher: PartyField | None = None
    copyright_holder: PartyField | None = Field(None, alias="copyrightHolder")
    copyright_year: StrictInt | None = Field(None, alias="copyrightYear")
    funder: PartyField | None = None
    sponsor: PartyField | None = None
    provider: PartyField | None = None
    producer: PartyField | None = None
    license: _CreativeWorkReference = None
    citation: SerializeAsAny[
        ScholarlyArticle
        | CreativeWork
        | str
        | list[ScholarlyArticle | CreativeWork | str]
        | None
    ] = None
    review: Review | str | None = None
    is_part_of: _CreativeWorkReference = Field(None, alias="isPartOf")
    has_part: _CreativeWorkReference = Field(None, alias="hasPart")
    encoding: MediaObject | list[MediaObject] | None = None
    keywords: str | list[str] | None = None
    position: StrictInt | str | None = None
    date_created: _DateOrString = Field(None, alias="dateCreated")
    date_modified: _DateOrString = Field(None, alias="dateModified")
    date_published: _DateOrString = Field(None, alias="datePublished")

    @field_validator("type")
    @classmethod
    def reject_known_non_creative_work_type(cls, value: str) -> str:
        if value in _NON_CREATIVE_WORK_TYPES:
            raise ValueError(f"{value} is not a CreativeWork type")
        return value


_CreativeWorkReference: TypeAlias = SerializeAsAny[
    CreativeWork | str | list[CreativeWork | str] | None
]


class MediaObject(CreativeWork):
    """A schema.org media object used by ``encoding``."""

    type: Literal["MediaObject"] = Field("MediaObject", alias="@type", frozen=True)
    content_url: str | None = Field(None, alias="contentUrl")
    encoding_format: str | None = Field(None, alias="encodingFormat")
    content_size: str | None = Field(None, alias="contentSize")


class DataFeed(CreativeWork):
    """A schema.org data feed used by ``supportingData``."""

    type: Literal["DataFeed"] = Field("DataFeed", alias="@type", frozen=True)
    data_feed_element: str | RawJsonObject | list[str | RawJsonObject] | None = Field(
        None, alias="dataFeedElement"
    )


class Review(CreativeWork):
    """A schema.org review."""

    type: Literal["Review"] = Field("Review", alias="@type", frozen=True)
    review_body: str | None = Field(None, alias="reviewBody")
    review_aspect: str | None = Field(None, alias="reviewAspect")


class ScholarlyArticle(CreativeWork):
    """A schema.org scholarly article."""

    type: Literal["ScholarlyArticle"] = Field(
        "ScholarlyArticle", alias="@type", frozen=True
    )


def _source_binding(value: object) -> str:
    from .codemeta import CODEMETA_V4_CONTEXT, CodeMetaV4

    if isinstance(value, Mapping):
        context = value.get("@context", value.get("context"))
        return "v4" if context == CODEMETA_V4_CONTEXT else "source"
    return "v4" if isinstance(value, CodeMetaV4) else "source"


def _versioned_source_input(value: object) -> object:
    from .codemeta import CODEMETA_V4_CONTEXT, CodeMetaV4

    if (
        isinstance(value, SoftwareSourceCode)
        and value.context == CODEMETA_V4_CONTEXT
        and not isinstance(value, CodeMetaV4)
    ):
        return value.to_jsonld()
    return value


_SourceNode: TypeAlias = Annotated[
    Annotated["CodeMetaV4", Tag("v4")] | Annotated["SoftwareSourceCode", Tag("source")],
    Discriminator(_source_binding),
    BeforeValidator(_versioned_source_input),
]
_SourceReference: TypeAlias = _SourceNode | str | list[_SourceNode | str] | None


class SoftwareSourceCode(CreativeWork):
    """Stable, version-neutral SoftwareSourceCode information model."""

    context: JsonLdContext = Field(None, alias="@context")
    type: Literal["SoftwareSourceCode"] = Field(
        "SoftwareSourceCode", alias="@type", frozen=True
    )
    code_repository: str | None = Field(None, alias="codeRepository")
    programming_language: (
        ComputerLanguage | str | list[ComputerLanguage | str] | None
    ) = Field(None, alias="programmingLanguage")
    runtime_platform: str | list[str] | None = Field(None, alias="runtimePlatform")
    target_product: (
        SoftwareApplication
        | WebApplication
        | str
        | list[SoftwareApplication | WebApplication | str]
        | None
    ) = Field(None, alias="targetProduct")
    application_category: str | list[str] | None = Field(
        None, alias="applicationCategory"
    )
    application_sub_category: str | list[str] | None = Field(
        None, alias="applicationSubCategory"
    )
    download_url: str | list[str] | None = Field(None, alias="downloadUrl")
    file_size: str | None = Field(None, alias="fileSize")
    install_url: str | list[str] | None = Field(None, alias="installUrl")
    memory_requirements: str | list[str] | None = Field(
        None, alias="memoryRequirements"
    )
    operating_system: str | list[str] | None = Field(None, alias="operatingSystem")
    permissions: str | list[str] | None = None
    processor_requirements: str | list[str] | None = Field(
        None, alias="processorRequirements"
    )
    release_notes: str | list[str] | None = Field(None, alias="releaseNotes")
    software_help: _CreativeWorkReference = Field(None, alias="softwareHelp")
    software_requirements: _SourceReference = Field(None, alias="softwareRequirements")
    software_version: str | None = Field(None, alias="softwareVersion")
    storage_requirements: str | list[str] | None = Field(
        None, alias="storageRequirements"
    )
    file_format: str | list[str] | None = Field(None, alias="fileFormat")
    is_accessible_for_free: StrictBool | None = Field(None, alias="isAccessibleForFree")
    version: (
        StrictInt | StrictFloat | str | list[StrictInt | StrictFloat | str] | None
    ) = None
    supporting_data: DataFeed | list[DataFeed] | None = Field(
        None, alias="supportingData"
    )

    # CodeMeta vocabulary terms, including schema.org terms adopted in v4.
    maintainer: AgentField | None = None
    build_instructions: _CreativeWorkReference = Field(None, alias="buildInstructions")
    continuous_integration: str | list[str] | None = Field(
        None, alias="continuousIntegration"
    )
    development_status: str | RawJsonObject | None = Field(
        None, alias="developmentStatus"
    )
    embargo_end_date: _DateOrString = Field(None, alias="embargoEndDate")
    funding: _GrantReference | list[_GrantReference] | None = None
    has_source_code: _SourceReference = Field(None, alias="hasSourceCode")
    is_source_code_of: (
        SoftwareApplication
        | WebApplication
        | str
        | list[SoftwareApplication | WebApplication | str]
        | None
    ) = Field(None, alias="isSourceCodeOf")
    issue_tracker: str | list[str] | None = Field(None, alias="issueTracker")
    readme: str | list[str] | None = None
    reference_publication: (
        ScholarlyArticle | str | list[ScholarlyArticle | str] | None
    ) = Field(None, alias="referencePublication")
    software_suggestions: _SourceReference = Field(None, alias="softwareSuggestions")


class SoftwareApplication(CreativeWork):
    """A schema.org SoftwareApplication model."""

    type: Literal["SoftwareApplication"] = Field(
        "SoftwareApplication", alias="@type", frozen=True
    )
    application_category: str | list[str] | None = Field(
        None, alias="applicationCategory"
    )
    application_sub_category: str | list[str] | None = Field(
        None, alias="applicationSubCategory"
    )
    operating_system: str | list[str] | None = Field(None, alias="operatingSystem")
    software_version: str | None = Field(None, alias="softwareVersion")
    download_url: str | list[str] | None = Field(None, alias="downloadUrl")
    install_url: str | list[str] | None = Field(None, alias="installUrl")
    memory_requirements: str | list[str] | None = Field(
        None, alias="memoryRequirements"
    )
    processor_requirements: str | list[str] | None = Field(
        None, alias="processorRequirements"
    )
    storage_requirements: str | list[str] | None = Field(
        None, alias="storageRequirements"
    )
    permissions: str | list[str] | None = None
    supporting_data: DataFeed | list[DataFeed] | None = Field(
        None, alias="supportingData"
    )


class WebApplication(SoftwareApplication):
    """A schema.org WebApplication model."""

    type: Literal["WebApplication"] = Field(
        "WebApplication", alias="@type", frozen=True
    )


_MODEL_TYPES_NAMESPACE = {"PropertyValue": PropertyValue}

CreativeWork.model_rebuild(_types_namespace=_MODEL_TYPES_NAMESPACE)
MediaObject.model_rebuild(_types_namespace=_MODEL_TYPES_NAMESPACE)
DataFeed.model_rebuild(_types_namespace=_MODEL_TYPES_NAMESPACE)
Review.model_rebuild(_types_namespace=_MODEL_TYPES_NAMESPACE)
ScholarlyArticle.model_rebuild(_types_namespace=_MODEL_TYPES_NAMESPACE)
SoftwareApplication.model_rebuild(_types_namespace=_MODEL_TYPES_NAMESPACE)
WebApplication.model_rebuild(_types_namespace=_MODEL_TYPES_NAMESPACE)
Role.model_rebuild(_types_namespace=_MODEL_TYPES_NAMESPACE)
Person.model_rebuild(_types_namespace=_MODEL_TYPES_NAMESPACE)
Organization.model_rebuild(_types_namespace=_MODEL_TYPES_NAMESPACE)
