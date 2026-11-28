import com.brainmouse.app.OpticalFlow;
public final class OpticalFlowCheck {
    public static void main(String[] args){
        int w=96,h=72,seed=837123;int[] frame=new int[w*h];
        for(int i=0;i<frame.length;i++){seed=seed*1664525+1013904223;frame[i]=(seed>>>24)&255;}
        for(int[] shift:new int[][]{{0,0},{3,-2},{-4,5},{-6,-6}}){
            int[] current=new int[w*h];int dx=shift[0],dy=shift[1];
            for(int y=0;y<h;y++)for(int x=0;x<w;x++){int sx=x-dx,sy=y-dy;if(sx>=0&&sx<w&&sy>=0&&sy<h)current[y*w+x]=frame[sy*w+sx];}
            OpticalFlow.Result result=OpticalFlow.estimate(frame,current,w,h);
            if(result.dx!=dx||result.dy!=dy||result.confidence<.9)throw new AssertionError("Translation failed");
        }
        if(OpticalFlow.estimate(new int[w*h],new int[w*h],w,h).confidence!=0)throw new AssertionError("Flat surface accepted");
        System.out.println("Native Java optical-flow tests passed.");
    }
}
