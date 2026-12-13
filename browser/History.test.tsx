import {expect, test} from "vitest";
import {makeGameState} from "../test/fixtures";
import {turnLog,describe} from "./History";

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
