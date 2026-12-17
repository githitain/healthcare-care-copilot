import uuid


def raw_object_key(filename: str) -> str:
    safe = filename.replace("/", "_").replace("\\", "_")[:180]
    return f"raw/{uuid.uuid4().hex}_{safe}"