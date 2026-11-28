package com.brainmouse.app;
import android.Manifest;
import android.app.Activity;
import android.bluetooth.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.util.*;

public final class MainActivity extends Activity {
    private HidMouse mouse;private SurfaceCamera camera;private TextView status,quality;private Spinner hosts,rotation;
    private final List<BluetoothDevice> devices=new ArrayList<>();private LinearLayout cameraControls;
    private TouchpadView pad;private boolean foreground,clutch,cameraOn;private double speed=1.5,smoothX,smoothY;
    private CheckBox flipX,flipY;private Button cameraButton;
    private int dp(float value){return Math.round(value*getResources().getDisplayMetrics().density);}
    private TextView text(String value,int size,int color){TextView view=new TextView(this);view.setText(value);view.setTextSize(size);view.setTextColor(color);view.setPadding(0,dp(10),0,dp(10));return view;}
    private Button button(String label,Runnable action){Button value=new HoldButton(this);value.setText(label);value.setAllCaps(false);value.setMinHeight(dp(48));value.setOnClickListener(v->action.run());return value;}
    private void row(LinearLayout root,View... children){LinearLayout line=new LinearLayout(this);line.setOrientation(LinearLayout.HORIZONTAL);for(View view:children)line.addView(view,new LinearLayout.LayoutParams(0,ViewGroup.LayoutParams.WRAP_CONTENT,1));root.addView(line);}
    @Override public void onCreate(Bundle state){
        super.onCreate(state);getWindow().setStatusBarColor(Color.rgb(17,25,21));getWindow().setNavigationBarColor(Color.rgb(17,25,21));
        mouse=new HidMouse(this,value->runOnUiThread(()->{if(status!=null)status.setText(value);}));
        camera=new SurfaceCamera(this,new SurfaceCamera.Output(){public void status(String value){quality.setText(value);}public void frame(OpticalFlow.Result result){
            quality.setText(result.reason+" · "+Math.round(result.confidence*100)+"%");
            if(!clutch||!foreground||result.confidence<.22){smoothX=smoothY=0;return;}
            double angle=rotation.getSelectedItemPosition()*Math.PI/2;
            double x=-result.dx*Math.cos(angle)+result.dy*Math.sin(angle),y=-result.dx*Math.sin(angle)-result.dy*Math.cos(angle);
            if(flipX.isChecked())x=-x;if(flipY.isChecked())y=-y;
            double alpha=Math.hypot(x,y)>3?.85:.65;smoothX=alpha*x+(1-alpha)*smoothX;smoothY=alpha*y+(1-alpha)*smoothY;
            if(result.dx==0&&result.dy==0)smoothX=smoothY=0;mouse.move(smoothX*speed*3,smoothY*speed*3);
        }});
        ScrollView scroll=new ScrollView(this);scroll.setFillViewport(true);LinearLayout root=new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);root.setPadding(dp(20),dp(24),dp(20),dp(24));root.setBackgroundColor(Color.rgb(17,25,21));scroll.addView(root);setContentView(scroll);
        // Respect system bars on edge-to-edge Android versions.
        root.setOnApplyWindowInsetsListener((view,insets)->{view.setPadding(dp(20),dp(24)+insets.getSystemWindowInsetTop(),dp(20),dp(24)+insets.getSystemWindowInsetBottom());return insets;});
        root.addView(text("BrainMouse",30,Color.rgb(195,247,107)));root.addView(text("Native Bluetooth mouse · Android 9+",14,Color.LTGRAY));
        status=text("Allow Nearby devices to start.",15,Color.WHITE);root.addView(status);
        row(root,button("Pair with computer",this::discoverable),button("Refresh computers",()->{requestBluetooth();refreshHosts();}));
        hosts=new Spinner(this);root.addView(hosts);row(root,button("Connect selected",()->{if(hosts.getSelectedItemPosition()>=0&&hosts.getSelectedItemPosition()<devices.size())mouse.connect(devices.get(hosts.getSelectedItemPosition()));else status.setText("Pair from the computer’s Bluetooth settings first.");}),button("Release buttons",()->{clutch=false;mouse.release();}));
        pad=new TouchpadView(this,new TouchpadView.Input(){public void move(float x,float y){mouse.move(x*speed,y*speed);}public void scroll(float y){mouse.scroll(y*.08);}public void click(boolean right){mouse.click(right?2:1);}});
        root.addView(pad,new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,dp(245)));
        Button drag=button("Hold Drag",()->{});hold(drag,()->mouse.button(1,true),()->mouse.button(1,false));
        row(root,button("Left click",()->mouse.click(1)),drag,button("Right click",()->mouse.click(2)));
        root.addView(text("Pointer speed",14,Color.LTGRAY));SeekBar sensitivity=new SeekBar(this);sensitivity.setMax(35);sensitivity.setProgress(10);sensitivity.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener(){public void onProgressChanged(SeekBar bar,int p,boolean user){speed=.5+p*.1;}public void onStartTrackingTouch(SeekBar b){}public void onStopTrackingTouch(SeekBar b){}});root.addView(sensitivity);
        cameraButton=button("Enable surface camera",()->{if(cameraOn){stopCamera();return;}if(checkSelfPermission(Manifest.permission.CAMERA)!=PackageManager.PERMISSION_GRANTED)requestPermissions(new String[]{Manifest.permission.CAMERA},41);else startCamera();});root.addView(cameraButton);
        cameraControls=new LinearLayout(this);cameraControls.setOrientation(LinearLayout.VERTICAL);root.addView(cameraControls);cameraControls.setVisibility(View.GONE);
        quality=text("Camera is off",14,Color.rgb(195,247,107));cameraControls.addView(quality);
        Button clutchButton=button("Hold to move",()->{});hold(clutchButton,()->{clutch=true;smoothX=smoothY=0;},()->{clutch=false;smoothX=smoothY=0;});row(cameraControls,clutchButton,button("Toggle light",()->camera.light()));
        root.addView(text("Camera: keep lens 5–15 cm above a textured surface. Hold to move; release to reposition. Frames stay on this phone.",13,Color.LTGRAY));
        rotation=new Spinner(this);rotation.setAdapter(new ArrayAdapter<>(this,android.R.layout.simple_spinner_dropdown_item,new String[]{"Camera direction: 0°","Camera direction: 90°","Camera direction: 180°","Camera direction: 270°"}));root.addView(rotation);
        flipX=new CheckBox(this);flipX.setText("Flip camera X");flipY=new CheckBox(this);flipY.setText("Flip camera Y");row(root,flipX,flipY);
        root.addView(text("Keep the app open while controlling your computer. Leaving the app releases buttons and stops the mouse. Pairing and permission prompts must be approved on your devices.",13,Color.LTGRAY));
    }
    private void hold(Button button,Runnable down,Runnable up){((HoldButton)button).hold(down,up);}
    private boolean bluetoothAllowed(){return Build.VERSION.SDK_INT<31||checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT)==PackageManager.PERMISSION_GRANTED&&checkSelfPermission(Manifest.permission.BLUETOOTH_ADVERTISE)==PackageManager.PERMISSION_GRANTED;}
    private void requestBluetooth(){if(!bluetoothAllowed())requestPermissions(new String[]{Manifest.permission.BLUETOOTH_CONNECT,Manifest.permission.BLUETOOTH_ADVERTISE},40);else{mouse.start();refreshHosts();}}
    private void refreshHosts(){if(!bluetoothAllowed())return;try{devices.clear();devices.addAll(mouse.computers());List<String> labels=new ArrayList<>();for(BluetoothDevice device:devices)labels.add(device.getName()+" · "+device.getAddress());if(labels.isEmpty())labels.add("No paired computers yet");hosts.setAdapter(new ArrayAdapter<>(this,android.R.layout.simple_spinner_dropdown_item,labels));}catch(SecurityException error){status.setText("Allow Nearby devices to list paired computers.");}}
    private void discoverable(){if(!bluetoothAllowed()){requestBluetooth();return;}if(mouse.adapter()==null){status.setText("Bluetooth unavailable");return;}try{Intent intent=new Intent(BluetoothAdapter.ACTION_REQUEST_DISCOVERABLE);intent.putExtra(BluetoothAdapter.EXTRA_DISCOVERABLE_DURATION,120);startActivity(intent);}catch(SecurityException error){status.setText("Allow Nearby devices before pairing.");}catch(ActivityNotFoundException error){status.setText("This phone cannot open Bluetooth discoverability settings.");}}
    private void startCamera(){if(!foreground)return;cameraOn=true;cameraButton.setText("Stop surface camera");cameraControls.setVisibility(View.VISIBLE);quality.setText("Starting rear camera…");camera.start();}
    private void stopCamera(){clutch=false;cameraOn=false;camera.stop();if(cameraButton!=null)cameraButton.setText("Enable surface camera");if(cameraControls!=null)cameraControls.setVisibility(View.GONE);}
    @Override public void onRequestPermissionsResult(int request,String[] permissions,int[] results){super.onRequestPermissionsResult(request,permissions,results);if(request==40&&bluetoothAllowed()){mouse.start();refreshHosts();}if(request==41&&results.length>0&&results[0]==PackageManager.PERMISSION_GRANTED)startCamera();}
    @Override protected void onResume(){super.onResume();foreground=true;getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);requestBluetooth();}
    @Override protected void onPause(){foreground=false;stopCamera();mouse.stop();getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);super.onPause();}
    @Override protected void onDestroy(){mouse.close();super.onDestroy();}
}
