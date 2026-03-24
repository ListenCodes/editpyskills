import os
import tempfile
from pathlib import Path
from typing import Callable

from editpyskills.formatters.detect import run_formatter


def apply_validated_replace(
    target_path: str | Path,
    new_text: str,
    formatter: str | None,
    validator: Callable[[Path], object],
) -> tuple[str, str | None]:
    path = Path(target_path)
    temp_file = tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=path.parent,
        suffix=path.suffix,
        delete=False,
    )
    temp_path = Path(temp_file.name)
    try:
        with temp_file:
            temp_file.write(new_text)
        formatter_name, formatter_error = run_formatter(temp_path, formatter=formatter)
        validator(temp_path)
        os.replace(temp_path, path)
        return (formatter_name, formatter_error)
    except Exception:
        if temp_path.exists():
            temp_path.unlink()
        raise
