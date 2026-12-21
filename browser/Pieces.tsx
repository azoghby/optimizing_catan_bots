import { CardPing } from "./Production";
import { useRef, useState } from "react";
import type { GameState } from "../utils/api.types";

import {resources, seatName, rollRecipients} from "./Exchange";
export {resources};

// Editable Figma originals, grouped into 64-unit icon cells.
const art = {
  WOOD: <g transform="translate(0 0)">
    <path d="M9 32L29 20C33 18 36.6667 19 40 23L53 38C56.3333 42.6667 55.6667 46.6667 51 50L30 57L9 32Z" fill="#6C432B" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" stroke="#493529"/>
    <path d="M8 34L28 22C31.3333 20.6667 34.3333 21.6667 37 25L39 30L19 44L8 34Z" fill="#A66B3B" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" stroke="#493529"/>
    <path d="M21 39L42 27C45.3333 25.6667 48.3333 27 51 31L56 40L34 53L21 39Z" fill="#BC8449" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" stroke="#493529"/>
    <path d="M30 34L44 26ZM35 39L49 31ZM15 33L29 25Z" fill="#865130"/>
    <path d="M30 34L44 26M35 39L49 31M15 33L29 25" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" stroke="#493529"/>
    <path d="M21.6337 52.5954C26.51 50.0026 27.9409 43.1569 24.8295 37.3053C21.7181 31.4536 15.2427 28.8118 10.3663 31.4046C5.48996 33.9975 4.05914 40.8431 7.17052 46.6947C10.2819 52.5464 16.7573 55.1882 21.6337 52.5954Z" fill="#E4B77A" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" stroke="#493529"/>
    <path d="M35.6337 57.5954C40.51 55.0026 41.9409 48.1569 38.8295 42.3053C35.7181 36.4536 29.2427 33.8118 24.3663 36.4046C19.49 38.9975 18.0591 45.8431 21.1705 51.6947C24.2819 57.5464 30.7573 60.1882 35.6337 57.5954Z" fill="#EDC58B" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" stroke="#493529"/>
    <path d="M15 37C11 37.6667 10.3333 40.3333 13 45C15.6667 49.6667 18 49.3333 20 44C20.6667 41.3333 19.6667 40 17 40M29 42C25 42.6667 24.3333 45.3333 27 50C29.6667 54.6667 32 54.3333 34 49C34.6667 46.3333 33.6667 45 31 45" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" stroke="#A97440"/>
    <path d="M31 25C30.3333 19 32.3333 14 37 10" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" stroke="#493529"/>
    <path d="M32 20C22.6667 21.3333 17.6667 18 17 10C25 8.66667 30 12 32 20Z" fill="#64964B" strokeWidth="2.3" strokeLinecap="round" strokeLinejoin="round" stroke="#493529"/>
    <path d="M33 16C33.6667 8.66667 38.6667 5.66667 48 7C48 15 43 18 33 16Z" fill="#85AE57" strokeWidth="2.3" strokeLinecap="round" strokeLinejoin="round" stroke="#493529"/>
    <path d="M33 16L42 11M31 19L23 14" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" stroke="#45683A"/>
  </g>,
  BRICK: <g transform="translate(-64 0)">
    <path d="M70 37L91 28L111 34V48L90 57L70 50V37Z" fill="#BF5140" strokeWidth="2.5" strokeLinejoin="round" stroke="#493529"/>
    <path d="M70 37L91 28L111 34L90 44L70 37Z" fill="#E48162" strokeWidth="2.5" strokeLinejoin="round" stroke="#493529"/>
    <path d="M90 44L111 34V48L90 57V44Z" fill="#923F36" strokeWidth="2.2" strokeLinejoin="round" stroke="#493529"/>
    <path d="M91 28L109 21L122 27V42L111 48V34L91 28Z" fill="#CF624B" strokeWidth="2.5" strokeLinejoin="round" stroke="#493529"/>
    <path d="M91 28L109 21L122 27L105 35L91 28Z" fill="#ED9270" strokeWidth="2.5" strokeLinejoin="round" stroke="#493529"/>
    <path d="M105 35L122 27V42L111 48V34L105 35Z" fill="#AD493B" strokeWidth="2.2" strokeLinejoin="round" stroke="#493529"/>
    <path d="M77 20L99 10L117 17V30L96 40L77 33V20Z" fill="#CE6049" strokeWidth="2.5" strokeLinejoin="round" stroke="#493529"/>
    <path d="M77 20L99 10L117 17L96 27L77 20Z" fill="#F09876" strokeWidth="2.5" strokeLinejoin="round" stroke="#493529"/>
    <path d="M96 27L117 17V30L96 40V27Z" fill="#A64437" strokeWidth="2.2" strokeLinejoin="round" stroke="#493529"/>
    <path d="M81 25L90 28M74 42L83 45" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" stroke="#F2A17E"/>
  </g>,
  SHEEP: <g transform="translate(-128 0)">
    <path d="M141 43V55H148L150 44M164 44L166 55H173L172 41" fill="#615449" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" stroke="#493529"/>
    <path d="M140 27C134 23 131.667 25 133 33L138 37L140 27Z" fill="#E4D9BB" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" stroke="#493529"/>
    <path d="M140 21C138.667 15 141.333 12 148 12C151.333 7.33333 155.333 7 160 11C166.667 7.66667 171.333 9.33333 174 16C180.667 16.6667 183 20.3333 181 27C185 32.3333 184.333 37 179 41C178.333 47 174.667 49.3333 168 48C163.333 52 158.667 52 154 48C147.333 50.6667 142.667 49 140 43C134.667 40.3333 133.333 36.3333 136 31C133.333 26.3333 134.667 23 140 21Z" fill="#FFF4D8" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" stroke="#493529"/>
    <path d="M139 36C141.667 41.3333 145.667 43 151 41C155 46.3333 159.667 47 165 43C171 45.6667 176.333 43 181 35C181.667 39 180.667 41.6667 178 43C177.333 47.6667 174 49.3333 168 48C163.333 50.6667 158.667 50.3333 154 47C148 49.6667 143.667 48.3333 141 43C137 41 135.333 38.3333 136 35L139 36Z" fill="#E4D9BB"/>
    <path d="M161 26C155 21.3333 151.667 21.6667 151 27C152.333 31 155.667 32.6667 161 32M176 26C181.333 21.3333 184.667 21.3333 186 26C184.667 30 181.667 32 177 32" fill="#62564D" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" stroke="#493529"/>
    <path d="M160 26C166 22.6667 171.667 23 177 27V36C176.333 42 173.667 45.3333 169 46C163 45.3333 159.667 42 159 36L160 26Z" fill="#514940" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" stroke="#493529"/>
    <path d="M157 24C155.667 20 157 17.6667 161 17C163 13.6667 165.667 13.6667 169 17C174.333 15 178 16.6667 180 22C178 25.3333 175.667 26 173 24C170.333 26.6667 167.667 26.6667 165 24C161.667 26.6667 159 26.6667 157 24Z" fill="#FFF4D8" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" stroke="#493529"/>
    <path d="M165 35C165.884 35 166.6 34.1046 166.6 33C166.6 31.8954 165.884 31 165 31C164.116 31 163.4 31.8954 163.4 33C163.4 34.1046 164.116 35 165 35Z" fill="#FFF4D8"/>
    <path d="M173 35C173.884 35 174.6 34.1046 174.6 33C174.6 31.8954 173.884 31 173 31C172.116 31 171.4 31.8954 171.4 33C171.4 34.1046 172.116 35 173 35Z" fill="#FFF4D8"/>
    <path d="M167 40C168.333 41.3333 169.667 41.3333 171 40" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" stroke="#A0917D"/>
  </g>,
  WHEAT: <g transform="translate(-192 0)">
    <path d="M214 36H232L239 55L231 54L225 57L218 54L210 55L214 36Z" fill="#DBA13E" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" stroke="#493529"/>
    <path d="M219 43L217 52M224 43L225 53M229 43L233 51" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" stroke="#92602E"/>
    <path d="M222 42L207 15M224 42V7M227 42L241 14" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" stroke="#493529"/>
    <path d="M224 16C218.667 12 218.667 8.33333 224 5C229.333 8.33333 229.333 12 224 16ZM223 25C217 23.6667 214.333 20.3333 215 15C221 15.6667 223.667 19 223 25ZM225 25C224.333 19.6667 227 16.3333 233 15C233.667 20.3333 231 23.6667 225 25ZM223 34C216.333 32 213.333 28.6667 214 24C220 24.6667 223 28 223 34ZM225 34C225 28.6667 228 25.3333 234 24C234.667 29.3333 231.667 32.6667 225 34Z" fill="#F5C656" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" stroke="#493529"/>
    <path d="M210 21C204 19.6667 201.333 16.3333 202 11C208 11.6667 210.667 15 210 21ZM214 29C207.333 29.6667 203.333 27.3333 202 22C208 20.6667 212 23 214 29ZM216 29C212 24.3333 212 20.3333 216 17C220 21 220 25 216 29ZM220 38C213.333 38.6667 209.333 36.3333 208 31C214 29.6667 218 32 220 38Z" fill="#EDB347" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" stroke="#493529"/>
    <path d="M238 21C237.333 15 240 11.6667 246 11C246.667 16.3333 244 19.6667 238 21ZM234 29C233.333 23.6667 235.667 20.3333 241 19C243.667 23.6667 241.333 27 234 29ZM232 37C233.333 31 237.333 28.3333 244 29C243.333 34.3333 239.333 37 232 37Z" fill="#FFCF61" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" stroke="#493529"/>
    <path d="M215 38C221 40 227 40 233 38L234 44C227.333 46 220.667 46 214 44L215 38Z" fill="#B76C36" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" stroke="#493529"/>
    <path d="M218 41L229 42" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" stroke="#E8A252"/>
  </g>,
  ORE: <g transform="translate(-256 0)">
    <path d="M263 45L265 25L275 19L287 28L286 51L274 56L263 45Z" fill="#596D7A" strokeWidth="2.5" strokeLinejoin="round" stroke="#493529"/>
    <path d="M265 25L275 19L278 31L269 37L265 25Z" fill="#A9C2CD" strokeWidth="2.2" strokeLinejoin="round" stroke="#493529"/>
    <path d="M269 37L278 31L286 51L274 56L269 37Z" fill="#7893A3" strokeWidth="2.2" strokeLinejoin="round" stroke="#493529"/>
    <path d="M277 42L280 14L290 6L302 17L301 43L289 54L277 42Z" fill="#7794A7" strokeWidth="2.5" strokeLinejoin="round" stroke="#493529"/>
    <path d="M280 14L290 6L293 23L284 29L280 14Z" fill="#BBD3DC" strokeWidth="2.2" strokeLinejoin="round" stroke="#493529"/>
    <path d="M293 23L302 17L301 43L289 54L293 23Z" fill="#4E677B" strokeWidth="2.2" strokeLinejoin="round" stroke="#493529"/>
    <path d="M280 14L284 29L289 54L277 42L280 14Z" fill="#8FABBC" strokeWidth="2.2" strokeLinejoin="round" stroke="#493529"/>
    <path d="M291 48L299 29L310 24L317 35L311 51L300 57L291 48Z" fill="#7691A1" strokeWidth="2.5" strokeLinejoin="round" stroke="#493529"/>
    <path d="M299 29L310 24L307 38L297 41L299 29Z" fill="#B2CAD4" strokeWidth="2.2" strokeLinejoin="round" stroke="#493529"/>
    <path d="M307 38L317 35L311 51L300 57L307 38Z" fill="#526B7B" strokeWidth="2.2" strokeLinejoin="round" stroke="#493529"/>
    <path d="M284 15L289 11M269 26L273 24M301 31L306 29" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" stroke="#DCE8E9"/>
  </g>,
};

