import asyncio
from pathlib import Path
import struct
import sys
import time
import types
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ble_protocol import PACKET,SERVICE,AUTH,EVENTS,Decoder
from bluetooth_receiver import BluetoothReceiver
from mouse import Mouse

def packet(kind=1,sequence=0,x=0,y=0,buttons=0):
    return PACKET.pack(1,kind,sequence,x,y,buttons,0)

class BLEProtocolTests(unittest.TestCase):
    def test_swift_wire_golden_vector(self):
        self.assertEqual(packet(sequence=65535,x=-3,y=258,buttons=1),bytes([1,1,255,255,253,255,2,1,1,0]))
        self.assertEqual(Decoder().decode(packet(sequence=65535,x=-3,y=258,buttons=1)),(1,-3,160,1))

    def test_packet_validation_and_sequence_wrap(self):
        decoder=Decoder()
        decoder.decode(packet(sequence=65535));decoder.decode(packet(sequence=0))
        for invalid in [packet(sequence=0),packet(sequence=65534),b'',b'\x00'*10,
            packet(kind=2,sequence=1,x=1),packet(kind=4,sequence=1,buttons=1),packet(kind=1,sequence=1,buttons=8)]:
            with self.assertRaises(ValueError):decoder.decode(invalid)
        decoder.decode(packet(sequence=1))

    def test_button_snapshots_pause_release_and_heartbeat(self):
        mouse=Mouse(True);decoder=Decoder()
        decoder.apply(mouse,packet(kind=2,sequence=0,buttons=1));self.assertEqual(mouse.held,{'left'})
        decoder.apply(mouse,packet(kind=5,sequence=1));self.assertFalse(mouse.held)
        before=mouse.events;decoder.apply(mouse,packet(kind=5,sequence=2,buttons=1));self.assertEqual(mouse.events,before)
        decoder.apply(mouse,packet(sequence=3,x=10,buttons=3));self.assertEqual(mouse.held,{'left','right'})
        decoder.apply(mouse,packet(sequence=4,x=10,buttons=3),paused=True);self.assertFalse(mouse.held)
        decoder.apply(mouse,packet(kind=4,sequence=5));self.assertFalse(mouse.held)

class FakeScanner:
    @classmethod
    async def discover(cls,**kwargs):
        assert kwargs['service_uuids']==[SERVICE]
        return {'phone':(types.SimpleNamespace(name='Phone'),types.SimpleNamespace(local_name='BrainMouse iPhone',service_uuids=[SERVICE])),
                'other':(types.SimpleNamespace(name='Other'),types.SimpleNamespace(local_name='Other',service_uuids=[]))}

class FakeClient:
    def __init__(self,device,**kwargs):self.is_connected=False;self.callback=kwargs['disconnected_callback'];self.calls=[];self.fail=False
    async def connect(self):self.is_connected=True;self.calls.append('connect')
    async def write_gatt_char(self,uuid,data,response):
        self.calls.append(('auth',uuid,data,response))
        if data!=b'123456':raise ValueError('Wrong PIN')
    async def start_notify(self,uuid,callback):self.calls.append(('subscribe',uuid));self.notify=callback
    async def disconnect(self):self.is_connected=False;self.callback(self);self.calls.append('disconnect')

class BLETransportTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.receiver=types.SimpleNamespace(mouse=Mouse(True),ws=None,paused=False,last_event=0)
        self.ble=BluetoothReceiver(self.receiver,FakeScanner,FakeClient)
    async def asyncTearDown(self):await self.ble.disconnect()
    async def connect(self):await self.ble.scan();await self.ble.connect('phone','123456')
    async def test_discovery_authentication_order_and_control(self):
        devices=await self.ble.scan();self.assertEqual(devices,[{'id':'phone','name':'BrainMouse iPhone'}])
        await self.ble.connect('phone','123456');client=self.ble.client
        self.assertEqual(client.calls,['connect',('auth',AUTH,b'123456',True),('subscribe',EVENTS)])
        client.notify(None,packet(x=10,buttons=1));self.assertEqual(self.receiver.mouse.held,{'left'})
        await self.ble.disconnect();self.assertFalse(self.receiver.mouse.held)
        client.notify(None,packet(sequence=1,x=10,buttons=1));self.assertFalse(self.receiver.mouse.held)
    async def test_wrong_pin_disconnects_and_stale_scan_rejected(self):
        await self.ble.scan()
        with self.assertRaises(ValueError):await self.ble.connect('phone','000000')
        self.assertFalse(self.ble.connected);self.assertIsNone(self.ble.client);self.assertFalse(self.ble.busy)
        self.ble.scan_time=time.monotonic()-121
        with self.assertRaises(ValueError):await self.ble.connect('phone','123456')
    async def test_pause_malformed_and_lost_connection(self):
        await self.connect();client=self.ble.client
        client.notify(None,packet(kind=2,buttons=1));self.assertTrue(self.receiver.mouse.held)
        client.notify(None,b'bad');self.assertFalse(self.receiver.mouse.held)
        self.receiver.paused=True;before=self.receiver.mouse.events
        client.notify(None,packet(sequence=1,x=10,buttons=1));self.assertEqual(self.receiver.mouse.events,before)
        self.receiver.paused=False
        client.notify(None,packet(sequence=2,buttons=1));self.assertTrue(self.receiver.mouse.held)
        self.ble.last_seen=time.monotonic()-6;await self.ble.watchdog();self.assertFalse(self.receiver.mouse.held)
        self.assertFalse(self.ble.connected)
    async def test_web_controller_arbitration(self):
        await self.ble.scan();self.receiver.ws=object()
        with self.assertRaises(ValueError):await self.ble.connect('phone','123456')
    async def test_rate_limit_disconnect(self):
        await self.connect()
        for sequence in range(245):self.ble.client.notify(None,packet(kind=5,sequence=sequence))
        await asyncio.sleep(.01);self.assertFalse(self.ble.connected)

if __name__=='__main__':unittest.main()
