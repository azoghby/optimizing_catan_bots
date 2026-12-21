import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import TradeComposer from "./TradeComposer";
import { makeGameState } from "../test/fixtures";
import Negotiation, { LiveOffer, tradeUpdate } from "./Negotiation";

afterEach(cleanup);
const click = (name:string) => fireEvent.click(screen.getByRole("button",{name}));

test("trade steps prevent overpayment and asking for what you give", () => {
  const send = vi.fn().mockResolvedValue(undefined);
  render(<TradeComposer hand={[1,0,0,0,0]} send={send}/>);
  click("Offer trade");
  click("Increase Give wood");
  for (const name of ["Increase Give wood", "Increase Get wood", "Send offer"]) {
    expect(screen.getByRole("button",{name})).toBeDisabled();
  }
  click("Increase Get brick");
  click("Send offer");
  expect(send).toHaveBeenCalledWith([1,0,0,0,0,0,1,0,0,0]);
});

test("counteroffer stays in one dialog and sends proposer-oriented terms", () => {
  const submit = vi.fn().mockResolvedValue(undefined);
  render(<Negotiation color="RED" proposer="BLUE" hand={[0,2,0,0,0]} counters={{}}
    replies={[["RED","REJECT_TRADE",[1,0,0,0,0,0,1,0,0,0]]]} submit={submit}/>);
  click("Counteroffer");
  expect(screen.getAllByRole("dialog")).toHaveLength(1);
  expect(screen.getByRole("button",{name:"Send counteroffer"})).toBeDisabled();
  click("Back to offer");
  expect(submit).not.toHaveBeenCalled();
  click("Counteroffer");
  click("Increase Give brick");
  click("Send counteroffer");
  expect(submit).toHaveBeenCalledWith(["RED","COUNTER_TRADE",[1,0,0,0,0,0,2,0,0,0]]);
});

test("accepted offers come before counteroffers and require explicit confirmation", () => {
  const submit = vi.fn().mockResolvedValue(undefined);
  const offer = [1,0,0,0,0,0,1,0,0,0];
  const counter = [2,0,0,0,0,0,1,0,0,0];
  render(<Negotiation color="RED" proposer="RED" hand={[2,0,0,0,0]} counters={{BLUE:counter}}
    replies={[["RED","CONFIRM_TRADE",[...counter,"BLUE"]],["RED","CONFIRM_TRADE",[...offer,"WHITE"]],
      ["RED","CANCEL_TRADE",null]]} submit={submit}/>);
  expect(screen.getByRole("dialog",{name:"White accepted your offer"})).toBeTruthy();
  expect(screen.getAllByRole("button",{name:/Trade with/})[0].textContent).toBe("Trade with White");
  expect(submit).not.toHaveBeenCalled();
  click("Trade with White");
  expect(submit).toHaveBeenCalledWith(["RED","CONFIRM_TRADE",[...offer,"WHITE"]]);
});

test("show all acceptances until resolved, and report confirmed terms from your side", () => {
  const game = makeGameState({colors:["BLUE","RED","WHITE","ORANGE"],current_turn_index:0,
    current_prompt:"DECIDE_ACCEPTEES",acceptees:[false,false,true,true],action_records:[]});
  expect(tradeUpdate(game)?.headline).toBe("White and Orange accepted Blue’s offer");
  game.current_prompt = "PLAY_TURN";
  game.action_records.push([["BLUE","CANCEL_TRADE",null],null]);
  expect(tradeUpdate(game)).toBeUndefined();
  game.action_records.push([["BLUE","CONFIRM_TRADE",[1,0,0,0,0,0,2,0,0,0,"RED"]],null]);
  expect(tradeUpdate(game)).toEqual({headline:"You traded with Blue",detail:"2 brick for 1 wood"});
});

