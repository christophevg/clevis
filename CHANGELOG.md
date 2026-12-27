# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## 0.9.1 (2026-12-27)

### Fixed

- Type stubs/runtime typing: the `Parser` protocol is now *structurally
  satisfied* by `argparse.ArgumentParser` itself. Two defects made the
  `parser=` overload unusable from external (mypy) consumers:
  - `parse_known_args` was declared `tuple[Namespace, list[str]]`
    (typeshed stamps the second slot `Namespace`; runtime returns
    `list[str]`) — now `tuple[Namespace, Any]`.
  - `add_subparsers` was declared as a `**kwargs: Any` protocol method,
    which argparse's overloads can never satisfy — now a read-only
    property returning `Any` (satisfied by methods and attributes).
  - Side effect: the `type: ignore[return-value]` on
    `get_default_parser` became unnecessary and was removed.

## 0.9.0 (2026-12-27)

### Changed

- **Breaking**: project-level config files (e.g. `./yoker.toml`) now accept
  mode 644 and any stricter mode — fresh clones no longer trip
  `SecurityError: file permissions too open`. The file-permission check is
  now a permission *ceiling*: `UserConfigProvider` keeps the owner-only
  `0o600` default (secrets belong there), `ProjectConfigProvider` relaxes to
  `0o644`; files *writable* by group/other are still rejected at both levels.
  Re-tighten via the new `SecurityConfig["file_permissions_ceiling"]` key
  (e.g. `0o600`) — also honored by `load_toml_file`.

### Fixed

- Type stub: added the missing `overload` import (ruff F821/F811 in
  `src/clevis/__init__.pyi`).

## 0.8.0 (2026-11-23)

### Added

- **Keyring Interpolation**: `${keyring:service/username}` placeholders in TOML
  configuration files are expanded against the system keyring before parsing.
  - Clevis-owned pre-parse pass: works with every TOML backend (envtoml,
    tomlev, tomli, tomllib) — no backend support required.
  - `keyring` is imported lazily — only when a placeholder is actually
    encountered. Installs that never use the syntax stay dependency-free.
  - Missing package or missing entry raises a clear error
    (`clevis.keyring.KeyringError`, re-exported as `clevis.KeyringError`).
  - Syntax splits on the FIRST `/`: the username may contain `/`.
  - New `clevis` console command:
    `clevis keyring set <service> <username>` stores secrets interactively
    via getpass — no secrets in shell history. Requires the new `keyring`
    extra (`pip install clevis[keyring]`).
  - `clevis cat <file>` dumps a TOML file as fully interpreted by Clevis
    (keyring + env-var interpolation applied) as JSON — a debug helper for
    config loading issues.
- **rich dependency**: `rich` is now a core runtime dependency (>=15.0.0),
  used for pretty-printed output in the bundled examples.

## 0.7.0 (2026-07-15)

### Added

- **Configurable Default Subcommand**: `@configclass` now accepts a `default_cmd`
  parameter. When True (requires `cmd`), the subcommand runs automatically when no
  subcommand is specified on the CLI.

- **Configurable Config Override Cascade**: `get_config()` now accepts an
  optional `cascade` parameter — a list of `ConfigProvider` instances that
  replace the default middle layers (user-TOML and project-TOML).
  - `ConfigProvider` Protocol: zero-argument callable returning a dict, owning
    its own security and raising on failure
  - `UserConfigProvider` and `ProjectConfigProvider`: default provider classes
    encapsulating the existing TOCTOU-safe file permission checks (public API,
    reusable building blocks for custom cascades)
  - `DEFAULT_CASCADE`: tuple of default provider classes
    `(UserConfigProvider, ProjectConfigProvider)`
  - `deep_merge`: public recursive dict merge function for consistent merging
    across custom providers
  - Custom providers can contribute `[cmd]` sections consolidated by deep merge
  - When `cascade` is provided, `user`/`project` flags and `security` are
    ignored (each provider owns its security); an info log is emitted when
    `security` is also supplied

- **Public TOML API**: `load(fp)` and `loads(s)` functions exposed with
  stdlib-compatible signatures (drop-in for `tomllib.load`/`tomllib.loads`).
  - `load_toml`/`loads_toml` aliases also available for discoverability
  - These are RAW parsers with NO security checks, matching stdlib conventions.
    Use `get_config()` or `UserConfigProvider`/`ProjectConfigProvider` for
    secure file loading.

### Changed

