import {render} from "@testing-library/react";
import {expect,test} from "vitest";
import {Harbor} from "./Harbor";

test("connects the two assigned coastal nodes to the resource sign",()=>{
  const {container,getByRole}=render(<Harbor center={[300,200]} size={40} coordinate={[1,-1,0]}
    tile={{id:19,type:"PORT",resource:"ORE",direction:"WEST",port_nodes:[7,8]}}
    nodes={{
      7:{id:7,direction:"NORTHEAST",tile_coordinate:[0,0,0],building:null,color:null},
      8:{id:8,direction:"SOUTHEAST",tile_coordinate:[0,0,0],building:"CITY",color:"RED"},
    }}/>);
  expect(getByRole("button",{name:/2:1 ore port/})).toBeTruthy();
  const ends=container.querySelectorAll("[data-corner] circle:last-child");
  expect(ends).toHaveLength(2);
  expect(Number(ends[0].getAttribute("cx"))).toBeCloseTo(-86.603,2);
  expect(Array.from(ends,c=>Number(c.getAttribute("cy")))).toEqual([-50,50]);
});
