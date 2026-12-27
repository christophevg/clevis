"""
Type stubs for clevis - Configuration management for Python projects.

Provides type hints for IDE autocompletion and static type checking.
"""

from argparse import Action, Namespace
from collections.abc import Callable
from dataclasses import Field, dataclass
from enum import Enum
from pathlib import Path
from typing import Any, BinaryIO, Protocol, TypedDict, TypeVar, runtime_checkable

from clevis.keyring import KeyringError as KeyringError

# Type Variables

T = TypeVar("T")

__version__: str
"""Package version (e.g. "0.8.0")."""

# TOML Configuration File Constants

TOML_EXT: str
USER_CONFIG_TEMPLATE: str
PROJECT_CONFIG_TEMPLATE: str

# Security Types

class SecurityAction(Enum):
  """Action to take when security check fails."""

  DONT_CHECK = "dont_check"
  LOG = "log"
  REJECT = "reject"

class SecurityConfig(TypedDict, total=False):
  """Configuration for security checks."""

  file_permissions: SecurityAction
  directory_permissions: SecurityAction

class SecurityError(Exception):
  """Raised when a security check fails."""

  path: str
  check: str

  def __init__(self, message: str, path: str, check: str) -> None: ...

# Protocols

class Parser(Protocol):
  """
  Protocol for argparse-compatible parsers.

  Any class implementing these methods can be used as a parser for Clevis configuration.
  """

  def add_argument(
    self,
    *name_or_flags: str,
    action: Any = ...,
    default: Any = ...,
    type: Any = ...,
    help: Any = ...,
    dest: Any = ...,
    **kwargs: Any,
  ) -> Any:
    """Add an argument to the parser."""
    ...

  def add_subparsers(self, **kwargs: Any) -> Any: ...
  def parse_args(self, args: list[str] | None = None) -> Namespace:
    """Parse arguments and return a Namespace."""
    ...

  def parse_known_args(self, args: list[str] | None = None) -> tuple[Namespace, list[str]]:
    """Parse known arguments, returning (namespace, unknown_args)."""
    ...

class SubParser(Protocol):
  """Protocol for sub-parser management."""

  required: bool

  def add_parser(
    self,
    name: str,
    help: str | None = ...,
    aliases: list[str] | None = ...,
    **kwargs: Any,
  ) -> Parser:
    """Add a subparser with optional help and aliases."""
    ...

# Classes

@dataclass
class Factory:
  """
  Configuration factory for a dataclass.

  Collects parser configuration for deferred setup, allowing orchestration
  code to customize prefixes and parsers before configuration loading.
  """

  config_class: type
  prefix: str | None = None
  parser: Parser = ...
  cmd: str | None = None
  help: str | None = None
  aliases: list[str] | None = None
  config: str | None = None
  default_cmd: bool = False
  sub_parser: Parser | None = ...

  _configured: bool = False

  def configure_parser(self) -> None:
    """
    Configure the parser with arguments for this config class.

    Called automatically on first get_config() - usually not called directly.
    """
    ...

  def get_args(self, args: list[str] | None = None) -> dict[str, Any]:
    """
    Parse CLI arguments and return as dictionary.

    Args:
      args: CLI arguments (defaults to sys.argv[1:])

    Returns:
      Dictionary with dotted keys (e.g., {"database.host": "localhost"}).
      If prefix is set, keys are stripped of the prefix.
    """
    ...

  def list_fields(
    self, clz: type | None = None, path: list[str] | None = None
  ) -> list[tuple[Field[Any], list[str]]]:
    """
    Recursively list all fields in nested dataclasses.

    Args:
      clz: The dataclass to inspect (defaults to self.config_class)
      path: Current path in the hierarchy (used for recursion)

    Returns:
      List of (field, path) tuples for each leaf field.
    """
    ...

class ConfigError(Exception):
  """Raised when configuration is missing or invalid."""

  message: str
  field_path: str
  config_name: str
  suggest_cli: bool

  def __init__(
    self,
    message: str,
    field_path: str,
    config_name: str,
    suggest_cli: bool = ...,
  ) -> None: ...

# Config Override Cascade (P1-006)

@runtime_checkable
class ConfigProvider(Protocol):
  """Callable protocol that provides a configuration dict.

  Each provider owns its own security/validation and raises on failure.
  """

  def __call__(self) -> dict[str, Any]:
    """Return a configuration dict. Raise on failure."""
    ...

