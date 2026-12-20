import type {GameState} from "../utils/api.types";
import {expect, test} from "vitest";
import {makeGameState} from "../test/fixtures";
import {render} from "@testing-library/react";
import {TurnPanel,turnLog,describe} from "./History";

test("turn log separates public production from trades and accounts for empty rolls",()=>{
  const game = makeGameState({colors:["BLUE","RED","WHITE","ORANGE"],action_records:[
    [["RED","BUILD_SETTLEMENT",1],null],
    [["BLUE","ROLL",null],[3,3]],
    [["BLUE","CONFIRM_TRADE",[1,0,0,0,0,0,0,0,0,1,"RED"]],null],
    [["BLUE","END_TURN",null],null],
    [["RED","PLAY_KNIGHT_CARD",null],null],
    [["RED","ROLL",null],[3,4]],
  ],roll_payouts:{2:{RED:[0,0,0,0,2],BLUE:[1,1,0,0,0]},6:{}}});
  const {turns,totals} = turnLog(game);
  expect(turns.map(t=>[t.sum,t.number])).toEqual([[7,2],[6,1]]);
  expect(turns[0].actions).toEqual([game.action_records[4]]);
  expect(turns[1].actions).toEqual([game.action_records[2]]);
  expect(totals.get("RED")).toEqual([0,0,0,0,2]);
  expect(totals.get("BLUE")).toEqual([1,1,0,0,0]);
  expect(totals.get("WHITE")).toEqual([0,0,0,0,0]);
});

test("robber log distinguishes tile numbers from cards taken",()=>{
  const game = makeGameState();
  expect(describe(game,[["BLUE","MOVE_ROBBER",[[0,0,0],"WHITE"]],"WOOD"]))
    .toBe("moved the robber to wheat (11) and stole a card from White");
});

test("rolls without gains show just the roll line",()=>{
  const game = makeGameState({action_records:[
    [["RED","ROLL",null],[3,4]],
    [["BLUE","ROLL",null],[2,2]],
    [["WHITE","ROLL",null],[1,1]],
    [["ORANGE","ROLL",null],[4,4]],
  ],roll_payouts:{1:{},2:{BLUE:[0,0,0,0,0]},4:{RED:[1,0,0,0,0]}}});
  const {container,unmount} = render(<TurnPanel game={game}/>);
  const entries = container.querySelectorAll(".turn-entry");
  expect(entries).toHaveLength(4);
  expect(entries[0].querySelector(".paid-line")?.textContent).toContain("+1");
  for (const entry of Array.from(entries).slice(1)) {
    expect(entry.textContent).toBe(entry.querySelector(".roll-line")?.textContent);
  }
  unmount();
});

test("show the card lost by Red and conceal steals between bots",()=>{
  const game=makeGameState({action_records:[
    [["BLUE","ROLL",null],[4,3]],
    [["BLUE","MOVE_ROBBER",[[0,0,0],"RED"]],"BRICK"],
    [["WHITE","ROLL",null],[4,3]],
    [["WHITE","MOVE_ROBBER",[[0,0,0],"BLUE"]],"ORE"],
  ]});
  const {container,unmount}=render(<TurnPanel game={game}/>);
  const steals=container.querySelectorAll(".steal-result");
  expect(steals[0].textContent).toContain("White stole a card from Blue");
  expect(steals[1].textContent).toContain("1 brick from you");
  unmount();
});

test("group negotiations while keeping counteroffers in the responder's direction",()=>{
  const game=makeGameState({colors:["RED","WHITE","BLUE","ORANGE"],action_records:[
    [["RED","ROLL",null],[1,2]],
    [["RED","OFFER_TRADE",[1,0,0,0,0,0,1,0,0,0]],null],
    [["WHITE","COUNTER_TRADE",[2,0,0,0,0,0,1,0,0,0]],null],
    [["BLUE","REJECT_TRADE",null],null],
    [["ORANGE","REJECT_TRADE",null],null],
    [["RED","CONFIRM_TRADE",[2,0,0,0,0,0,1,0,0,0,"WHITE"]],null],
  ]});
  const {container,unmount}=render(<TurnPanel game={game}/>);
  expect(container.querySelectorAll(".activity-row")).toHaveLength(1);
  expect(container.querySelector("details")?.textContent).toContain("White countered with 1 brick for 2 wood");
  expect(container.querySelectorAll(".trade-receipt")).toHaveLength(1);
  unmount();
});

