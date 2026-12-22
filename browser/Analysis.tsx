import {useEffect, useState} from "react";
import {Piece, resources} from "./Pieces";

type Site = {tiles:[number,typeof resources[number]][]; pips:number};
type Decision = {move:number; turn:number; build:"city"|"settlement"} & (
  {kind:"site"; can_compare?:boolean; chosen:Site; best:Site} | {kind:"pass"; cards:number; limit:number}
);
export type Review = {expected:number[]; actual:number[]; stolen?:number[]; blocked?:number[]; decisions:Decision[]};

function SiteYield({site,label}: {site:Site;label:string}) {
  return <div className="site-yield">
    <span>{label}</span>
    {site.tiles.map(([number,resource],i)=><span key={i} title={resource.toLowerCase()}>
      <Piece name={resource}/><span className="sr-cost">{resource.toLowerCase()} </span>{number}
    </span>)}
    <b>{site.pips} cards</b>
  </div>;
}

function DecisionNote({d}: {d:Decision}) {
  if (d.kind === "pass") return <>
    <strong>A {d.build} was available</strong>
    <p>Red ended the turn with {d.cards} cards. Building would have added a point
      {d.cards > d.limit ? " and reduced the hand at risk on a seven." : ". Waiting kept those cards available for another plan."}</p>
  </>;
  const gap = d.best.pips-d.chosen.pips;
  return <>
    <strong>{d.build === "city" ? "City upgrade" : "Settlement"} · Expected cards per 36 rolls</strong>
    <SiteYield site={d.chosen} label="Red"/>
    {gap > 0 && <SiteYield site={d.best} label="Alternative"/>}
    <p>{gap > 0
      ? <>Another legal site offered {gap} more {gap===1?"card":"cards"} per 36 rolls on average.</>
      : <>Red matched the highest production available for this {d.build}.</>}</p>
  </>;
}

const total = (values:number[])=>values.reduce((a,b)=>a+b,0);

type Outcome = {cards:number; points:number; rolls:number};
type Comparison = {pairs:[Outcome,Outcome][]; horizon:number; other:Site};

export function Results({result,siteShown=false}: {result:Comparison; siteShown?:boolean}) {
  const {pairs,horizon,other} = result;
  const mean = (side:0|1, key:keyof Outcome) =>
    (total(pairs.map(pair=>pair[side][key]))/pairs.length).toFixed(1);
  const ahead = pairs.filter(([a,b])=>a.points>b.points).length;
  const behind = pairs.filter(([a,b])=>a.points<b.points).length;
  const shortened = pairs.some(pair=>pair.some(o=>o.rolls<horizon));
  return <div className="comparison">
    {!siteShown && <SiteYield site={other} label="Alternative"/>}
    <p>Site yield above is per 36 rolls. Below are averages over the next {horizon} rolls{shortened?" or until someone won":""}.</p>
    <table aria-label="Matched simulations">
      <thead><tr><th>Move</th><th>Cards rolled</th><th>Points at end</th></tr></thead>
      <tbody>{([0,1] as const).map(i=><tr key={i}><th>{i?"Alternative":"Played"}</th>
        <td>{mean(i,"cards")}</td><td>{mean(i,"points")}</td></tr>)}</tbody>
    </table>
    <p>{ahead+behind===0 ? "Both moves finished level on points in every pair." :
      <>The played move led on points {ahead} {ahead===1?"time":"times"}, and the alternative led {behind} {behind===1?"time":"times"}. Tied on points in {pairs.length-ahead-behind} of {pairs.length} pairs.</>}</p>
    <p>Normal plays all seats in {pairs.length} paired simulations with matching dice and sampled hidden cards. These short runs can’t predict who would win.</p>
  </div>;
}

function Compare({id,d}: {id:string; d:Decision}) {
  const [pending,setPending] = useState(false);
  const [error,setError] = useState(false);
  const [result,setResult] = useState<Comparison>();
  const [open,setOpen] = useState(false);
  if (d.kind==="site" && !d.can_compare) return null;
  async function run() {
    if (result) {setOpen(!open); return;}
    setPending(true);
    setError(false);
    try {
      const {localFetch}=await import("../bridge");
      const response=await localFetch("/api/games/"+id+"/analysis/"+d.move);
      if (!response.ok) throw new Error();
      setResult(await response.json());
      setOpen(true);
    } catch {setError(true)} finally {setPending(false)}
  }
  return <>
    <button className="compare-move" disabled={pending} onClick={run} aria-expanded={open}>
      {pending?"Playing both moves…":open?"Hide comparison":result?"Show comparison":d.kind==="pass"?"Simulate building instead":"Simulate another site"}
    </button>
    {error && <p role="alert">Couldn’t simulate this move. Try again.</p>}
    {open && result && <Results result={result} siteShown={d.kind==="site" && d.best.pips>d.chosen.pips}/>}
  </>;
}

