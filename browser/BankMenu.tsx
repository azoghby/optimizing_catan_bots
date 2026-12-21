import {useState} from "react";
import {Button, Popover} from "@mui/material";
import type {MaritimeTradeAction, ResourceCard} from "../utils/api.types";
import {Piece, resources} from "./Pieces";

type Props = {
  actions: MaritimeTradeAction[];
  disabled: boolean;
  submit: (action:MaritimeTradeAction)=>Promise<void>;
};

export default function BankMenu({actions,disabled,submit}:Props) {
  const [anchor,setAnchor]=useState<HTMLButtonElement|null>(null);
  const [give,setGive]=useState<ResourceCard>();
  const [get,setGet]=useState<ResourceCard>();
  const [pending,setPending]=useState(false);
  const [failed,setFailed]=useState(false);
  // Legal actions already account for ports, inventory and bank shortages.
  const price=(r:ResourceCard)=>actions.find(a=>a[2][0]===r)?.[2].slice(0,4).filter(Boolean).length;
  const option=(r:ResourceCard)=>actions.find(a=>a[2][0]===give && a[2][4]===r);
  const selected=get && option(get);
  function open(button:HTMLButtonElement) {
    const available=resources.filter(price);
    setGive(available.length===1 ? available[0] : undefined);
    setGet(undefined);
    setFailed(false);
    setAnchor(button);
  }
  async function confirm() {
    if (!selected || pending || failed || disabled) return;
    setPending(true);
    try { await submit(selected); setAnchor(null); }
    catch { setFailed(true); }
    finally { setPending(false); }
  }
  const tray=anchor?.closest(".player-tray");
  const top=anchor && tray ? tray.getBoundingClientRect().top-anchor.getBoundingClientRect().top : 0;
  return <>
    <Button disabled={disabled || !actions.length} variant="contained" color="secondary"
      aria-haspopup="dialog" aria-expanded={!!anchor} onClick={e=>open(e.currentTarget)}>Bank</Button>
    <Popover open={!!anchor} anchorEl={anchor} onClose={()=>{if(!pending) setAnchor(null);}}
      anchorOrigin={{vertical:top,horizontal:"center"}} transformOrigin={{vertical:"bottom",horizontal:"center"}}>
      <div role="dialog" aria-label="Bank trade" className="bank-picker" aria-busy={pending}>
        {(["give","get"] as const).map(side=><div key={side} role="group" aria-label={"You "+side}>
          <strong>You {side}</strong>
          <div className="bank-options">
            {resources.map(r=>{
              const giving=side==="give";
              const count=giving ? price(r) : 1;
              return <button key={r} className={"stock-"+r} aria-pressed={(giving ? give : get)===r}
                aria-label={(giving ? "Give "+(count ? count+" " : "") : "Get 1 ")+r.toLowerCase()}
                disabled={pending || failed || (giving ? !count : !option(r))}
                onClick={()=>{
                  if (!giving) setGet(r);
                  else if (give!==r) {setGive(r);setGet(undefined);}
                }}>
                <Piece name={r}/>
                <span>{giving && count ? count+" " : ""}{r.toLowerCase()}</span>
              </button>;
            })}
          </div>
        </div>)}
        <div className="bank-summary" role="status">
          {failed ? "Reload to check your hand before retrying." :
            give && get && selected ? "Give "+price(give)+" "+give.toLowerCase()+" for 1 "+get.toLowerCase() :
            give ? "Choose what to receive." : "Choose what to give."}
        </div>
        <div className="build-confirm">
          <button disabled={pending} onClick={()=>setAnchor(null)}>Cancel</button>
          <button disabled={!selected || pending || failed || disabled} onClick={confirm}>
            {pending ? "Trading…" : "Confirm trade"}
          </button>
        </div>
      </div>
    </Popover>
  </>;
}
