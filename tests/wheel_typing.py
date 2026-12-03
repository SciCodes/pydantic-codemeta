"""Type-check this consumer against the installed wheel."""

from typing import Literal, assert_type

from pydantic import JsonValue

from pydantic_codemeta import CodeMetaV3, CodeMetaV4, Organization, Person, Role

assert_type(
    CodeMetaV3.from_jsonld({}).context, Literal["https://w3id.org/codemeta/3.0"]
)
assert_type(
    CodeMetaV4.from_jsonld({}).context, Literal["https://w3id.org/codemeta/4.0"]
)

payload = assert_type(CodeMetaV4.from_jsonld({}).to_jsonld(), dict[str, JsonValue])
assert_type(CodeMetaV4.from_jsonld(payload), CodeMetaV4)

assert_type(
    Role.from_jsonld({"schema:author": "urn:person:1"}).author_link,
    Person | Organization | str | None,
)
