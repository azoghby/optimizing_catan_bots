import { useSevenRoll } from "./Production";
import { tilePixelVector, type CubeCoordinate } from "../utils/coordinates";
import robber from "./robber.svg";

type Props = { active: boolean; center: [number, number]; size: number; desert: boolean; coordinate: CubeCoordinate };

export default function Robber({active, center, size, coordinate, desert}: Props) {
  const seven = useSevenRoll();
  const [x,y] = tilePixelVector(coordinate, size, ...center);
  // Keep the middle of the tile free for the roll and production dots.
  return <img className="robber" data-lift={active || seven} src={robber} alt="Robber blocks production on this tile"
    draggable={false} style={{left:x+size*(desert ? 0 : .56), top:y-size*(desert ? .41 : .18), width:size*(desert ? .76 : .60)}}/>;
}
