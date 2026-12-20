import {createPortal} from "react-dom";
import useMediaQuery from "@mui/material/useMediaQuery";
import {createContext,useContext,useState} from "react";
import Dialog from "@mui/material/Dialog";
import type {GameState} from "../utils/api.types";
import {playerKey} from "../utils/stateUtils";
import "./Development.css";

export const DevTarget=createContext<HTMLDivElement|null|undefined>(undefined);

const cards = {
  KNIGHT: {
    name:"Knight", tint:"#d3e7f3", effect:"Move the robber and steal a random resource from an adjacent opponent, if possible. This Knight counts toward Largest Army.",
    art:<>
      <path fill="#d8503c" d="M28 19Q16 7 6 26Q5 1 29 6Q41 9 36 21Z"/>
      <path fill="#8caac1" d="M15 48V30a18 18 0 0 1 36 0v18L35 58Z"/>
      <path fill="#d9edf4" d="M15 31Q16 11 35 12L32 31Z"/>
      <path fill="#334556" d="M12 26l22 5 20-5-4 10-17 3-17-4Z"/>
      <path fill="#f3c365" d="M30 12h7v27h-7z"/>
      <path d="M25 41v6m7-4v8m7-9v7m6-9v5"/>
    </>,
  },
  ROAD_BUILDING: {
    name:"Road Building", tint:"#f4d7bd", effect:"Place up to two connected roads without spending wood or brick.",
    art:<>
      <path fill="#9aba65" d="M4 41 32 24l28 15-26 20Z"/>
      <path fill="#ffe2a0" d="m12 47 17-10-7-6 9-6 8 4-6 3 10 6-21 14Z"/>
      <path fill="#ac683c" d="M39 40V7h6v35Z"/>
      <path fill="#e69150" d="M23 10h28l8 7-8 7H23Z"/>
      <path d="M30 17h18m-4-4 5 4-5 4"/>
    </>,
  },
  YEAR_OF_PLENTY: {
    name:"Year of Plenty", tint:"#dbebbe", effect:"Take up to two resources from the bank. You can choose two of the same resource if both are available.",
    art:<>
      <path fill="#78a951" d="M29 34Q9 31 9 9q18 1 20 25M31 26Q36 5 56 9q-2 19-25 17"/>
      <circle cx="21" cy="30" r="12" fill="#e66340"/><circle cx="35" cy="21" r="11" fill="#ffc852"/><circle cx="46" cy="32" r="10" fill="#9cc74e"/>
      <path fill="#ce8544" d="M8 34h48l-8 20H16Z"/><rect x="5" y="30" width="54" height="8" rx="3" fill="#ffca6d"/>
      <path d="m22 39 3 14m17-14-3 14m-7-14v14M14 46h36"/>
    </>,
  },
  MONOPOLY: {
    name:"Monopoly", tint:"#e6d9f2", effect:"Choose one resource. Every opponent gives you all the cards they hold of that type.",
    art:<>
      {[42,33,24].map(y=><g key={y}><path transform={'translate(0 '+y+')'} fill="#da8b35" d="M5 0v8a19 7 0 0 0 38 0V0Z"/><ellipse cx="24" cy={y} rx="19" ry="7" fill="#ffdd76"/></g>)}
      <circle cx="42" cy="38" r="17" fill="#ffcf51"/><circle cx="42" cy="38" r="12" stroke="#ba6c21"/>
      <path fill="#fff4ae" d="m42 29 6 9-6 9-6-9Z"/>
    </>,
  },
  VICTORY_POINT: {
    name:"Victory Point", tint:"#ffedb5", effect:"Each card adds one hidden point to your score automatically. Your total already includes it.",
    art:<>
      <path fill="#ffbf37" d="m6 19 15 12L32 9l11 22 15-12-7 29H13Z"/>
      <path fill="#ffde7c" d="M13 45h38v9H13Z"/>
      <path fill="#d9482d" d="m32 25 6 9-6 7-6-7Z"/>
      {[7,32,57].map(x=><circle key={x} cx={x} cy={x===32?9:18} r="4" fill="#fff1a2"/>)}
    </>,
  },
};
type Kind = keyof typeof cards;
type Item = {label:string;disabled:boolean;onClick:()=>void};
export function Illustration({kind}:{kind:Kind}) {
  return <svg viewBox="0 0 64 64" fill="none" stroke="#493529" strokeWidth="2.7" strokeLinejoin="round" strokeLinecap="round" aria-hidden="true">{cards[kind].art}</svg>;
}

