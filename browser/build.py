"""Build the static browser target after running setup.sh, without altering the local UI."""
import argparse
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


def runtime(adaptive=False):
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
        if adaptive:
            # Local trial only. Register after engine initialization so this
            # cannot change the default build or the desktop mode registry.
            for module in ("v23", "v24"):
                archive.write(ROOT / "bots" / (module + ".py"), "bots/" + module + ".py")
            archive.writestr("engine.py", (HERE / "engine.py").read_text() + """
from bots.v24 import AdaptiveExpert
class TrialExpert(AdaptiveExpert):
    LABEL = "Expert"
MODES["EXPERT"] = TrialExpert
""")
        else:
            archive.write(HERE / "engine.py", "engine.py")
        archive.write(HERE / "review.py", "review.py")
        for module in ("__init__ army_draw bot endgame card_memory knight_inference card_timing development discard intelligence land_strategy "
                       "opening_plan player production_forecast race_search robber_plan trade_policy turn_search threat_routes "
                       "midgame_policy v18 v18_phases v18_offers v18_plan v19 v20 v20_trade v20_5 v20_public v20_7 v20_negotiation last_point practice counter_value").split():
            archive.write(ROOT / "bots" / (module + ".py"), "bots/" + module + ".py")


        for item in ("bots/models/fast.json", "bots/models/responses.json",
                     "experiments/midgame_world.py", "evaluations/eval_trade_styles.py",
                     "evaluations/v18_corpus.py", "evaluations/v18_trades.py"):
            archive.write(ROOT / item, item)
        for package in ("experiments", "evaluations"):
            archive.writestr(package + "/__init__.py", "")


def change(file, old, new):
    path = UI / "src" / file
    text = path.read_text()
    if old not in text:
        raise ValueError(f"Expected {old!r} in {file}")
    path.write_text(text.replace(old, new))


