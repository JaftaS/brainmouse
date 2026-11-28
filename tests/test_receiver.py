import asyncio
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aiohttp.test_utils import TestClient, TestServer
from cryptography import x509
from certificates import prepare
from mouse import Mouse, dispatch
from receiver import Receiver


class RecordingMouse(Mouse):
    def __init__(self):
        super().__init__(dry_run=True)
        self.record = []

    def _send(self, flags, x=0, y=0, data=0):
        self.record.append((flags, x, y, data))
        super()._send(flags, x, y, data)


class InputTests(unittest.TestCase):
    def test_fractional_motion_and_clamp(self):
        mouse = RecordingMouse()
        for _ in range(4):
            dispatch(mouse, {'type':'move', 'dx':.25, 'dy':-.25})
        self.assertEqual(mouse.record, [(1,1,-1,0)])
        dispatch(mouse, {'type':'move', 'dx':900, 'dy':-900})
        self.assertEqual(mouse.record[-1], (1,160,-160,0))

    def test_invalid_packet_never_injects(self):
        mouse = RecordingMouse()
        for packet in [None, [], {}, {'type':'move','dx':1,'dy':float('nan')},
            {'type':'move','dx':True,'dy':1}, {'type':'button','button':'middle','down':True},
            {'type':'button','button':'left','down':1}, {'type':'scroll','dy':'20'}]:
            with self.subTest(packet=packet), self.assertRaises(ValueError):
                dispatch(mouse, packet)
        self.assertEqual(mouse.record, [])

    def test_idempotent_buttons_and_release(self):
        mouse = RecordingMouse()
        mouse.button('left', True)
        mouse.button('left', True)
        mouse.button('right', True)
        mouse.release()
        mouse.release()
        self.assertEqual(len(mouse.record), 4)
        self.assertFalse(mouse.held)

    def test_certificate_ca_persists_and_ip_refreshes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cert, _ = prepare(root, ['127.0.0.1','192.168.1.10'])
            ca_first = (root / 'BrainMouse-CA.cer').read_bytes()
            leaf = x509.load_pem_x509_certificate(cert.read_bytes())
            ca = x509.load_der_x509_certificate(ca_first)
            leaf.verify_directly_issued_by(ca)
            self.assertIn('192.168.1.10', str(leaf.extensions.get_extension_for_class(x509.SubjectAlternativeName)))
            prepare(root, ['127.0.0.1','192.168.1.11'])
            self.assertEqual(ca_first, (root / 'BrainMouse-CA.cer').read_bytes())
            leaf = x509.load_pem_x509_certificate(cert.read_bytes())
            leaf.verify_directly_issued_by(ca)
            self.assertIn('192.168.1.11', str(leaf.extensions.get_extension_for_class(x509.SubjectAlternativeName)))


class ReceiverTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.mouse = RecordingMouse()
        self.receiver = Receiver(self.mouse, ['127.0.0.1'])
        self.client = TestClient(TestServer(self.receiver.app()))
        await self.client.start_server()
        self.origin = str(self.client.make_url('/')).rstrip('/')
        self.headers = {'Origin': self.origin}

    async def asyncTearDown(self):
        await self.client.close()

    async def pair(self):
        response = await self.client.post('/api/pair', json={'pin':self.receiver.pin}, headers=self.headers)
        self.assertEqual(response.status, 200)
        return (await response.json())['token']

    async def ws(self):
        token = await self.pair()
        ws = await self.client.ws_connect('/ws', headers=self.headers)
        await ws.send_json({'token':token})
        self.assertEqual((await ws.receive_json())['type'], 'ready')
        return ws

    async def barrier(self, ws):
        await ws.send_json({'type':'ping', 'at':42})
        self.assertEqual((await ws.receive_json())['type'], 'pong')

    async def test_pages_headers_and_qr(self):
        for path in ['/', '/receiver', '/assets/app.js', '/assets/style.css', '/assets/setup.html', '/qr.png']:
            response = await self.client.get(path)
            self.assertEqual(response.status, 200, path)
            self.assertEqual(response.headers['X-Frame-Options'], 'DENY')
            self.assertTrue(await response.read())

    async def test_origin_host_pin_and_expiry(self):
        response = await self.client.post('/api/pair', json={'pin':self.receiver.pin})
        self.assertEqual(response.status, 403)
        response = await self.client.get('/', headers={'Host':'evil.invalid'})
        self.assertEqual(response.status, 403)
        response = await self.client.post('/api/pair', json={'pin':'bad'}, headers=self.headers)
        self.assertEqual(response.status, 401)
        self.receiver.pin_until = 0
        response = await self.client.post('/api/pair', json={'pin':self.receiver.pin}, headers=self.headers)
        self.assertEqual(response.status, 401)
        await self.client.get('/api/status')  # Refreshes expired code.
        old = self.receiver.pin
        await self.pair()
        self.assertNotEqual(old, self.receiver.pin)

    async def test_pair_attempt_rate_limit(self):
        for _ in range(5):
            await self.client.post('/api/pair', json={'pin':'bad'}, headers=self.headers)
        response = await self.client.post('/api/pair', json={'pin':self.receiver.pin}, headers=self.headers)
        self.assertEqual(response.status, 429)

    async def test_unauthenticated_ws_cannot_inject(self):
        ws = await self.client.ws_connect('/ws', headers=self.headers)
        await ws.send_json({'type':'move','dx':100,'dy':100})
        await ws.receive()
        self.assertTrue(ws.closed)
        self.assertEqual(self.mouse.events, 0)

    async def test_real_protocol_motion_pause_and_disconnect_release(self):
        ws = await self.ws()
        await ws.send_json({'type':'move','dx':12,'dy':-8})
        await ws.send_json({'type':'button','button':'left','down':True})
        await self.barrier(ws)
        self.assertEqual(self.mouse.record[:2], [(1,12,-8,0),(2,0,0,0)])
        self.assertEqual(self.mouse.held, {'left'})
        response = await self.client.post('/api/pause', headers=self.headers)
        self.assertTrue((await response.json())['paused'])
        self.assertEqual((await ws.receive_json())['type'], 'state')
        self.assertFalse(self.mouse.held)
        before = self.mouse.events
        await ws.send_json({'type':'move','dx':99,'dy':99})
        await self.barrier(ws)
        self.assertEqual(self.mouse.events, before)
        await self.client.post('/api/pause', headers=self.headers)
        await ws.receive_json()
        await ws.send_json({'type':'button','button':'right','down':True})
        await self.barrier(ws)
        await ws.close()
        await asyncio.sleep(.05)
        self.assertFalse(self.mouse.held)
        self.assertIsNone(self.receiver.ws)

    async def test_invalid_json_releases_button(self):
        ws = await self.ws()
        await ws.send_json({'type':'button','button':'left','down':True})
        await ws.send_str('not json')
        self.assertEqual((await ws.receive_json())['type'], 'error')
        self.assertFalse(self.mouse.held)

    async def test_second_controller_and_expired_token_rejected(self):
        ws = await self.ws()
        other = await self.client.ws_connect('/ws', headers=self.headers)
        await other.send_json({'token':self.receiver.token})
        await other.receive()
        self.assertTrue(other.closed)
        self.assertIsNotNone(self.receiver.ws)
        self.assertFalse(ws.closed)
        await ws.close()
        await asyncio.sleep(.02)
        self.receiver.token_until = 0
        other = await self.client.ws_connect('/ws', headers=self.headers)
        await other.send_json({'token':self.receiver.token})
        await other.receive()
        self.assertTrue(other.closed)

    async def test_button_watchdog(self):
        ws = await self.ws()
        await ws.send_json({'type':'button','button':'left','down':True})
        await self.barrier(ws)
        self.receiver.last_event = time.monotonic() - 3
        await asyncio.sleep(.55)
        self.assertFalse(self.mouse.held)

    async def test_active_session_expiration(self):
        ws = await self.ws()
        self.receiver.token_until = 0
        await asyncio.sleep(.55)
        await ws.receive()
        self.assertTrue(ws.closed)
        self.assertFalse(self.mouse.held)

    async def test_bluetooth_dashboard_api_and_web_arbitration(self):
        from test_bluetooth import FakeScanner, FakeClient
        self.receiver.ble.scanner=FakeScanner
        self.receiver.ble.client_factory=FakeClient
        response=await self.client.post('/api/ble/scan')
        self.assertEqual(response.status,403)
        response=await self.client.post('/api/ble/scan',headers=self.headers)
        self.assertEqual((await response.json())['devices'][0]['id'],'phone')
        response=await self.client.post('/api/ble/connect',headers=self.headers,json={'id':'phone','pin':'123456'})
        self.assertEqual(response.status,200)
        response=await self.client.get('/api/status')
        self.assertTrue((await response.json())['bluetooth']['connected'])
        response=await self.client.post('/api/pair',headers=self.headers,json={'pin':self.receiver.pin})
        self.assertEqual(response.status,409)
        response=await self.client.post('/api/ble/disconnect',headers=self.headers)
        self.assertFalse((await response.json())['connected'])


if __name__ == '__main__':
    unittest.main()