class FileConfigProvider:
  """Shared base for file-based TOML config providers.

  Encapsulates the TOCTOU-safe FD access pattern and directory/file
  permission checks. Subclass this to get security checks for free when
  loading TOML from non-standard paths.
  """

  _path_template: str

  def __init__(
    self,
    name: str,
    security: SecurityConfig | None = ...,
  ) -> None: ...
  def _root_dir(self) -> Path: ...
  def _resolve_path(self, name: str) -> Path: ...
  def __call__(self) -> dict[str, Any]: ...

class UserConfigProvider(FileConfigProvider):
  """ConfigProvider that loads user-level TOML (~/.{name}.toml).

  Owns its own security checks (file and directory permissions, TOCTOU-safe
  FD access). If the file does not exist, returns an empty dict.
  """

  def __init__(
    self,
    name: str,
    security: SecurityConfig | None = ...,
  ) -> None: ...
  def __call__(self) -> dict[str, Any]: ...

class ProjectConfigProvider(FileConfigProvider):
  """ConfigProvider that loads project-level TOML (./{name}.toml).

  Owns its own security checks (file and directory permissions, TOCTOU-safe
  FD access). If the file does not exist, returns an empty dict.
  """

  def __init__(
    self,
    name: str,
    security: SecurityConfig | None = ...,
  ) -> None: ...
  def __call__(self) -> dict[str, Any]: ...

DEFAULT_CASCADE: tuple[type[ConfigProvider], ...]
"""Default cascade of provider classes (user-TOML, then project-TOML)."""

def build_default_cascade(
  name: str,
  security: SecurityConfig | None = ...,
  user: bool = ...,
  project: bool = ...,
) -> list[ConfigProvider]:
  """Build a list of default ConfigProvider instances.

  Instantiates DEFAULT_CASCADE classes with the given name and security,
  filtered by user/project flags.
  """
  ...

def deep_merge(
  base: dict[str, Any],
  overlay: dict[str, Any],
) -> dict[str, Any]:
  """Recursively merge overlay onto base, returning a new dict.

  Nested dicts are merged recursively; all other types (lists, scalars) are
  replaced by the overlay value. Inputs are not modified.
  """
  ...

# Public TOML API (P1-006)

def load(fp: BinaryIO) -> dict[str, Any]:
  """Load TOML from a binary file object. Drop-in for tomllib.load.

  RAW parser — no security checks.
  """
  ...

def loads(s: str) -> dict[str, Any]:
  """Load TOML from a string. Drop-in for tomllib.loads.

  RAW parser — no security checks.
  """
  ...

# Descriptive aliases
load_toml: Callable[[BinaryIO], dict[str, Any]]
loads_toml: Callable[[str], dict[str, Any]]

# Public Security Helpers (P1-006)

def check_file_permissions(
  path: Path,
  action: SecurityAction,
) -> tuple[bool, int | None]:
  """Check if file has secure permissions (owner-only readable), TOCTOU-safe.

  Returns (check_passed, file_descriptor). Caller must close fd if not None.
  """
  ...

def check_directory_permissions(
  path: Path,
  action: SecurityAction,
) -> bool:
  """Check if parent directory is world-writable.

  Returns True if check passes or is skipped. Raises SecurityError on REJECT.
  """
  ...

def load_toml_from_fd(fd: int) -> dict[str, Any]:
  """Load TOML from a file descriptor.

  Wraps the fd in a file object for the TOML parser. The file object takes
  ownership of the fd and closes it.
  """
  ...

def load_toml_file(
  path: Path,
  security: SecurityConfig | None = ...,
) -> dict[str, Any]:
  """Securely load a TOML file with Clevis's default security checks.

  Combines directory check, TOCTOU-safe file check, and TOML parsing.
  Returns empty dict if file does not exist.
  """
  ...

# Functions

