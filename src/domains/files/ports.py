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
