import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { Exchange, ResourceHand, Roll } from "./Pieces";
import { makeGameState } from "../test/fixtures";

afterEach(cleanup);

test("resource cards show all five counts, including zeros", () => {
  const {container} = render(<ResourceHand counts={[2,0,1,0,3]}/>);
  expect(screen.getByText("6 cards")).toBeTruthy();
  expect(Array.from(container.querySelectorAll(".stock"), node => node.textContent))
    .toEqual(["wood2","brick0","sheep1","wheat0","ore3"]);
});

test("an incoming offer shows only the amount still needed to accept", () => {
  const terms = {give:[3,0,0,0,1], get:[0,1,0,0,0]};
  const {container, rerender} = render(<Exchange {...terms} hand={[2,1,0,0,1]}/>);
  expect(container.querySelector(".shortfall")?.textContent).toContain("1 wood");
  expect(container.querySelector(".shortfall")?.textContent).not.toContain("ore");
  rerender(<Exchange {...terms} hand={[3,1,0,0,1]}/>);
  expect(container.querySelector(".shortfall")).toBeNull();
});

test("last roll stays visible across subsequent moves", () => {
  const game = makeGameState();
  game.action_records = [];
  const {container, rerender} = render(<Roll game={game}/>);
  expect(container.childElementCount).toBe(0);
  game.action_records = [[["RED","ROLL",null],[1,3]], [["BLUE","ROLL",null],[4,6]], [["BLUE","END_TURN",null],null]];
  rerender(<Roll game={game}/>);
  expect(screen.getByLabelText("Last roll 4 + 6 = 10")).toBeTruthy();
});

test("dice animate once per roll, including repeat values, and skip saved rolls", () => {
  const game = makeGameState();
  game.action_records = [[["RED","ROLL",null],[3,4]]];
  const {container,rerender} = render(<Roll game={game}/>);
  expect(container.querySelector(".tumble")).toBeNull();
  game.action_records.push([["BLUE","ROLL",null],[3,4]]);
  rerender(<Roll game={game}/>);
  const pair = container.querySelector(".tumble");
  expect(pair).toBeTruthy();
  expect(container.querySelector(".roll-result")?.textContent).toBe("Blue rolled 7");
  game.action_records.push([["BLUE","END_TURN",null],null]);
  rerender(<Roll game={game}/>);
  expect(container.querySelector(".tumble")).toBe(pair);
  const dialog = container.querySelector("dialog")!;
  dialog.showModal = () => dialog.setAttribute("open","");
  fireEvent.click(screen.getByLabelText("Last roll 3 + 4 = 7"));
  expect(screen.getAllByRole("listitem").map(row=>row.querySelector("small")?.textContent))
    .toEqual(["Move 2","Move 1"]);
});