test("the live offer follows each response and disappears once the proposer decides",()=>{
  const terms=[1,0,0,0,0,0,1,0,0,0];
  const game=makeGameState({colors:["RED","BLUE","ORANGE","WHITE"],current_turn_index:0,
    current_prompt:"DECIDE_TRADE",current_color:"WHITE",current_playable_actions:[],
    action_records:[
      [["RED","OFFER_TRADE",terms],null],
      [["BLUE","ACCEPT_TRADE",terms],null],
      [["ORANGE","REJECT_TRADE",terms],null],
    ]});
  const {container,rerender}=render(<LiveOffer game={game}/>);
  expect(screen.getByRole("img",{name:"1 wood"})).toBeVisible();
  expect(screen.getByRole("img",{name:"1 brick"})).toBeVisible();
  expect(container.querySelector('[data-reply=Accepted]')?.textContent).toContain("Blue");
  expect(container.querySelector('[data-reply=Declined]')?.textContent).toContain("Orange");
  expect(container.querySelector('[data-reply=Thinking]')?.textContent).toContain("White");
  expect(tradeUpdate(game)?.headline).toBe("Blue accepted your offer");
  game.current_prompt="PLAY_TURN";
  rerender(<LiveOffer game={game}/>);
  expect(container.childElementCount).toBe(0);
});

test("a short hand can counter in place and keep the other players’ replies visible",()=>{
  const terms=[1,0,0,0,0,0,2,0,0,0];
  const game=makeGameState({colors:["BLUE","WHITE","ORANGE","RED"],current_turn_index:0,
    current_prompt:"DECIDE_TRADE",current_color:"RED",acceptees:[false,true,false,false],
    counteroffers:[null,null,terms,null],action_records:[[["BLUE","OFFER_TRADE",terms],null]]});
  const submit=vi.fn();
  render(<Negotiation game={game} color="RED" proposer="BLUE" hand={[0,1,0,0,0]} counters={{ORANGE:terms}}
    replies={[["RED","REJECT_TRADE",terms]]} submit={submit}/>);
  expect(screen.getByRole("button",{name:"Accept"})).toBeDisabled();
  expect(screen.getByText("Missing")).toBeTruthy();
  expect(screen.getByRole("dialog")).not.toHaveAttribute("aria-modal","true");
  click("Hide trade offer");
  expect(screen.queryByRole("dialog")).toBeNull();
  click("Review trade");
  click("Counteroffer");
  expect(screen.getByText("Accepted")).toBeTruthy();
  expect(screen.getByText("Countered")).toBeTruthy();
  expect(screen.getByText(/Original offer/)).toBeTruthy();
  click("Back to offer");
  click("Decline");
  expect(submit).toHaveBeenCalledWith(["RED","REJECT_TRADE",terms]);
});

test("asking Blue about one wood keeps the two-wood offer available",async()=>{
  const terms=[0,0,0,1,0,2,0,0,0,0];
  const game=makeGameState({colors:["BLUE","RED","WHITE","ORANGE"],current_turn_index:0,
    current_prompt:"DECIDE_TRADE",current_color:"RED",action_records:[[["BLUE","OFFER_TRADE",terms],null]]});
  const submit=vi.fn().mockResolvedValue(undefined);
  const check=vi.fn().mockResolvedValue({ok:true,json:async()=>({interested:false})});
  vi.stubGlobal("fetch",check);
  try {
    render(<Negotiation game={game} color="RED" proposer="BLUE" hand={[2,0,0,0,0]} counters={{}}
      replies={[["RED","REJECT_TRADE",terms],["RED","ACCEPT_TRADE",terms]]} submit={submit}/>);
    click("Counteroffer");
    click("Decrease Give wood");
    click("Ask Blue first");
    expect(await screen.findByText(/Blue would pass/)).toBeVisible();
    expect(JSON.parse(check.mock.calls[0][1].body)).toEqual({state_index:game.state_index,terms:[0,0,0,1,0,1,0,0,0,0]});
    expect(submit).not.toHaveBeenCalled();
    click("Back to offer");
    click("Accept");
    expect(submit).toHaveBeenCalledWith(["RED","ACCEPT_TRADE",terms]);
  } finally { vi.unstubAllGlobals(); }
});
