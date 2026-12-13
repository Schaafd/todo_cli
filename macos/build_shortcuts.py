"""Extract Apple's non-executable action catalog from the Mac companion source."""

import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = [ROOT / "src/todo_cli/macos" / name for name in ("MacActions.swift", "TaskZenSearch.swift")]
ACTIONS = ("MacAddTask", "MacFindTasks", "MacOpenTask", "MacCompleteTask")


def build(dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        subprocess.run(
            [
                "xcodebuild",
                "-project",
                str(ROOT / "macos/TaskZenSearch.xcodeproj"),
                "-target",
                "TaskZenSearch",
                "-configuration",
                "Release",
                f"SYMROOT={work}/products",
                f"OBJROOT={work}/obj",
                "-quiet",
                "build",
            ],
            check=True,
        )
        app = work / "products/Release/TaskZenSearch.app"
        [catalog] = app.glob("Contents/**/Metadata.appintents")
        data = (catalog / "extract.actionsdata").read_bytes()
        for name in ACTIONS:
            if name.encode() not in data:
                raise SystemExit(f"Mac App Intents metadata is missing {name}.")
            print(f"Found {name} in the Mac App Intents catalog.")
        for path in catalog.rglob("*"):
            if path.is_symlink() or path.suffix in (".p8", ".dylib", ".swift", ".key", ".mobileprovision"):
                raise SystemExit("Unexpected resource in App Intents catalog.")
            if path.is_file():
                print(path.relative_to(app), path.stat().st_size)
        shutil.copytree(catalog, dest / "Metadata.appintents")
        (dest / "sources.sha256").write_text(
            "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT)}\n" for p in FILES)
        )


if __name__ == "__main__":
    build(Path(sys.argv[1]))
