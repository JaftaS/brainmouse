package com.brainmouse.app;
import android.content.Context;
import android.Manifest;
import android.content.pm.PackageManager;
import android.graphics.ImageFormat;
import android.hardware.camera2.*;
import android.media.*;
import android.os.*;
import android.util.Size;
import android.view.Surface;
import java.nio.ByteBuffer;
import java.util.*;

public final class SurfaceCamera {
    public interface Output {void frame(OpticalFlow.Result result);void status(String text);}
    private final Context context;private final Output output;private final Handler main=new Handler(Looper.getMainLooper());
    private HandlerThread thread;private Handler handler;private CameraDevice camera;private CameraCaptureSession session;private ImageReader reader;
    private CameraManager manager;private String cameraId;private int[] previous;private long lastFrame;private volatile int generation;
    private boolean light;
    public SurfaceCamera(Context c,Output o){context=c;output=o;}
    public void start(){
        stop();int current=++generation;thread=new HandlerThread("BrainMouse-camera");thread.start();handler=new Handler(thread.getLooper());
        handler.post(()->{
            try{
                manager=context.getSystemService(CameraManager.class);CameraCharacteristics characteristics=null;
                for(String id:manager.getCameraIdList()){CameraCharacteristics info=manager.getCameraCharacteristics(id);Integer facing=info.get(CameraCharacteristics.LENS_FACING);if(facing!=null&&facing==CameraCharacteristics.LENS_FACING_BACK){cameraId=id;characteristics=info;break;}}
                if(characteristics==null)throw new IllegalStateException("No rear camera found");
                Size[] sizes=characteristics.get(CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP).getOutputSizes(ImageFormat.YUV_420_888);
                Size size=Arrays.stream(sizes).filter(s->s.getWidth()>=160&&s.getHeight()>=120).min(Comparator.comparingInt(s->s.getWidth()*s.getHeight())).orElse(sizes[0]);
                reader=ImageReader.newInstance(size.getWidth(),size.getHeight(),ImageFormat.YUV_420_888,2);
                reader.setOnImageAvailableListener(source->{
                    try(Image image=source.acquireLatestImage()){
                        if(image==null||current!=generation||image.getTimestamp()-lastFrame<50_000_000)return;lastFrame=image.getTimestamp();
                        Image.Plane plane=image.getPlanes()[0];ByteBuffer data=plane.getBuffer();int[] gray=new int[96*72];int stride=plane.getRowStride(),step=plane.getPixelStride();
                        for(int y=0;y<72;y++)for(int x=0;x<96;x++)gray[y*96+x]=data.get(y*image.getHeight()/72*stride+x*image.getWidth()/96*step)&255;
                        OpticalFlow.Result result=OpticalFlow.estimate(previous,gray,96,72);previous=gray;
                        main.post(()->{if(current==generation)output.frame(result);});
                    }catch(Exception error){main.post(()->output.status("Camera frame error: "+error.getMessage()));}
                },handler);
                if(context.checkSelfPermission(Manifest.permission.CAMERA)!=PackageManager.PERMISSION_GRANTED)throw new SecurityException("Camera permission required");
                manager.openCamera(cameraId,new CameraDevice.StateCallback(){
                    @Override public void onOpened(CameraDevice device){if(current!=generation){device.close();return;}camera=device;try{device.createCaptureSession(Collections.singletonList(reader.getSurface()),new CameraCaptureSession.StateCallback(){
                        @Override public void onConfigured(CameraCaptureSession value){if(current!=generation){value.close();return;}session=value;repeat();main.post(()->output.status("Camera ready. Hold to move above a textured surface."));}
                        @Override public void onConfigureFailed(CameraCaptureSession value){main.post(()->output.status("Camera configuration failed."));}
                    },handler);}catch(CameraAccessException error){main.post(()->output.status(error.getMessage()));}}
                    @Override public void onDisconnected(CameraDevice device){device.close();main.post(()->output.status("Camera disconnected."));}
                    @Override public void onError(CameraDevice device,int error){device.close();main.post(()->output.status("Camera error "+error));}
                },handler);
            }catch(Exception error){main.post(()->{if(current==generation)output.status("Camera unavailable: "+error.getMessage());});}
        });
    }
    private void repeat(){try{if(session==null||camera==null)return;CaptureRequest.Builder request=camera.createCaptureRequest(CameraDevice.TEMPLATE_PREVIEW);request.addTarget(reader.getSurface());request.set(CaptureRequest.CONTROL_AF_MODE,CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_VIDEO);request.set(CaptureRequest.FLASH_MODE,light?CaptureRequest.FLASH_MODE_TORCH:CaptureRequest.FLASH_MODE_OFF);session.setRepeatingRequest(request.build(),null,handler);}catch(Exception error){main.post(()->output.status("Camera control: "+error.getMessage()));}}
    public void light(){Handler h=handler;if(h!=null)h.post(()->{light=!light;repeat();});}
    public void stop(){
        generation++;Handler h=handler;HandlerThread t=thread;handler=null;thread=null;
        Runnable cleanup=()->{if(session!=null)session.close();if(camera!=null)camera.close();if(reader!=null)reader.close();session=null;camera=null;reader=null;previous=null;lastFrame=0;light=false;};
        if(h!=null){h.post(cleanup);t.quitSafely();try{t.join(1000);}catch(InterruptedException error){Thread.currentThread().interrupt();}}else cleanup.run();
    }
}
