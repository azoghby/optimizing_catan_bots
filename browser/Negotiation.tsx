import {localFetch} from "../bridge";
import {seatName} from "./Exchange";
export {seatName};
import { Exchange, TradeCards } from "./Pieces";
import { useState } from "react";
import { Button, Paper, Portal, DialogActions, DialogContent, DialogTitle } from "@mui/material";
import type { GameActionRecord, Color, DomesticTrade, GameAction, GameState } from "../utils/api.types";
import { TradeEditor, bundleText } from "./TradeComposer";

type Props = {
  game?:GameState;
  replies: DomesticTrade[];
  color: Color;
  proposer: Color;
  accepted?: Color[];
  counters: Partial<Record<Color, number[] | null>>;
  hand: number[];
  submit: (action: GameAction) => Promise<void>;
};

export function acceptedText(seats: Color[], proposer: Color) {
  const names = new Intl.ListFormat("en").format(seats.map(seatName));
  return names+" accepted "+(proposer === "RED" ? "your" : seatName(proposer)+"’s")+" offer";
}

type Response = "Accepted" | "Declined" | "Countered" | "Thinking" | "Waiting" | "Your choice";
export function negotiationState(game:GameState) {
  if (!["DECIDE_TRADE","DECIDE_ACCEPTEES"].includes(game.current_prompt)) return null;
  const proposer=game.colors[game.current_turn_index];
  const answers=new Map<Color,Response>();
  let terms:number[] | undefined;
  for (let i=game.action_records.length-1;i>=0;i--) {
    const [seat,action,value]=game.action_records[i][0];
    if (action==="OFFER_TRADE") {
      terms=value?.slice(0,10).map(Number);
      break;
    }
    if (action==="REJECT_TRADE") answers.set(seat,"Declined");
    else if (action==="ACCEPT_TRADE") answers.set(seat,"Accepted");
    else if (action==="COUNTER_TRADE") answers.set(seat,"Countered");
    else break;
  }
  const players=game.colors.flatMap((seat,i)=>{
    if (seat===proposer) return [];
    const status:Response=game.acceptees?.[i] ? "Accepted" : game.counteroffers?.[i] ? "Countered" :
      answers.get(seat) ?? (seat!==game.current_color ? "Waiting" : seat==="RED" ? "Your choice" : "Thinking");
    return [{seat,status}];
  });
  return {players,proposer,terms};
}

function Responses({offer}:{offer:NonNullable<ReturnType<typeof negotiationState>>}) {
  return <div className="trade-responses" role="status" aria-label="Trade replies" aria-atomic="true">
    {offer.players.map(({seat,status})=>
      <div key={seat} data-reply={status}>
        <strong className="trade-seat"><i aria-hidden="true" className={"house "+seat}/>{seatName(seat)}</strong>
        <span>{status}</span>
      </div>)}
  </div>;
}

export function LiveOffer({game}:{game:GameState}) {
  const offer=negotiationState(game);
  if (!offer?.terms || game.current_playable_actions.some(a=>a[1]==="REJECT_TRADE" || a[1]==="CANCEL_TRADE")) return null;
  const {terms,proposer}=offer;
  return <section className="live-offer" aria-label="Trade in progress">
    <div className="offer-terms"><strong>{proposer==="RED" ? "Your offer" : seatName(proposer)+"’s offer"}</strong>
      <span className="trade-preview"><TradeCards counts={terms.slice(0,5)}/> for <TradeCards counts={terms.slice(5)}/></span>
    </div>
    <Responses offer={offer}/>
  </section>;
}

// An acceptance is provisional until the proposer chooses a partner.
// Only name the selected player, even if several seats said yes.
export function completedTrade(records:GameActionRecord[]) {
  const last=records[records.length-1]?.[0];
  if (last?.[1]!=="CONFIRM_TRADE") return;
  const [from,,terms]=last;
  const partner=terms?.[10];
  if (typeof partner!=="string" || from==="RED" || partner==="RED") return;
  for (let i=records.length-2;i>=0;i--) {
    const [seat,kind]=records[i][0];
    if (kind==="COUNTER_TRADE" && seat===partner)
      return seatName(from)+" accepted "+seatName(partner)+"’s counteroffer";
    if (!["ACCEPT_TRADE","COUNTER_TRADE","REJECT_TRADE"].includes(kind)) break;
  }
  return seatName(partner)+" accepted "+seatName(from)+"’s offer";
}

