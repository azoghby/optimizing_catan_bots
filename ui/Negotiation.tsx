import { useState } from "react";
import { Button, Dialog, DialogActions, DialogContent, DialogTitle } from "@mui/material";
import type { Color, DomesticTrade, GameAction } from "../utils/api.types";
import TradeComposer, { bundleText } from "./TradeComposer";

type Props = {
  replies: DomesticTrade[];
  color: Color;
  proposer: Color;
  counters: Partial<Record<Color, number[] | null>>;
  hand: number[];
  submit: (action: GameAction) => Promise<void>;
};

export default function Negotiation({ replies, color, proposer, counters, hand, submit }: Props) {
  const [open, setOpen] = useState(true);
  const [pending, setPending] = useState(false);
  const [failed, setFailed] = useState(false);
  const reject = replies.find(a => a[1] === "REJECT_TRADE");
  const accept = replies.find(a => a[1] === "ACCEPT_TRADE");
  const cancel = replies.find(a => a[1] === "CANCEL_TRADE");
  const choices = replies.filter(a => a[1] === "CONFIRM_TRADE");
  const original = reject?.[2]?.slice(0,10).map(Number);
  const reverse = (terms: number[]) => [...terms.slice(5,10), ...terms.slice(0,5)];

  async function act(action: GameAction) {
    if (pending) return;
    setPending(true);
    try {
      await submit(action);
    } catch {
      setFailed(true);
      setPending(false);
    }
  }

  return <>
    <Button onClick={() => setOpen(true)}>Review trade</Button>
    <Dialog open={open} onClose={() => setOpen(false)} fullWidth maxWidth="xs" aria-labelledby="negotiation-title">
      <DialogTitle id="negotiation-title">{reject ? proposer + " offered a trade" : "Choose a trading partner"}</DialogTitle>
      <DialogContent>
        {original && <p>You give {bundleText(original.slice(5))}<br/>You get {bundleText(original.slice(0,5))}</p>}
        {choices.map(a => a[2] && <div className="trade-option" key={String(a[2][10])}>
          <span><strong>{counters[a[2][10] as Color] ? "Counteroffer" : "Original offer accepted"}</strong><br/>You give {bundleText(a[2].slice(0,5))}<br/>You get {bundleText(a[2].slice(5,10))}</span>
          <Button disabled={pending} variant="contained" onClick={() => act(a)}>Trade with {a[2][10]}</Button>
        </div>)}
        {cancel && Object.entries(counters).map(([seat, terms]) => terms &&
          !choices.some(a => a[2]?.[10] === seat) && <p key={seat}><strong>{seat} countered</strong><br/>
          You give {bundleText(terms.slice(0,5))} for {bundleText(terms.slice(5))}. You don't have enough to pay.</p>)}
        {cancel && !choices.length && <p>There is no exchange you can complete.</p>}
        {failed && <p role="alert">The trade could not be saved. Refresh to load the latest move.</p>}
      </DialogContent>
      <DialogActions sx={{ flexWrap: "wrap" }}>
        <Button onClick={() => setOpen(false)}>View board</Button>
        {cancel && <Button disabled={pending} onClick={() => act(cancel)}>Cancel trade</Button>}
        {reject && <Button disabled={pending} onClick={() => act(reject)}>Decline</Button>}
        {original && !pending && <TradeComposer hand={hand} original={reverse(original)}
          send={terms => act([color, "COUNTER_TRADE", reverse(terms)])}/>}
        {accept && <Button disabled={pending} variant="contained" onClick={() => act(accept)}>Accept</Button>}
      </DialogActions>
    </Dialog>
  </>;
}
