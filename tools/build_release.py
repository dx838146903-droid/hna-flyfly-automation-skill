"""Build clean, reproducible ZIP packages for the HNA Skills."""

from __future__ import annotations

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
SKILLS = (
    "skills/hna-flyfly-route-runner",
    "skills/hna-flyfly-query-operator",
)
EXCLUDED_DIRS = {".git", ".venv", "__pycache__", "build", "dist"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".pyd", ".apk", ".aab"}


def package_files(skill_dir: Path):
    for path in sorted(skill_dir.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(skill_dir)
        if any(part in EXCLUDED_DIRS for part in relative.parts):
            continue
        if path.suffix.lower() in EXCLUDED_SUFFIXES:
            continue
        yield path, relative.as_posix()


def build(skill_relative: str, output_dir: Path) -> tuple[Path, int]:
    skill_dir = ROOT / skill_relative
    if not (skill_dir / "SKILL.md").is_file():
        raise SystemExit(f"Missing SKILL.md: {skill_dir}")
    output = output_dir / f"{skill_dir.name}.zip"
    output_dir.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        count = 0
        for path, relative in package_files(skill_dir):
            archive.write(path, relative)
            count += 1
    return output, count


def verify(archive_path: Path) -> None:
    forbidden = ("__pycache__/", ".pyc", ".pyo", ".apk", ".aab", ".git/")
    with ZipFile(archive_path) as archive:
        bad = [name for name in archive.namelist() if any(token in name for token in forbidden)]
    if bad:
        raise SystemExit(f"Forbidden files in {archive_path.name}: {', '.join(bad)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build clean HNA Skill ZIP packages")
    parser.add_argument("--output-dir", type=Path, default=ROOT)
    args = parser.parse_args()
    for skill in SKILLS:
        archive, count = build(skill, args.output_dir)
        verify(archive)
        print(f"{archive.name}: {count} files; clean archive verified")


if __name__ == "__main__":
    main()
