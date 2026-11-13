"""Walking-skeleton domain logic: pure, no I/O."""


def greeting(name: str = "world") -> str:
    """Return the greeting for ``name``; blank names fall back to "world"."""
    cleaned = name.strip()
    return f"Hello, {cleaned or 'world'}!"
