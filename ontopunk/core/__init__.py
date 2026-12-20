"""Core service layer: all logic, the only write path, no printing, no argv parsing."""

from .model import OntoError
from .service import (
    certify_candidate,
    certify_page,
    check,
    demote_page,
    discard,
    domain_detail,
    domain_list,
    init,
    note,
    review,
)

__all__ = [
    "OntoError",
    "certify_candidate",
    "certify_page",
    "check",
    "demote_page",
    "discard",
    "domain_detail",
    "domain_list",
    "init",
    "note",
    "review",
]
