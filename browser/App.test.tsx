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
  expect(screen.getByRole("radiogroup", {name:"Difficulty"})).toBeVisible();
  const normal = screen.getByRole("radio", {name:"Normal"});
  const expert = screen.getByRole("radio", {name:"Expert"});
  expect(screen.getAllByRole("radio")).toHaveLength(2);
  expect(normal).toBeChecked();
  fireEvent.click(expert);
  expect(expert).toBeChecked();
  expect(normal).not.toBeChecked();
  fireEvent.click(normal);
  expect(normal).toBeChecked();
  expect(screen.getByRole("button",{name:"Play now"})).toBeEnabled();
});
