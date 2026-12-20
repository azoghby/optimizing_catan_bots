import type {Color,GameActionRecord} from "../utils/api.types";

export const resources = ["WOOD", "BRICK", "SHEEP", "WHEAT", "ORE"] as const;
export type Party = Color | "Bank";
export type Deal = {from:Color; partner:Party; give:number[]; get:number[]};

export function exchange([[from,type,terms]]:GameActionRecord):Deal|null {
  if (type==="CONFIRM_TRADE" && terms && typeof terms[10]==="string") {
    return {from, partner:terms[10], give:terms.slice(0,5).map(Number), get:terms.slice(5,10).map(Number)};
  }
  if (type==="MARITIME_TRADE") {
    const give = resources.map(r=>terms.slice(0,-1).filter(t=>t===r).length);
    const get = resources.map(r=>Number(r===terms[terms.length-1]));
    return {from,partner:"Bank",give,get};
  }
  return null;
}

export function theft(record?:GameActionRecord) {
  if (!record) return null;
  const [[thief,type,terms],result]=record;
  if (type!=="MOVE_ROBBER" || !terms[1]) return null;
  const victim=terms[1] as Color;
  const resource=thief==="RED" || victim==="RED" ? resources.find(r=>r===result) : undefined;
  return {thief,victim,resource};
}

export function seatName(color: Color) {
  return color === "RED" ? "You" : color[0]+color.slice(1).toLowerCase();
}

export function rollRecipients(colors: Color[], paid?: Partial<Record<Color,number[]>>) {
  return colors.flatMap(color=>{
    const counts = paid?.[color];
    return counts?.some(n=>n>0) ? [[color,counts] as const] : [];
  }).sort(([a],[b])=>Number(b==="RED")-Number(a==="RED"));
}
