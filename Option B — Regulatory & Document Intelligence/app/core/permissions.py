
from typing import Final


ROLE_ACCESS_LEVELS: Final[dict[str, frozenset[str]]] = {
    "viewer": frozenset({
        "public",
    }),
    "analyst": frozenset({
        "public",
        "internal",
    }),
    "compliance_officer": frozenset({
        "public",
        "internal",
        "restricted",
    }),
}


def get_allowed_access_levels(role: str) -> frozenset[str]:
    """
    Return the document access levels allowed for a role.

    Raises:
        ValueError: If the supplied role is not recognized.
    """

    if not isinstance(role, str):
        raise ValueError("Role must be a string.")

    normalized_role = role.strip().lower()

    if normalized_role not in ROLE_ACCESS_LEVELS:
        raise ValueError(f"Unknown role: {role}")

    return ROLE_ACCESS_LEVELS[normalized_role]


def has_document_access(
    role: str,
    access_level: str,
) -> bool:
    """
    Check whether a role can access a document's access level.

    Raises:
        ValueError: If the supplied role is not recognized.
    """

    allowed_levels = get_allowed_access_levels(role)

    return access_level.strip().lower() in allowed_levels
