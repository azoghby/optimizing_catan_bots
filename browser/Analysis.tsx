import {useEffect, useState} from "react";
import {Piece, resources} from "./Pieces";

type Site = {tiles:[number,typeof resources[number]][]; pips:number};
type Decision = {move:number; turn:number; build:"city"|"settlement"} & (
  {kind:"site"; chosen:Site; best:Site} | {kind:"pass"; cards:number; limit:number}
);
export type Review = {expected:number[]; actual:number[]; decisions:Decision[]};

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
    <section>
      <h3>Decisions to revisit</h3>
      <p>Site comparisons count production only, before robber blocks and bank shortages. A lower yield can be worth a better resource mix.</p>
      {(showAll?decisions:highlights).map(d=><article key={d.move}>
        <div>{d.turn?"Turn "+d.turn:"Setup"} · Move {d.move}
          <a target="_blank" rel="noreferrer" href={"#/games/"+id+"/states/"+(d.move-1)}>View position ↗</a>
        </div>
        <DecisionNote d={d}/>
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
