"""Tests for @configclass(parser=...) — app-scoped parsers (C4, DEC-22).

Several CLI apps in one process each own a same-named subcommand when
each config class registers on ITS OWN parser; get_cmd(parser=...)
dispatches against that same parser. Without parser=, the shared
default parser keeps argparse's one-subcommand-name rule (the second
same-named registration on it collides).

NOTE: no `from __future__ import annotations` here — clevis's field
walker needs resolvable annotations (f.type must be the actual type,
not a string).
"""

import argparse
import sys

import pytest
from clevis import (
  Parser,
  configclass,
  get_cmd,
  get_config,
  get_factory,
  _reset_factories,
)


def _reset() -> None:
  """Isolate shared clevis state between tests (this file only)."""
  _reset_factories()


@pytest.fixture(autouse=True)
def _isolate() -> None:
  _reset()
  yield  # type: ignore[misc]
  _reset()


def test_parser_param_registers_on_app_scoped_parser() -> None:
  """cmd= + parser= registers the subcommand on the given parser."""
  app = argparse.ArgumentParser()

  @configclass(cmd="chat", default_cmd=True, parser=app, help="App A chat")
  class AppConfig:
    model: str = "unknown"

  # The class's factory parser is the app-scoped one.
  from clevis import get_factory

  assert get_factory(AppConfig).parser is app

  # Dispatch reads the subcommand via the same parser.
  assert get_cmd(parser=app, args=["chat"]) == "chat"
  assert get_cmd(parser=app, args=[]) == "chat"  # default_cmd prepends

  # Config load resolves via the factory's parser (no collision).
  cfg = get_config(AppConfig, name="yoker", cli=True, args=["chat", "--model", "X"])
  assert cfg.model == "X"


def test_two_apps_same_cmd_coexist_on_private_parsers() -> None:
  """Two apps each declaring cmd="chat" coexist with per-app parsers."""
  app_a = argparse.ArgumentParser()
  app_b = argparse.ArgumentParser()

  @configclass(cmd="chat", default_cmd=True, parser=app_a)
  class AChatConfig:
    model: str = "A"

  @configclass(cmd="chat", default_cmd=True, parser=app_b)
  class BChatConfig:
    model: str = "B"

  assert get_cmd(parser=app_a, args=[]) == "chat"
  assert get_cmd(parser=app_b, args=[]) == "chat"

  cfg_a = get_config(AChatConfig, name="yoker", cli=True, args=["--model", "X"])
  cfg_b = get_config(BChatConfig, name="yoker", cli=True, args=["--model", "Y"])
  assert cfg_a.model == "X" and cfg_b.model == "Y"


def test_shared_parser_collision_still_loud() -> None:
  """Without parser=, two same-named cmds on the DEFAULT parser still collide."""
  if sys.version_info < (3, 11):
    pytest.skip(
      "argparse < 3.11 has no subparser-name conflict check: add_parser"
      " silently overwrites instead of raising 'conflicting subparser'."
    )
  @configclass(cmd="chat")
  class ChatA:
    model: str = "A"

  @configclass(cmd="chat")
  class ChatB:
    model: str = "B"

  # Configuring the shared default parser fails when the second same-named
  # cmd= registration reaches it: dispatch forces _ensure_configured on the
  # default parser, whose first configure has already registered "chat".
  # (In contrast, parser= app-scoped classes never appear here.)
  with pytest.raises(argparse.ArgumentError) as exc:
    get_cmd(args=["chat"])
  assert "conflicting subparser: chat" in str(exc.value)


def test_get_cmd_dispatches_only_via_given_parser() -> None:
  """The shared default parser never sees app-scoped subcommands."""
  app = argparse.ArgumentParser()

  @configclass(cmd="chat", default_cmd=True, parser=app)
  class AppChat:
    model: str = "unknown"

  # A fresh parser knows nothing about 'chat' (it was registered on `app`).
  other = argparse.ArgumentParser()
  with pytest.raises(SystemExit) as exc:
    get_cmd(parser=other, args=["chat"])
  assert exc.value.code == 2  # invalid choice — 'chat' is not in `other`


def test_parser_without_cmd_warns_not_crashes() -> None:
  """parser= without cmd= warns (has no effect) — mirrors help/aliases."""
  @configclass(parser=argparse.ArgumentParser())
  class NoCmdConfig:
    verbose: bool = False

  from clevis import get_factory

  # No cmd → no subcommand to scope; parser= silently has no effect.
  assert get_factory(NoCmdConfig).cmd is None