def main(adaptive=False):
    global UI, DIST
    UI = CACHE / ("adaptive-ui" if adaptive else "ui")
    DIST = UI / "dist"
    CACHE.mkdir(exist_ok=True, parents=True)
    if UI.exists():
        shutil.rmtree(UI)
    shutil.copytree(SOURCE, UI, ignore=shutil.ignore_patterns("node_modules", "dist", ".env*", ".git"))
    (UI / "node_modules").symlink_to(SOURCE / "node_modules", target_is_directory=True)
    for name in ("BankMenu.tsx", "BankMenu.test.tsx", "BuildMenu.tsx", "BuildMenu.test.tsx", "LiveMove.ts", "TableScores.tsx", "Development.tsx", "Development.css", "Exchange.ts", "Development.test.tsx", "Harbor.tsx", "Harbor.css", "Harbor.test.tsx", "HomePage.tsx", "HomePage.css", "Analysis.tsx", "Recap.tsx", "Recap.css", "Recap.test.tsx", "Guide.tsx", "Feedback.tsx", "Feedback.test.tsx", "Pieces.tsx", "Production.tsx", "History.tsx", "History.test.tsx", "TradeComposer.test.tsx", "TradeComposer.tsx", "Negotiation.tsx", "Robber.tsx", "robber.svg", "GameScreen.tsx", "Pieces.test.tsx"):
        shutil.copy(HERE / name, UI / "src/pages")
    shutil.copy(HERE / "bridge.ts", UI / "src")
    # The static app replaces the server lobby and routes controls through a Worker.
    # Keep the upstream integration tests exercising their browser equivalents.
    shutil.copy(HERE / "App.test.tsx", UI / "src")
    with (UI / "vitest.setup.ts").open("a") as setup:
        setup.write("""\nimport {vi} from 'vitest';
vi.mock('./src/bridge', () => ({localFetch: (...args: Parameters<typeof fetch>) => fetch(...args)}));
""")
    change("pages/PracticeControls.test.tsx", "Let v_17 play", "Let bot play")
    change("pages/PracticeControls.test.tsx", '"Take back"', '"Take back seat"')
    shutil.copy(HERE / "GameScreen.test.tsx", UI / "src/pages")
    for art in (HERE / "terrain").glob("tile_*.svg"):
        shutil.copy(art, UI / "src/assets")
    change("App.tsx", "BrowserRouter as Router", "HashRouter as Router")
    change("main.tsx", "import * as serviceWorker from './serviceWorker';", "import './bridge';")
    change("main.tsx", "serviceWorker.unregister();", "")
    for page in ("pages/PracticeControls.tsx", "pages/MoveBookmarks.tsx"):
        change(page, 'import { API_URL }', 'import { localFetch as fetch } from "../bridge";\nimport { API_URL }')
    change("pages/MoveBookmarks.tsx", 'href={`/games/', 'href={`#/games/')
    change("pages/ActionsToolbar.tsx", '!replayMode && (', '!replayMode && !gameState.is_initial_build_phase && (')
    change("utils/api.types.ts", "counteroffers?:", "roll_payouts?: Record<number, Partial<Record<Color, number[]>>>; acceptees?: boolean[]; counteroffers?:")
    change("pages/ActionsToolbar.tsx", "proposer={gameState.colors[gameState.current_turn_index]}",
           "proposer={gameState.colors[gameState.current_turn_index]} accepted={gameState.colors.filter((_,i) => gameState.acceptees?.[i])}")
    change("utils/api.types.ts", "seat_control?: {", 'seat_control?: { mode?: string; assisted?: "yes" | "no" | "unknown";')
    change("utils/api.types.ts", "winning_color: Color | null;", "winning_color: Color | null; winner_points?: number; final_points?: Partial<Record<Color, number>>;")
    toolbar = UI / "src/pages/ActionsToolbar.tsx"
    toolbar.write_text('import Feedback from "./Feedback";\n' + toolbar.read_text())
    change("pages/ActionsToolbar.tsx", "{(botsTurn || gameState.winning_color) && (",
           "{gameState.winning_color && !replayMode ? <Feedback game={gameState} /> : botsTurn && (")
    change("pages/PracticeControls.tsx", "{state, update}: {state: GameState;",
           "{state, update, paused = false}: {paused?: boolean; state: GameState;")
    change("pages/PracticeControls.tsx", "const active = !state.winning_color",
           "const active = !paused && !state.winning_color")
    change("pages/PracticeControls.tsx", "disabled={pending || failed} onClick={() => run(true)}",
           "disabled={paused || pending || failed} onClick={() => run(true)}")
    change("pages/PracticeControls.tsx", "    const timer = window.setTimeout(() => run(), delays[pace]);",
           '    const timer = window.setTimeout(() => run(), moveDelay(state, pace === "Slow"));')
    change("pages/PracticeControls.tsx", 'const delays = { Normal: 300, Slow: 3000, Manual: 0 };',
           'import {moveDelay} from "./LiveMove";\nconst paces = ["Normal","Slow","Manual"] as const;')
    change("pages/PracticeControls.tsx", "keyof typeof delays", "typeof paces[number]")
    change("pages/PracticeControls.tsx", "Object.keys(delays)", "paces")
    change("pages/PracticeControls.tsx", 'const saved = localStorage.getItem("winter-pace");',
           'let saved; try { saved = localStorage.getItem("winter-pace"); } catch { return "Slow"; }')
    change("pages/PracticeControls.tsx", 'localStorage.setItem("winter-pace", next);',
           'try { localStorage.setItem("winter-pace", next); } catch { /* Keep the session preference. */ }')
    controls = UI / "src/pages/PracticeControls.tsx"
    text = controls.read_text().replace('import { humanizeActionRecord } from "../utils/promptUtils";',
        'import { describe } from "./History";').replace('import { bundleText } from "./TradeComposer";',
        'import { seatName } from "./Negotiation";')
    controls.write_text(text[:text.index("  const [color, type, terms]")] +
        '  return seatName(record[0][0]) + " " + describe(state,record);\n' + text[text.index("}\n\nexport default function PracticeControls"):])
    change("pages/PracticeControls.tsx", ": lastMove(state)}",
           ': pending && active ? "Bot is thinking…" : lastMove(state)}')
    change("pages/PracticeControls.tsx", "<label>Bot pace", "{!state.winning_color && <><label>Bot pace")
    change("pages/PracticeControls.tsx", '<span role="status">', '</>}<span role="status" data-failed={failed ? "yes" : "no"}>')
    change("pages/Board.tsx", "coordinate={gameState.robber_coordinate}",
           'coordinate={gameState.robber_coordinate} desert={gameState.tiles.some(({coordinate,tile}) => tile.type === "DESERT" && String(coordinate) === String(gameState.robber_coordinate))}')
    # Port markers share the board coordinate system with the clickable nodes.
    change("utils/api.types.ts", 'type: "PORT";', 'type: "PORT"; port_nodes?: [number,number];')
    change("pages/Board.test.tsx", 'screen.getByText("3:1 any")',
           'screen.getByRole("button", {name: /3:1 any port/})')
    tile = UI / "src/pages/Tile.tsx"
    source = tile.read_text()
    source = source[:source.index("const calculatePortPosition")] + source[source.index("type TileProps"):]
    start = source.index('  } else if (tile.type === "PORT")')
    source = source[:start] + source[source.index("  }\n\n  return (", start):]
    tile.write_text(source.replace('import maritimeTile from "../assets/tile_maritime.svg";', '').replace('  type Direction,', ''))
    change("pages/Board.tsx", 'import Tile from', 'import { Harbor } from "./Harbor";\nimport Tile from')
    change("pages/Board.tsx", "  const nodes = Object.values", """  const ports = new Map<number,string>();
  for (const {tile} of gameState.tiles) {
    if (tile.type === "PORT") {
      const label = tile.resource ? "2:1 " + tile.resource.toLowerCase() : "3:1 any";
      tile.port_nodes?.forEach(id=>ports.set(id,label+" port"));
    }
  }
  const nodes = Object.values""")
    change("pages/Board.tsx", "        building={building}", "        harbor={ports.get(id)}\n        building={building}")
    change("pages/Board.tsx", "      {edges}", """      {gameState.tiles.map(entry=>entry.tile.type === "PORT" &&
        <Harbor key={String(entry.coordinate)} {...entry} center={center} size={size} nodes={gameState.nodes}/>)}
      {edges}""")
    change("pages/Node.tsx", "  flashing: boolean;", "  harbor?: string;\n  flashing: boolean;")
    change("pages/Node.tsx", "  flashing,", "  harbor,\n  flashing,")
    change("pages/Node.tsx", '      className="node"', """      className="node"
      data-harbor={harbor}
      aria-label={flashing && harbor ? (building ? "Upgrade city at " : "Place settlement at ") + harbor : undefined}""")
    change("pages/Tile.tsx", 'import cn from "classnames";', 'import cn from "classnames";\nimport { TilePing } from "./Production";')
    change("pages/Tile.tsx", "      {contents}", "      {contents}\n      <TilePing coordinate={coordinate}/>")
    actions = "pages/ActionsToolbar.tsx"
    change(actions, 'import TradeComposer, { Hand } from "./TradeComposer";',
           'import TradeComposer from "./TradeComposer";\nimport { ResourceHand as Hand } from "./Pieces";')
    change(actions, "Players &amp; history", "Turn log")
    change(actions, '        Use\n', '        Cards\n')
    change(actions, '        Buy\n', '        Build\n')
    change(actions, '        Trade\n', '        Bank\n')
    change(actions, '? "ROLL"\n                : "END"', '? "Roll dice"\n                : "End turn"')
    change(actions, """  const setIsMovingRobber = useCallback(() => {
    dispatch({ type: ACTIONS.SET_IS_MOVING_ROBBER });
  }, [dispatch]);""", "  if (isMoveRobber) return null;")
    change(actions, ": isMoveRobber\n              ? setIsMovingRobber\n              :", ":")
    change(actions, ': isMoveRobber\n            ? "ROB"\n            :', ':')
    zoom = "pages/ZoomableBoard.tsx"
    change(zoom, "state.isMovingRobber && isPlayersTurn(gameState)",
           'isPlayersTurn(gameState) && gameState.current_prompt === "MOVE_ROBBER"')
    change(zoom, "state.isMovingRobber", "canMove")
    change(zoom, "    setVictims(matches);",
           "    if (matches.length === 1) void steal(matches[0]);\n    else setVictims(matches);")
    change(zoom, "      setFailed(true);", "      setVictims([action]);\n      setFailed(true);")
    change("pages/Board.tsx", "      tile={tile}", "      tile={tile}\n      blocked={String(coordinate) === String(gameState.robber_coordinate)}")
    change("pages/Tile.tsx", "  tile: Tile;", "  tile: Tile;\n  blocked: boolean;")
    change("pages/Tile.tsx", "  tile,", "  tile,\n  blocked,")
    change("pages/Tile.tsx", "      key={coordinate}", """      key={coordinate}
      data-blocked={blocked || undefined}
      title={blocked ? "Robber · No production" : undefined}""")
    change("pages/Board.tsx", "<Robber", "<Robber active={isMovingRobber}")
    change("pages/Tile.tsx", "      {contents}", """      {contents}
      {flashing && <button type="button" className="robber-target"
        aria-label={"Move robber to " + (tile.type === "RESOURCE_TILE" ? tile.resource.toLowerCase()+" "+tile.number : "desert") + " at " + coordinate}/> }""")
    change(actions, "  if (isMoveRobber) return null;", """  if (isMoveRobber) return null;
  if (!isRoadBuilding && (state.isBuildingRoad || state.isBuildingSettlement || state.isBuildingCity)) {
    return <Button onClick={() => dispatch({type:ACTIONS.SET_GAME_STATE, data:gameState})}>Cancel placement</Button>;
  }""")
    for component in ("Node", "Edge"):
        change("pages/" + component + ".tsx", "      onClick={onClick}", """      role={flashing ? "button" : undefined}
      tabIndex={flashing ? 0 : undefined}
      onKeyDown={flashing ? e => {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); e.currentTarget.click(); }
      } : undefined}
      onClick={onClick}""")
    change(actions, 'href="#"', 'type="button"')
    change(actions, "useRef<HTMLAnchorElement>", "useRef<HTMLButtonElement>")
    change("pages/PracticeControls.tsx", 'aria-label="Practice controls">', 'aria-label="Practice controls"><h2>Practice · {state.seat_control?.mode === "EXPERT" ? "Expert" : "Normal"}</h2>')
    change("pages/PracticeControls.tsx", '"Let v_17 play"', '"Let bot play"')
    change("pages/PracticeControls.tsx", '"v_17 plays your seat"', '"Bot playing Red"')
    change("pages/PracticeControls.tsx", '"Take back"', '"Take back seat"')
    # Reuse the existing legal-action callbacks and resource pickers in the illustrated hand.
    change(actions, 'import SimCardIcon from "@mui/icons-material/SimCard";',
           'import Development, {DevTarget} from "./Development";')
    source = toolbar.read_text()
    start = source.index("      <OptionsButton", source.index("      {gameState.current_playable_actions.some"))
    end = source.index("      <OptionsButton", start+1)
    toolbar.write_text(source[:start] + source[end:])
    change(actions, '      {gameState.current_playable_actions.some',
           '      <Development game={gameState} items={isPlayingDevCard ? [] : useItems}/>\n      {gameState.current_playable_actions.some')
    change(actions, 'if (isMoveRobber) return null;', 'if (isMoveRobber) return <Development game={gameState}/>;')
    change(actions, 'return <Button onClick={() => dispatch({type:ACTIONS.SET_GAME_STATE, data:gameState})}>Cancel placement</Button>;',
           'return <><Development game={gameState}/><Button onClick={() => dispatch({type:ACTIONS.SET_GAME_STATE, data:gameState})}>Cancel placement</Button></>;')
    change(actions, 'return <Negotiation key=', 'return <><Development game={gameState}/><Negotiation key=')
    change(actions, 'submit={action => carryOutAction(action)()} />;', 'submit={action => carryOutAction(action)()} /></>;')
    change(actions, '          <PlayButtons />\n        )}', '          <PlayButtons />\n        ) || <Development game={gameState}/>}')
    # Render the card buttons beside the resource hand while keeping their legal
    # play callbacks in PlayButtons. The slot exists even when the hand is empty.
    change(actions, "  const { gameState } = state;", "  const [dock,setDock] = useState<HTMLDivElement|null>(null);\n  const { gameState } = state;")
    change(actions, '      </div>\n      <div className="actions-toolbar">',
           '        <div ref={setDock} className="dev-dock"/>\n      </div>\n      <DevTarget.Provider value={dock}><div className="actions-toolbar">')
    change(actions, '      </div>\n    </>\n  );\n}\n\ntype OptionItem',
           '      </div></DevTarget.Provider>\n    </>\n  );\n}\n\ntype OptionItem')
    change(actions, '<Negotiation key={gameState.state_index}', '<Negotiation game={gameState} key={gameState.state_index}')
    change(actions, 'import BuildIcon from "@mui/icons-material/Build";', 'import BuildMenu, {type BuildItem} from "./BuildMenu";')
    change(actions, 'const buildItems = [', 'const buildItems: BuildItem[] = [')
    change(actions, """      <OptionsButton
        disabled={buildActionTypes.size === 0 || isPlayingDevCard}
        menuListId="build-menu-list"
        icon={<BuildIcon />}
        items={buildItems}
      >
        Build
      </OptionsButton>""", """      <BuildMenu items={buildItems} disabled={buildActionTypes.size === 0 || isPlayingDevCard}/>""")
    # The illustrated pickers replace the upstream instant-action menus.
    source = toolbar.read_text().split("type OptionItem =")[0]
    start = source.index("  const tradeItems =")
    end = source.index("  if (isMoveRobber)", start)
    source = source[:start] + source[end:]
    start = source.index("      <OptionsButton")
    end = source.index("      </OptionsButton>", start) + len("      </OptionsButton>")
    source = source[:start] + """      <BankMenu key={gameState.state_index} actions={tradeActions}
        disabled={isPlayingDevCard} submit={action => carryOutAction(action)()} />""" + source[end:]
    source = source.replace('import React, {', 'import {').replace('  useRef,\n  useEffect,\n', '')
    source = source.replace('import { humanizeTradeAction } from "../utils/promptUtils";',
                            'import BankMenu from "./BankMenu";')
    for component in ("AccountBalanceIcon", "MenuItem", "ClickAwayListener", "Grow", "Paper", "Popper", "MenuList"):
        source = "".join(line for line in source.splitlines(True) if not line.startswith("import " + component + " from "))
    toolbar.write_text(source)
    for mode in ("MONOPOLY", "YEAR_OF_PLENTY"):
        start_picker = "dispatch({ type: ACTIONS.SET_IS_PLAYING_" + mode + " });"
        change(actions, start_picker, start_picker + "\n    setResourceSelectorOpen(true);")
    selector = "components/ResourceSelector.tsx"
    shutil.copy(HERE / "ResourceSelector.scss", UI / "src/components")
    change(selector, 'import React from "react";', 'import React from "react";\nimport { Piece } from "../pages/Pieces";')
    change(selector, "      {resource}\n", "      <Piece name={resource}/>{resource.toLowerCase()}\n")
    change(selector, "Select Resource to Monopolize", "Monopoly · Choose one")
    change(selector, "Select Resources for Year of Plenty", "Year of Plenty · Choose a set")
    shutil.copy(HERE / "practice.css", UI / "src/pages")
    index = UI / "index.html"
    index.write_text(index.read_text().replace('href="/', 'href="./').replace("Strong Catan AI Player", "Be the first to reach 10 points.")
                     .replace("<title>Catanatron", "<title>Catan Offline"))
    share = """<meta property="og:title" content="Catan Offline" />
  <meta property="og:description" content="Be the first to reach 10 points." />
  <meta property="og:type" content="website" />
  <meta name="twitter:card" content="summary" />"""
    index.write_text(index.read_text().replace("</head>", share + "\n</head>"))
    change_start = index.read_text().replace('background-color: #030000', 'background-color: #faf8ef')
    if '<div id="root"></div>' not in change_start:
        raise ValueError("Missing startup container")
    index.write_text(change_start.replace('<div id="root"></div>', (HERE / "startup.html").read_text()))
    # Old offline caches ignore query strings. Give both worker and engine
    # distinct paths so a fresh entry page cannot boot a previous policy.
    DIST.mkdir(exist_ok=True)
    runtime(adaptive)
    archive = DIST / "engine.zip"
    engine_name = "engine-" + hashlib.sha256(archive.read_bytes()).hexdigest()[:16] + ".zip"
    archive.rename(DIST / engine_name)
    script = (HERE / "worker.js").read_text().replace("./engine.zip", "./" + engine_name)
    worker_name = "worker-" + hashlib.sha256(script.encode()).hexdigest()[:16] + ".js"
    (DIST / worker_name).write_text(script)
    change("bridge.ts", "./worker.js", "./" + worker_name)
    run("npm", "run", "build", "--", "--base", "./", "--emptyOutDir=false", cwd=UI)
    # Distinct navigation path for browsers still serving an old cached root.
    shutil.copy(DIST / "index.html", DIST / "play.html")
    manifest = DIST / "manifest.json"
    info = json.loads(manifest.read_text())
    info.update(short_name="Catan Offline", name="Catan Offline", theme_color="#113730", background_color="#f6f6ef")
    manifest.write_text(json.dumps(info, indent=2))
    for page in ("practice.html", "offline.html"):
        shutil.copy(DIST / "index.html", DIST / page)
    shutil.copy(ROOT / "playtest/feedback.html", DIST)
    shutil.copy(ROOT / ".upstream/LICENSE", DIST / "LICENSE.txt")
    (DIST / ".nojekyll").touch()
    files = sorted(p for p in DIST.rglob("*") if p.is_file() and p.name != ".nojekyll")
    digest = hashlib.sha256()
    hashes = {}
    for file in files:
        content = file.read_bytes()
        digest.update(content)
        hashes["./" + file.relative_to(DIST).as_posix()] = hashlib.sha256(content).hexdigest()
    hashes["./"] = hashes["./index.html"]
    worker = (HERE / "offline.js").read_text()
    (DIST / "offline.js").write_text(worker.replace("@HASHES@", json.dumps(hashes)).replace("@BUILD@", digest.hexdigest()[:16]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adaptive", action="store_true",
                        help="Build V24 in .local/web/adaptive-ui/dist, separate from the release")
    main(parser.parse_args().adaptive)
