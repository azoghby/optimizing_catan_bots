import type { GameNode, PlacedTile } from "../utils/api.types";
import { getNodeDelta, SQRT3, tilePixelVector } from "../utils/coordinates";
import { Piece } from "./Pieces";
import "./Harbor.css";

type Props = PlacedTile & {
  center: [number,number];
  size: number;
  nodes: Record<string,GameNode>;
};

function Anchor() {
  return <svg className="piece" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.2" aria-hidden="true">
    <circle cx="12" cy="5" r="2.5"/>
    <path d="M12 8v13M7 10h10M3 14q2 7 9 7t9-7M2 17l1-3 3 1m12 0 3-1 1 3"/>
  </svg>;
}

export function Harbor({tile,coordinate,center,size,nodes}:Props) {
  if (tile.type!=="PORT") return null;
  const [x,y]=tilePixelVector(coordinate,size,...center);
  // Leave room between the sign and the nearest corner, even on small boards.
  const diagonal=tile.direction.includes("NORTH") || tile.direction.includes("SOUTH");
  const vertical=diagonal ? (tile.direction.includes("NORTH") ? 29 : -29) : 0;
  const horizontal=(tile.direction.includes("WEST") ? 1 : -1) * (diagonal ? 13 : 5);
  const ratio=tile.resource?"2:1":"3:1";
  const name=tile.resource?.toLowerCase() ?? "any";
  const detail=tile.resource ? "Trade two "+name+" for one other resource" :
    "Trade three of any one resource for one other resource";
  return <div className="harbor"
    style={{left:x,top:y,fontSize:size}}>
    <svg className="docks" width={size*2} height={size*2} viewBox="-100 -100 200 200" aria-hidden="true">
      {tile.port_nodes?.map(id=>{
        const node=nodes[id];
        const [cx,cy]=tilePixelVector(node.tile_coordinate,100,0,0);
        const [px,py]=tilePixelVector(coordinate,100,0,0);
        const [dx,dy]=getNodeDelta(node.direction,100*SQRT3,200);
        const a=cx+dx-px, b=cy+dy-py;
        const path="M"+horizontal+" "+vertical+" L"+a+" "+b;
        return <g key={id} data-corner={id}>
          <circle className="dock-focus" cx={a} cy={b} r="28" stroke="#fff6bb" strokeWidth="6"/>
          <path d={path} stroke="#503623" strokeWidth="13"/>
          <path d={path} stroke="#e3ad64" strokeWidth="9"/>
          <path d={path} stroke="#885530" strokeWidth="9" strokeDasharray="1.8 9"/>
          <circle cx={a} cy={b} r="10" fill="#ffcd73" stroke="#533821" strokeWidth="4"/>
        </g>;
      })}
    </svg>
    <button className="harbor-sign" type="button" title={detail}
      style={{left:horizontal*size/100,top:vertical*size/100}}
      aria-label={ratio+" "+name+" port. "+detail+". Highlight both corners"}
      onClick={event=>event.currentTarget.focus({preventScroll:true})}
      onKeyDown={event=>{if(event.key==="Escape") event.currentTarget.blur()}}>
      {tile.resource ? <Piece name={tile.resource}/> : <Anchor/>}
      <b>{ratio}<span className="sr-cost"> {name}</span></b>
    </button>
  </div>;
}
