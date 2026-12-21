import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,test,vi} from "vitest";
import type {MaritimeTradeAction} from "../utils/api.types";
import BankMenu from "./BankMenu";

afterEach(cleanup);
const actions:MaritimeTradeAction[]=[
  ["RED","MARITIME_TRADE",["WOOD","WOOD",null,null,"ORE"]],
  ["RED","MARITIME_TRADE",["BRICK","BRICK","BRICK",null,"WHEAT"]],
  ["RED","MARITIME_TRADE",["SHEEP","SHEEP","SHEEP","SHEEP","BRICK"]],
];
const button=(name:string)=>screen.getByRole("button",{name});
function open(choices=actions) {
  const submit=vi.fn().mockReturnValue(new Promise(()=>{}));
  render(<BankMenu actions={choices} disabled={false} submit={submit}/>);
  fireEvent.click(button("Bank"));
  return submit;
}
test("changing payment clears the receipt and prevents an accidental exchange",()=>{
  const submit=open();
  fireEvent.click(button("Give 2 wood"));
  expect(button("Get 1 wheat")).toBeDisabled();
  fireEvent.click(button("Get 1 ore"));
  expect(screen.getByText("Give 2 wood for 1 ore")).toBeVisible();
  fireEvent.click(button("Give 3 brick"));
  expect(button("Confirm trade")).toBeDisabled();
  fireEvent.click(button("Get 1 wheat"));
  fireEvent.click(button("Cancel"));
  expect(submit).not.toHaveBeenCalled();
});
test.each(actions.map((action,i)=>({action,i})))("confirms only the selected legal exchange $i",({action,i})=>{
  const submit=open([action]);
  expect(document.querySelectorAll(".bank-options svg")).toHaveLength(10);
  expect(button("Confirm trade")).toBeDisabled();
  fireEvent.click(button("Get 1 "+action[2][4]!.toLowerCase()));
  expect(submit).not.toHaveBeenCalled();
  const confirm=button("Confirm trade");
  fireEvent.click(confirm);
  fireEvent.click(confirm);
  expect(submit).toHaveBeenCalledOnce();
  expect(submit).toHaveBeenCalledWith(actions[i]);
});
