"""Offline custody of consented study records. Never import into a matcher."""


class StudyError(ValueError):
    """Safe refusal. Never attach operator inputs or local data."""


def require(condition):
    if not condition:
        raise StudyError("Study operation unavailable")
