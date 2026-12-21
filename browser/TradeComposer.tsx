import { useState, type ReactNode } from "react";
import { Button, Dialog, DialogActions, DialogContent, DialogTitle } from "@mui/material";
import { Piece, resources, TradeCards } from "./Pieces";

export { resources };
export const bundleText = (counts: readonly (number | string)[]) =>
  resources.flatMap((r, i) => counts[i] ? [counts[i] + " " + r.toLowerCase()] : []).join(" + ");

type Offer = { hand: number[]; send: (terms: number[]) => Promise<void> };

export function TradeEditor({hand, send, original, close, context}: Offer & {context?:ReactNode;original?:number[]; close:()=>void}) {
  const [terms,setTerms] = useState<number[]>(() => original ?
    original.map((n,i) => i < 5 ? Math.min(n,hand[i]) : n) : Array(10).fill(0));
  const [pending,setPending] = useState(false);
  const [failed,setFailed] = useState(false);
  const give = terms.slice(0,5), get = terms.slice(5);
  const valid = give.some(Boolean) && get.some(Boolean) &&
    (!original || terms.some((n,i) => n !== original[i]));
  async function submit() {
    if (!valid || pending) return;
    setPending(true);
    try { await send(terms); close(); }
    catch { setFailed(true); setPending(false); }
  }
  return <>
    <DialogTitle id="trade-title">{original ? "Counteroffer" : "Offer a trade"}</DialogTitle>
    <DialogContent>
      {original && <div className="original-offer">Original offer <span className="trade-preview">Give <TradeCards counts={original.slice(0,5)}/> for <TradeCards counts={original.slice(5)}/></span></div>}
      {context}
      <table className="trade-grid">
        <thead><tr><th>In hand</th><th>You give</th><th>You get</th></tr></thead>
        <tbody>{resources.map((r,i) => <tr key={r}>
          <th scope="row"><div className="trade-stock"><Piece name={r}/>{r.toLowerCase()} <b>{hand[i]}</b></div></th>
          {[0,5].map(offset => {
            const index = i+offset, amount = terms[index];
            const limit = terms[(offset ? 0 : 5)+i] ? 0 : offset ? 19 : hand[i];
            const label = (offset ? "Get " : "Give ")+r.toLowerCase();
            function change(value:number) {
              setTerms(terms.map((n,j)=> j === index ? Math.max(0,Math.min(limit, Math.floor(value)||0)) : n));
            }
            return <td key={offset}><div className="stepper" data-selected={amount>0}>
              <button aria-label={"Decrease "+label} disabled={pending || !amount} onClick={()=>change(amount-1)}>−</button>
              <input type="number" inputMode="numeric" aria-label={label} min="0" max={limit}
                value={amount || ""} placeholder="0" disabled={!limit || pending}
                onChange={e=>change(e.target.valueAsNumber)}/>
              <button aria-label={"Increase "+label} disabled={pending || amount>=limit} onClick={()=>change(amount+1)}>+</button>
            </div></td>;
          })}
        </tr>)}</tbody>
      </table>
      <div className="offer-preview" role="status">
        {failed ? "Couldn’t save the offer. Check your game before retrying." :
          valid ? "Give "+bundleText(give)+" for "+bundleText(get) :
          original && give.some(Boolean) && get.some(Boolean) ? "Change a quantity to counter." :
          "Pick at least one card on each side."}
      </div>
    </DialogContent>
    <DialogActions>
      <Button disabled={pending} onClick={close}>{original ? "Back to offer" : "Cancel"}</Button>
      <Button disabled={!valid || pending} variant="contained" onClick={submit}>
        {pending ? "Sending…" : original ? "Send counteroffer" : "Send offer"}
      </Button>
    </DialogActions>
  </>;
}

export default function TradeComposer({hand,send}:Offer) {
  const [open,setOpen] = useState(false);
  const close = () => setOpen(false);
  return <>
    <Button variant="contained" disabled={!hand.some(Boolean)} onClick={()=>setOpen(true)}>Offer trade</Button>
    <Dialog open={open} onClose={close} fullWidth maxWidth="xs" aria-labelledby="trade-title">
      <TradeEditor hand={hand} send={send} close={close}/>
    </Dialog>
  </>;
}
