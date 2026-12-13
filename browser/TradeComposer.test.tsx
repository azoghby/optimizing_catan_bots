import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import TradeComposer from "./TradeComposer";
import Negotiation from "./Negotiation";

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
