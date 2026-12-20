import {test, expect, vi} from "vitest";
import {render, screen, fireEvent} from "@testing-library/react";
import App from "./App";

vi.mock("./utils/apiClient", () => ({createGame:vi.fn(), getState:vi.fn()}));

test("practice opens with Fast selected and lets the player change opponents before starting", () => {
  render(<App/>);
  const menu = screen.getByRole("combobox", {name:"Bots for new games"});
  expect(menu).toHaveValue("FAST");
  expect(screen.getAllByRole("option").map(el=>el.textContent)).toEqual(["Classic","Fast","Advanced","Expert"]);
  fireEvent.change(menu, {target:{value:"EXPERT"}});
  expect(menu).toHaveValue("EXPERT");
  expect(screen.getByRole("button",{name:"Play now"})).toBeEnabled();
});