export default function Development({game,items=[]}:{game:GameState;items?:Item[]}) {
  const dock=useContext(DevTarget);
  const compact=useMediaQuery("(max-width:700px), (min-width:881px) and (max-width:1020px)");
  const [expanded,expand]=useState(false);
  const [selected,select] = useState<Kind|null>(null);
  const prefix = playerKey(game,"RED")+"_";
  const held = (Object.keys(cards) as Kind[]).flatMap(kind=>{
    const count = game.player_state[prefix+kind+"_IN_HAND"];
    if (!count) return [];
    const card = cards[kind];
    const play = items.find(item=>item.label===card.name && !item.disabled);
    const status = kind==="VICTORY_POINT" ? "+"+count+" VP" : play ? "Ready" :
      game.winning_color ? "Game over" : game.current_color!=="RED" ? "Your turn only" :
      game.player_state[prefix+"HAS_PLAYED_DEVELOPMENT_CARD_IN_TURN"] ||
      game.player_state[prefix+kind+"_OWNED_AT_START"] === false ? "Next turn" : "On hold";
    const reason = status==="Next turn" ?
      (game.player_state[prefix+"HAS_PLAYED_DEVELOPMENT_CARD_IN_TURN"]
        ? "You already played a development card this turn. You can play another on your next turn."
        : "You bought this card this turn. You can play it starting next turn.") :
      status==="Your turn only" ? "Wait for your turn to play this card." :
      status==="On hold" ? "You still have this card. It can’t be played at this step." : "";
    return [{kind,count,card,play,status,reason}];
  });
  if (dock===null) return null;
  const total=held.reduce((sum,c)=>sum+c.count,0);
  const ready=held.some(c=>c.play);
  const detail = held.find(entry=>entry.kind===selected);
  const buttons=held.map(({kind,count,card,play,status})=>
      <button key={kind} type="button" style={{backgroundColor:card.tint}} data-ready={!!play}
        aria-label={card.name+", "+count+" in hand, "+status} title={card.name+" · "+status} onClick={()=>{expand(false);select(kind)}}>
        <Illustration kind={kind}/><span>{card.name}<small>{status}</small></span>
        <b>{count}</b>
      </button>);
  const hand=<section className="dev-hand" aria-label="Your development cards">
    {compact || !total ? <button className="dev-stack" type="button" data-ready={ready}
      aria-label={"Development cards, "+total+" in hand"+(ready?", ready to play":"")} aria-haspopup="dialog"
      onClick={()=>held.length===1 ? select(held[0].kind) : expand(true)}>
      <span className="dev-fan">{held.slice(0,3).map(c=><Illustration key={c.kind} kind={c.kind}/>)}</span>
      <span>Devs</span><b>{total}</b>
    </button> : buttons}
    <Dialog open={expanded} onClose={()=>expand(false)} className="dev-list" aria-labelledby="hand-title">
      <h2 id="hand-title">Development cards</h2>
      {total ? buttons : <p>Buy a card from Build for 1 sheep, 1 wheat and 1 ore. Your cards will appear here.</p>}
      <button type="button" onClick={()=>expand(false)}>Close</button>
    </Dialog>
    {detail && <Dialog open onClose={()=>select(null)} aria-labelledby="dev-name" className="dev-detail">
      <div style={{backgroundColor:detail.card.tint}}><Illustration kind={detail.kind}/></div>
      <h2 id="dev-name">{detail.card.name}</h2>
      <strong>{detail.count} in hand · {detail.status}</strong>
      <p>{detail.card.effect}</p>
      {detail.reason && <aside>{detail.reason}</aside>}
      <footer><button onClick={()=>select(null)}>Close</button>
        {detail.play && <button onClick={()=>{select(null);detail.play?.onClick()}}>
          {detail.kind==="MONOPOLY" ? "Choose resource" : detail.kind==="YEAR_OF_PLENTY" ? "Choose resources" : "Play "+detail.card.name}
        </button>}
      </footer>
    </Dialog>}
  </section>;
  return dock ? createPortal(hand,dock) : hand;
}
