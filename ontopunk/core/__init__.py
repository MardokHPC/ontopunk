"""Core service layer: all logic, the only write path, no printing, no argv parsing."""

from .model import OntoError
from .service import (
    brief,
    certify_candidate,
    certify_page,
    check,
    demote_page,
    discard,
    domain_detail,
    domain_list,
    feedback,
    graph,
    init,
    list_candidates,
    note,
    page_detail,
    record_brief,
    review,
    search,
)

__all__ = [
    "OntoError",
    "brief",
    "certify_candidate",
    "certify_page",
    "check",
    "demote_page",
    "discard",
    "domain_detail",
    "domain_list",
    "feedback",
    "graph",
    "init",
    "list_candidates",
    "note",
    "page_detail",
    "record_brief",
    "review",
    "search",
]
