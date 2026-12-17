import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { makeGameState } from "../test/fixtures";
import Feedback, { researchLog } from "./Feedback";

afterEach(cleanup);

test("feedback stays available before game over, without research export", () => {
  const game = makeGameState();
  render(<Feedback game={game}/>);
  expect(screen.getByText("Give feedback")).toBeTruthy();
  expect(screen.queryByText("Export moves")).toBeNull();
  expect(()=>researchLog(game)).toThrow();
});

test("public log preserves dice and locations but drops all private results", () => {
  const game = makeGameState({winning_color:"BLUE",action_records:[
    [["RED","ROLL",null],[4,3]],
    [["RED","DISCARD_RESOURCE","ORE"],"ORE"],
    [["RED","MOVE_ROBBER",[[0,0,0],"BLUE"]],"ORE"],
    [["RED","BUY_DEVELOPMENT_CARD",null],"KNIGHT"],
    [["BLUE","BUILD_ROAD",[1,2]],null],
  ]});
  const log = researchLog(game);
  expect(log.bot_mode).toBe("unknown");
  expect(log.red_assisted).toBe("unknown");
  expect(log.moves).toEqual([
    ["RED","ROLL",[4,3]],["RED","DISCARD_RESOURCE",null],
    ["RED","MOVE_ROBBER",[[0,0,0],"BLUE"]],["RED","BUY_DEVELOPMENT_CARD",null],
    ["BLUE","BUILD_ROAD",[1,2]],
  ]);
  expect(JSON.stringify(log)).not.toMatch(/game-123|player_state|development_listdeck|KNIGHT|ORE/);
});

test("a fresh opt-in is required every time the dialog opens", () => {
  const {container} = render(<Feedback game={makeGameState({winning_color:"RED"})}/>);
  const dialog = container.querySelector("dialog")!;
  dialog.showModal = () => dialog.setAttribute("open","");
  dialog.close = () => {dialog.removeAttribute("open"); fireEvent(dialog,new Event("close"))};
  fireEvent.click(screen.getByText("Export moves"));
  expect(screen.getByText("Download JSON")).toBeDisabled();
  fireEvent.click(screen.getByRole("checkbox"));
  expect(screen.getByText("Download JSON")).toBeEnabled();
  fireEvent.click(screen.getByText("Cancel"));
  fireEvent.click(screen.getByText("Export moves"));
  expect(screen.getByText("Download JSON")).toBeDisabled();
});
