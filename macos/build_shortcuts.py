"""Extract Apple's non-executable action catalog from the Mac companion source."""

import hashlib
import json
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
        output = dest / "Metadata.appintents"
        output.mkdir()
        for name in ("extract.actionsdata", "version.json"):
            path = catalog / name
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 512_000:
                raise SystemExit("Unexpected resource in App Intents catalog.")
            data = json.loads(path.read_bytes())
            if name == "extract.actionsdata":
                if set(data["actions"]) != set(ACTIONS) or len(data["autoShortcuts"]) != len(ACTIONS):
                    raise SystemExit("Expected exactly four Mac App Intents and shortcuts.")
                for action, record in data["actions"].items():
                    if (
                        record["fullyQualifiedTypeName"] != f"TaskZenSearch.{action}"
                        or record["effectiveBundleIdentifiers"]
                    ):
                        raise SystemExit("The catalog must work with every local profile.")
                    print(f"Found {action} in the Mac App Intents catalog.")
            print(path.relative_to(app), path.stat().st_size)
            shutil.copyfile(path, output / name)
        (dest / "sources.sha256").write_text(
            "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT)}\n" for p in FILES)
        )


def verify(folder: Path) -> None:
    shipped = FILES[0].parent / "Metadata.appintents"
    fresh = folder / "Metadata.appintents"
    new = json.loads((fresh / "extract.actionsdata").read_bytes())
    old = json.loads((shipped / "extract.actionsdata").read_bytes())
    # Xcode serializes unordered sets and dictionaries differently across
    # identical builds. Keep phrase, parameter and shortcut order significant.
    for document in (new, old):
        for action in document["actions"].values():
            # This dictionary is an alternating array of key, value pairs.
            # Sorting the whole array would lose the key/value associations.
            metadata = action.get("typeSpecificMetadata")
            if metadata:
                if len(metadata) % 2 or not all(isinstance(k, str) for k in metadata[::2]):
                    raise SystemExit("Unexpected action metadata structure.")
                action["typeSpecificMetadata"] = sorted(
                    zip(metadata[::2], metadata[1::2]), key=lambda pair: pair[0]
                )
            for parameter in action.get("parameters", []):
                if "resolvableInputTypes" in parameter:
                    parameter["resolvableInputTypes"].sort(key=lambda value: json.dumps(value, sort_keys=True))
    for key in ("actions", "autoShortcuts", "autoShortcutProviderMangledName", "entities", "queries"):
        if new[key] != old[key]:
            raise SystemExit(f"The bundled catalog differs in {key}. Refresh it using the Mac build guide.")
    print("The shipped actions, phrases, entities and queries match the Xcode build.")


if __name__ == "__main__":
    if sys.argv[1:] and sys.argv[1] == "--verify":
        verify(Path(sys.argv[2]))
    else:
        build(Path(sys.argv[1]))
