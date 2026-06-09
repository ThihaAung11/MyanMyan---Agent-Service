from pathlib import Path


class LocalFileStorage:
    def __init__(self, root: str) -> None:
        self.root = Path(root).expanduser().resolve()

    async def save(
        self,
        *,
        bucket: str,
        path: str,
        content: bytes,
        mime_type: str,
    ) -> None:
        del mime_type
        destination = (self.root / bucket / path).resolve()
        storage_root = (self.root / bucket).resolve()
        if storage_root not in destination.parents and destination != storage_root:
            raise ValueError("Invalid storage path")

        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)

    async def read(self, *, bucket: str, path: str) -> bytes:
        source = (self.root / bucket / path).resolve()
        storage_root = (self.root / bucket).resolve()
        if storage_root not in source.parents and source != storage_root:
            raise ValueError("Invalid storage path")
        return source.read_bytes()
