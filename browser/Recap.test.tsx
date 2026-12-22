import {expect, test} from "vitest";
import {makeGameState} from "../test/fixtures";
import {recap} from "./Recap";

test("credits completed deals once per participant and filters production by dice total",()=>{
  const game = makeGameState({colors:["RED","BLUE","WHITE","ORANGE"], winning_color:"BLUE",
    final_points:{RED:8, BLUE:10, WHITE:4, ORANGE:7},
    action_records:[
      [["RED","ROLL",null],[2,4]],
      [["RED","OFFER_TRADE",[1,0,0,0,0,0,0,0,0,1]],null],
      [["WHITE","ACCEPT_TRADE",[1,0,0,0,0,0,0,0,1,0]],null],
      [["RED","CONFIRM_TRADE",[1,0,0,0,0,0,0,0,0,1,"BLUE"]],null],
      [["BLUE","ROLL",null],[3,3]],
      [["WHITE","ROLL",null],[3,4]],
      [["ORANGE","ROLL",null],[1,1]],
    ],roll_payouts:{1:{RED:[1,0,0,0,0]},5:{RED:[0,1,0,0,0]},6:{},7:{RED:[0,0,0,2,0]}}});
  const {rolls, totals, seats, count} = recap(game);
  expect(count).toBe(4);
  expect(rolls.map(r=>r.count)).toEqual([1,0,0,0,2,1,0,0,0,0,0]);
  expect(rolls[5].expected).toBeCloseTo(4/6);
  expect(rolls[4].payouts.get("RED")).toEqual([1,1,0,0,0]);
  expect(totals.get("RED")).toEqual([1,1,0,2,0]);
  expect(seats.map(s=>[s.color,s.trades])).toEqual([["BLUE",1],["RED",1],["ORANGE",0],["WHITE",0]]);
});

import {render,fireEvent} from "@testing-library/react";
import {ReviewBody} from "./Analysis";

test("review links to the previous state and separates passing from production",()=>{
  const {container,getByText,unmount} = render(<ReviewBody id="example" data={{
    expected:[1,2,3,4,5],actual:[2,3,4,5,6],
    stolen:[0,1,4,3,1],blocked:[0,0,0,10,0],
    decisions:[{kind:"pass",turn:6,build:"city",move:30,cards:8,limit:7},
      ...[2,4,25].map(move=>({kind:"site" as const,turn:0,build:"settlement" as const,move,
        chosen:{pips:5,tiles:[[6,"WOOD"]] as [number,"WOOD"][]},best:{pips:8,tiles:[[5,"ORE"],[9,"ORE"]] as [number,"ORE"][]}}))]
  }}/>);
  expect(container.querySelector("tbody tr:last-child td:last-child")?.textContent).toBe("+5.0");
  const impact=container.querySelector('table[aria-label*="losses"]')!;
  expect(Array.from(impact.querySelectorAll("tbody tr:last-child td"), el=>el.textContent)).toEqual(["9","10"]);
  expect(impact.textContent).not.toContain("Wood");
  expect(container.querySelector('a[href="#/games/example/states/29"]')).toBeTruthy();
  expect(getByText("A city was available")).toBeTruthy();
  fireEvent.click(getByText("Review all 4 decisions"));
  expect(container.querySelectorAll("article").length).toBe(4);
  unmount();
});

import {Results} from "./Analysis";

test("paired comparisons count equal points and label short games",()=>{
  const a={cards:3,points:4,rolls:8}, b={cards:4,points:5,rolls:6};
  const {getByText,unmount}=render(<Results result={{pairs:[[a,b],[a,a],[b,a]],horizon:8,
    other:{tiles:[[3,"ORE"]],pips:2}}}/>);
  expect(getByText(/Tied on points in 1 of 3/)).toBeTruthy();
  expect(getByText(/until someone won/)).toBeTruthy();
  unmount();
});
