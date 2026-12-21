import {useState} from "react";
import {Button, Popover} from "@mui/material";
import {Piece, recipes, resources} from "./Pieces";

const illustrations = {
  Road: <>
    <path fill="#97291e" d="M4 28 36 10l8 5v7L12 40l-8-5Z"/>
    <path fill="#fa6950" d="M4 28 36 10l8 5-32 18Z"/>
    <path fill="#dc3927" d="M12 33v7l-8-5v-7Z"/>
  </>,
  Settlement: <>
    <path fill="#9b2c20" d="M5 22 18 9h12l13 13v17H5Z"/>
    <path fill="#f54c36" d="M5 39V22L18 9l13 13v17Z"/>
    <path fill="#ff8967" d="M18 9h12l13 13H31Z"/>
  </>,
  City: <>
    <path fill="#a62e20" d="M3 41V15L13 5h10l10 10v8h12v18Z"/>
    <path fill="#ee4934" d="M3 41V15L13 5l10 10v14h13v12Z"/>
    <path fill="#ff8967" d="M13 5h10l10 10H23ZM23 29l10-6h12l-9 6Z"/>
  </>,
  Development: <g stroke="#173d39">
    <rect x="9" y="3" width="30" height="42" rx="4" fill="#21594d"/>
    <rect x="12" y="6" width="24" height="36" rx="2" fill="none" stroke="#e5c881" strokeWidth="1.5"/>
    <path fill="#f8d689" d="m24 12 10 6v12l-10 6-10-6V18Z"/>
    <path fill="#21594d" d="m18 24 6-6 6 6v5H18Z"/>
  </g>,
};

type Item = keyof typeof illustrations;
export type BuildItem = {label:Exclude<Item,"Development">|"Development Card"; disabled:boolean; onClick:()=>void|Promise<void>};
type Props = {disabled:boolean; items:BuildItem[]};

function Preview({name}:{name:Item}) {
  const cost = recipes.find(([label])=>label===name)![1];
  return <>
    <svg aria-hidden="true" width="38" height="38" viewBox="0 0 48 48" stroke="#68291d" strokeWidth="2" strokeLinejoin="round">
      {illustrations[name]}
    </svg>
    <span>{name==="Development" ? "Development card" : name}</span>
    <span className="build-price">
      {resources.map((r,i)=>cost[i] ? <span key={r} title={cost[i]+" "+r.toLowerCase()}>
        <span className="sr-cost">{cost[i]} {r.toLowerCase()} </span>
        {Array.from({length:cost[i]},(_,j)=><Piece key={j} name={r}/>)}
      </span> : null)}
    </span>
  </>;
}

export default function BuildMenu({items,disabled}:Props) {
  const [anchor,setAnchor]=useState<HTMLButtonElement|null>(null);
  const [confirm,setConfirm]=useState(false);
  const [pending,setPending]=useState(false);
  const [failed,setFailed]=useState(false);
  const card=items.find(item=>item.label==="Development Card")!;
  function close() {
    setAnchor(null);
    setConfirm(false);
    setFailed(false);
  }
  async function buy() {
    if (pending || card.disabled || disabled) return;
    setPending(true);
    try { await card.onClick(); close(); }
    catch { setFailed(true); }
    finally { setPending(false); }
  }
  // Keep the hand visible while comparing the price to the cards held.
  const tray=anchor?.closest(".player-tray");
  const top=anchor && tray ? tray.getBoundingClientRect().top-anchor.getBoundingClientRect().top : 0;
  return <>
    <Button disabled={disabled} variant="contained" color="secondary" aria-haspopup="dialog"
      aria-expanded={!!anchor} onClick={e=>setAnchor(e.currentTarget)}>Build</Button>
    <Popover open={!!anchor} anchorEl={anchor} onClose={()=>{if(!pending) close();}}
      anchorOrigin={{vertical:top,horizontal:"center"}} transformOrigin={{vertical:"bottom",horizontal:"center"}}>
      <div className="build-picker" role="dialog" aria-label="Build" aria-busy={pending}>
        {confirm ? <>
          <div className="build-preview"><Preview name="Development"/></div>
          {failed ? <p role="alert">Couldn’t confirm the purchase. Reload to check your hand.</p> :
            <p>Spend these resources to draw one card?</p>}
          <div className="build-confirm">
            <button autoFocus disabled={pending} onClick={close}>Cancel</button>
            <button disabled={pending || failed || card.disabled || disabled} onClick={buy}>{pending ? "Buying…" : "Buy card"}</button>
          </div>
        </> : items.map(item=>
          <button className="build-preview" key={item.label} disabled={disabled || item.disabled}
            onClick={()=>{
              if (item===card) setConfirm(true);
              else {close(); item.onClick();}
            }}>
            <Preview name={item.label==="Development Card" ? "Development" : item.label}/>
          </button>)}
      </div>
    </Popover>
  </>;
}
