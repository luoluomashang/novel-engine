from __future__ import annotations

import os
import subprocess
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


class FileTransaction:
    def __init__(self) -> None:
        self._backups: list[tuple[Path, bytes | None]] = []
        self._seen: set[Path] = set()

    def write_text(self, path: Path, content: str) -> None:
        self._remember(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def delete_file(self, path: Path) -> None:
        self._remember(path)
        if path.exists():
            safe_unlink(path)

    def rollback(self) -> None:
        for path, original in reversed(self._backups):
            if original is None:
                if path.exists():
                    safe_unlink(path)
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(original)
        self._clear()

    def commit(self) -> None:
        self._clear()

    def _remember(self, path: Path) -> None:
        resolved = path.resolve()
        if resolved in self._seen:
            return
        self._seen.add(resolved)
        self._backups.append((resolved, resolved.read_bytes() if resolved.exists() else None))

    def _clear(self) -> None:
        self._backups.clear()
        self._seen.clear()


_ACTIVE_TRANSACTION: FileTransaction | None = None


def active_file_transaction() -> FileTransaction | None:
    return _ACTIVE_TRANSACTION


@contextmanager
def use_file_transaction(transaction: FileTransaction) -> Iterator[FileTransaction]:
    global _ACTIVE_TRANSACTION
    previous = _ACTIVE_TRANSACTION
    _ACTIVE_TRANSACTION = transaction
    try:
        yield transaction
    finally:
        _ACTIVE_TRANSACTION = previous


def safe_unlink(path: Path) -> None:
    try:
        path.unlink()
    except PermissionError:
        grant_windows_full_control(path)
        path.unlink()


def grant_windows_full_control(path: Path) -> None:
    if os.name != "nt":
        return
    user = os.environ.get("USERNAME") or os.environ.get("USER")
    if not user:
        return
    domain = os.environ.get("USERDOMAIN", "").strip()
    principal = f"{domain}\\{user}" if domain else user
    subprocess.run(
        ["icacls", str(path), "/grant", f"{principal}:F", "/C"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