test("show pre-roll actions, free roads and paid builds without leaking draws",()=>{
  const game=makeGameState({action_records:[
    [["BLUE","PLAY_ROAD_BUILDING",null],null],
    [["BLUE","BUILD_ROAD",[1,2]],null],
    [["BLUE","BUILD_ROAD",[2,3]],null],
    [["BLUE","ROLL",null],[1,2]],
    [["BLUE","BUILD_CITY",3],null],
    [["BLUE","BUY_DEVELOPMENT_CARD",null],"KNIGHT"],
    [["BLUE","END_TURN",null],null],
    [["RED","PLAY_KNIGHT_CARD",null],null]
  ]});
  const {container,unmount}=render(<TurnPanel game={game}/>);
  expect(container.querySelector(".turn-entry")?.textContent).toContain("You played a Knight");
  expect(container.querySelectorAll(".activity-cost")).toHaveLength(2);
  expect(container.textContent?.match(/free road/g)).toHaveLength(2);
  expect(container.textContent).not.toContain("KNIGHT");
  unmount();
});

import {moveDelay,scoreChanges} from "./LiveMove";

test("show an award transfer without exposing opponents' hidden points",()=>{
  const base={colors:["BLUE","RED","WHITE","ORANGE"] as GameState["colors"]};
  const before=makeGameState({...base,player_state:{P0_VICTORY_POINTS:6,P0_HAS_ROAD:true,P1_VICTORY_POINTS:4,P1_ACTUAL_VICTORY_POINTS:5}});
  const after=makeGameState({...base,player_state:{P0_VICTORY_POINTS:4,P1_VICTORY_POINTS:6,P1_ACTUAL_VICTORY_POINTS:7,P1_HAS_ROAD:true},final_points:{BLUE:7}});
  expect(scoreChanges(before,after)).toEqual([{color:"BLUE",points:-2},{color:"RED",points:2,award:"Longest Road"}]);
});

test("both paces leave more time for a build or payout than a rejection",()=>{
  const sample=(record:GameState["action_records"][number])=>makeGameState({is_initial_build_phase:false,action_records:[record]});
  for(const slow of [true,false]){
    const reply=moveDelay(sample([["BLUE","REJECT_TRADE",null],null]),slow);
    expect(moveDelay(sample([["BLUE","BUILD_CITY",2],null]),slow)).toBeGreaterThan(reply);
    expect(moveDelay(sample([["BLUE","ROLL",null],[4,1]]),slow)).toBeGreaterThan(reply);
  }
});

import {tradeUpdate} from "./Negotiation";

test("announce only the selected partner and keep the exchange in the turn log",()=>{
  const terms=[1,0,0,0,0,0,2,0,0,0];
  const game=makeGameState({action_records:[
    [["BLUE","ROLL",null],[4,2]],
    [["BLUE","OFFER_TRADE",terms],null],
    [["WHITE","ACCEPT_TRADE",terms],null],
    [["ORANGE","ACCEPT_TRADE",terms],null],
    [["BLUE","CONFIRM_TRADE",[...terms,"WHITE"]],null],
  ]});
  expect(tradeUpdate(game)).toEqual({headline:"White accepted Blue’s offer",
    detail:"Blue gave 1 wood · White gave 2 brick"});
  const {container,unmount}=render(<TurnPanel game={game}/>);
  expect(container.querySelector(".trade-receipt strong")?.textContent).toBe("White accepted Blue’s offer");
  unmount();
  game.action_records.splice(2,1,[["WHITE","COUNTER_TRADE",terms],null]);
  expect(tradeUpdate(game)?.headline).toBe("Blue accepted White’s counteroffer");
});

import TableScores from "./TableScores";

test("a hidden point changes only the owner's private total until the game ends",()=>{
  const base=makeGameState({colors:["BLUE","RED","WHITE","ORANGE"],bot_colors:["BLUE","WHITE","ORANGE"],
    winning_color:null,player_state:{P0_VICTORY_POINTS:4,P0_ACTUAL_VICTORY_POINTS:6,
      P1_VICTORY_POINTS:5,P1_ACTUAL_VICTORY_POINTS:5,P2_VICTORY_POINTS:2,P3_VICTORY_POINTS:3}});
  const {container,rerender,unmount}=render(<TableScores state={base}/>);
  const points=(color:string)=>container.querySelector('[data-seat="'+color+'"] td')?.textContent;
  expect(points("RED")).toBe("5");
  const drawn={...base,player_state:{...base.player_state,P1_ACTUAL_VICTORY_POINTS:7}};
  expect(scoreChanges(base,drawn)).toEqual([]);
  rerender(<TableScores state={drawn}/>);
  expect(points("RED")).toBe("5 (7)");
  expect(points("BLUE")).toBe("4");
  rerender(<TableScores state={{...drawn,winning_color:"WHITE",final_points:{BLUE:6,RED:7,WHITE:10,ORANGE:3}}}/>);
  expect(points("RED")).toBe("7");
  expect(points("BLUE")).toBe("6");
  expect(container.querySelector(".private-vp")).toBeNull();
  unmount();
});
