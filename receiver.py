import argparse
import asyncio
import collections
import io
import ipaddress
import json
from pathlib import Path
import secrets
import socket
import ssl
import sys
import time
import webbrowser

from aiohttp import web, WSMsgType
import qrcode
from certificates import prepare
from mouse import Mouse, dispatch
from bluetooth_receiver import BluetoothReceiver

BASE = Path(sys.executable if getattr(sys, 'frozen', False) else __file__).resolve().parent
WEB = Path(getattr(sys, '_MEIPASS', BASE)) / 'web'


def addresses():
    found = {'127.0.0.1'}
    try:
        found.update(a[4][0] for a in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET))
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(('8.8.8.8', 80))  # Route lookup only; sends no data.
            found.add(sock.getsockname()[0])
    except OSError:
        pass
    return sorted(found, key=lambda x: (x.startswith('127.'), x))


class Receiver:
    def __init__(self, mouse, ips, port=8764, tls_port=8765):
        self.mouse, self.ips, self.port, self.tls_port = mouse, ips, port, tls_port
        self.allowed_hosts = {'localhost', *ips}
        self.pin = ''
        self.pin_until = 0
        self.token = None
        self.token_until = 0
        self.ws = None
        self.paused = False
        self.last_event = 0
        self.last_seen = 0
        self.attempts = collections.defaultdict(collections.deque)
        self.ble = BluetoothReceiver(self)
        self.rotate_pin()

    def rotate_pin(self):
        self.pin = f'{secrets.randbelow(1000000):06}'
        self.pin_until = time.monotonic() + 600

    def local(self, request):
        try:
            return ipaddress.ip_address(request.remote).is_loopback
        except ValueError:
            return False

    def origin(self, request):
        return request.headers.get('Origin') == f'{request.scheme}://{request.host}'

    async def index(self, request):
        return web.FileResponse(WEB / 'index.html')

    async def android(self, request):
        apk = BASE / 'BrainMouse-Android.apk'
        if not apk.exists():
            raise web.HTTPNotFound(text='Place BrainMouse-Android.apk beside the receiver executable, or use the APK in the download.')
        return web.FileResponse(apk,headers={'Content-Type':'application/vnd.android.package-archive',
            'Content-Disposition':'attachment; filename="BrainMouse-Android.apk"'})

    async def dashboard(self, request):
        if not self.local(request):
            raise web.HTTPForbidden(text='Open the receiver dashboard on the computer itself.')
        return web.FileResponse(WEB / 'receiver.html')

    async def status(self, request):
        if not self.local(request):
            raise web.HTTPForbidden()
        if time.monotonic() > self.pin_until:
            self.rotate_pin()
        return web.json_response(dict(pin=self.pin, connected=self.ws is not None or self.ble.connected,
            paused=self.paused, dryRun=self.mouse.dry_run, events=self.mouse.events,
            bluetooth=dict(connected=self.ble.connected, busy=self.ble.busy,
                name=self.ble.name, error=self.ble.error),
            urls=[f'http://{ip}:{self.port}' for ip in self.ips if not ip.startswith('127.')],
            secureUrls=[f'https://{ip}:{self.tls_port}' for ip in self.ips if not ip.startswith('127.')]))

    async def pause(self, request):
        if not self.local(request) or not self.origin(request):
            raise web.HTTPForbidden()
        self.paused = not self.paused
        self.mouse.release()
        if self.ws is not None:
            await self.ws.send_json({'type': 'state', 'paused': self.paused})
        return web.json_response({'paused': self.paused})

    async def pair(self, request):
        if not self.origin(request):
            raise web.HTTPForbidden(text='Same-origin pairing required')
        if self.ble.connected or self.ble.busy:
            raise web.HTTPConflict(text='Disconnect the Bluetooth controller first.')
        now = time.monotonic()
        attempts = self.attempts[request.remote]
        while attempts and attempts[0] < now - 60:
            attempts.popleft()
        if len(attempts) >= 5:
            raise web.HTTPTooManyRequests(text='Too many attempts. Wait one minute.')
        attempts.append(now)
        try:
            data = await request.json()
            pin = data.get('pin', '')
        except (ValueError, AttributeError):
            raise web.HTTPBadRequest(text='Enter the six-digit pairing code.')
        if not isinstance(pin, str) or now > self.pin_until or not secrets.compare_digest(pin, self.pin):
            raise web.HTTPUnauthorized(text='Incorrect or expired code. Check the receiver.')
        if self.ws is not None:
            await self.ws.close(code=4001, message=b'Paired another controller')
        self.mouse.release()
        self.token = secrets.token_urlsafe(32)
        self.token_until = now + 12 * 3600
        self.rotate_pin()
        return web.json_response({'token': self.token})

    async def websocket(self, request):
        if not self.origin(request):
            raise web.HTTPForbidden()
        ws = web.WebSocketResponse(max_msg_size=2048, heartbeat=5)
        await ws.prepare(request)
        owner = False
        try:
            first = await ws.receive_json(timeout=5)
            token = first.get('token') if isinstance(first, dict) else None
            if (not isinstance(token, str) or self.token is None or time.monotonic() > self.token_until
                    or not secrets.compare_digest(token, self.token)):
                await ws.close(code=4003, message=b'Pair first')
                return ws
            if self.ws is not None or self.ble.connected or self.ble.busy:
                await ws.close(code=4009, message=b'Controller already connected')
                return ws
            self.ws = ws
            owner = True
            self.last_seen = time.monotonic()
            await ws.send_json({'type': 'ready', 'paused': self.paused, 'dryRun': self.mouse.dry_run})
            bucket, bucket_at = 240, time.monotonic()
            async for message in ws:
                if message.type != WSMsgType.TEXT:
                    break
                now = time.monotonic()
                self.last_seen = now
                bucket = min(240, bucket + (now - bucket_at) * 180)
                bucket_at = now
                if bucket < 1:
                    await ws.close(code=4008, message=b'Too many events')
                    break
                bucket -= 1
                try:
                    packet = json.loads(message.data)
                    if not isinstance(packet, dict):
                        raise ValueError('Expected an object')
                    if packet.get('type') == 'ping':
                        await ws.send_json({'type': 'pong', 'at': packet.get('at')})
                    elif not self.paused:
                        dispatch(self.mouse, packet)
                        self.last_event = now
                except (ValueError, TypeError, OSError) as error:
                    self.mouse.release()
                    await ws.send_json({'type': 'error', 'message': str(error)})
        except (asyncio.TimeoutError, ValueError, TypeError):
            await ws.close(code=4003, message=b'Authentication required')
        finally:
            if owner and self.ws is ws:
                self.ws = None
                self.mouse.release()
        return ws

    async def qr(self, request):
        if not self.local(request):
            raise web.HTTPForbidden()
        ip = next((ip for ip in self.ips if not ip.startswith('127.')), '127.0.0.1')
        secure = request.query.get('secure') == '1'
        url = f'{"https" if secure else "http"}://{ip}:{self.tls_port if secure else self.port}'
        image = qrcode.make(url)
        buffer = io.BytesIO()
        image.save(buffer, format='PNG')
        return web.Response(body=buffer.getvalue(), content_type='image/png')

    async def bluetooth(self, request):
        if not self.local(request) or not self.origin(request):
            raise web.HTTPForbidden()
        action = request.match_info['action']
        try:
            if action == 'scan':
                return web.json_response({'devices':await self.ble.scan()})
            if action == 'connect':
                data = await request.json()
                if not isinstance(data,dict):
                    raise ValueError('Expected a phone and pairing code.')
                await self.ble.connect(data.get('id'),data.get('pin'))
                return web.json_response({'connected':True})
            if action == 'disconnect':
                await self.ble.disconnect()
                return web.json_response({'connected':False})
            raise web.HTTPNotFound()
        except web.HTTPException:
            raise
        except Exception as error:
            raise web.HTTPBadRequest(text=str(error))

    async def certificate(self, request):
        return web.FileResponse(BASE / '.runtime' / 'BrainMouse-CA.cer',
            headers={'Content-Type': 'application/x-x509-ca-cert',
                     'Content-Disposition': 'attachment; filename="BrainMouse-CA.cer"'})

    async def watchdog(self):
        while True:
            await asyncio.sleep(0.5)
            await self.ble.watchdog()
            if self.mouse.held and time.monotonic() - self.last_event > 2:
                self.mouse.release()
            if self.ws is not None and time.monotonic() > self.token_until:
                await self.ws.close(code=4003, message=b'Session expired; pair again')
            if self.ws is not None and time.monotonic() - self.last_seen > 8:
                await self.ws.close(code=4000, message=b'Connection timed out')

    def app(self):
        @web.middleware
        async def guard(request, handler):
            try:
                host = request.url.host
            except ValueError:
                raise web.HTTPBadRequest()
            if host not in self.allowed_hosts:
                raise web.HTTPForbidden(text='Unknown receiver address')
            response = await handler(request)
            response.headers.update({'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff',
                'Referrer-Policy': 'no-referrer', 'X-Frame-Options': 'DENY',
                'Content-Security-Policy': "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; media-src 'self' blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"})
            return response
        app = web.Application(middlewares=[guard], client_max_size=2048)
        app.add_routes([web.get('/', self.index), web.get('/android.apk', self.android), web.get('/receiver', self.dashboard),
            web.get('/api/status', self.status), web.post('/api/pause', self.pause),
            web.post('/api/pair', self.pair), web.get('/ws', self.websocket),
            web.post('/api/ble/{action}', self.bluetooth),
            web.get('/qr.png', self.qr), web.get('/certificate', self.certificate)])
        app.router.add_static('/assets', WEB, show_index=False)
        async def background(app):
            task = asyncio.create_task(self.watchdog())
            yield
            task.cancel()
            await self.ble.disconnect()
            if self.ws is not None:
                await self.ws.close(code=1001, message=b'Receiver shutting down')
            self.mouse.release()
            try:
                await task
            except asyncio.CancelledError:
                pass
        app.cleanup_ctx.append(background)
        return app


