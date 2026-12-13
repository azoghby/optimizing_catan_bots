import axios from "axios";
import { expect, test, vi } from "vitest";
import { getState, postAction, setPerspective } from "../utils/apiClient";

vi.mock("axios", () => ({default: {get: vi.fn(), post: vi.fn()}}));

test("the original human perspective follows the game across navigation, replays and actions", async () => {
  setPerspective("RED");
  const get = vi.mocked(axios.get);
  get.mockResolvedValueOnce({status: 200, data: {seat: "BLUE"}}).mockResolvedValueOnce({data: {}});
  await getState("a");
  expect(get).toHaveBeenLastCalledWith(expect.stringMatching(/games\/a\/states\/latest$/), {params: {as: "BLUE"}});
  get.mockResolvedValueOnce({status: 409}).mockResolvedValueOnce({data: {}});
  await getState("b");
  expect(get).toHaveBeenLastCalledWith(expect.stringMatching(/games\/b\/states\/latest$/), {params: {as: "RED"}});
  setPerspective(null);
  get.mockResolvedValueOnce({data: {}});
  await getState("a", 1);
  expect(get).toHaveBeenLastCalledWith(expect.stringMatching(/games\/a\/states\/1$/), {params: {as: "BLUE"}});
  vi.mocked(axios.post).mockResolvedValueOnce({data: {}});
  await postAction("a");
  expect(axios.post).toHaveBeenCalledWith(expect.stringMatching(/games\/a\/actions$/), undefined, {params: {as: "BLUE"}});
  expect(get).toHaveBeenCalledTimes(5);
});

test("a failed lookup cannot fall through to another player's hand", async () => {
  vi.mocked(axios.get).mockRejectedValueOnce(new Error("unavailable"));
  await expect(getState("unavailable")).rejects.toThrow("unavailable");
  expect(axios.get).toHaveBeenLastCalledWith(expect.stringMatching(/\/controller$/), expect.anything());
});
