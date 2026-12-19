import TableScores from "./TableScores";
import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,test,vi} from "vitest";
import {makeGameState} from "../test/fixtures";
import Development from "./Development";
import {exchange} from "./Exchange";
import {TurnPanel} from "./History";

afterEach(cleanup);

test("show only our cards and use legal play callbacks",()=>{
  const game=makeGameState({colors:["BLUE","RED","WHITE","ORANGE"],current_color:"RED",
    player_state:{P0_MONOPOLY_IN_HAND:1,P1_KNIGHT_IN_HAND:2,P1_VICTORY_POINT_IN_HAND:1,P1_ROAD_BUILDING_IN_HAND:1,P1_ROAD_BUILDING_OWNED_AT_START:false}});
  const onClick=vi.fn();
  render(<Development game={game} items={[{label:"Knight",disabled:false,onClick}]}/>);
  expect(screen.queryByText("Monopoly")).toBeNull();
  expect(screen.getByLabelText(/Road Building, 1 in hand, Next turn/)).toBeTruthy();
  fireEvent.click(screen.getByLabelText(/Knight, 2 in hand, Ready/));
  fireEvent.click(screen.getByText("Play Knight"));
  expect(onClick).toHaveBeenCalledTimes(1);
});

test("only final trades show both transfers, including port discounts",()=>{
  const game=makeGameState({action_records:[
    [["BLUE","ROLL",null],[4,3]],
    [["BLUE","ACCEPT_TRADE",null],null],
    [["BLUE","CONFIRM_TRADE",[2,0,0,0,0,0,0,0,0,1,"RED"]],null],
    [["BLUE","MARITIME_TRADE",["SHEEP","SHEEP",null,null,"WHEAT"]],null],
  ]});
  expect(exchange(game.action_records[1])).toBeNull();
  const {container}=render(<TurnPanel game={game}/>);
  const rows=container.querySelectorAll(".trade-receipt");
  expect(rows).toHaveLength(2);
  expect(rows[0].textContent).toMatch(/Blue gave2 sheep.*Bank gave1 wheat/);
  expect(rows[1].textContent).toMatch(/Blue gave2 wood.*You gave1 ore/);
});

test("a victory point is visible without a play action",()=>{
  const game=makeGameState({colors:["RED","BLUE","WHITE","ORANGE"],player_state:{P0_VICTORY_POINT_IN_HAND:2}});
  render(<Development game={game}/>);
  fireEvent.click(screen.getByLabelText(/Victory Point, 2 in hand/));
  expect(screen.getByText(/already includes/)).toBeTruthy();
  expect(screen.queryByText(/Play Victory/)).toBeNull();
});

test("after playing a Knight the other card remains inspectable and counts stay distinct",()=>{
  const game=makeGameState({colors:["RED","BLUE","ORANGE","WHITE"],bot_colors:["BLUE","ORANGE","WHITE"],
    current_color:"RED",current_prompt:"MOVE_ROBBER",
    player_state:{P0_KNIGHT_IN_HAND:1,P0_PLAYED_KNIGHT:2,P0_HAS_PLAYED_DEVELOPMENT_CARD_IN_TURN:true,
      P1_PLAYED_KNIGHT:3,P1_HAS_ARMY:true,P1_NUM_DEVELOPMENT_CARDS_IN_HAND:4}});
  const {container}=render(<><TableScores state={game}/><Development game={game}/></>);
  expect(container.querySelector("[data-seat=RED] td:nth-child(4)")?.textContent).toBe("1");
  expect(container.querySelector("[data-seat=RED] .army-count")?.textContent).toBe("2 Knights played");
  expect(container.querySelector("[data-seat=BLUE] .army-count")?.textContent).toContain("3 Knights playedLargest Army");
  fireEvent.click(screen.getByLabelText("Knight, 1 in hand, Next turn"));
  expect(screen.getByText(/already played/)).toBeTruthy();
  expect(screen.queryByText("Play Knight")).toBeNull();
});
