"""Path normalization for local workspace files."""
import sys
from pathlib import Path


def canonical_local_root(path):
    """Resolve only macOS's system /var/folders alias, preserving user symlinks.

    macOS reports temporary paths under /var/folders even though the canonical
    location is /private/var/folders. A user-created link has a different
    resolved target and remains visible to the caller's symlink checks.
    """
    root = Path(path).absolute()
    text = root.as_posix()
    if sys.platform == "darwin" and text.startswith("/var/folders/"):
        canonical = root.resolve()
        if canonical.as_posix() == "/private" + text:
            return canonical
    return root
