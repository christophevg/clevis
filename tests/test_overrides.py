"""Tests for get_config(overrides=...) — C5 (P1-013).

Program-provided override dict, deep-merged AFTER the middle cascade
(TOML) and BEFORE CLI args:  TOML < overrides < CLI  (CLI wins).

Primary consumer: yoker-core's manifest-aware config loader (agent.toml
overrides from a resolved source must beat user/project TOML yet remain
overridable on the CLI), replacing a hand-rolled reimplementation of the
cascade.

Two config shapes, deliberately split:

  - ``TomlCfg`` — a plain dataclass: fine for dict-merge tests (dacite
    from_dict), has NO registered CLI args (registration happens at
    @configclass decoration), so it must not be used with cli parsing.
  - ``CliCfg`` — @configclass on a MODULE-LOCAL parser (parser=, C4):
    hermetic CLI parsing; the shared default parser would fight other
    test files' registrations.
"""

from argparse import ArgumentParser
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path

import pytest
from clevis import (
  ConfigError,
  ProjectConfigProvider,
  configclass,
  get_config,
)

PARSER = ArgumentParser()
appconfig = partial(configclass, parser=PARSER)


@pytest.fixture(autouse=True)
def _ensure_cli_registration():
  """Re-assert CliCfg's registration before each test.

  Clevis's own suite calls ``_reset_factories()`` mid-run (e.g.
  test_bug_regression, test_security — alphabetically before this file),
  which wipes decoration-time factory state (cmd + parser= assignments).
  This is the LIVE demonstration of the C2 hardening issue (decorator
  metadata should survive registry resets). Until C2 lands, registration
  is re-asserted here so this file stays hermetic regardless of order.
  """
  from clevis import get_factory

  factory = get_factory(CliCfg)
  factory.cmd = "x"
  factory.parser = PARSER


@dataclass
class Agent:
  model: str = "unknown"
  timeout: int = 30


@dataclass
class TomlCfg:
  """Plain dataclass: dict-merge tests only (no registered CLI args)."""

  source: str = "default-source"
  dry_run: bool = False
  agent: Agent | None = None
  tags: list[str] = field(default_factory=list)


@appconfig(cmd="x", help="C5 test subcommand")
class CliCfg:
  """@configclass with a cmd on a module-local parser (hermetic CLI parsing).

  clevis's C4 contract: parser= applies only together with cmd= (an
  app-scoped parser exists to own subcommand namespaces), so the CLI-layer
  tests parse argv in cmd-mode shape: ["x", "--source", ...].
  """

  source: str = "default-source"
  dry_run: bool = False


class TestOverridesMergeOrder:
  """The contract: TOML < overrides < CLI."""

  def test_overrides_beat_defaults(self) -> None:
    """No TOML, no CLI: overrides fill the fields."""
    config = get_config(
      TomlCfg,
      name="test",
      user=False,
      project=False,
      cli=False,
      overrides={"source": "override-src"},
    )
    assert config.source == "override-src"

  def test_overrides_beat_project_toml(
    self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
  ) -> None:
    """Project TOML sets a value; overrides win."""
    project_file = tmp_path / "test.toml"
    project_file.write_text('source = "toml-src"\n')
    project_file.chmod(0o600)
    monkeypatch.setattr(Path, "cwd", lambda: tmp_path)
    config = get_config(
      TomlCfg,
      name="test",
      user=False,
      project=True,
      cli=False,
      overrides={"source": "override-src"},
    )
    assert config.source == "override-src"

  def test_cli_beats_overrides(self) -> None:
    """Both override and CLI set the same field: the CLI wins."""
    config = get_config(
      CliCfg,
      name="test",
      user=False,
      project=False,
      cli=True,
      args=["x", "--source", "cli-src"],
      overrides={"source": "override-src"},
    )
    assert config.source == "cli-src"

  def test_layered_field_split(
    self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
  ) -> None:
    """The full yoker scenario: TOML loses to override, override loses to
    CLI — different fields per layer."""
    project_file = tmp_path / "test.toml"
    project_file.write_text("dry_run = true\n")
    project_file.chmod(0o600)
    monkeypatch.setattr(Path, "cwd", lambda: tmp_path)
    config = get_config(
      CliCfg,
      name="test",
      user=False,
      project=True,
      cli=True,
      args=["x", "--source", "cli-src"],
      overrides={"source": "override-src"},
    )
    # source: toml(none) < override < cli
    assert config.source == "cli-src"
    # dry_run: set by TOML, untouched by override/CLI
    assert config.dry_run is True


class TestOverridesDeepMerge:
  """Nested dicts merge key-by-key; scalars and lists replace."""

  def test_nested_partial_dict_merges_key_by_key(self) -> None:
    """A nested override dict must not replace sibling defaults."""
    config = get_config(
      TomlCfg,
      name="test",
      user=False,
      project=False,
      cli=False,
      overrides={"agent": {"model": "llama3"}},
    )
    assert config.agent is not None
    assert config.agent.model == "llama3"
    assert config.agent.timeout == 30  # sibling default preserved

  def test_nested_value_over_toml(
    self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
  ) -> None:
    """Nested override beats TOML nesting; TOML sibling keys preserved."""
    project_file = tmp_path / "test.toml"
    project_file.write_text('[agent]\nmodel = "toml-model"\ntimeout = 99\n')
    project_file.chmod(0o600)
    monkeypatch.setattr(Path, "cwd", lambda: tmp_path)
    config = get_config(
      TomlCfg,
      name="test",
      user=False,
      project=True,
      cli=False,
      overrides={"agent": {"model": "override-model"}},
    )
    assert config.agent is not None
    assert config.agent.model == "override-model"
    assert config.agent.timeout == 99  # TOML sibling preserved

  def test_list_value_replaces_wholesale(self) -> None:
    """List overrides replace (same semantics as TOML-CLI lists)."""
    config = get_config(
      TomlCfg,
      name="test",
      user=False,
      project=False,
      cli=False,
      overrides={"tags": ["a", "b"]},
    )
    assert config.tags == ["a", "b"]


class TestOverridesEdgeCases:
  def test_overrides_none_is_noop(self) -> None:
    """Default None behaves exactly as before (no merge, no error)."""
    config = get_config(
      TomlCfg,
      name="test",
      user=False,
      project=False,
      cli=False,
    )
    assert config.source == "default-source"

  def test_overrides_empty_dict_is_noop(self) -> None:
    config = get_config(
      TomlCfg,
      name="test",
      user=False,
      project=False,
      cli=False,
      overrides={},
    )
    assert config.source == "default-source"

  def test_unknown_top_level_key_raises(self) -> None:
    """An override key that is not a dataclass field must fail loudly
    (dacite would silently drop it)."""
    with pytest.raises(ConfigError):
      get_config(
        TomlCfg,
        name="test",
        user=False,
        project=False,
        cli=False,
        overrides={"nonexistent_field": "x"},
      )

  def test_overrides_work_with_cascade(self) -> None:
    """overrides compose with a custom cascade (still TOML < overrides < CLI)."""
    config = get_config(
      TomlCfg,
      name="test",
      cli=False,
      cascade=[ProjectConfigProvider(str(Path(__file__).parent / "nonexistent.toml"))],
      overrides={"source": "override-with-cascade"},
    )
    assert config.source == "override-with-cascade"
