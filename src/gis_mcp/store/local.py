"""Local filesystem storage adapter.

Stores files directly on the local disk under a configurable root directory.
This is the default backend used when no cloud provider is configured.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from .base import StorageAdapter, StorageEntry


class LocalStorageAdapter(StorageAdapter):
    """Store files on the local filesystem.

    All logical paths are resolved against a single root directory
    (default ``~/.gis_mcp/data``), which is created on first use.
    """

    provider = "local"  # Backend identifier used by the factory

    def __init__(self, root: Optional[Path] = None):
        # Default to ~/.gis_mcp/data when no root is given; create it on demand
        if root is None:
            root = Path.home() / ".gis_mcp" / "data"
        self._root = Path(root).expanduser().resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    # --- Local-path bridging ---------------------------------------------

    def get_local_root(self) -> Path:
        return self._root

    def _resolve(self, path: str = "") -> Path:
        """Resolve a logical path to a real local path under the storage root."""
        clean = str(path or "").lstrip("/").replace("\\", "/")
        if not clean:
            return self._root
        return (self._root / clean).resolve()

    # --- Core read/write operations -------------------------------------

    def write_bytes(self, path: str, data: bytes) -> str:
        """Write bytes to ``path`` and return the logical stored path."""
        target = self._resolve(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return str(path).lstrip("/").replace("\\", "/")

    def read_bytes(self, path: str) -> bytes:
        """Read bytes from ``path``, raising FileNotFoundError if missing."""
        target = self._resolve(path)
        if not target.is_file():
            raise FileNotFoundError(f"File not found: {path}")
        return target.read_bytes()

    # --- Path queries ----------------------------------------------------

    def exists(self, path: str = "") -> bool:
        return self._resolve(path).exists()

    def is_file(self, path: str) -> bool:
        return self._resolve(path).is_file()

    def is_dir(self, path: str = "") -> bool:
        return self._resolve(path).is_dir()

    # --- Directory operations --------------------------------------------

    def ensure_dir(self, path: str) -> None:
        self._resolve(path).mkdir(parents=True, exist_ok=True)

    def list_dir(self, path: str = "") -> List[StorageEntry]:
        """List immediate children; a single file path yields a one-entry list."""
        target = self._resolve(path)
        if not target.exists():
            raise FileNotFoundError(f"Path not found: {path or 'root'}")

        # A file path is listed as a single file entry
        if target.is_file():
            stat = target.stat()
            clean = str(path).lstrip("/").replace("\\", "/")
            return [
                StorageEntry(
                    name=target.name,
                    path=clean,
                    type="file",
                    size=stat.st_size,
                    modified=stat.st_mtime,
                )
            ]

        # Otherwise walk the directory, returning entries sorted dirs-first
        entries: List[StorageEntry] = []
        for item in target.iterdir():
            stat = item.stat()
            relative = item.relative_to(self._root)
            entries.append(
                StorageEntry(
                    name=item.name,
                    path=str(relative).replace("\\", "/"),
                    type="file" if item.is_file() else "directory",
                    size=stat.st_size if item.is_file() else None,
                    modified=stat.st_mtime,
                )
            )
        entries.sort(key=lambda e: (e.type != "directory", e.name.lower()))
        return entries

    # --- Introspection ---------------------------------------------------

    def describe(self) -> str:
        return f"local:{self._root}"