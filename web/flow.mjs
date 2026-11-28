// Sparse block matching of luminance frames. No frames leave the phone.
// dx/dy describe scene movement; camera motion has the opposite sign.
export function estimateFlow(previous, current, width, height, radius = 7) {
  if (!previous || previous.length !== current.length || current.length !== width * height)
    return {dx:0,dy:0,confidence:0,reason:'Collecting frames'};
  const points = [];
  let mean = 0, squared = 0;
  for (let y=radius+5;y<height-radius-5;y+=3) {
    for(let x=radius+5;x<width-radius-5;x+=3) {
      const index=y*width+x, value=previous[index];
      points.push([index,value]); mean+=value; squared+=value*value;
    }
  }
  const variance=squared/points.length-(mean/points.length)**2;
  if (variance<90) return {dx:0,dy:0,confidence:0,reason:'Find a more textured surface'};
  const candidates=[];
  for(let dy=-radius;dy<=radius;dy++) for(let dx=-radius;dx<=radius;dx++) {
    let error=0;
    for(const [index,value] of points) error+=Math.abs(value-current[index+dy*width+dx]);
    candidates.push({dx,dy,error:error/points.length});
  }
  candidates.sort((a,b)=>a.error-b.error);
  const best=candidates[0];
  const other=candidates.find(p=>Math.abs(p.dx-best.dx)>1||Math.abs(p.dy-best.dy)>1);
  const unique=(other.error-best.error)/Math.max(1,other.error);
  const confidence=Math.max(0,Math.min(1,unique*2.5)) * Math.max(0,1-best.error/40);
  if (Math.abs(best.dx)===radius||Math.abs(best.dy)===radius)
    return {dx:0,dy:0,confidence:0,reason:'Move more slowly'};
  if (confidence<.22) return {dx:0,dy:0,confidence,reason:'Tracking weak · reposition phone'};
  return {dx:best.dx,dy:best.dy,confidence,reason:'Surface locked'};
}

export function orient(dx,dy,rotation=0,invertX=false,invertY=false) {
  const angle=rotation*Math.PI/180;
  return {dx:(dx*Math.cos(angle)-dy*Math.sin(angle))*(invertX?-1:1),
          dy:(dx*Math.sin(angle)+dy*Math.cos(angle))*(invertY?-1:1)};
}
