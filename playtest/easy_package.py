"""Build an optional Mac source archive with an isolated first-run bootstrap."""
from pathlib import Path
import re
import stat
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

if __package__:
    from . import package
else:
    import package


def build(destination):
    pilot = Path(__file__).parent
    with TemporaryDirectory() as tmp:
        source = Path(tmp) / "pilot.zip"
        package.build(source)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(source) as original, ZipFile(destination, "w", compression=ZIP_DEFLATED) as out:
            prefix = "Offline practice/"
            setup = original.read(prefix + "setup.sh").decode()
            match = re.search(r"^for patch in ([a-z0-9. -]+); do$", setup, re.M)
            if not match:
                raise ValueError("Check patch order in setup.sh")
            for patch in match[1].split():
                original.getinfo(prefix + "patches/" + patch)
            launcher = (pilot / "easy_start.command").read_text().replace("@PATCH_NAMES@", match[1])
            if re.search(r"^revision=(\w+)$", setup, re.M)[1] not in launcher:
                raise ValueError("Update the pinned upstream tarball and checksum")
            for item in original.infolist():
                if item.filename not in {prefix + "Start.command", prefix + "START HERE.txt"}:
                    out.writestr(item, original.read(item))
            start = ZipInfo(prefix + "Start.command")
            start.external_attr = (stat.S_IFREG | 0o755) << 16
            out.writestr(start, launcher)
            out.write(pilot / "easy_README.txt", prefix + "START HERE.txt")


if __name__ == "__main__":
    dest = package.ROOT / ".local/playtest/Offline-practice-Mac.zip"
    build(dest)
    print(dest)