- **BREAKING: Shallow → Deep Merge**: The merge of user-level and project-level
  TOML files changed from shallow (`dict.update`) to deep (recursive dict merge).
  Nested tables are now merged key-by-key instead of being replaced wholesale.
  A project TOML `[database]` section now adds to (not replaces) the user TOML
  `[database]` section. Users who relied on wholesale replacement should provide
  all keys in the overriding TOML section. List fields are still replaced (not
  appended) in the cascade layer; only CLI args append to lists.
  - **Security note**: Deep merge allows a config source to override individual
    nested fields without replacing the entire section. A compromised config
    file can surgically modify security-relevant settings (e.g., `ssl_mode`,
    `verify_certificates`) while preserving other fields from earlier sources.
    Applications with security-sensitive nested config should review their
    config cascade trust model.

## 0.6.0 (2026-06-29)

### Added

- **CLI Field Exclusion**: Dataclass fields can now be hidden from CLI argument generation
  - Set `metadata={"cli": False}` on a dataclass field to exclude it from the CLI
  - Field remains loadable via TOML, env, and defaults; only CLI args are suppressed
  - Nested dataclass fields with `cli=False` skip the entire subtree
- **register_field metadata parameter**: `register_field()` gained a keyword-only `metadata` param
  - Pass `{"cli": False}` to register runtime fields excluded from CLI
  - Defaults to `{}`, preserving previous behavior (backward compatible)

### Changed

- **Single CLI Walker**: Refactored field enumeration into a single `_iter_cli_fields` walker
  - One source of truth for CLI-visible fields; all consumers (parser config, `list_fields`, `list_fields_with_owners`) route through it
  - Exclusion logic centralized in `_is_cli_excluded` (strict `is False` identity check)
- **ConfigError suggest_cli hardening**: CLI suggestions in error messages are now suppressed for excluded field paths via `_is_field_path_excluded`

## 0.5.0 (2026-06-12)

### Added

- **CLI Argument Aliases**: Support for short-form CLI arguments via `metadata["cli_aliases"]`
  - Define multiple names for the same argument (e.g., `["-v", "--verbose"]`)
  - Improved CLI ergonomics for frequently used options
- **List-Append CLI Behavior**: Intelligent merging of CLI list arguments with TOML configuration
  - `--field X --field Y` appends values to TOML base
  - `--no-field` clears the list (sets to empty)
  - Automatic list field detection and merging
- **Dynamic Field Registration**: Runtime field registration for plugin architectures
  - `register_field()` function to add fields after dataclass definition
  - Enables plugin systems that extend configuration schema
  - Field owner tracking for introspection
- **Security Parameter**: File permission validation configuration
  - `SecurityAction` enum: `DONT_CHECK`, `LOG`, `REJECT`
  - `SecurityConfig` typed dict for granular control
  - TOCTOU-safe checks using file descriptors
- **Factory Pattern**: Multi-module orchestration support
  - `get_factory(clz)` returns singleton Factory for each config class
  - `@configclass` decorator combines `@dataclass` with factory registration
  - Custom prefix and parser configuration per class
- **Subcommand Support**: CLI subcommands with help and aliases
  - `cmd`, `help`, and `aliases` parameters in `@configclass`
  - `get_cmd()` function to retrieve active subcommand
  - Proper TOML section extraction for subcommands

### Changed

- **Test Coverage**: Achieved 92% test coverage
- **Code Quality Polish**:
  - Refactored ParserRegistry for cleaner API
  - Lazy initialization improvements
  - Extracted constants and helper functions
- **Documentation**: Consolidated and improved documentation structure

## 0.4.0 (2026-06-09)

### Added

- **Dynamic Field Registration API (P2-007)**: New `register_field()` function enables runtime field registration for plugin systems
  - Register new configuration fields after dataclass definition
  - Support for plugins that extend configuration schema
  - Enhanced introspection with `field.owner` tracking
- **Plugin System Capabilities**: Infrastructure for extending configuration schemas dynamically
  - Field registration API for third-party extensions
  - Example plugins demonstrating dynamic registration
- **Enhanced Subcommand Validation**: Validation that subcommand configs are not nested incorrectly
  - Prevents configuration schema errors
  - Better error messages for nested configuration issues

### Fixed

- **Nested Config Handling**: Fixed duplicate CLI args from nested configs
  - Tracks `nested_prefix` for config hierarchy
  - Prevents argument duplication in subcommands
- **Dynamic Registration**: Resolved repr and TOML loading issues
  - Fixed factory creation in `register_field` check
  - Correct TOML config extraction for subcommands

### Changed

- **Documentation**: Comprehensive documentation upgrade with examples
  - Added API review and field owner tracking tests
  - New examples: environment, validation, library_mode, simple plugin registration
  - Examples README index for better navigation
  - Improved consistency across documentation

### Added

