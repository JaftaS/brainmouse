import com.brainmouse.app.HidMouse;
public final class HidDescriptorCheck {
    public static void main(String[] args){
        byte[] data=HidMouse.DESCRIPTOR;int size=0,count=0,reportId=0,bits=0;boolean x=false,y=false,wheel=false;
        for(int at=0;at<data.length;){int prefix=data[at++]&255;int length=prefix&3;if(length==3)length=4;int value=0;for(int n=0;n<length;n++)value|=(data[at++]&255)<<(8*n);
            int tag=prefix&0xFC;if(tag==0x74)size=value;if(tag==0x94)count=value;if(tag==0x84)reportId=value;if(tag==0x80)bits+=size*count;
            if(tag==0x08&&value==0x30)x=true;if(tag==0x08&&value==0x31)y=true;if(tag==0x08&&value==0x38)wheel=true;
        }
        if(reportId!=1||bits!=32||!x||!y||!wheel)throw new AssertionError("Invalid mouse HID descriptor");
        System.out.println("Android HID descriptor passed: report ID 1, 32 input bits, relative X/Y/wheel.");
    }
}
