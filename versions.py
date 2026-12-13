"""Load isolated historical policies from immutable commits in the local repository."""
from importlib import import_module
from pathlib import Path
import subprocess

RELEASES = {
    "v_16": "91b44412624e6096ca414adc4f75dd1338af869b",
    "v_15": "554da36a2c6f2ff7f4e35099ec0a94c1d802bf6c",
    "v_14": "89e506de55aa45ded63563e8dc16a4f66f911902",
    "v_13": "5db6d76ff73e53c88596a6ba2ec69f9ca71d9ccd",
    "v_12": "5a1ea9fe6c82082844780e2cfcb490aeaf648922",
    "v_11": "b7afc4ed9925999edb079a43aa0739520418d371",
    "v_10": "65a20f8cb713f6b063559443be2f6483c6901860",
    "v_1": "8627561597df63784061d32b3aab53c8cf8ca5e2",
    "v_2": "c9f4ca6e58754c94ad0fb53bc5087f516afef118",
    "v_3": "8ca0e2cf43539953aa430f7701729bab0e3634d9",
    "v_4": "e1eff8a475e43838550d954e58019884291f8b75",
    "v_5": "95e4d8bb39530ed0cbd5736d41a15208784b37e5",
    "v_6": "7204a012b560ee6be7650c8ff2ec9b5f4448d7db",
    "v_7": "d9169a5d95a108982f70d2ae650300b634e12c6d",
    "v_9": "4214c309c7417d63b858955b2c2d131b8a07b1c0",
    "v_8": "c949c597675624160f94afc553d091c709f322e1",
}


def export_policy(directory, revision, name):
    package = Path(directory, name)
    package.mkdir()
    (package / "__init__.py").touch()
    names = subprocess.check_output(["git", "ls-tree", "--name-only", revision], text=True,
                                    cwd=Path(__file__).parent).splitlines()
    # Releases up to v_17 kept their policy files at the repository root.
    prefix = "bots/" if "bots" in names else ""
    if prefix:
        names = subprocess.check_output(["git", "ls-tree", "--name-only", revision + ":bots"],
                                        cwd=Path(__file__).parent, text=True).splitlines()
    modules = [name[:-3] for name in names if name.endswith(".py")
               and not name.startswith(("eval_", "test_")) and name not in ("server.py", "versions.py", "__init__.py")]
    for module in modules:
        filename = module + ".py"
        source = subprocess.check_output(["git", "show", f"{revision}:{prefix}{filename}"],
                                         cwd=Path(__file__).parent, text=True)
        for dependency in modules:
            source = source.replace(f"from {dependency} import", f"from .{dependency} import")
        (package / filename).write_text(source)

    if "player" not in modules:
        (package / "player.py").write_text("from .winter import WinterPlayer as BotPlayer\n")


def load_release(directory, label):
    package = "_catan_" + label
    if (Path(__file__).parent / "pilot_policies" / "__init__.py").is_file():
        package = "pilot_policies." + package
    else:
        export_policy(directory, RELEASES[label], package)
    cls = import_module(package + ".player").BotPlayer
    cls.LABEL = label
    return cls
