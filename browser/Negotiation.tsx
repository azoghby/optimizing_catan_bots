import { Exchange } from "./Pieces";
import { useState } from "react";
import { Button, Dialog, DialogActions, DialogContent, DialogTitle } from "@mui/material";
import type { Color, DomesticTrade, GameAction, GameState } from "../utils/api.types";
import { TradeEditor, bundleText } from "./TradeComposer";

type Props = {
  replies: DomesticTrade[];
  color: Color;
  proposer: Color;
  accepted?: Color[];
  counters: Partial<Record<Color, number[] | null>>;
  hand: number[];
  submit: (action: GameAction) => Promise<void>;
};

export function seatName(color: Color) {
  return color === "RED" ? "You" : color[0]+color.slice(1).toLowerCase();
}

export function acceptedText(seats: Color[], proposer: Color) {
  const names = new Intl.ListFormat("en").format(seats.map(seatName));
  return names+" accepted "+(proposer === "RED" ? "your" : seatName(proposer)+"’s")+" offer";
}

export function tradeUpdate(game: GameState) {
  const last = game.action_records[game.action_records.length-1]?.[0];
  if (last?.[1] === "CONFIRM_TRADE" && last[2]) {
    const [from,,terms] = last;
    const partner = terms[10];
    if (typeof partner !== "string") return;
    const reverse = partner === "RED";
    const give = bundleText(terms.slice(0,5)), get = bundleText(terms.slice(5,10));
    return {
      headline: reverse ? "You traded with "+seatName(from) : seatName(from)+" traded with "+seatName(partner),
      detail: reverse ? get+" for "+give : give+" for "+get,
    };
  }
  if (!["DECIDE_TRADE","DECIDE_ACCEPTEES"].includes(game.current_prompt)) return;
  const seats = game.colors.filter((_,i)=>game.acceptees?.[i]);
  if (seats.length) return {headline:acceptedText(seats,game.colors[game.current_turn_index])};
}

export default function Negotiation({ accepted = [], replies, color, proposer, counters, hand, submit }: Props) {
  const [open, setOpen] = useState(true);
  const [editing,setEditing] = useState(false);
  const [pending, setPending] = useState(false);
  const [failed, setFailed] = useState(false);
  const reject = replies.find(a => a[1] === "REJECT_TRADE");
  const accept = replies.find(a => a[1] === "ACCEPT_TRADE");
  const cancel = replies.find(a => a[1] === "CANCEL_TRADE");
  const isCounter = (a: DomesticTrade) => !!counters[a[2]?.[10] as Color];
  const choices = replies.filter(a => a[1] === "CONFIRM_TRADE")
    .sort((a,b) => Number(isCounter(a))-Number(isCounter(b)));
  const accepting = choices.flatMap(a => {
    const seat = a[2]?.[10];
    return typeof seat === "string" && !counters[seat] ? [seat] : [];
  });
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
    <Dialog open={open} onClose={() => setOpen(false)} fullWidth maxWidth="xs" aria-labelledby={editing ? "trade-title" : "negotiation-title"}>
      {editing && original ? <TradeEditor hand={hand} original={reverse(original)}
        close={()=>setEditing(false)} send={terms=>submit([color, "COUNTER_TRADE", reverse(terms)])}/> : <>
      <DialogTitle id="negotiation-title">{reject ? seatName(proposer)+" offers a trade" :
        accepting.length ? acceptedText(accepting,proposer) : "Choose a trading partner"}</DialogTitle>
      <DialogContent>
        {reject && accepted.length > 0 && <p className="accepted-note">{acceptedText(accepted,proposer)}</p>}
        {accepting.length > 0 && <p className="confirm-note">Choose a partner to complete the trade.</p>}
        {original && <Exchange give={original.slice(5)} get={original.slice(0,5)} hand={hand}/>}
        {choices.map(a => a[2] && <div className="trade-option" data-accepted={!isCounter(a)} key={String(a[2][10])}>
          <div><strong className="trade-seat"><i className={"house "+a[2][10]}/>{seatName(a[2][10] as Color)}
            <small>{isCounter(a) ? "Counteroffer" : "Accepted"}</small></strong>
            <Exchange give={a[2].slice(0,5).map(Number)} get={a[2].slice(5,10).map(Number)}/></div>
          <Button disabled={pending} variant="contained" onClick={() => act(a)}>Trade with {seatName(a[2][10] as Color)}</Button>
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
        {original && <Button disabled={pending || !hand.some(Boolean)} onClick={()=>setEditing(true)}>Counteroffer</Button>}
        {accept && <Button disabled={pending} variant="contained" onClick={() => act(accept)}>Accept</Button>}
      </DialogActions>
      </>}
    </Dialog>
  </>;
}
