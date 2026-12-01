"""Shared library for the Herdr <-> Orc bridge tools.

Modules:
  errors  exit codes and the single exception type the CLIs translate
  herdr   the Herdr client: socket JSON-RPC, CLI fallbacks, test overrides
  scope   project scopes: slug, resolution, workspace/pane lookups
  state   mailbox directory layout (scoped and legacy flat)
"""

__all__ = ["errors", "herdr", "scope", "state"]
