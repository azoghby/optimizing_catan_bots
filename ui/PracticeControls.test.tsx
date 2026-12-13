import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { getState, postAction } from "../utils/apiClient";
import { isPlayersTurn, getHumanColor } from "../utils/stateUtils";
import { makeGameState } from "../test/fixtures";
import PracticeControls from "./PracticeControls";

vi.mock("./MoveBookmarks", () => ({ default: () => null }));
vi.mock("../utils/apiClient", () => ({getState: vi.fn(), postAction: vi.fn()}));

const state = makeGameState();
const delegated = {...state, seat_control: {seat: "BLUE", controller: "v_17", revision: 1}} as const;
const fetchControl = vi.fn();

beforeEach(() => {
  localStorage.setItem("winter-pace", "Manual");
  vi.stubGlobal("fetch", fetchControl.mockResolvedValue({ok: true}));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  localStorage.clear();
  vi.resetAllMocks();
});

test("delegation, manual stepping and reclaim use the latest revision and cursor", async () => {
  const update = vi.fn();
  vi.mocked(getState).mockResolvedValueOnce(delegated);
  const {rerender} = render(<PracticeControls state={state} update={update}/>);
  fireEvent.click(screen.getByRole("button", {name: "Let v_17 play"}));
  await waitFor(() => expect(update).toHaveBeenCalledWith(delegated));
  expect(isPlayersTurn(delegated)).toBe(false);
  expect(getHumanColor(delegated)).toBe("BLUE");

  const stepped = {...delegated, state_index: 13};
  vi.mocked(getState).mockResolvedValueOnce(stepped);
  rerender(<PracticeControls state={delegated} update={update}/>);
  fireEvent.click(screen.getByRole("button", {name: "Next bot move"}));
  await waitFor(() => expect(update).toHaveBeenCalledWith(stepped));

  const reclaimed = {...stepped, seat_control: {...stepped.seat_control, controller: "human" as const, revision: 2}};
  vi.mocked(getState).mockResolvedValueOnce(reclaimed);
  rerender(<PracticeControls state={stepped} update={update}/>);
  fireEvent.click(screen.getByRole("button", {name: "Take back"}));
  await waitFor(() => expect(update).toHaveBeenCalledWith(reclaimed));
  expect(isPlayersTurn(reclaimed)).toBe(true);
  expect(fetchControl.mock.calls.map(([url, init]) =>
    [new URL(url).pathname, init.method, JSON.parse(init.body)]
  )).toEqual([
    ["/api/games/game-123/controller", "PUT", {state_index: 12, revision: 0, controller: "v_17"}],
    ["/api/games/game-123/controller/step", "POST", {state_index: 12, revision: 1}],
    ["/api/games/game-123/controller", "PUT", {state_index: 13, revision: 1, controller: "human"}],
  ]);
  expect(postAction).not.toHaveBeenCalled();
});

test("stale or interrupted requests recover without submitting a second move", async () => {
  fetchControl.mockResolvedValueOnce({ok: false, status: 409});
  vi.mocked(getState).mockResolvedValueOnce(delegated);
  const update = vi.fn();
  render(<PracticeControls state={state} update={update}/>);
  fireEvent.click(screen.getByRole("button", {name: "Let v_17 play"}));
  fireEvent.click(await screen.findByRole("button", {name: "Reload move"}));
  await waitFor(() => expect(update).toHaveBeenCalledWith(delegated));
  expect(fetchControl).toHaveBeenCalledTimes(1);
  expect(postAction).not.toHaveBeenCalled();
});

test("finished games and tables without a single human have no switch", () => {
  const update = vi.fn();
  for (const overrides of [{bot_colors: []}, {bot_colors: state.colors}, {winning_color: state.current_color}]) {
    const {unmount} = render(<PracticeControls state={{...state, ...overrides}} update={update}/>);
    expect(screen.queryByText("Let v_17 play")).toBeNull();
    unmount();
  }
});