export function Piece({name}: {name: keyof typeof art}) {
  return <svg className="piece" viewBox="0 0 64 64" fill="none" aria-hidden="true">{art[name]}</svg>;
}

export function ResourceHand({counts}: {counts:number[]}) {
  const total = counts.reduce((sum, n) => sum+n, 0);
  return <section className="rack" aria-label="Your resources">
    <div>Your hand<small>{total} {total === 1 ? "card" : "cards"}</small></div>
    {resources.map((r,i) => <div key={r} data-count={counts[i]} className={"stock stock-"+r}>
      <Piece name={r}/><span>{r.toLowerCase()}</span><b>{counts[i]}</b><CardPing resource={r}/>
    </div>)}
  </section>;
}

export const recipes = [
  ["Road", [1,1,0,0,0]], ["Settlement", [1,1,1,1,0]],
  ["City", [0,0,0,2,3]], ["Development", [0,0,1,1,1]],
] as const;

export function Costs() {
  return <section className="recipes"><h2>Building costs</h2>
    {recipes.map(([label,cost]) => <div key={label}>{label}
      <span>{resources.map((name,i) => cost[i] ?
        <span key={name} title={cost[i]+" "+name.toLowerCase()}>
          <span className="sr-cost">{cost[i]} {name.toLowerCase()}</span>
          {Array.from({length:cost[i]},(_,n) => <Piece key={n} name={name}/>)}
        </span> : null)}</span>
    </div>)}
  </section>;
}

