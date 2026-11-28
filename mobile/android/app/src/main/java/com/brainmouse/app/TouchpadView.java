package com.brainmouse.app;
import android.content.Context;
import android.graphics.*;
import android.view.*;

public final class TouchpadView extends View {
    public interface Input {void move(float x,float y);void scroll(float dy);void click(boolean right);}
    private final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Input input;private float x,y,distance;private long started;private int maxPointers;private boolean cancelled;
    public TouchpadView(Context context,Input input){super(context);this.input=input;setContentDescription("Touchpad. One finger points, two fingers scroll. Tap to click.");setFocusable(true);}
    @Override protected void onDraw(Canvas canvas){super.onDraw(canvas);canvas.drawColor(Color.rgb(33,48,32));paint.setColor(Color.rgb(74,96,64));
        float d=getResources().getDisplayMetrics().density;
        for(float yy=14*d;yy<getHeight();yy+=14*d)for(float xx=14*d;xx<getWidth();xx+=14*d)canvas.drawCircle(xx,yy,d*.6f,paint);
        paint.setTextAlign(Paint.Align.CENTER);paint.setColor(Color.rgb(195,247,107));paint.setTextSize(22*d);canvas.drawText("Make your move.",getWidth()/2f,getHeight()/2f-6*d,paint);
        paint.setColor(Color.rgb(164,180,168));paint.setTextSize(14*d);canvas.drawText("One finger points · two fingers scroll",getWidth()/2f,getHeight()/2f+24*d,paint);
    }
    private float[] center(MotionEvent e,int excluded){float sx=0,sy=0;int n=0;for(int i=0;i<e.getPointerCount();i++)if(i!=excluded){sx+=e.getX(i);sy+=e.getY(i);n++;}return new float[]{sx/Math.max(1,n),sy/Math.max(1,n)};}
    @Override public boolean onTouchEvent(MotionEvent event){
        int action=event.getActionMasked();float[] c=center(event,-1);float density=getResources().getDisplayMetrics().density;
        if(action==MotionEvent.ACTION_DOWN){getParent().requestDisallowInterceptTouchEvent(true);started=event.getEventTime();distance=0;maxPointers=1;cancelled=false;x=c[0];y=c[1];return true;}
        if(action==MotionEvent.ACTION_POINTER_DOWN){maxPointers=Math.max(maxPointers,event.getPointerCount());x=c[0];y=c[1];}
        if(action==MotionEvent.ACTION_MOVE){float dx=(c[0]-x)/density,dy=(c[1]-y)/density;distance+=Math.hypot(dx,dy);x=c[0];y=c[1];if(event.getPointerCount()==2)input.scroll(dy);else if(maxPointers==1)input.move(dx,dy);}
        if(action==MotionEvent.ACTION_POINTER_UP){c=center(event,event.getActionIndex());x=c[0];y=c[1];}
        if(action==MotionEvent.ACTION_CANCEL){cancelled=true;getParent().requestDisallowInterceptTouchEvent(false);}
        if(action==MotionEvent.ACTION_UP){if(!cancelled&&event.getEventTime()-started<260&&distance<9&&maxPointers<=2){input.click(maxPointers==2);performClick();}getParent().requestDisallowInterceptTouchEvent(false);}
        return true;
    }
    @Override public boolean performClick(){super.performClick();return true;}
}
