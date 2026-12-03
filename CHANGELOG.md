# Changelog

All notable changes to `pydantic-codemeta` are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html).
See [the release policy](docs/specs/release-policy.md) for the full versioning
rules and release process.

## [Unreleased]

## [0.3.0] - 2026-12-03

### Added

- Read a role’s author through the typed `Role.author_link` property while
  preserving the submitted JSON-LD spelling.
- An opt-in `CodeMetaV4` binding with typed `encodingFormat` and the CodeMeta
  4.0 context. The open `CodeMeta` model continues to default to CodeMeta 3.0.
- Support for Grant funding objects, DefinedTerm development statuses, and
  CreativeWork build instructions alongside legacy string values.
- `WebApplication` support in software application relationships and explicit
  DateTime value objects for v4 embargo dates.
- The wheel ships a `py.typed` marker, and type checkers infer the exact
  context string for each versioned model. `to_jsonld()` returns
  `dict[str, JsonValue]` for typed downstream consumers.

### Fixed

- Preserve ID-only role author references and explicitly supplied actor types.
- Preserve nested v4 fields, including typed embargo dates, when serializing,
  reparsing, or adapting source-code relationships. A nested dependency containing only a name
  now dumps with `serialize_as_any=True` on Pydantic 2.8.
- Validate a nested open-model v4 record against the same binding as its
  JSON-LD mapping before attaching it to the parent.
- Preserve the distinction between omitted and explicitly null nested
  contexts in the v3 adapters.
- Include the repository metadata fixture in the standalone test image.

### Changed

- Concrete model types and versioned contexts are frozen after construction.
  Assigning to either field raises a Pydantic `ValidationError`.
- Refresh the dependency lockfile to the latest compatible stable releases.

### Deprecated

- `CodeMeta.from_legacy_jsonld()` and `CodeMetaV3.from_legacy_jsonld()` now
  emit a `DeprecationWarning` and will be removed in a future release.

## [0.2.0] - 2026-11-30

### Added

- A security policy with private vulnerability reporting through GitHub.

### Changed

- Require Pydantic 2.8 or newer within the 2.x series and test the minimum in CI.
- Share date validation across schema.org and CodeMeta fields.
- Refresh the dependency lockfile and remove unused direct dependencies.

### Fixed

- Accept multiple `Person` affiliations and preserve scalar and list forms
  when round-tripping CodeMeta records.
- Preserve subtype-specific JSON-LD fields such as `contentUrl` when serializing
  models in relationships that accept a generic `CreativeWork`.
- Run Docker Compose tests and package builds as the host user so generated
  files have the correct ownership.

## [0.1.0] - 2026-09-09

### Added

- Pydantic v2 models for CodeMeta 3.0 and schema.org vocabulary terms.
- `CodeMeta`, `CodeMetaV3`, `SoftwareSourceCode`, `SoftwareApplication`, and
  supporting schema.org models (`Person`, `Organization`, `CreativeWork`, ...).
- `from_jsonld()` and `to_jsonld()` for JSON-LD parsing and serialization.
- `normalize_jsonld_context()` and `migrate_legacy_codemeta()` for explicit
  context normalization and legacy migration.
- `CITATION.cff` and `codemeta.json` metadata.
- Docker-based test and packaging workflows.
- `make format` target to format Python and Markdown with `ruff` and `mdformat`.
- `make json-check` and `make json-format` targets to validate and canonicalize
  JSON files with `python -m json.tool`.
- `make cff-check` (with `make cff-validate` alias) target to validate
  `CITATION.cff` with the `ghcr.io/scicodes/cffconvert:v2026.08` container image.
- Dev dependencies for formatting: `ruff`, `mdformat`, `mdformat-gfm`,
  `mdformat-frontmatter`.
- Release policy governing Semantic Versioning 2.0.0 and the release process.
