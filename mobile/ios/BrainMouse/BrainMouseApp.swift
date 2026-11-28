import SwiftUI
import UIKit
import Foundation

@main
struct BrainMouseApp: App {
    var body: some Scene { WindowGroup { MouseScreen().preferredColorScheme(.dark) } }
}

struct MouseScreen: View {
    @StateObject private var bluetooth = BluetoothMouse()
    @StateObject private var camera = SurfaceCamera()
    @Environment(\.scenePhase) private var scenePhase
    @State private var speed = 1.5
    @State private var rotation = 0
    @State private var flipX = false
    @State private var flipY = false
    @State private var clutch = false
    @State private var smoothX = 0.0
    @State private var smoothY = 0.0
    private let lime = Color(red: 0.76, green: 0.97, blue: 0.42)
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                HStack { Text("BrainMouse").font(.largeTitle.weight(.semibold)).foregroundColor(lime)
                    Spacer(); Text("iPHONE / BLE").font(.caption.monospaced()).foregroundColor(.secondary) }
                Text(bluetooth.status).font(.subheadline).accessibilityIdentifier("connectionStatus")
                if !bluetooth.connected {
                    Text("PHONE PAIRING CODE").font(.caption).foregroundColor(.secondary)
                    Text(bluetooth.pin).font(.system(size: 38, weight: .medium, design: .monospaced)).foregroundColor(lime)
                    Text("On the Windows BrainMouse dashboard, choose Scan for iPhone, select this phone, and enter this code. Approve Bluetooth pairing on both devices.").font(.subheadline).foregroundColor(.secondary)
                }
                Button(bluetooth.enabled ? "Stop Bluetooth" : "Enable Bluetooth") {
                    if bluetooth.enabled { bluetooth.stop(); camera.stop(); clutch = false }
                    else { bluetooth.start() }
                }.buttonStyle(.borderedProminent).tint(lime).foregroundColor(.black)
                ZStack {
                    Touchpad(move: { bluetooth.move($0 * speed, $1 * speed) }, scroll: { bluetooth.scroll($0 * 5) }, click: { bluetooth.click($0 ? 2 : 1) })
                    VStack(spacing: 14) {
                        Image(systemName: "cursorarrow").font(.largeTitle).foregroundColor(lime)
                        Text("Make your move.").font(.title3)
                        Text("One finger points · two fingers scroll").font(.caption).foregroundColor(.secondary)
                    }.allowsHitTesting(false)
                }.frame(height: 240)
                HStack(spacing: 10) {
                    Button("Left click") { bluetooth.click(1) }.buttonStyle(.bordered).frame(maxWidth: .infinity)
                    HoldButton(title: "Hold Drag", down: { bluetooth.button(1, down: true) }, up: { bluetooth.button(1, down: false) }).frame(width: 110, height: 48)
                    Button("Right click") { bluetooth.click(2) }.buttonStyle(.bordered).frame(maxWidth: .infinity)
                }
                HStack { Text("Pointer speed"); Spacer(); Text(String(format: "%.1f×", speed)).foregroundColor(lime) }
                Slider(value: $speed, in: 0.5...4, step: 0.1).tint(lime)
                Divider()
                Text("Surface motion · experimental").font(.title3)
                Button(camera.running ? "Stop camera" : "Enable surface camera") {
                    clutch = false; smoothX = 0; smoothY = 0
                    if camera.running { camera.stop() } else { camera.start() }
                }.buttonStyle(.bordered)
                Text("\(camera.status) · \(Int(camera.confidence * 100))%").font(.subheadline).foregroundColor(lime)
                if camera.running {
                    HStack {
                        HoldButton(title: "Hold to move", down: { clutch = true; smoothX = 0; smoothY = 0 }, up: { clutch = false; smoothX = 0; smoothY = 0 }).frame(height: 48)
                        Button("Light") { camera.toggleLight() }.buttonStyle(.bordered)
                    }
                }
                Text("Keep the rear lens 5–15 cm above a textured surface. Hold to move, release to reposition. Camera frames stay on this phone.").font(.subheadline).foregroundColor(.secondary)
                Picker("Camera direction", selection: $rotation) { ForEach(0..<4) { Text("\($0 * 90)°").tag($0) } }.pickerStyle(.segmented)
                Toggle("Flip camera X", isOn: $flipX); Toggle("Flip camera Y", isOn: $flipY)
                Button("Release all buttons") { clutch = false; bluetooth.release() }.buttonStyle(.bordered)
                Text("Keep BrainMouse open. Switching apps stops control and the camera. iPhone uses the Windows receiver; Android has a separate native HID app.").font(.footnote).foregroundColor(.secondary)
            }.padding(22)
        }.background(Color(red: 0.067, green: 0.098, blue: 0.082)).tint(lime)
        .onAppear { UIApplication.shared.isIdleTimerDisabled = true; camera.motion = applyCameraMotion }
        .onChange(of: scenePhase) { phase in
            if phase != .active { clutch = false; bluetooth.release() }
            if phase == .background { camera.stop(); bluetooth.stop() }
            UIApplication.shared.isIdleTimerDisabled = phase == .active
        }
        .onDisappear { camera.stop(); bluetooth.stop(); UIApplication.shared.isIdleTimerDisabled = false }
    }
    private func applyCameraMotion(_ dx: Double, _ dy: Double) {
        guard clutch else { smoothX = 0; smoothY = 0; return }
        let angle = Double(rotation) * .pi / 2
        var x = dx * cos(angle) - dy * sin(angle), y = dx * sin(angle) + dy * cos(angle)
        if flipX { x = -x }; if flipY { y = -y }
        let alpha = hypot(x, y) > 3 ? 0.85 : 0.65
        smoothX = alpha * x + (1 - alpha) * smoothX; smoothY = alpha * y + (1 - alpha) * smoothY
        if dx == 0 && dy == 0 { smoothX = 0; smoothY = 0 }
        bluetooth.move(smoothX * speed * 3, smoothY * speed * 3)
    }
}