function Die({value}: {value:number}) {
  const dots = [[],[4],[0,8],[0,4,8],[0,2,6,8],[0,2,4,6,8],[0,2,3,5,6,8]][value];
  return <svg width="29" height="29" viewBox="0 0 30 30" aria-hidden="true">
    <rect x="1" y="1" width="28" height="28.5" rx="6.5" fill="var(--die-edge,#bcaa86)" />
    <rect x="1" y=".5" width="28" height="26.5" rx="6" fill="var(--die-face,#fff6de)" />
    <path d="M3 8 Q3 2.5 8 2.5 H22 Q26 2.5 27 6" fill="none" stroke="#fff" strokeOpacity=".7" strokeWidth="1.4"/>
    {dots?.map(n => <circle key={n} cx={8+7*(n%3)} cy={7+7*Math.floor(n/3)} r="2.5" fill="#183933" stroke="#0004" strokeWidth=".6"/>)}
  </svg>;
}

// Faces in front, back, top, bottom, left, right order. Opposites sum to seven.
const faces = [
  [], [1,6,2,5,3,4], [2,5,6,1,3,4], [3,4,2,5,6,1],
  [4,3,2,5,1,6], [5,2,1,6,3,4], [6,1,5,2,3,4],
];

export function Cube({value}: {value:number}) {
  return <div className="die-cube">{faces[value].map(n => <Die key={n} value={n}/>)}</div>;
}