export function ReviewBody({data,id}: {data:Review; id:string}) {
  const {actual,expected,decisions} = data;
  const [showAll,expand] = useState(false);
  const highlights = decisions.slice().sort((a,b)=>{
    const priority = (d:Decision)=>d.kind==="pass" ? 20 : d.best.pips-d.chosen.pips;
    return priority(b)-priority(a);
  }).slice(0,3).sort((a,b)=>a.move-b.move);
  return <div className="recap-body analysis">
    <h3>Red’s production</h3>
    <p>Expected cards use all 36 dice outcomes with the buildings, robber and bank in place before each roll.</p>
    <table aria-label="Red’s resource production compared with fair dice">
      <thead><tr><th>Resource</th><th>Expected</th><th>Received</th><th>Difference</th></tr></thead>
      <tbody>{[...resources,"Total"].map((name,i)=>{
        const resource=resources[i];
        const received=actual[i] ?? total(actual);
        const mean=expected[i] ?? total(expected);
        const delta=Number((received-mean).toFixed(1));
        return <tr key={name}><th scope="row">{resource && <Piece name={resource}/>}{name[0]+name.slice(1).toLowerCase()}</th>
          <td>{mean.toFixed(1)}</td><td>{received}</td><td data-sign={Math.sign(delta)}>{delta>0?"+":""}{delta.toFixed(1)}</td></tr>;
      })}</tbody>
    </table>
    {data.stolen && data.blocked && <section>
      <h3>Robber impact</h3>
      <p>Cards taken from your hand and production missed on rolls the bank could pay. Discards on a 7 are excluded.</p>
      <table aria-label="Red’s losses to the robber">
        <thead><tr><th>Resource</th><th>Stolen</th><th>Blocked</th></tr></thead>
        <tbody>{resources.map((resource,i)=>{
          const stolen=data.stolen?.[i] ?? 0, blocked=data.blocked?.[i] ?? 0;
          if (!stolen && !blocked) return null;
          return <tr key={resource}><th scope="row"><Piece name={resource}/>{resource[0]+resource.slice(1).toLowerCase()}</th>
            <td>{stolen}</td><td>{blocked}</td></tr>;
        })}
        <tr><th scope="row">Total</th><td>{total(data.stolen)}</td><td>{total(data.blocked)}</td></tr></tbody>
      </table>
    </section>}
    <section>
      <h3>Decisions to revisit</h3>
      <p>Site comparisons count production only, before robber blocks and bank shortages. A lower yield can be worth a better resource mix.</p>
      {(showAll?decisions:highlights).map(d=><article key={d.move}>
        <div>{d.turn?"Turn "+d.turn:"Setup"} · Move {d.move}
          <a target="_blank" rel="noreferrer" href={"#/games/"+id+"/states/"+(d.move-1)}>View position ↗</a>
        </div>
        <DecisionNote d={d}/>
        <Compare id={id} d={d}/>
      </article>)}
      {decisions.length>highlights.length && <button onClick={()=>expand(!showAll)}>{showAll ? "Show highlights" : "Review all "+decisions.length+" decisions"}</button>}
    </section>
  </div>;
}

export default function Analysis({id}: {id:string}) {
  const [data,setData] = useState<Review>();
  const [failed,setFailed] = useState(false);
  const [attempt,retry] = useState(0);
  useEffect(()=>{
    let active=true;
    async function load() {
      const {localFetch}=await import("../bridge");
      const response=await localFetch("/api/games/"+id+"/analysis");
      if (!response.ok) throw new Error();
      const result=await response.json();
      if (active) setData(result);
    }
    load().catch(()=>{if (active) setFailed(true)});
    return ()=>{active=false};
  },[id,attempt]);
  if (failed) return <div className="recap-body" role="alert">Couldn’t replay the game. <button onClick={()=>{setFailed(false);retry(attempt+1)}}>Try again</button></div>;
  if (!data) return <div className="recap-body" role="status">Reviewing Red’s turns…</div>;
  return <ReviewBody data={data} id={id}/>;
}
