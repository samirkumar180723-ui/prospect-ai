"""Application-level errors mapped to HTTP status codes in main.py."""
from __future__ import annotations


class WorkflowError(Exception):
    """An action was requested out of pipeline order or against policy.

    Examples: qualifying before researching, sending an unapproved draft.
    """

    status_code = 409


class NotFoundError(Exception):
    """Requested object does not exist."""

    status_code = 404