function RollGains({game,move}: {game:GameState;move:number}) {
  const recipients = rollRecipients(game.colors, game.roll_payouts?.[move]);
  if (!recipients.length) return null;
  return <div className="roll-gains">{recipients.map(([color,counts])=>
    <div className="roll-recipient" key={color}>
      <i aria-hidden="true" className={"house "+color}/>{seatName(color)}
      <span className="sr-cost"> received </span>
      {resources.map((resource,j)=>{
        const count = counts[j];
        return count ? <span key={resource} className="roll-resource" title={count+" "+resource.toLowerCase()}>
          <Piece name={resource}/>+{count}<span className="sr-cost"> {resource.toLowerCase()} </span>
        </span> : null;
      })}
    </div>)}</div>;
}

export function RollResult({game}: {game:GameState}) {
  const move = game.action_records.length;
  const record = game.action_records[move-1];
  if (record?.[0][1] !== "ROLL") return null;
  const [a,b] = record[1] as [number,number];
  const roller = record[0][0];
  return <div key={move} className="roll-result">
    <strong><i className={"house "+roller} aria-hidden="true"/>{seatName(roller)} rolled <b>{a+b}</b></strong>
    <RollGains game={game} move={move}/>
  </div>;
}

export function Roll({game}: {game:GameState}) {
  const history = useRef<HTMLDialogElement>(null);
  const [open,setOpen] = useState(false);
  const rolls = [];
  for (let i=game.action_records.length-1; i>=0; i--) {
    const record = game.action_records[i];
    if (record[0][1] !== "ROLL") continue;
    const [a,b] = record[1] as [number,number];
    rolls.push({i,a,b,color:record[0][0]});
    if (!open) break;
  }
  const latest = rolls[0];
  if (!latest) return null;
  const {a,b,i} = latest;
  return <>
    <button className="last-roll" aria-label={`Last roll ${a} + ${b} = ${a+b}`}
      title="View rolls and resources" aria-haspopup="dialog" aria-describedby="last-roller"
      onClick={()=>{setOpen(true); history.current?.showModal();}}>
      <span id="last-roller" className="sr-cost">{seatName(latest.color)} rolled. View rolls and resources.</span>
      <i className={"house "+latest.color} aria-hidden="true"/>
      <div key={i} className="dice-pair" aria-hidden="true">
        <Cube value={a}/><Cube value={b}/>
      </div>
      <b key={"sum"+i}>{a+b}</b>
    </button>
    <dialog ref={history} className="practice-guide roll-log" aria-labelledby="roll-title" onClose={()=>setOpen(false)}>
      <form method="dialog"><button autoFocus>Close</button></form>
      <h2 id="roll-title">Roll history</h2>
      <ol reversed>{open && rolls.map(r=><li key={r.i}><div className="roll-summary">
        <i className={"house "+r.color} aria-hidden="true"/>
        <span>{seatName(r.color)}</span>
        <small>Move {r.i+1}</small>
        <div aria-label={r.a+" plus "+r.b}><Die value={r.a}/><Die value={r.b}/></div>
        <b>{r.a+r.b}</b></div>
        <RollGains game={game} move={r.i+1}/>
      </li>)}</ol>
    </dialog>
  </>;
}

