"""Small text helpers shared by the agent and the scorer."""


def norm(text: str | None) -> str:
    """Lower-case and collapse whitespace, so quotes can be compared with their sources."""
    return " ".join((text or "").lower().split())
