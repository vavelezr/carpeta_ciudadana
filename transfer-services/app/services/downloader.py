import os, hashlib, aiofiles, httpx
from typing import Optional

STORAGE_DIR = "storage"

async def download_and_verify(url: str, sha256_expected: Optional[str]) -> str:
    os.makedirs(STORAGE_DIR, exist_ok=True)
    filename = url.split("/")[-1] or "file.bin"
    dest = os.path.join(STORAGE_DIR, filename)

    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
        r = await client.get(url)
        r.raise_for_status()
        async with aiofiles.open(dest, "wb") as f:
            await f.write(r.content)

    if sha256_expected:
        h = hashlib.sha256()
        async with aiofiles.open(dest, "rb") as f:
            content = await f.read()
            h.update(content)
        if h.hexdigest() != sha256_expected:
            raise ValueError("sha256_no_coincide")

    return dest
