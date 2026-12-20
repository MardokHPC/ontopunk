"""Core service layer: all logic, the only write path, no printing, no argv parsing."""

from .model import OntoError
from .service import check, domain_detail, domain_list, init, review

__all__ = ["OntoError", "check", "domain_detail", "domain_list", "init", "review"]
