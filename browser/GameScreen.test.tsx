import { useContext } from "react";
import { act, cleanup, render, screen } from "@testing-library/react";
import { createTheme, ThemeProvider } from "@mui/material/styles";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { StateProvider, store } from "../store";
import type { GameState } from "../utils/api.types";
import { getState, postAction, setPerspective } from "../utils/apiClient";
import { makeGameState } from "../test/fixtures";
import GameScreen from "./GameScreen";

const snackbar = vi.hoisted(() => ({
  enqueueSnackbar: vi.fn(),
  closeSnackbar: vi.fn(),
}));

vi.mock("../utils/apiClient", () => ({
  getState: vi.fn(),
  postAction: vi.fn(),
  getMctsAnalysis: vi.fn(),
  setPerspective: vi.fn(),
}));
vi.mock("../components/Snackbar", () => ({
  dispatchSnackbar: vi.fn(),
}));
vi.mock("notistack", () => ({
  useSnackbar: () => snackbar,
}));
vi.mock("./ZoomableBoard", () => ({
  default: () => <div data-testid="board">Board</div>,
}));

const theme = createTheme();
const baseState = makeGameState({
  current_color:"RED", bot_colors:["BLUE"], current_playable_actions:[["RED","ROLL",null]],
});

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((resolvePromise) => {
    resolve = resolvePromise;
  });
  return { promise, resolve };
}

function StateIndexProbe() {
  const { state } = useContext(store);
  return <output data-testid="state-index">{state.gameState?.state_index}</output>;
}

function renderGameScreen({
  initialEntry = "/games/game-123",
  routePath = "/games/:gameId",
  replayMode = false,
}: {
  initialEntry?: string;
  routePath?: string;
  replayMode?: boolean;
} = {}) {
  return render(
    <ThemeProvider theme={theme}>
      <StateProvider>
        <MemoryRouter initialEntries={[initialEntry]}>
          <Routes>
            <Route
              path={routePath}
              element={<GameScreen replayMode={replayMode} />}
            />
          </Routes>
        </MemoryRouter>
        <StateIndexProbe />
      </StateProvider>
    </ThemeProvider>
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  localStorage.removeItem("winter-pace");
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ok: true, json: async () => []}));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

test("loads a persisted API state into the real gameplay controls", async () => {
  vi.mocked(getState).mockResolvedValue(baseState);

  renderGameScreen();

  expect(await screen.findByTestId("board")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Roll dice" })).toBeEnabled();
  expect(screen.getAllByRole("table", {name: "Player scores and cards in hand"})).toHaveLength(2);
  expect(screen.getAllByRole("columnheader", {name: "Points"})).toHaveLength(2);
  expect(screen.getAllByRole("row", {name: /You 0 0 resources 0 development cards/})).toHaveLength(2);
  expect(screen.getByTestId("state-index")).toHaveTextContent("12");
  expect(getState).toHaveBeenCalledWith("game-123", undefined);
  // The client's seat lookup supersedes the Red fallback on single-human tables.
  expect(setPerspective).toHaveBeenCalledWith("RED");
  expect(setPerspective).toHaveBeenCalledBefore(vi.mocked(getState));
  expect(postAction).not.toHaveBeenCalled();
});

test("advances a persisted bot turn and publishes the returned state", async () => {
  const botTurn = makeGameState({
    bot_colors:["BLUE"], current_color:"BLUE", current_playable_actions:[],
    action_records:[[['BLUE','ROLL',null],[3,5]]],
    roll_payouts:{1:{RED:[0,0,0,2,0], BLUE:[1,0,0,0,0]}},
  });
  const humanTurn: GameState = makeGameState({
    ...baseState,
    state_index: 13,
    action_records: [
      ...botTurn.action_records,
      [["BLUE", "END_TURN", null], null],
    ] as GameState["action_records"],
  });
  const actionResponse = deferred<GameState>();
  vi.mocked(getState).mockResolvedValue(botTurn);
  vi.mocked(postAction).mockReturnValue(actionResponse.promise);

  vi.useFakeTimers();
  await act(async () => { renderGameScreen(); });
  expect(screen.getByTestId("board")).toBeInTheDocument();
  expect(document.querySelector(".turn-heading")).toHaveTextContent("Blue rolled 8");
  expect(document.querySelector(".turn-heading")).toHaveTextContent("You received +2 wheat");
  expect(screen.getByLabelText("Bot pace")).toHaveValue("Slow");
  await act(async () => { await vi.advanceTimersByTimeAsync(3099); });
  expect(postAction).not.toHaveBeenCalled();
  await act(async () => { await vi.advanceTimersByTimeAsync(1); });
  expect(postAction).toHaveBeenCalledWith("game-123");
  await act(async () => { await vi.advanceTimersByTimeAsync(3000); });
  expect(postAction).toHaveBeenCalledOnce();

  await act(async () => {
    actionResponse.resolve(humanTurn);
    await actionResponse.promise;
  });

  await act(async () => {
    await vi.runAllTimersAsync();
  });

  expect(screen.getByTestId("state-index")).toHaveTextContent("13");
  expect(screen.getByRole("button", { name: "Roll dice" })).toBeEnabled();
  expect(screen.getByText("Blue ended the turn")).toBeVisible();
  expect(postAction).toHaveBeenCalledOnce();
});

test("loads a historical state without advancing bots in replay mode", async () => {
  vi.mocked(getState).mockResolvedValue(makeGameState({ state_index: 7 }));

  renderGameScreen({
    initialEntry: "/games/game-123/states/7",
    routePath: "/games/:gameId/states/:stateIndex",
    replayMode: true,
  });

  expect(await screen.findByTestId("board")).toBeInTheDocument();
  expect(screen.getByTestId("state-index")).toHaveTextContent("7");
  expect(getState).toHaveBeenCalledWith("game-123", "7");
  expect(postAction).not.toHaveBeenCalled();
  expect(screen.queryByRole("button", { name: "Roll dice" })).not.toBeInTheDocument();
});

test("a live roll lands before payouts and the next bot timer starts", async () => {
  vi.useFakeTimers();
  const before = makeGameState({bot_colors:["BLUE"],current_color:"BLUE",current_playable_actions:[],action_records:[]});
  vi.mocked(getState).mockResolvedValue(before);
  vi.mocked(postAction).mockResolvedValue({...before,state_index:before.state_index+1,
    action_records:[[["BLUE","ROLL",null],[4,4]]],roll_payouts:{1:{RED:[1,0,0,0,0]}}});
  await act(async () => { renderGameScreen(); });
  await act(async () => { await vi.advanceTimersByTimeAsync(2000); });
  expect(screen.getByText("Blue is rolling")).toBeVisible();
  expect(document.querySelectorAll(".tumble .die-cube")).toHaveLength(2);
  expect(document.querySelector(".roll-result")).toBeNull();
  await act(async () => { await vi.advanceTimersByTimeAsync(820); });
  expect(document.querySelector(".roll-result")).toHaveTextContent("Blue rolled 8");
  expect(document.querySelector(".roll-result")).toHaveTextContent("You received +1 wood");
  await act(async () => { await vi.advanceTimersByTimeAsync(3099); });
  expect(postAction).toHaveBeenCalledOnce();
});
