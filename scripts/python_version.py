"""Print the exact Python version required by the project."""

import re
import tomllib
from pathlib import Path


if __name__ == "__main__":
    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    with pyproject.open("rb") as file:
        requirement = tomllib.load(file)["project"]["requires-python"]

    match = re.fullmatch(r"==([0-9]+\.[0-9]+\.[0-9]+)", requirement)
    if match is None:
        raise SystemExit("requires-python must pin an exact Python patch version")
    print(match[1])
