"""Build a source-only pilot ZIP. Explicit inputs exclude saves, notes and Git history."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from versions import RELEASES, export_policy

PILOT = ROOT / "playtest"
EXTRAS = {
    "START HERE.txt": PILOT / "START_HERE.txt",
    "Start.command": PILOT / "Start.command",
    "launch.py": PILOT / "launch.py",
    "OFFLINE_PLAYTEST.md": ROOT / "docs/OFFLINE_PLAYTEST.md",
    "template.csv": PILOT / "template.csv",
    "feedback.html": PILOT / "feedback.html",
    "practice/__init__.py": ROOT / "practice/__init__.py",
    "practice/bookmarks.py": ROOT / "practice/bookmarks.py",
    "setup.sh": ROOT / "setup.sh",
}


def inputs():
    files = dict(EXTRAS)
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    for name in tracked:
        path = Path(name)
        if ((path.parent == Path("bots") and path.suffix == ".py")
                or name in {"server.py", "versions.py"}
                or (path.parent == Path("ui") and path.suffix in {".css", ".tsx", ".ts"})
                or (path.parent == Path("patches") and path.suffix == ".patch")):
            files[name] = ROOT / path
    return files


def build(destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as tmp:
        policies = Path(tmp) / "pilot_policies"
        policies.mkdir()
        (policies / "__init__.py").touch()
        for label, revision in RELEASES.items():
            export_policy(policies, revision, "_catan_" + label)
        files = inputs()
        files.update({p.relative_to(tmp).as_posix(): p for p in policies.rglob("*.py")})
        with ZipFile(destination, "w", compression=ZIP_DEFLATED) as archive:
            for name, path in sorted(files.items()):
                if path.is_symlink():
                    raise ValueError(f"Unexpected symlink {name}")
                # Only the volunteer archive defaults to three baseline seats.
                dest = "Offline practice/" + name
                if name in ("patches/draft-default.patch", "patches/practice-tests.patch"):
                    text = path.read_text()
                    if "V_9" not in text:
                        raise ValueError(f"Check pilot seat defaults in {name}")
                    archive.writestr(dest, text.replace("V_9", "V_17").replace("v_9", "v_17"))
                else:
                    archive.write(path, dest)


if __name__ == "__main__":
    dest = ROOT / ".local/playtest/Offline-practice.zip"
    build(dest)
    print(dest)
