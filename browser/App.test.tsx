import {test, expect, vi} from "vitest";
import {render, screen, fireEvent} from "@testing-library/react";
import App from "./App";

vi.mock("./utils/apiClient", () => ({createGame:vi.fn(), getState:vi.fn()}));

test("practice opens with Normal selected and lets the player change opponents before starting", () => {
  render(<App/>);
  expect(screen.getByRole("heading", {name:"Catan Offline"})).toBeVisible();
  expect(screen.getByText("Be the first to reach 10 points.")).toBeVisible();
  const note = screen.getByRole("complementary", {name:"Offline play"});
  expect(note).toHaveTextContent("Open this page once on Wi-Fi");
  expect(note).toHaveTextContent("bookmark this page");
  expect(note).not.toHaveTextContent("Ready offline");
  const menu = screen.getByRole("combobox", {name:"Bots for new games"});
  expect(menu).toHaveValue("NORMAL");
  expect(screen.getAllByRole("option").map(el=>el.textContent)).toEqual(["Normal","Expert"]);
  fireEvent.change(menu, {target:{value:"EXPERT"}});
  expect(menu).toHaveValue("EXPERT");
  expect(screen.getByRole("button",{name:"Play now"})).toBeEnabled();
});