export function tradeUpdate(game: GameState) {
  const last = game.action_records[game.action_records.length-1]?.[0];
  if (last?.[1] === "CONFIRM_TRADE" && last[2]) {
    const [from,,terms] = last;
    const partner = terms[10];
    if (typeof partner !== "string") return;
    const reverse = partner === "RED";
    const give = bundleText(terms.slice(0,5)), get = bundleText(terms.slice(5,10));
    const completed=completedTrade(game.action_records);
    if (completed) return {
      headline:completed,
      detail:seatName(from)+" gave "+give+" · "+seatName(partner)+" gave "+get,
    };
    return {
      headline: reverse ? "You traded with "+seatName(from) : seatName(from)+" traded with "+seatName(partner),
      detail: reverse ? get+" for "+give : give+" for "+get,
    };
  }
  if (!["DECIDE_TRADE","DECIDE_ACCEPTEES"].includes(game.current_prompt)) return;
  const seats = negotiationState(game)?.players.filter(p=>p.status==="Accepted").map(p=>p.seat) ?? [];
  if (seats.length) {
    const proposer=game.colors[game.current_turn_index];
    return {headline:acceptedText(seats,proposer),
      detail:game.current_prompt==="DECIDE_ACCEPTEES" ?
        (proposer==="RED" ? "Choose a partner to complete the trade" : seatName(proposer)+" is choosing a partner") : undefined};
  }
}

function focusOffer(panel: HTMLDivElement | null) {
  panel?.focus({preventScroll:true});
}

export default function Negotiation({ game, accepted = [], replies, color, proposer, counters, hand, submit }: Props) {
  const offer=game && negotiationState(game);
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

  async function ask(terms:number[]) {
    if (!game) throw Error();
    const result = await localFetch("/api/games/"+game.game.id+"/counter-check", {
      method:"POST", body:JSON.stringify({state_index:game.state_index,terms:reverse(terms)}),
    });
    if (!result.ok) throw Error();
    return (await result.json()).interested as boolean;
  }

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
    <Button aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "Hide trade" : "Review trade"}</Button>
    {open && <Portal><div className="offer-dialog">
      <Paper role="dialog" className="MuiDialog-paper offer-sheet" elevation={0} data-incoming={!!original && !editing}
        aria-labelledby={editing ? "trade-title" : "negotiation-title"}
        tabIndex={-1} ref={focusOffer}
        onKeyDown={e => { if (e.key === "Escape") setOpen(false); }}>
      {editing && original ? <TradeEditor context={offer && <Responses offer={offer}/>}  hand={hand} original={reverse(original)}
        quote={game ? {name:seatName(proposer),ask} : undefined}
        close={()=>setEditing(false)} send={terms=>submit([color, "COUNTER_TRADE", reverse(terms)])}/> : <>
      <DialogTitle id="negotiation-title">{reject ? seatName(proposer)+" offers a trade" :
        accepting.length ? acceptedText(accepting,proposer) : "Choose a trading partner"}</DialogTitle>
      <DialogContent>
        {original && <Exchange give={original.slice(5)} get={original.slice(0,5)} hand={hand}/>}
        {offer && <Responses offer={offer}/>}
        {reject && !offer && accepted.length > 0 && <p className="accepted-note">{acceptedText(accepted,proposer)}</p>}
        {accepting.length > 0 && <p className="confirm-note">Choose a partner to complete the trade.</p>}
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
        <Button aria-label="Hide trade offer" onClick={() => setOpen(false)}>×</Button>
        {cancel && <Button disabled={pending} onClick={() => act(cancel)}>Cancel trade</Button>}
        {reject && <Button disabled={pending} onClick={() => act(reject)}>Decline</Button>}
        {original && <Button disabled={pending || !hand.some(Boolean)} onClick={()=>setEditing(true)}>Counteroffer</Button>}
        {reject && <Button disabled={pending || !accept} variant="contained" onClick={() => accept && act(accept)}>Accept</Button>}
      </DialogActions>
      </>}
      </Paper>
    </div></Portal>}
  </>;
}