- **Factory Pattern for Multi-Module Configuration (P2-001)**: New `Factory` class and `configclass` decorator enable orchestration code to customize prefixes and parsers before configuration loading
  - `get_factory(clz)` returns singleton Factory for each config class
  - `@configclass` decorator combines `@dataclass` with factory registration
  - Support for subcommands with `cmd`, `help`, and `aliases` parameters
- **Security Parameter for Config Validation (P2-002)**: New `security` parameter in `get_config()` controls file/directory permission checks
  - `SecurityAction` enum: `DONT_CHECK`, `LOG`, `REJECT`
  - `SecurityConfig` typed dict for configuring security behavior
  - `SecurityError` exception for rejected configs
  - TOCTOU-safe file permission checks using file descriptors
- **Type Stub Files for IDE Support (P2-004)**: Added `py.typed` marker and type stub files for better IDE autocomplete and type hints
- **Cookbook Documentation (P2-005)**: New documentation section with practical usage patterns and examples
- **Subcommand Help and Aliases (P2-006)**: Extended `configclass` decorator with `help` and `aliases` parameters for subcommand documentation

### Fixed

- Addressed code review issues for PR #9 (subcommand enhancements)
- Use LOG security in examples instead of REJECT
- Update tests to use `security=DONT_CHECK` for cleaner test isolation
- Restore formatted `ConfigError` messages after factory pattern changes

## 0.3.3 (2026-06-07)

### Added
- Support for `Literal["A", "B", "C"]` types with validation
- Support for container types: `list[T]`, `dict[K, V]`, `set[T]`, `tuple[T, ...]`
- Automatic conversion of TOML arrays to `tuple` and `set` types
- Support for nested dataclasses as dict values: `dict[str, DataclassType]`
- Compatibility with `frozen=True` dataclasses

### Changed
- Enhanced `unpack_type()` to properly handle container types and Literal types
- Updated `from_dict()` to use `Config(cast=[tuple, set])` for automatic type casting
- Improved type hints with `Union` and `get_origin` imports

### Fixed
- `unpack_type()` now correctly returns container types as-is instead of treating them as unions
- `unpack_type()` now correctly returns Literal types as-is for dacite validation

## 0.3.2 (2026-06-07)

### Added
- `config` parameter in `@configclass` decorator to specify TOML extraction key independently from CLI command name
- Support for reusing TOML sections across multiple CLI commands
- Ability to extract TOML configuration without CLI subcommand

### Changed
- Enhanced Factory class with `config` attribute for flexible TOML section extraction
- Improved documentation with examples of config parameter usage

## 0.3.1 (2026-06-07)

### Fixed
- Prevent cmd/prefix conflicts and root field leakage in subcommand configs
- Raise ConfigError when TOML section is not a table/dict
- Clear root-level fields before extracting subcommand section

### Added
- Comprehensive edge case and subcommand tests (51 tests)
- Example demonstrating subcommand configuration pattern

## 0.3.0 (2026-06-05)

### Added
- Security checks for configuration file permissions
- TOCTOU-safe file permission checking using file descriptors
- ConfigError with actionable error messages
- Support for subcommands in CLI applications
- `get_cmd()` function to retrieve active subcommand
- `cmd`, `help`, and `aliases` parameters in `@configclass` decorator
- Environment variable interpolation support (via envtoml and tomlev)
- Multiple TOML parser fallback (envtoml > tomlev > tomli > tomllib)

### Changed
- Improved error messages with field path and configuration suggestions
- Better handling of nested configuration classes

### Security
- Configuration files now reject group/other readable permissions by default
- World-writable directories are rejected by default
- Security checks can be configured via SecurityAction enum

## 0.2.0 (2026-05-30)

### Added

- **Optional CLI Support**: New `cli` parameter in `get_config()` allows disabling CLI argument parsing
  - Library mode: `cli=False` skips `sys.argv` parsing entirely
  - Testing: Cleaner test setup without CLI interference
  - Better error messages: Errors omit CLI suggestions when `cli=False`
- **PACKAGE.md**: Agent-ready documentation for AI assistants
- **Package badge**: Added pkgq PACKAGE.md badge to README

### Changed

- Switched from `uv publish` to `twine` for PyPI uploads
- Improved test coverage for CLI parsing behavior

### Fixed

- Fixed `test_cli_false_skips_sys_argv` to properly verify `sys.argv` is ignored
- Removed trailing blank line from `__init__.py`

## 0.1.0 (2026-05-30)

### Added

- Initial release
- Configuration management for Python projects with dataclass-based schemas
- TOML file support with layered configuration (user < project < CLI)
- Environment variable interpolation via envtoml/tomlev
- Auto-generated CLI arguments from dataclass fields
- Helpful, actionable error messages
