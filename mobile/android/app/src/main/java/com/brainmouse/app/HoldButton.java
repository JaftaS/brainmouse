package com.brainmouse.app;
import android.content.Context;
import android.view.MotionEvent;
import android.widget.Button;

/** Releases on cancellation, including when a parent scroll gesture wins. */
public final class HoldButton extends Button {
    private Runnable down,up;
    public HoldButton(Context context){super(context);}
    public void hold(Runnable down,Runnable up){this.down=down;this.up=up;}
    @Override public boolean onTouchEvent(MotionEvent event){
        if(down==null)return super.onTouchEvent(event);
        switch(event.getActionMasked()){
            case MotionEvent.ACTION_DOWN:down.run();setPressed(true);return true;
            case MotionEvent.ACTION_UP:up.run();setPressed(false);performClick();return true;
            case MotionEvent.ACTION_CANCEL:up.run();setPressed(false);return true;
            default:return true;
        }
    }
    @Override public boolean performClick(){super.performClick();return true;}
}
