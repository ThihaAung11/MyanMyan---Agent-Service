from typing import Protocol


class FileStorage(Protocol):
    async def save(
        self,
        *,
        bucket: str,
        path: str,
        content: bytes,
        mime_type: str,
    ) -> None:
        """Implemented by infrastructure storage adapters."""

    async def read(self, *, bucket: str, path: str) -> bytes:
        """Return stored file bytes for worker-side validation."""
