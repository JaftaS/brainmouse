import assert from 'node:assert/strict';
import {estimateFlow,orient} from '../web/flow.mjs';
const w=96,h=72;
let seed=837123;
function random(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed>>>24;}
const frame=Uint8Array.from({length:w*h},random);
function shifted(dx,dy){
  const next=new Uint8Array(w*h);
  for(let y=0;y<h;y++)for(let x=0;x<w;x++){
    const sx=x-dx,sy=y-dy;
    next[y*w+x]=sx>=0&&sx<w&&sy>=0&&sy<h?frame[sy*w+sx]:0;
  }
  return next;
}
for(const [dx,dy] of [[0,0],[3,-2],[-4,5],[1,1],[-6,-6]]){
  const result=estimateFlow(frame,shifted(dx,dy),w,h);
  assert.equal(result.dx,dx);assert.equal(result.dy,dy);assert.ok(result.confidence>.9);
}
let result=estimateFlow(new Uint8Array(w*h).fill(128),new Uint8Array(w*h).fill(128),w,h);
assert.equal(result.confidence,0);
result=estimateFlow(frame,shifted(7,0),w,h);assert.equal(result.confidence,0);
result=estimateFlow(frame,Uint8Array.from({length:w*h},random),w,h);assert.ok(result.confidence<.22);
result=estimateFlow(null,frame,w,h);assert.equal(result.confidence,0);
const rotated=orient(3,-2,90);assert.ok(Math.abs(rotated.dx-2)<1e-8);assert.ok(Math.abs(rotated.dy-3)<1e-8);
assert.deepEqual(orient(3,-2,0,true,true),{dx:-3,dy:2});
const start=performance.now();for(let n=0;n<100;n++)estimateFlow(frame,shifted(3,-2),w,h);
console.log(`Optical tests passed: translations, stationary, low texture, lost tracking, boundaries, calibration. ${(performance.now()-start)/100} ms/frame on this computer.`);
