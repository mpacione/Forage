"""Content validation utilities for detecting binary/garbage content."""


def is_binary_content(content: str, threshold: float = 0.05) -> bool:
    """Detect if content is binary data (e.g. PDF bytes passed as text).

    Checks the ratio of non-printable characters (excluding common whitespace)
    against a threshold. Content with >5% non-printable characters is considered binary.

    Args:
        content: Text content to validate.
        threshold: Maximum allowed ratio of non-printable characters (default 0.05 = 5%).

    Returns:
        True if content appears to be binary, False otherwise.
    """
    if not content:
        return False

    non_printable = sum(
        1 for c in content
        if not c.isprintable() and c not in ('\n', '\r', '\t')
    )
    return (non_printable / len(content)) > threshold
