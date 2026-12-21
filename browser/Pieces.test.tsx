import { production } from "./Production";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { BankSupply, Exchange, ResourceHand, Roll, RollResult } from "./Pieces";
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
  expect(container.querySelector(".shortfall [role=img]")).toHaveAccessibleName("1 wood");
  expect(container.querySelectorAll(".shortfall .trade-card")).toHaveLength(1);
  expect(screen.getByRole("img",{name:"3 wood, 1 ore"}).querySelectorAll(".stock-WOOD")).toHaveLength(3);
  expect(screen.getByRole("img",{name:"1 brick"})).toHaveTextContent(/^$/);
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

test("corner dice track repeated values and keep the history between rolls", () => {
  const game = makeGameState();
  game.action_records = [[["RED","ROLL",null],[3,4]]];
  const {container,rerender} = render(<Roll game={game}/>);
  expect(container.querySelector(".tumble")).toBeNull();
  game.action_records.push([["BLUE","ROLL",null],[3,4]]);
  rerender(<Roll game={game}/>);
  const pair = container.querySelector(".dice-pair");
  expect(pair).toBeTruthy();
  expect(container.querySelector(".dice-reveal")).toBeNull();
  game.action_records.push([["BLUE","END_TURN",null],null]);
  rerender(<Roll game={game}/>);
  expect(container.querySelector(".dice-pair")).toBe(pair);
  const dialog = container.querySelector("dialog")!;
  dialog.showModal = () => dialog.setAttribute("open","");
  fireEvent.click(screen.getByLabelText("Last roll 3 + 4 = 7"));
  expect(screen.getAllByRole("listitem").map(row=>row.querySelector("small")?.textContent))
    .toEqual(["Move 2","Move 1"]);
});

test("only unblocked matching tiles pulse and gains use Red’s actual inventory", () => {
  const before = makeGameState();
  before.colors = ["RED","BLUE","WHITE","ORANGE"];
  before.action_records = [];
  before.player_state = {P0_WOOD_IN_HAND:1};
  const game = {...before, player_state:{P0_WOOD_IN_HAND:3}, action_records:before.action_records.slice()};
  game.action_records.push([["BLUE","ROLL",null],[4,4]]);
  game.robber_coordinate = [0,0,0];
  game.tiles = [
    {coordinate:[0,0,0],tile:{type:"RESOURCE_TILE",resource:"ORE",number:8,id:0}},
    {coordinate:[1,0,-1],tile:{type:"RESOURCE_TILE",resource:"WOOD",number:8,id:1}},
    {coordinate:[0,1,-1],tile:{type:"RESOURCE_TILE",resource:"BRICK",number:6,id:2}},
    {coordinate:[-1,1,0],tile:{type:"RESOURCE_TILE",resource:"SHEEP",number:8,id:3}},
  ];
  game.nodes = {0:{id:0,color:"RED",building:"CITY",tile_coordinate:[1,0,-1],direction:"NORTH"}};
  game.adjacent_tiles = {0:game.tiles.map(t=>t.tile)};
  const pulse = production(before,game)!;
  expect([...pulse.sources]).toEqual([["WOOD",["1,0,-1","1,0,-1"]]]);
  game.player_state.P0_WOOD_IN_HAND = 2;
  expect(production(before,game)?.sources.get("WOOD")).toEqual(["1,0,-1"]);
  expect([...pulse.tiles]).toEqual(["1,0,-1","-1,1,0"]);
  expect([...pulse.gains]).toEqual([["WOOD",2],["SHEEP",0]]);
  expect(production(game,game)).toBeNull();
});

test("a new seven triggers the robber without a resource payout", () => {
  const before = makeGameState({action_records:[]});
  const game = {...before,action_records:before.action_records.slice()};
  game.action_records.push([["BLUE","ROLL",null],[4,3]]);
  const pulse = production(before,game)!;
  expect(pulse.seven).toBe(true);
  expect(pulse.tiles.size).toBe(0);
  expect(pulse.sources.size).toBe(0);
  expect(production(game,game)).toBeNull();
});

test("opponent flights follow public payouts even if a city produces less than two",()=>{
  const before=makeGameState({action_records:[]});
  const game=makeGameState({action_records:[[["RED","ROLL",null],[4,4]]],
    tiles:[{coordinate:[1,0,-1],tile:{type:"RESOURCE_TILE",resource:"ORE",number:8,id:3}}],
    nodes:{0:{id:0,color:"BLUE",building:"CITY",tile_coordinate:[1,0,-1],direction:"NORTH"}},
    roll_payouts:{1:{BLUE:[0,0,0,0,1]}}});
  game.adjacent_tiles={0:[game.tiles[0].tile]};
  expect(production(before,game)?.flights).toEqual([{to:"BLUE",resource:"ORE",tile:"1,0,-1"}]);
  game.roll_payouts={1:{}};
  expect(production(before,game)?.flights).toEqual([]);
});

test("bank stacks follow the public supply without showing counts",()=>{
  const {container,rerender}=render(<BankSupply counts={[19,10,9,5,4]}/>);
  const stacks=()=>Array.from(container.querySelectorAll<HTMLElement>(".bank-stack"),s=>s.dataset.depth);
  expect(stacks()).toEqual(["3","3","2","2","1"]);
  rerender(<BankSupply counts={[0,1,5,10,19]}/>);
  expect(stacks()).toEqual(["0","1","2","3","3"]);
  expect(screen.getByRole("img",{name:"Wood · Empty"})).toBeTruthy();
  expect(container.textContent).toBe("Bank");
});

test("the roller and each actual resource payout stay paired in roll history", () => {
  const game = makeGameState();
  game.colors = ["BLUE","WHITE","ORANGE","RED"];
  game.action_records = [[["BLUE","ROLL",null],[4,4]]];
  game.roll_payouts = {1:{BLUE:[2,0,0,0,0],RED:[0,0,1,2,0],WHITE:[0,0,0,0,0]}};
  const view = () => <><RollResult game={game}/><Roll game={game}/></>;
  const {container,rerender} = render(view());
  expect(container.querySelector(".roll-result strong")?.textContent).toBe("Blue rolled 8");
  const gains = () => Array.from(container.querySelectorAll(".roll-recipient"), el=>el.textContent?.trim());
  expect(gains()).toEqual(["You received +1 sheep +2 wheat","Blue received +2 wood"]);
  game.action_records.push([["RED","ROLL",null],[4,3]]);
  rerender(view());
  expect(container.querySelector(".roll-result strong")?.textContent).toBe("You rolled 7");
  expect(gains()).toEqual([]);
  const dialog = container.querySelector("dialog")!;
  dialog.showModal = () => dialog.setAttribute("open","");
  fireEvent.click(screen.getByLabelText("Last roll 4 + 3 = 7"));
  expect(gains()).toEqual(["You received +1 sheep +2 wheat","Blue received +2 wood"]);
  expect(dialog.querySelector("li:first-child .roll-gains")).toBeNull();
});
