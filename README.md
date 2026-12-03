# pydantic-codemeta

Pydantic v2 models for parsing, validating, and serializing [CodeMeta](https://codemeta.github.io/) JSON-LD metadata, with typed Python APIs and round-trip preservation of unknown properties.

## Features

- Typed CodeMeta and schema.org models built on Pydantic v2
- JSON-LD aliases such as `@context`, `@type`, and `codeRepository`
- Preservation of unknown JSON-compatible properties
- Explicit legacy CodeMeta migration without implicit document rewriting
- Version-specific context validation with `CodeMetaV3` and, in the development checkout, `CodeMetaV4`

## Requirements

- Python 3.11 or newer
- Pydantic 2.8 or newer within the 2.x series

## Installation

```bash
python -m pip install pydantic-codemeta
```

## Usage

Parse a CodeMeta document into a validated model and serialize it back to
JSON-LD:

```python
from pydantic_codemeta import CodeMeta

document = {
    "@context": "https://w3id.org/codemeta/3.0",
    "@type": "SoftwareSourceCode",
    "name": "Example",
    "codeRepository": "https://example.org/repository",
}

metadata = CodeMeta.from_jsonld(document)

assert metadata.code_repository == "https://example.org/repository"
assert metadata.to_jsonld()["codeRepository"] == document["codeRepository"]
```

Python attributes use snake_case names. `to_jsonld()` emits the corresponding
CodeMeta and schema.org aliases.

### Parsing Behavior

- `CodeMeta.from_jsonld()` preserves the supplied `@context` and defaults to
  CodeMeta 3.0 when it is omitted.
- In the development checkout, use `CodeMetaV4.from_jsonld(document)` for
  a 4.0 record. Each versioned model supplies its own default context and
  rejects a different explicit root context. A v3 record can refer to a
  dependency that declares its own v4 context.
- In the development checkout, assigning to a concrete model's `type` or a
  versioned model's `context` raises a Pydantic `ValidationError`. For example,
  changing a `Person` object's type to `Organization` would make its serialized
  identity disagree with the model that validated it. Ordinary metadata such
  as `name` remains editable.
- The v3 compatibility constructor `from_legacy_jsonld()` is deprecated and
  will be removed in a future release. Apply any needed rewrites before
  calling `from_jsonld()`.
- Unknown JSON-compatible properties survive parse and serialization round trips.

See the
[model specification](https://github.com/SciCodes/pydantic-codemeta/blob/main/docs/specs/codemeta-pydantic-v2.md)
for the complete field, context, migration, date, collision, and round-trip
contracts.

## Development

Install [uv](https://docs.astral.sh/uv/), then create the development
environment and run the test suite:

```bash
uv sync --locked
uv run --locked python -m pytest -q -s
```

Build and validate the distribution artifacts:

```bash
uv build
uv run --locked twine check dist/*
```

Docker-based checks are also available:

```bash
make docker-test
make docker-package
```

## TestPyPI rehearsal

See the [TestPyPI rehearsal instructions](https://github.com/SciCodes/pydantic-codemeta/blob/main/CONTRIBUTING.md#testpypi-rehearsal)
for setup and smoke testing. Publishing a GitHub Release triggers the
production PyPI upload through Trusted Publishing.

## Contributing

Contributions are welcome. See
[CONTRIBUTING.md](https://github.com/SciCodes/pydantic-codemeta/blob/main/CONTRIBUTING.md)
for development setup, testing, formatting, pull request guidelines, and the
release process.

## License

`pydantic-codemeta` is distributed under the
[MIT License](https://github.com/SciCodes/pydantic-codemeta/blob/main/LICENSE).