async def main(args):
    ips = addresses()
    receiver = Receiver(Mouse(args.dry_run), ips, args.port, args.tls_port)
    cert, key = prepare(BASE / '.runtime', ips)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(cert, key)
    runner = web.AppRunner(receiver.app(), shutdown_timeout=2)
    await runner.setup()
    try:
        await web.TCPSite(runner, '0.0.0.0', args.port).start()
        await web.TCPSite(runner, '0.0.0.0', args.tls_port, ssl_context=context).start()
        print(f'\nBrainMouse {"DEMO (no OS input)" if args.dry_run else "WINDOWS RECEIVER"}', flush=True)
        print(f'Receiver dashboard: http://localhost:{args.port}/receiver', flush=True)
        print(f'Phone addresses: {", ".join(f"http://{ip}:{args.port}" for ip in ips if not ip.startswith("127."))}', flush=True)
        print(f'Pairing code: {receiver.pin} (refreshes on the dashboard). Ctrl+C stops the receiver.', flush=True)
        if (args.open or getattr(sys, 'frozen', False)) and not args.no_open:
            webbrowser.open(f'http://localhost:{args.port}/receiver')
        await asyncio.Event().wait()
    finally:
        await runner.cleanup()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='BrainMouse local Windows receiver')
    parser.add_argument('--port', type=int, default=8764)
    parser.add_argument('--tls-port', type=int, default=8765)
    parser.add_argument('--dry-run', action='store_true', help='Demonstrate without moving the real cursor')
    parser.add_argument('--open', action='store_true', help='Open the receiver dashboard')
    parser.add_argument('--no-open', action='store_true', help='Do not open a browser automatically')
    try:
        asyncio.run(main(parser.parse_args()))
    except KeyboardInterrupt:
        pass
