"""Windows is the BLE central; the foreground iPhone app is the peripheral.

Scanning and connection are initiated only from the local receiver dashboard.
The PIN write and input notification characteristic require link encryption.
"""
import asyncio
import time
from ble_protocol import SERVICE, EVENTS, AUTH, Decoder


class BluetoothReceiver:
    def __init__(self, receiver, scanner=None, client_factory=None):
        self.receiver = receiver
        self.scanner = scanner
        self.client_factory = client_factory
        self.devices = {}
        self.scan_time = 0
        self.client = None
        self.connected = False
        self.busy = False
        self.name = ''
        self.error = ''
        self.last_seen = 0
        self.decoder = Decoder()
        self.generation = 0
        self.window_at = 0
        self.window_count = 0

    async def scan(self):
        if self.busy or self.connected:
            raise ValueError('Disconnect the current Bluetooth session before scanning.')
        self.busy = True
        try:
            if self.scanner is None:
                from bleak import BleakScanner
                scanner = BleakScanner
            else:
                scanner = self.scanner
            found = await scanner.discover(timeout=5, service_uuids=[SERVICE], return_adv=True)
            self.devices = {address: (device, adv.local_name or device.name or 'BrainMouse iPhone')
                for address, (device, adv) in found.items()
                if SERVICE in [uuid.lower() for uuid in adv.service_uuids]}
            self.scan_time = time.monotonic()
            self.error = ''
            return [{'id':address, 'name':name} for address, (_,name) in self.devices.items()]
        except Exception as error:
            self.error = str(error)
            raise
        finally:
            self.busy = False

    async def connect(self, address, pin):
        if self.busy or self.connected or self.receiver.ws is not None:
            raise ValueError('Disconnect the active controller first.')
        if not isinstance(pin,str) or len(pin)!=6 or not pin.isascii() or not pin.isdigit():
            raise ValueError('Enter the six-digit code displayed by the iPhone app.')
        if address not in self.devices or time.monotonic()-self.scan_time > 120:
            raise ValueError('Scan again and select your phone.')
        self.busy = True
        self.error = ''
        self.generation += 1
        generation = self.generation
        self.decoder = Decoder()
        device, name = self.devices[address]
        self.name = name
        try:
            if self.client_factory is None:
                from bleak import BleakClient
                factory = BleakClient
            else:
                factory = self.client_factory
            self.client = factory(device, disconnected_callback=lambda _:self.lost(generation),
                pair=True, timeout=45, winrt={'use_cached_services':False})
            await self.client.connect()
            await self.client.write_gatt_char(AUTH, pin.encode('ascii'), response=True)
            await self.client.start_notify(EVENTS, lambda _, data:self.notification(generation,data))
            if not self.client.is_connected:
                raise ConnectionError('Phone disconnected during authentication.')
            self.connected = True
            self.last_seen = time.monotonic()
            self.receiver.mouse.release()
        except Exception as error:
            self.error = str(error)
            await self.disconnect()
            raise
        finally:
            self.busy = False

    def notification(self, generation, data):
        if generation != self.generation or not self.connected:
            return
        now = time.monotonic()
        if now-self.window_at > 1:
            self.window_at, self.window_count = now, 0
        self.window_count += 1
        if self.window_count > 240:
            self.error = 'Phone exceeded the Bluetooth event limit.'
            asyncio.create_task(self.disconnect())
            return
        try:
            kind = self.decoder.apply(self.receiver.mouse,data,self.receiver.paused)
            self.last_seen = now
            if kind != 5:
                self.receiver.last_event = now
        except (ValueError,OSError) as error:
            self.receiver.mouse.release()
            self.error = str(error)

    def lost(self, generation):
        if generation == self.generation:
            self.connected = False
            self.receiver.mouse.release()

    async def disconnect(self):
        self.generation += 1
        client, self.client = self.client, None
        self.connected = False
        self.receiver.mouse.release()
        if client is not None:
            try:
                await client.disconnect()
            except Exception:
                pass

    async def watchdog(self):
        if self.connected and time.monotonic()-self.last_seen > 5:
            self.error = 'Phone stopped sending Bluetooth heartbeats.'
            await self.disconnect()
