import { useState } from "react";
import { Button, Dialog, DialogActions, DialogContent, DialogTitle } from "@mui/material";

export const resources = ["WOOD", "BRICK", "SHEEP", "WHEAT", "ORE"] as const;
export const bundleText = (counts: readonly (number | string)[]) =>
  resources.flatMap((r, i) => counts[i] ? [counts[i] + " " + r.toLowerCase()] : []).join(" + ");

export function Hand({ counts }: { counts: number[] }) {
  return <section className="winter-hand" aria-label="Your resources">
    <strong>Your hand · {counts.reduce((a,b) => a+b, 0)} cards</strong>
    <div>{resources.map((r,i) => <span key={r}>{r.toLowerCase()} <b>{counts[i]}</b></span>)}</div>
  </section>;
}

export default function TradeComposer({ hand, send }: { hand: number[]; send: (terms: number[]) => void }) {
  const [open, setOpen] = useState(false);
  const [terms, setTerms] = useState<number[]>(Array(10).fill(0));
  const give = terms.slice(0,5);
  const ask = terms.slice(5);
  const valid = give.some(Boolean) && ask.some(Boolean) &&
    give.every((n,i) => n <= hand[i] && !(n && ask[i]));
  function setCount(index: number, count: number, limit: number) {
    setTerms(previous => previous.map((n,i) => i === index ?
      Math.max(0, Math.min(limit, Math.floor(count) || 0)) : n));
  }
  return <>
    <Button variant="contained" disabled={!hand.some(Boolean)} onClick={() => {
      setTerms(Array(10).fill(0)); setOpen(true);
    }}>Offer trade</Button>
    <Dialog open={open} onClose={() => setOpen(false)} fullWidth maxWidth="xs" aria-labelledby="trade-title">
      <DialogTitle id="trade-title">Offer a player trade</DialogTitle>
      <DialogContent>
        <table className="trade-grid"><thead><tr><th>Resource</th><th>In hand</th><th>You give</th><th>You get</th></tr></thead>
          <tbody>{resources.map((r,i) => <tr key={r}><th>{r.toLowerCase()}</th><td>{hand[i]}</td>
            {[0,5].map(offset => {
              const index = offset+i;
              const limit = offset ? 19 : hand[i];
              return <td key={offset}><input type="number" min="0" max={limit}
                disabled={!limit || !!terms[(offset ? 0 : 5)+i]}
                aria-label={(offset ? "Get " : "Give ")+r.toLowerCase()}
                value={terms[index] || ""} placeholder="0"
                onChange={e => setCount(index, e.target.valueAsNumber, limit)} /></td>;
            })}</tr>)}</tbody></table>
        <p>You give {bundleText(give) || "—"}<br/>You get {bundleText(ask) || "—"}</p>
      </DialogContent>
      <DialogActions><Button onClick={() => setOpen(false)}>Cancel</Button>
        <Button disabled={!valid} variant="contained" onClick={() => {setOpen(false); send(terms);}}>Send offer</Button>
      </DialogActions>
    </Dialog>
  </>;
}
