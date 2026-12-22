#!/usr/bin/env python3
"""Thin wrapper for checkouts: delegates to ontopunk.install_chat.

Prefer ``onto install-chat`` (available after a pip/uv install). From a clone
this script keeps the same flags and behavior: --home, --no-agent-rules,
--no-agent-commands and --rules-only.
"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = str(Path(__file__).resolve().parent)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from ontopunk.install_chat import (  # noqa: E402
    ANTIGRAVITY_RULE_HEADER,
    AUTO_RULE_BEGIN,
    AUTO_RULE_BODY,
    AUTO_RULE_END,
    COMMANDS,
    COMMAND_MARKER,
    COMMAND_TARGETS,
    CURSOR_RULE_HEADER,
    NOOP_MESSAGE,
    RULE_TARGETS,
    InstallError,
    build_parser,
    install,
    install_agent_commands,
    install_agent_rules,
    main,
    run_install,
)

if __name__ == "__main__":
    sys.exit(main())
