package com.brainmouse.app;

import android.bluetooth.*;
import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import java.util.*;

/** Standard Bluetooth Classic HID mouse; no computer receiver is needed. */
public final class HidMouse implements BluetoothProfile.ServiceListener {
    public interface Status { void changed(String message); }
    public static final byte[] DESCRIPTOR = new byte[]{
        0x05,0x01,0x09,0x02,(byte)0xA1,0x01,(byte)0x85,0x01,0x09,0x01,(byte)0xA1,0x00,
        0x05,0x09,0x19,0x01,0x29,0x02,0x15,0x00,0x25,0x01,(byte)0x95,0x02,0x75,0x01,(byte)0x81,0x02,
        (byte)0x95,0x01,0x75,0x06,(byte)0x81,0x03,0x05,0x01,0x09,0x30,0x09,0x31,0x09,0x38,
        0x15,(byte)0x81,0x25,0x7F,0x75,0x08,(byte)0x95,0x03,(byte)0x81,0x06,(byte)0xC0,(byte)0xC0};
    private final Context context;
    private final Status status;
    private final BluetoothAdapter adapter;
    private final Handler main = new Handler(Looper.getMainLooper());
    private BluetoothHidDevice hid;
    private BluetoothDevice host;
    private boolean registered, requested, active, boot;
    private int buttons;
    private double remainderX,remainderY,remainderWheel;
    private long lastInput;
    private final Runnable watchdog = new Runnable() { public void run() {
        if(buttons!=0 && android.os.SystemClock.uptimeMillis()-lastInput>2000) release();
        main.postDelayed(this,500);
    }};

