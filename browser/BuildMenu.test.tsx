import {cleanup, fireEvent, render, screen} from "@testing-library/react";
import {afterEach, expect, test, vi} from "vitest";
import BuildMenu, {type BuildItem} from "./BuildMenu";

afterEach(cleanup);
function setup() {
  const buy=vi.fn(), place=vi.fn();
  const items:BuildItem[]=[
    {label:"Development Card",disabled:false,onClick:buy},
    {label:"City",disabled:true,onClick:place},
    {label:"Settlement",disabled:false,onClick:place},
    {label:"Road",disabled:false,onClick:place},
  ];
  render(<BuildMenu items={items} disabled={false}/>);
  fireEvent.click(screen.getByRole("button",{name:"Build"}));
  return {buy,place};
}
test("shows the four pieces with their prices and preserves placement and disabled actions",()=>{
  const {buy,place}=setup();
  expect(document.querySelectorAll(".build-preview > svg")).toHaveLength(4);
  expect(screen.getByRole("button",{name:/City.*2 wheat.*3 ore/})).toBeDisabled();
  fireEvent.click(screen.getByRole("button",{name:/Road.*1 wood.*1 brick/}));
  expect(place).toHaveBeenCalledOnce();
  expect(buy).not.toHaveBeenCalled();
});
test("canceling a development card costs nothing",()=>{
  const {buy}=setup();
  fireEvent.click(screen.getByRole("button",{name:/Development card.*1 sheep.*1 wheat.*1 ore/}));
  fireEvent.click(screen.getByRole("button",{name:"Cancel"}));
  expect(buy).not.toHaveBeenCalled();
});
test("only an explicit confirmation buys a card",()=>{
  const {buy}=setup();
  buy.mockReturnValue(new Promise(()=>{}));
  fireEvent.click(screen.getByRole("button",{name:/Development card/}));
  expect(buy).not.toHaveBeenCalled();
  const button=screen.getByRole("button",{name:"Buy card"});
  fireEvent.click(button);
  fireEvent.click(button);
  expect(buy).toHaveBeenCalledOnce();
});
