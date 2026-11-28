package com.brainmouse.app;

/** Same confidence-gated block matcher as web/flow.mjs; luminance only. */
public final class OpticalFlow {
    public static final class Result {
        public final int dx,dy;public final double confidence;public final String reason;
        Result(int x,int y,double c,String r){dx=x;dy=y;confidence=c;reason=r;}
    }
    public static Result estimate(int[] previous,int[] current,int width,int height){
        if(previous==null||previous.length!=current.length)return new Result(0,0,0,"Collecting frames");
        int radius=7,count=0;double sum=0,squared=0;
        for(int y=12;y<height-12;y+=3)for(int x=12;x<width-12;x+=3){int v=previous[y*width+x];sum+=v;squared+=v*v;count++;}
        if(count==0||squared/count-Math.pow(sum/count,2)<90)return new Result(0,0,0,"Find a textured surface");
        double[] errors=new double[225];double best=Double.MAX_VALUE;int bx=0,by=0,index=0;
        for(int dy=-radius;dy<=radius;dy++)for(int dx=-radius;dx<=radius;dx++){
            double error=0;for(int y=12;y<height-12;y+=3)for(int x=12;x<width-12;x+=3)
                error+=Math.abs(previous[y*width+x]-current[(y+dy)*width+x+dx]);
            error/=count;errors[index++]=error;if(error<best){best=error;bx=dx;by=dy;}
        }
        if(Math.abs(bx)==radius||Math.abs(by)==radius)return new Result(0,0,0,"Move more slowly");
        double other=Double.MAX_VALUE;index=0;
        for(int dy=-radius;dy<=radius;dy++)for(int dx=-radius;dx<=radius;dx++){
            if(Math.abs(dx-bx)>1||Math.abs(dy-by)>1)other=Math.min(other,errors[index]);index++;
        }
        double confidence=Math.max(0,Math.min(1,(other-best)/Math.max(1,other)*2.5))*Math.max(0,1-best/40);
        return confidence<.22?new Result(0,0,confidence,"Tracking weak · reposition"):new Result(bx,by,confidence,"Surface locked");
    }
}
