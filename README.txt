BRAINMOUSE 0.2 — WI-FI + NATIVE BLUETOOTH
====================================

NATIVE BLUETOOTH — NEW IN 0.2

Android: install BrainMouse-Android.apk on an Android 9+ phone. It acts as
a standard Bluetooth HID mouse and pairs directly with your computer.
This is a compiled, debug-signed test APK. Keep the app in the foreground.

iPhone: mobile/ios/BrainMouse.xcodeproj contains the native iOS 16+ app.
Build/sign it with Xcode on a Mac; no signed IPA is included. The app sends
encrypted custom BLE notifications to the updated Windows receiver.
The receiver dashboard now has Scan / Connect / Disconnect iPhone controls.

Both native apps include touchpads, buttons, scrolling, dragging, direct
camera surface tracking, torch controls, and camera-axis calibration.
See mobile/BLUETOOTH-SETUP.txt for pairing and build instructions.
Native camera mode needs no browser certificate. The iOS simulator build
and unit tests pass in GitHub Actions. Real phone testing and iOS device
signing/installation are still outstanding.

START HERE FOR WI-FI (WINDOWS 10/11, 64-BIT)

1. Extract the entire download into a folder you own.
2. Double-click BrainMouse.exe. No Python installation is needed for the EXE.
3. Keep its console open. Your receiver dashboard opens in your browser.
4. Connect your phone and computer to the same Wi-Fi or phone hotspot.
5. Scan the dashboard QR code, or type the displayed address on your phone.
6. Enter the six-digit code from your computer. Slide your finger to move!

If Windows Firewall asks, allow the receiver on your private network.
Default TCP ports: 8764 (HTTP touchpad), 8765 (HTTPS touchpad + camera).
No firewall rules, trusted certificates, or system settings are changed by
this app. Any firewall/certificate setup is performed by you.

CONTROLS

One finger: move. Tap: left click. Two-finger tap: right click.
Two-finger slide: vertical scroll. Visible Left / Right buttons also work.
Hold Drag with one finger, then slide another finger on the touchpad.
Settings gear: pointer speed and camera direction calibration.
Computer dashboard: Pause / Resume. Console: Ctrl+C to shut down.
Phone Disconnect button: stop controlling this computer.

CAMERA SURFACE MODE — EXPERIMENTAL

Open 'Setup & how it works' in the app for complete certificate instructions.
The phone browser needs a trusted HTTPS origin to access its camera.
Install only this receiver's BrainMouse-CA.cer on your phone, trust it as
described in setup, then open the HTTPS phone address on the dashboard.
Pair again on HTTPS (HTTP/HTTPS have separate browser sessions).

Select Surface motion, Enable camera, and allow camera access.
Hold the rear camera above a textured surface, typically 5–15 cm, adjusted
to your camera's focusing distance. Hold 'Hold to move' while moving the
phone. Release it to lift/reposition. Use the optional Light button when
supported, and rotate/flip camera axes in settings if needed.

The camera cannot normally focus when the phone is flat on a desk.
This version is a camera-tracking prototype, not a replacement for the
dedicated optics in a conventional mouse. It needs physical phone testing.
The light illuminates the surface; a light sensor alone does not measure
two-dimensional translation.

WHAT THE 'BRAIN' DOES

Sparse optical block matching estimates the motion of surface texture.
Texture, match ambiguity, and matching error determine tracking confidence.
Weak or too-fast tracking suppresses movement. Adaptive smoothing reduces
small-motion jitter. Only cursor deltas leave the phone, not camera frames.
These are computer-vision algorithms; no trained AI model is included.

CONNECTION SUPPORT

Implemented: Wi-Fi, phone hotspot, or another reachable IP network.
Native Bluetooth: Android HID app plus iPhone custom BLE app/Windows receiver.
Actual pairing on physical phones has not been verified in this environment.
Wi-Fi browser mode remains available independently of the native apps.
The actual OS receiver is Windows only. Other systems can use --dry-run.
Remote networks need an existing trusted private network path; there is no
cloud relay, port-forwarding setup, or bundled remote-access integration.

SECURITY & PRIVACY

Use HTTP mode only on a network you trust: its traffic is unencrypted.
Trusted HTTPS encrypts the WebSocket and pairing traffic.
Do not expose receiver ports to the public internet.
Pair codes expire in 10 minutes, rotate after use, and allow 5 attempts/min/IP.
Only one controller WebSocket is active. Sessions last at most 12 hours.
Phone app switching/tab hiding stops camera capture and closes control.
Disconnects release buttons. With no movement/button event for 2 seconds,
held buttons release automatically. Windows protected/admin windows can
reject input from an ordinary receiver process.

The receiver creates a local CA and private keys in .runtime next to the EXE.
Keep that folder private; never share or commit it. The download archive
contains no generated certificates, private keys, or paired-device tokens.
Remove the BrainMouse CA from your phone when finished.
Restart the receiver if your computer IP changes; the server certificate
refreshes and the existing CA stays the same.

TROUBLESHOOTING

- Check both devices are on the same network and the IP is correct.
- Guest Wi-Fi/client isolation, a VPN, or a firewall may block the phone.
- Scan the QR for the Wi-Fi adapter; the dashboard lists all detected IPv4s.
- Camera needs the HTTPS address and full CA trust, not just a warning bypass.
- Smooth, dark, shiny, blurry, or repeating surfaces can fail tracking.
- Keep awake requires browser support and a secure context.
- An occupied port prevents startup. Stop the other receiver first or run:
  BrainMouse.exe --port 8874 --tls-port 8875
  (Use those printed addresses; setup's localhost shortcut uses default ports.)

RUN FROM SOURCE

Install Python 3.11+ and double-click START.cmd, or in this folder run:
  python -m venv .venv
  .venv\Scripts\python -m pip install -r requirements.txt
  .venv\Scripts\python receiver.py --open

DEVELOPMENT CHECKS

  .venv\Scripts\python -m unittest discover -s tests -v
  node tests/test_flow.mjs

Source files: receiver.py (network/auth), mouse.py (Windows input),
certificates.py (local TLS), web/app.js (phone interactions),
web/flow.mjs (surface motion), and web/receiver-ui.js (computer dashboard).

To rebuild the Windows EXE with PyInstaller 6.22.3:
  python -m pip install -r requirements.txt pyinstaller==6.22.3
  python -m PyInstaller --onefile --name BrainMouse --add-data "web;web" --collect-submodules bleak --collect-submodules winrt receiver.py

REFERENCE DOCUMENTATION

Browser camera secure-context requirements:
https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia
Windows input injection:
https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput

This is a tested local prototype, not a signed commercial installer.
