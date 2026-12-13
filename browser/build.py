"""Build the static browser target after running setup.sh, without altering the local UI."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CACHE = ROOT / ".local/web"
SOURCE = ROOT / ".upstream/ui"
UI = CACHE / "ui"
DIST = UI / "dist"
VERSION = "0.29.3"


def run(*args, cwd=CACHE):
    subprocess.run(args, cwd=cwd, check=True)


def runtime():
    directory = CACHE / "package"
    if not (directory / "pyodide.js").exists():
        run("npm", "pack", "pyodide@" + VERSION, "--silent")
        run("tar", "-xzf", f"pyodide-{VERSION}.tgz")
    runtime = DIST / "runtime"
    runtime.mkdir()
    for name in ("pyodide.js", "pyodide.asm.js", "pyodide.asm.wasm", "pyodide-lock.json", "python_stdlib.zip"):
        shutil.copy(directory / name, runtime)
    lock = json.loads((runtime / "pyodide-lock.json").read_text())["packages"]
    for name in ("networkx", "numpy"):
        asset = lock[name]
        path = CACHE / asset["file_name"]
        if not path.exists():
            run("curl", "-fsSL", "--retry", "3", "-o", path,
                f"https://cdn.jsdelivr.net/pyodide/v{VERSION}/full/{path.name}")
        if hashlib.sha256(path.read_bytes()).hexdigest() != asset["sha256"]:
            raise ValueError(f"Bad digest for {name}")
    shutil.copy(CACHE / lock["numpy"]["file_name"], runtime)
    with ZipFile(DIST / "engine.zip", "w", ZIP_DEFLATED) as archive:
        with ZipFile(CACHE / lock["networkx"]["file_name"]) as nx:
            for item in nx.namelist():
                if "/tests/" not in item and (item.endswith(".py") or "LICENSE" in item):
                    archive.writestr(item, nx.read(item))
        origin = ROOT / ".upstream/catanatron"
        for path in (origin / "catanatron").rglob("*.py"):
            rel = path.relative_to(origin)
            if rel.parts[1] not in ("gym", "cli", "web"):
                archive.write(path, rel.as_posix())
        archive.write(ROOT / ".upstream/LICENSE", "Catanatron-LICENSE")
        archive.write(HERE / "engine.py", "engine.py")
        for module in ("army_draw bot card_memory card_timing development discard intelligence land_strategy "
                       "opening_plan player production_forecast race_search trade_policy turn_search threat_routes").split():
            archive.write(ROOT / (module + ".py"), module + ".py")


def change(file, old, new):
    path = UI / "src" / file
    text = path.read_text()
    if old not in text:
        raise ValueError(f"Expected {old!r} in {file}")
    path.write_text(text.replace(old, new))


def main():
    CACHE.mkdir(exist_ok=True, parents=True)
    if UI.exists():
        shutil.rmtree(UI)
    shutil.copytree(SOURCE, UI, ignore=shutil.ignore_patterns("node_modules", "dist", ".env*", ".git"))
    (UI / "node_modules").symlink_to(SOURCE / "node_modules", target_is_directory=True)
    for name in ("HomePage.tsx", "HomePage.css", "Guide.tsx", "Feedback.tsx", "Pieces.tsx", "History.tsx", "Robber.tsx", "robber.svg", "GameScreen.tsx", "Pieces.test.tsx"):
        shutil.copy(HERE / name, UI / "src/pages")
    shutil.copy(HERE / "bridge.ts", UI / "src")
    change("App.tsx", "BrowserRouter as Router", "HashRouter as Router")
    change("main.tsx", "import * as serviceWorker from './serviceWorker';", "import './bridge';")
    change("main.tsx", "serviceWorker.unregister();", "")
    for page in ("pages/PracticeControls.tsx", "pages/MoveBookmarks.tsx"):
        change(page, 'import { API_URL }', 'import { localFetch as fetch } from "../bridge";\nimport { API_URL }')
    change("pages/MoveBookmarks.tsx", 'href={`/games/', 'href={`#/games/')
    change("pages/ActionsToolbar.tsx", '!replayMode && (', '!replayMode && !gameState.is_initial_build_phase && (')
    change("pages/PracticeControls.tsx", 'saved === "Normal" || saved === "Manual" ? saved : "Slow"', 'saved === "Slow" || saved === "Manual" ? saved : "Normal"')
    change("utils/api.types.ts", "seat_control?: {", 'seat_control?: { assisted?: "yes" | "no" | "unknown";')
    change("utils/api.types.ts", "winning_color: Color | null;", "winning_color: Color | null; winner_points?: number;")
    change("pages/TableScores.tsx", "color, vp: (color === human",
           "color, vp: (color === state.winning_color ? state.winner_points : undefined) ?? (color === human")
    toolbar = UI / "src/pages/ActionsToolbar.tsx"
    toolbar.write_text('import Feedback from "./Feedback";\n' + toolbar.read_text())
    change("pages/ActionsToolbar.tsx", "{(botsTurn || gameState.winning_color) && (",
           "{gameState.winning_color && !replayMode ? <Feedback game={gameState} /> : botsTurn && (")
    change("pages/PracticeControls.tsx", "<label>Bot pace", "{!state.winning_color && <><label>Bot pace")
    change("pages/PracticeControls.tsx", '<span role="status">', '</>}<span role="status">')
    change("pages/Board.tsx", "coordinate={gameState.robber_coordinate}",
           'coordinate={gameState.robber_coordinate} desert={gameState.tiles.some(({coordinate,tile}) => tile.type === "DESERT" && String(coordinate) === String(gameState.robber_coordinate))}')
    actions = "pages/ActionsToolbar.tsx"
    change(actions, 'import TradeComposer, { Hand } from "./TradeComposer";',
           'import TradeComposer from "./TradeComposer";\nimport { ResourceHand as Hand } from "./Pieces";')
    change(actions, "Players &amp; history", "History")
    change(actions, '        Use\n', '        Cards\n')
    change(actions, '        Buy\n', '        Build\n')
    change(actions, '        Trade\n', '        Bank\n')
    change(actions, '? "ROLL"\n                : "END"', '? "Roll dice"\n                : "End turn"')
    change(actions, '? "ROB"', '? "Move robber"')
    change(actions, 'href="#"', 'type="button"')
    change(actions, "useRef<HTMLAnchorElement>", "useRef<HTMLButtonElement>")
    change("pages/TableScores.tsx", '<tr key={seat.color}>',
           '<tr key={seat.color} aria-current={seat.color === (state.winning_color || state.current_color)}>')
    change("pages/TableScores.tsx", ">Devs<", ">Dev cards<")
    change("pages/TableScores.tsx", ">VP<", '>Points<')
    change("pages/PracticeControls.tsx", 'aria-label="Practice controls">', 'aria-label="Practice controls"><h2>Practice</h2>')
    change("pages/PracticeControls.tsx", '"Let v_17 play"', '"Let bot play"')
    change("pages/PracticeControls.tsx", '"v_17 plays your seat"', '"Bot playing Red"')
    change("pages/PracticeControls.tsx", '"Take back"', '"Take back seat"')
    change("pages/Negotiation.tsx", 'import { useState }', 'import { Exchange } from "./Pieces";\nimport { useState }')
    change("pages/Negotiation.tsx", '<p>You give {bundleText(original.slice(5))}<br/>You get {bundleText(original.slice(0,5))}</p>',
           '<Exchange give={original.slice(5)} get={original.slice(0,5)} hand={hand}/>')
    change("pages/TradeComposer.tsx", 'import { useState }', 'import { Exchange, Piece, resources } from "./Pieces";\nimport { useState }')
    change("pages/TradeComposer.tsx", 'export const resources = ["WOOD", "BRICK", "SHEEP", "WHEAT", "ORE"] as const;', "export { resources };")
    change("pages/TradeComposer.tsx", '<th>{r.toLowerCase()}</th>', '<th><Piece name={r}/>{r.toLowerCase()}</th>')
    change("pages/TradeComposer.tsx", '<p>You give {bundleText(give) || "—"}<br/>You get {bundleText(ask) || "—"}</p>',
           '<Exchange give={give} get={ask}/>')
    change("pages/TradeComposer.tsx", 'input type="number"', 'input type="number" inputMode="numeric"')
    shutil.copy(HERE / "practice.css", UI / "src/pages")
    index = UI / "index.html"
    index.write_text(index.read_text().replace('href="/', 'href="./').replace("Strong Catan AI Player", "Practice against three computer players in your browser.")
                     .replace("<title>Catanatron", "<title>Catan practice"))
    change_start = index.read_text().replace('background-color: #030000', 'background-color: #faf8ef')
    if '<div id="root"></div>' not in change_start:
        raise ValueError("Missing startup container")
    index.write_text(change_start.replace('<div id="root"></div>', (HERE / "startup.html").read_text()))
    run("npm", "run", "build", "--", "--base", "./", cwd=UI)
    # Distinct navigation path for browsers still serving an old cached root.
    shutil.copy(DIST / "index.html", DIST / "play.html")
    manifest = DIST / "manifest.json"
    info = json.loads(manifest.read_text())
    info.update(short_name="Practice", name="Catan practice", theme_color="#113730", background_color="#f6f6ef")
    manifest.write_text(json.dumps(info, indent=2))
    runtime()
    shutil.copy(HERE / "worker.js", DIST)
    shutil.copy(ROOT / "playtest/feedback.html", DIST)
    shutil.copy(ROOT / ".upstream/LICENSE", DIST / "LICENSE.txt")
    (DIST / ".nojekyll").touch()
    files = sorted(p for p in DIST.rglob("*") if p.is_file() and p.name != ".nojekyll")
    digest = hashlib.sha256()
    for file in files:
        digest.update(file.read_bytes())
    worker = (HERE / "offline.js").read_text()
    urls = ["./"] + ["./" + p.relative_to(DIST).as_posix() for p in files]
    (DIST / "offline.js").write_text(worker.replace("@FILES@", json.dumps(urls)).replace("@BUILD@", digest.hexdigest()[:16]))


if __name__ == "__main__":
    main()
