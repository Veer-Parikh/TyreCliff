import json
import os
from collections.abc import Callable
from pathlib import Path
from tempfile import NamedTemporaryFile


def atomic_write(path: Path, write: Callable[[Path], None]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False) as handle:
        temporary = Path(handle.name)
    try:
        write(temporary)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def json_text(data: object) -> str:
    return json.dumps(data, indent=2, sort_keys=True) + "\n"
