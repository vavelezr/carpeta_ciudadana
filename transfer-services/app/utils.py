import hashlib
def body_digest(body: dict) -> str:
    raw = str(sorted(body.items())).encode()
    return hashlib.sha256(raw).hexdigest()
