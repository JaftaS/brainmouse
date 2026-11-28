"""BrainMouse BLE v1: one 10-byte notification fits the minimum ATT MTU."""
import struct

SERVICE = '9e2a0001-3c1a-4b2a-a0e5-8c3107b31f10'
EVENTS = '9e2a0002-3c1a-4b2a-a0e5-8c3107b31f10'
AUTH = '9e2a0003-3c1a-4b2a-a0e5-8c3107b31f10'
PACKET = struct.Struct('<BBHhhBB')


class Decoder:
    def __init__(self):
        self.sequence = None

    def decode(self, data):
        if len(data) != PACKET.size:
            raise ValueError('BLE packet must contain 10 bytes')
        version, kind, sequence, dx, dy, buttons, reserved = PACKET.unpack(data)
        if version != 1 or kind not in range(1, 6) or buttons & ~3 or reserved:
            raise ValueError('Invalid BLE packet')
        if kind in (2, 4, 5) and (dx or dy):
            raise ValueError('Unexpected movement payload')
        if kind == 3 and dx:
            raise ValueError('Unexpected horizontal scroll')
        if kind == 4 and buttons:
            raise ValueError('Release must clear all buttons')
        if self.sequence is not None and not 0 < (sequence-self.sequence) % 65536 < 32768:
            raise ValueError('Duplicate or out-of-order BLE packet')
        self.sequence = sequence
        return kind, max(-160, min(160, dx)), max(-360 if kind == 3 else -160,
            min(360 if kind == 3 else 160, dy)), buttons

    def apply(self, mouse, data, paused=False):
        kind, dx, dy, buttons = self.decode(data)
        if paused:
            mouse.release()
            return kind
        if kind == 4:
            mouse.release()
        else:
            for bit, name in [(1,'left'),(2,'right')]:
                down = bool(buttons & bit)
                # Heartbeats can clear a missed release, but never start a press.
                if kind != 5 or not down:
                    mouse.button(name, down)
            if kind == 1:
                mouse.move(dx,dy)
            elif kind == 3:
                mouse.scroll(dy)
        return kind
