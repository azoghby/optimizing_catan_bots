import { tilePixelVector, type CubeCoordinate } from "../utils/coordinates";
import robber from "./robber.svg";

type Props = { center: [number, number]; size: number; desert: boolean; coordinate: CubeCoordinate };

export default function Robber({center, size, coordinate, desert}: Props) {
  const [x,y] = tilePixelVector(coordinate, size, ...center);
  // Keep the middle of the tile free for the roll and production dots.
  return <img className="robber" src={robber} alt="Robber blocks production on this tile"
    draggable={false} style={{left:x+size*(desert ? 0 : .56), top:y-size*(desert ? .41 : .18), width:size*(desert ? .76 : .60)}}/>;
}
