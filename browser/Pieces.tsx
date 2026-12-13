import type { GameState } from "../utils/api.types";

export const resources = ["WOOD", "BRICK", "SHEEP", "WHEAT", "ORE"] as const;

const art = {
  WOOD: <><path fill="#87502e" d="M18 29h6v10h-6z"/><path fill="#29704c" d="M21 2 10 18h5L5 29h7l-5 5h28l-6-6h7L26 17h5Z"/><path fill="#67a85e" stroke="none" d="M20 6v25H12l6-5h-8l10-10h-6Z"/></>,
  BRICK: <><path fill="#b64827" d="m3 19 19-8 17 8v11l-20 9-16-9Z"/><path fill="#ec9056" d="m3 19 19-8 17 8-20 9Z"/><path fill="#cf643d" d="M19 28v11L3 30V19Z"/><path fill="#c1542e" d="M8 10 22 4l12 6v9l-15 7-11-6Z"/><path fill="#ffa972" d="m8 10 14-6 12 6-15 7Z"/><path d="M19 17v9"/></>,
  SHEEP: <><path d="M12 25v11m16-11v11" strokeWidth="4"/><path fill="#fffdf2" d="M8 28C0 26 2 18 6 17c-2-6 4-10 9-8 4-6 11-5 13 0 8-1 10 7 7 11 4 7-4 12-9 10-5 5-10 3-12 0-2 1-5 0-6-2Z"/><path fill="#484945" d="M24 17q-8-5-7 1l6 4q2 10 7 8 5 0 5-9l5-4q0-5-7-1-5-3-9 1Z"/><path stroke="#fff" d="M27 21v1m5-1v1"/></>,
  WHEAT: <g fill="#f4b833"><path d="M10 39 30 6"/><path d="M27 12Q26 4 36 2q-1 10-9 10ZM23 19Q15 15 21 6q7 6 2 13Zm0 0q4-9 15-5-5 8-15 5ZM18 27q-9-3-5-14 8 6 5 14Zm0 0q5-9 16-5-5 8-16 5ZM13 34Q3 31 6 20q9 4 7 14Zm0 0q5-9 16-4-6 8-16 4Z"/></g>,
  ORE: <><path fill="#697885" d="m3 29 6-17 14-7 10 7 6 19-18 7Z"/><path fill="#b5c3c9" d="m9 12 14-7 10 7-14 8Z"/><path fill="#889dac" d="M3 29 9 12l10 8 2 18Z"/><path fill="#536575" d="m20 34 6-12 8-1 6 11-10 6Z"/><path fill="#ced6d9" d="m20 34 6-12 8-1-5 10Z"/></>,
};

export function Piece({name}: {name: keyof typeof art}) {
  return <svg className="piece" viewBox="0 0 42 42" aria-hidden="true" stroke="#3b3929" strokeWidth="1.6" strokeLinejoin="round" strokeLinecap="round">{art[name]}</svg>;
}

export function ResourceHand({counts}: {counts:number[]}) {
  const total = counts.reduce((sum, n) => sum+n, 0);
  return <section className="rack" aria-label="Your resources">
    <div>Your hand<small>{total} {total === 1 ? "card" : "cards"}</small></div>
    {resources.map((r,i) => <div key={r} className={"stock stock-"+r}>
      <Piece name={r}/><span>{r.toLowerCase()}</span><b>{counts[i]}</b>
    </div>)}
  </section>;
}

const recipes = [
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
    <rect x="1" y="1" width="28" height="28" rx="6" fill="#fff6de" />
    {dots?.map(n => <circle key={n} cx={8+7*(n%3)} cy={8+7*Math.floor(n/3)} r="2.4" fill="#183933"/>)}
  </svg>;
}

export function Roll({game}: {game:GameState}) {
  const roll = [...game.action_records].reverse().find(r => r[0][1] === "ROLL");
  if (!roll) return null;
  const [a,b] = roll[1] as [number, number];
  return <div className="last-roll" aria-label={`Last roll ${a} + ${b} = ${a+b}`}>
    <Die value={a}/><Die value={b}/><span>Last roll <b>{a+b}</b></span>
  </div>;
}

export function Exchange({give, get, hand}: {give:number[]; get:number[]; hand?:number[]}) {
  const missing = hand ? give.map((n,i) => Math.max(0,n-hand[i])) : [];
  function bundle(counts:number[]) {
    if (!counts.some(Boolean)) return "—";
    return counts.map((n,i) => n ? <span key={i}><Piece name={resources[i]}/>{n} {resources[i].toLowerCase()}</span> : null);
  }
  return <div className="exchange">
    <div><strong>You give</strong>{bundle(give)}</div>
    <div><strong>You get</strong>{bundle(get)}</div>
    {missing.some(Boolean) && <div className="shortfall"><strong>To accept, you still need</strong>{bundle(missing)}</div>}
  </div>;
}