    public HidMouse(Context context, Status status) {
        this.context=context;this.status=status;
        BluetoothManager manager=context.getSystemService(BluetoothManager.class);
        adapter=manager==null?null:manager.getAdapter();main.post(watchdog);
    }
    public BluetoothAdapter adapter(){return adapter;}
    public boolean connected(){return host!=null&&hid!=null&&registered;}
    public void start(){
        active=true;
        try {
            if(adapter==null){status.changed("This phone has no Bluetooth adapter.");return;}
            if(!adapter.isEnabled()){status.changed("Turn on Bluetooth, then tap Refresh computers.");return;}
            if(hid==null&&!requested){requested=adapter.getProfileProxy(context,this,BluetoothProfile.HID_DEVICE);
                if(!requested)status.changed("This phone does not expose the Bluetooth HID device profile.");}
            else register();
        }catch(SecurityException error){status.changed("Allow Nearby devices to use Bluetooth.");}
    }
    private void register(){
        if(!active||hid==null||registered||requested)return;
        requested=true;
        try{
            boolean accepted=hid.registerApp(new BluetoothHidDeviceAppSdpSettings("BrainMouse","Phone touchpad and optical mouse","BrainMouse",BluetoothHidDevice.SUBCLASS1_MOUSE,DESCRIPTOR),
                null,null,context.getMainExecutor(),callback);
            if(!accepted){requested=false;status.changed("HID registration was rejected by this phone.");}
        }catch(SecurityException error){permissionLost();}
    }
    @Override public void onServiceConnected(int profile,BluetoothProfile proxy){requested=false;hid=(BluetoothHidDevice)proxy;register();}
    @Override public void onServiceDisconnected(int profile){hid=null;host=null;registered=requested=false;buttons=0;status.changed("Bluetooth service disconnected.");}
    private final BluetoothHidDevice.Callback callback=new BluetoothHidDevice.Callback(){
        @Override public void onAppStatusChanged(BluetoothDevice pluggedDevice,boolean value){
            registered=value;requested=false;
            if(!value){host=null;buttons=0;status.changed("Mouse stopped. Keep BrainMouse in the foreground.");}
            else if(!active){try{hid.unregisterApp();}catch(SecurityException error){permissionLost();}}
            else status.changed("Mouse ready. Pair from your computer, then choose it below.");
        }
        @Override public void onConnectionStateChanged(BluetoothDevice device,int state){
            if(state==BluetoothProfile.STATE_CONNECTED){host=device;buttons=0;boot=false;release();try{status.changed("Connected to "+device.getName());}catch(SecurityException error){permissionLost();}}
            else if(state==BluetoothProfile.STATE_DISCONNECTED){host=null;buttons=0;status.changed("Disconnected. Select a paired computer to reconnect.");}
            else status.changed("Connecting to computer…");
        }
        @Override public void onGetReport(BluetoothDevice device,byte type,byte id,int size){
            try{
            if(type==BluetoothHidDevice.REPORT_TYPE_INPUT&&(id==1||boot&&id==0))
                hid.replyReport(device,type,id,report(0,0,0));
            else hid.reportError(device,BluetoothHidDevice.ERROR_RSP_UNSUPPORTED_REQ);
            }catch(SecurityException error){permissionLost();}
        }
        @Override public void onSetProtocol(BluetoothDevice device,byte protocol){boot=protocol==BluetoothHidDevice.PROTOCOL_BOOT_MODE;}
        @Override public void onSetReport(BluetoothDevice device,byte type,byte id,byte[] data){try{hid.reportError(device,BluetoothHidDevice.ERROR_RSP_UNSUPPORTED_REQ);}catch(SecurityException error){permissionLost();}}
        @Override public void onVirtualCableUnplug(BluetoothDevice device){host=null;buttons=0;status.changed("Computer unpaired the mouse.");}
    };
    public List<BluetoothDevice> computers(){
        try {return adapter==null?Collections.emptyList():new ArrayList<>(adapter.getBondedDevices());}
        catch(SecurityException error){return Collections.emptyList();}
    }
    public void connect(BluetoothDevice device){
        if(!registered||hid==null){status.changed("Mouse profile not ready. Keep the app open and try Refresh.");start();return;}
        try{
            release();if(host!=null)hid.disconnect(host);
            if(!hid.connect(device))status.changed("Cannot connect. Remove old pairing and pair again from your computer.");
        }catch(SecurityException error){permissionLost();}
    }
    private byte[] report(int dx,int dy,int wheel){return boot?new byte[]{(byte)buttons,(byte)dx,(byte)dy}:new byte[]{(byte)buttons,(byte)dx,(byte)dy,(byte)wheel};}
    private void send(int dx,int dy,int wheel){
        if(!connected())return;
        try{if(!hid.sendReport(host,boot?0:1,report(dx,dy,wheel)))status.changed("Bluetooth could not send input. Check the computer connection.");}
        catch(SecurityException error){permissionLost();}
    }
    private void permissionLost(){host=null;buttons=0;registered=requested=false;status.changed("Bluetooth permission was revoked. Allow Nearby devices and refresh.");}
    public void move(double dx,double dy){
        if(!connected())return;
        remainderX+=Math.max(-254,Math.min(254,dx));remainderY+=Math.max(-254,Math.min(254,dy));
        int x=(int)remainderX,y=(int)remainderY;remainderX-=x;remainderY-=y;lastInput=android.os.SystemClock.uptimeMillis();
        while(x!=0||y!=0){int sx=Math.max(-127,Math.min(127,x)),sy=Math.max(-127,Math.min(127,y));send(sx,sy,0);x-=sx;y-=sy;}
    }
    public void scroll(double wheel){
        if(!connected())return;remainderWheel+=wheel;int amount=(int)remainderWheel;remainderWheel-=amount;
        if(amount!=0)send(0,0,Math.max(-127,Math.min(127,amount)));lastInput=android.os.SystemClock.uptimeMillis();
    }
    public void button(int bit,boolean down){
        if(!connected()){buttons=0;return;}buttons=down?buttons|bit:buttons&~bit;lastInput=android.os.SystemClock.uptimeMillis();send(0,0,0);
    }
    public void click(int bit){button(bit,true);main.postDelayed(()->button(bit,false),35);}
    public void release(){buttons=0;remainderX=remainderY=remainderWheel=0;send(0,0,0);}
    public void stop(){active=false;release();try{if(hid!=null){if(host!=null)hid.disconnect(host);hid.unregisterApp();}}catch(SecurityException ignored){}host=null;registered=requested=false;}
    public void close(){stop();main.removeCallbacks(watchdog);if(adapter!=null&&hid!=null)adapter.closeProfileProxy(BluetoothProfile.HID_DEVICE,hid);}
}