export function TradeCards({counts}: {counts: readonly (number|string)[]}) {
  const cards = resources.flatMap((resource,i) =>
    Array.from({length:Number(counts[i])}, () => resource));
  if (!cards.length) return <>—</>;
  const label = resources.flatMap((r,i) => counts[i] ? [counts[i]+" "+r.toLowerCase()] : []).join(", ");
  return <span className="trade-cards" data-packed={cards.length>4} role="img" aria-label={label}>
    {cards.map((name,i) => <span key={i} className={"trade-card stock-"+name} title={name.toLowerCase()}>
      <Piece name={name}/>
    </span>)}
  </span>;
}

export function Exchange({give, get, hand}: {give:number[]; get:number[]; hand?:number[]}) {
  const missing = hand ? give.map((n,i) => Math.max(0,n-hand[i])) : [];
  return <div className="exchange">
    <div><strong>You give</strong><TradeCards counts={give}/></div>
    <div><strong>You get</strong><TradeCards counts={get}/></div>
    {missing.some(Boolean) && <div className="shortfall"><strong>Missing</strong><TradeCards counts={missing}/></div>}
  </div>;
}

export function BankSupply({counts}:{counts:number[]}) {
  if (!counts || counts.length !== resources.length) return null;
  return <div className="bank-supply" role="group" aria-label="Bank supply">
    <span>Bank</span>
    {resources.map((resource,i)=>{
      const count=counts[i];
      const depth=count>=10 ? 3 : count>=5 ? 2 : count>0 ? 1 : 0;
      const label=resource[0]+resource.slice(1).toLowerCase()+" · "+["Empty","Low","Medium","Plenty"][depth];
      return <div key={resource} role="img" title={label} aria-label={label}
        className={"bank-stack stock-"+resource} data-depth={depth}>
        {Array.from({length:Math.max(1,depth)},(_,j)=>
          <span key={j}>{j===depth-1 || !depth ? <Piece name={resource}/> : null}</span>)}
      </div>;
    })}
  </div>;
}
