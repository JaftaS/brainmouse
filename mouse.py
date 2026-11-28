"""Real OS mouse adapter. Windows uses SendInput without an extra driver."""
import ctypes
import math
import sys


class Mouse:
    def __init__(self, dry_run=False):
        self.dry_run = dry_run
        self.held = set()
        self.events = 0
        self.rem_x = self.rem_y = 0.0
        if not dry_run and sys.platform != 'win32':
            raise RuntimeError('This receiver supports Windows 10/11. Use --dry-run for a UI demo elsewhere.')
        if not dry_run:
            from ctypes import wintypes as w
            class MI(ctypes.Structure):
                _fields_ = [('dx', w.LONG), ('dy', w.LONG), ('mouseData', w.DWORD),
                            ('dwFlags', w.DWORD), ('time', w.DWORD), ('dwExtraInfo', ctypes.c_size_t)]
            class KI(ctypes.Structure):
                _fields_ = [('wVk', w.WORD), ('wScan', w.WORD), ('dwFlags', w.DWORD),
                            ('time', w.DWORD), ('dwExtraInfo', ctypes.c_size_t)]
            class HI(ctypes.Structure):
                _fields_ = [('uMsg', w.DWORD), ('wParamL', w.WORD), ('wParamH', w.WORD)]
            class U(ctypes.Union):
                _fields_ = [('mi', MI), ('ki', KI), ('hi', HI)]
            class INPUT(ctypes.Structure):
                _anonymous_ = ('u',)
                _fields_ = [('type', w.DWORD), ('u', U)]
            self.MI, self.INPUT = MI, INPUT
            self.user32 = ctypes.WinDLL('user32', use_last_error=True)
            self.user32.SendInput.argtypes = [w.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
            self.user32.SendInput.restype = w.UINT

    def _send(self, flags, x=0, y=0, data=0):
        if not self.dry_run:
            event = self.INPUT(type=0, mi=self.MI(x, y, data & 0xffffffff, flags, 0, 0))
            if self.user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(event)) != 1:
                raise OSError('Windows rejected mouse input. Protected/admin windows may block it.')
        self.events += 1

    def move(self, x, y):
        self.rem_x += x
        self.rem_y += y
        ix, iy = math.trunc(self.rem_x), math.trunc(self.rem_y)
        self.rem_x -= ix
        self.rem_y -= iy
        if ix or iy:
            self._send(0x0001, ix, iy)

    def button(self, name, down):
        if down == (name in self.held):
            return
        self._send({'left': (0x0004, 0x0002), 'right': (0x0010, 0x0008)}[name][down])
        if down:
            self.held.add(name)
        else:
            self.held.discard(name)

    def release(self):
        for name in tuple(self.held):
            self.button(name, False)
        self.rem_x = self.rem_y = 0.0

    def scroll(self, amount):
        self._send(0x0800, data=round(amount))


def number(value, limit):
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
        raise ValueError('Expected a finite number')
    return max(-limit, min(limit, value))


def dispatch(mouse, packet):
    """Validate the entire packet before any side effect."""
    if not isinstance(packet, dict):
        raise ValueError('Expected an object')
    kind = packet.get('type')
    if kind == 'move':
        x, y = number(packet.get('dx'), 160), number(packet.get('dy'), 160)
        mouse.move(x, y)
    elif kind == 'button':
        name, down = packet.get('button'), packet.get('down')
        if name not in ('left', 'right') or not isinstance(down, bool):
            raise ValueError('Invalid button')
        mouse.button(name, down)
    elif kind == 'scroll':
        mouse.scroll(number(packet.get('dy'), 360))
    elif kind == 'release':
        mouse.release()
    else:
        raise ValueError('Unsupported event')
