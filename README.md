# BrainMouse

**Turn any phone into a mouse.**

[![Verify BrainMouse](https://github.com/JaftaS/brainmouse/actions/workflows/ci.yml/badge.svg)](https://github.com/JaftaS/brainmouse/actions/workflows/ci.yml)

BrainMouse is an open-source phone mouse project with a Wi-Fi browser touchpad, a native Android Bluetooth HID app, and a native iPhone Bluetooth app with a Windows receiver. Use your finger on the phone screen, or try moving the whole phone above a surface with camera tracking.

**Prototype v0.2.0:** Android test APK and Windows receiver builds are available. The iPhone implementation is supplied as an Xcode project. Physical-phone Bluetooth pairing, camera accuracy, and host compatibility still need device testing. The tagline describes the project's goal; the current supported paths are listed below.

[Download the prototype](https://github.com/JaftaS/brainmouse/releases/tag/v0.2.0) · [Bluetooth setup](mobile/BLUETOOTH-SETUP.txt) · [Verification report](TEST-REPORT.txt) · [Contribute](CONTRIBUTING.md)

## Connection options

| Phone mode | Computer connection | Requirements |
| --- | --- | --- |
| Android native Bluetooth | Standard Bluetooth HID mouse reports | Android 9+ phone with HID Device profile support; compatible Bluetooth mouse host. Windows receiver is unnecessary. |
| iPhone native Bluetooth | Custom encrypted BLE service to BrainMouse receiver | iOS 16+, Windows 10/11 with Bluetooth LE; Mac/Xcode and your signing team to build/install the phone app. |
| Phone browser over Wi-Fi | HTTP/HTTPS WebSocket to BrainMouse receiver | Reachable local network or hotspot; Windows 10/11 receiver. Browser camera access needs trusted HTTPS. |

Android and iPhone native apps stay in the foreground during control. The Windows receiver currently supplies actual OS cursor control only on Windows; `--dry-run` demonstrates the receiver elsewhere.

## Features

- One-finger pointer movement and tap-to-click.
- Two-finger scrolling and right-click gestures.
- Visible left/right buttons and a hold-to-drag control.
- Adjustable pointer speed.
- Experimental rear-camera surface tracking, confidence gating, smoothing, axis rotation/inversion, and optional torch.
- Pairing, receiver pause/resume, button-release watchdogs, and connection cleanup.
- Local processing: camera frames stay on the phone; cursor movement and button events travel to the computer.

The tracking “brain” uses computer-vision block matching and filtering. No trained AI model is included. A camera usually cannot focus with the phone lying flat on a desk; hold its rear lens above a textured surface and use the hold-to-move control.

## Quick start: Wi-Fi

1. Download and extract the [prototype release](https://github.com/JaftaS/brainmouse/releases/tag/v0.2.0).
2. On Windows, run `BrainMouse.exe` and keep its console open.
3. Connect the phone and computer to the same Wi-Fi or hotspot.
4. Scan the dashboard QR code or open the displayed phone address.
5. Enter the pairing code shown on the computer and use the touchpad.

The receiver dashboard is at `http://localhost:8764/receiver`. Default TCP ports are **8764** for HTTP and **8765** for HTTPS. Allow the receiver on your private network if Windows Firewall requests it. Use a network you trust: HTTP traffic is unencrypted. Do not expose receiver ports to the public internet.

To run from source, install Python 3.11+ and use:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python receiver.py --open
```

`START.cmd` performs these setup steps. Add `--dry-run` to validate control without moving the real cursor. Press Ctrl+C in the receiver console to stop.

## Android Bluetooth

1. Install `BrainMouse-Android.apk` from the release on an Android 9+ phone. This is a debug-signed test APK.
2. Open BrainMouse, grant Nearby devices permission, and tap **Pair with computer**.
3. Add the phone from the computer's Bluetooth settings and approve pairing on both devices.
4. Return to BrainMouse, **Refresh computers**, choose the paired computer, and **Connect selected**.

Keep the app open. Some manufacturers disable the HID Device profile; the app reports registration failure. Stop Android control from the phone app or computer Bluetooth settings. The Windows receiver's Pause button applies to its Wi-Fi/iPhone sessions.

Build with JDK 17 and Android SDK 35/build tools 35.0.0:

```sh
cd mobile/android
./gradlew assembleDebug lintDebug
```

On Windows use `gradlew.bat`. The wrapper pins Gradle 8.11.1 with a distribution checksum; the Android Gradle plugin is 8.9.2. The APK is created at `app/build/outputs/apk/debug/app-debug.apk`.

## iPhone Bluetooth

1. On a Mac, open [`mobile/ios/BrainMouse.xcodeproj`](mobile/ios/BrainMouse.xcodeproj).
2. Select the BrainMouse target and your signing team. Choose your own bundle ID if needed, select a connected iPhone, and Run.
3. On the phone, tap **Enable Bluetooth** and grant access.
4. Run the updated Windows receiver. On its dashboard, choose **Scan for iPhone** and select the phone.
5. Enter the six-digit code **displayed on the iPhone**, click **Connect Bluetooth**, and approve system pairing on both devices.

This uses a custom BLE service and a companion receiver. It does not emulate a system HID mouse on iPhone. No signed IPA or TestFlight build is provided. See [Mac build instructions](mobile/ios/BUILD-ON-MAC.txt).

## Camera setup

Both native apps access their cameras directly. Enable the surface camera, allow access, hold the lens above a textured surface, and hold **Hold to move** while sliding the phone. Release to reposition. Adjust rotation and axis flips until the direction matches your phone.

For browser camera mode, follow the local HTTPS/CA installation instructions in the running app's **Setup & how it works** page, or see [the detailed guide](README.txt). Each receiver generates its own local certificate authority in `.runtime/`. Install only your own receiver's certificate, keep its private keys private, and remove the phone's CA trust when finished.

## Development and verification

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
node tests/test_flow.mjs
```

The Python suite includes fake BLE peers to test protocol and transport behavior. These tests do not establish physical-radio interoperability.

Native Java optical checks, with JDK 17:

```sh
mkdir -p build/java-tests
javac -d build/java-tests mobile/android/app/src/main/java/com/brainmouse/app/OpticalFlow.java mobile/android/OpticalFlowCheck.java
java -cp build/java-tests OpticalFlowCheck
```

On a Mac, build and run the iOS simulator unit tests:

```sh
bash mobile/ios/build-and-test.sh
```

GitHub Actions runs Python/JavaScript/Java checks, the Android build and lint checks, and the iOS simulator build/tests. Check the current run before relying on a platform build. Simulators do not replace real-phone Bluetooth/camera testing.

Windows executable build:

```powershell
python -m pip install -r requirements.txt pyinstaller==6.22.3
python -m PyInstaller --onefile --name BrainMouse --add-data "web;web" --collect-submodules bleak --collect-submodules winrt receiver.py
```

Place the Android APK beside the receiver executable as `BrainMouse-Android.apk` to enable its dashboard download link.

## Project layout

| Path | Purpose |
| --- | --- |
| `receiver.py`, `mouse.py` | Local receiver, authentication, and Windows input |
| `bluetooth_receiver.py`, `ble_protocol.py` | Windows BLE central and packet validation |
| `certificates.py` | Installation-specific local HTTPS certificates |
| `web/` | Wi-Fi phone controller and computer dashboard |
| `mobile/android/` | Native Java/Camera2/Bluetooth HID Android app |
| `mobile/ios/` | SwiftUI/CoreBluetooth/AVFoundation iPhone app and Xcode project |
| `tests/` | Receiver, BLE protocol, and browser optical algorithm checks |
| `mobile/BLE-PROTOCOL.txt` | Custom iPhone-to-Windows BLE protocol |

## License

BrainMouse's original code is available under the [MIT License](LICENSE). Third-party components retain their own licenses; see [third-party notices](THIRD_PARTY_LICENSES.txt). Binary downloads are distributed in GitHub Releases; generated keys, signing credentials, and build caches are excluded from source control.