def get_config(
  clz: type[T],
  name: str = ...,
  user: bool = ...,
  project: bool = ...,
  cli: bool = ...,
  args: list[str] | None = ...,
  security: SecurityConfig | None = ...,
  cascade: list[ConfigProvider] | None = ...,
  overrides: dict[str, Any] | None = ...,
) -> T:
  """
  Load configuration from TOML files and CLI arguments.

  Middle cascade:
      When ``cascade`` is None (default), the default cascade (user-TOML,
      project-TOML) is used, filtered by the user/project flags. When
      ``cascade`` is a list of ConfigProvider instances, those providers
      replace the default middle layers and user/project flags are ignored.

  The middle cascade uses deep merge (recursive dict merge). CLI args are a
  fixed last step with list-append semantics.

  Args:
      clz: The dataclass type to populate
      name: Configuration file name (without .toml extension)
      user: Whether to load user-level config(~/.{name}.toml). Ignored when
          ``cascade`` is provided.
      project: Whether to load project-level config (./{name}.toml). Ignored
          when ``cascade`` is provided.
      cli: Whether to parse CLI arguments from sys.argv (default: True)
      args: Optional list of CLI arguments (overrides sys.argv when provided)
      security: Security check configuration for the default providers. If
          None, defaults to maximally strict (reject on all security issues).
          Ignored when ``cascade`` is provided.
      cascade: Optional list of ConfigProvider instances replacing the
          default middle layers. When provided, ``user``/``project`` and
          ``security`` are ignored.
      overrides: Optional dict deep-merged AFTER the middle cascade and
          BEFORE CLI args, i.e. TOML < overrides < CLI (CLI wins).

  Returns:
      An instance of the dataclass with merged configuration

  Raises:
      ConfigError: If required fields are missing or values have wrong type
      SecurityError: If security checks fail (when action="reject")
      ImportError: If no TOML parser is available
  """
  ...

def get_factory(clz: type) -> Factory:
  """
  Get the Factory for a configuration class.

  Returns the same Factory instance for a given class (singleton pattern).
  Creates a new Factory if one doesn't exist.

  Args:
    clz: The dataclass type to get a factory for.

  Returns:
    Factory instance for the given class.
  """
  ...

def get_cmd(parser: Any = None, args: list[str] | None = None) -> str | None:
  """
  Get the active subcommand name from parsed arguments.

  Args:
    parser: Optional parser to use (defaults to _default_parser)
    args: Optional list of CLI arguments (for testing)

  Returns:
    The subcommand name or None if no subcommand was used.
  """
  ...

def get_sub_parser(parser: Parser) -> SubParser:
  """
  Get or create a sub-parser for a given parser.

  Args:
    parser: The parser to get a sub-parser for.

  Returns:
    The SubParser instance for adding subcommands.
  """
  ...

def apply_to_dict(args: dict[str, Any], dct: dict[str, Any]) -> None:
  """
  Apply dotted command line arguments to a nested dictionary.

  Modifies the dictionary in-place, creating nested structure as needed.

  Args:
      args: Dictionary with dotted keys (e.g., "database.host")
      dct: Target dictionary to modify
  """
  ...

def unpack_type(type_def: type) -> type:
  """
  Given a type, if a union type, return the not-None type (dataclass).

  For Optional[T] or T | None, returns T.
  For non-union types, returns the type as-is.

  Args:
      type_def: The type to unpack

  Returns:
      The non-None type from a union, or the type itself

  Raises:
      ValueError: If union has more than 2 types (not supported yet)
  """
  ...

@overload
def configclass(cls: type[T]) -> type[T]: ...


@overload
def configclass(
  *,
  cmd: str,
  help: str | None = None,
  aliases: list[str] | None = None,
  config: str | None = None,
  default_cmd: bool = False,
  parser: Parser | None = None,
) -> Callable[[type[T]], type[T]]: ...


def configclass(
  cls: type[T] | None = None,
  cmd: str | None = None,
  help: str | None = None,
  aliases: list[str] | None = None,
  config: str | None = None,
  default_cmd: bool = False,
  parser: Parser | None = None,
) -> type[T] | Callable[[type[T]], type[T]]:
  """
  Decorator that registers a dataclass with Clevis's factory system.

  Applies @dataclass to the class and registers it with get_factory().

  Usage::

    @configclass
    class MyConfig:
      name: str = "default"

  This is equivalent to::

    @dataclass
    class MyConfig:
      name: str = "default"

    get_factory(MyConfig)  # register

  Args:
    cls: The class to decorate (when used without parentheses)
    cmd: Optional subcommand name for this config
    help: Optional help text for the subcommand
    aliases: Optional list of alternative names for the subcommand
    config: Optional TOML extraction key (requires cmd)
    default_cmd: If True, this subcommand runs when no subcommand is given (requires cmd)
    parser: Optional app-scoped parser for this class's subcommand (requires cmd).
      Pass the SAME parser to get_cmd() for dispatch.

  Returns:
    The decorated class (now a dataclass).
  """
  ...

def _reset_factories() -> None:
  """
  Clear all registered factories and configured parsers.

  For testing only - ensures test isolation by resetting global state.
  Creates a fresh default parser.
  """
  ...
