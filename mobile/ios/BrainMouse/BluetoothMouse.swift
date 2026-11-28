import Foundation
import Combine
import CoreBluetooth

/// Foreground GATT peripheral. Windows subscribes after an encrypted PIN write.
final class BluetoothMouse: NSObject, ObservableObject, CBPeripheralManagerDelegate {
    @Published private(set) var status = "Tap Enable Bluetooth to start."
    @Published private(set) var pin = "------"
    @Published private(set) var connected = false
    @Published private(set) var enabled = false
    private var manager: CBPeripheralManager?
    private var events: CBMutableCharacteristic?
    private var authorized: UUID?
    private var subscriber: CBCentral?
    private var sequence: UInt16 = 0
    private var buttons: UInt8 = 0
    private var remainderX = 0.0, remainderY = 0.0, remainderWheel = 0.0
    private var timer: Timer?
    private var pinTime = Date(), authorizationTime = Date(), lastInput = Date()
    private var attemptTime = Date.distantPast, attempts = 0
    private struct Pending { let data: Data; let time: Date; let critical: Bool }
    private var queue: [Pending] = []
    private func rotatePIN() { pin = String(format: "%06d", Int.random(in: 0...999999)); pinTime = Date() }

    func start() {
        guard !enabled else { return }
        enabled = true; rotatePIN(); status = "Starting Bluetooth…"
        if manager == nil { manager = CBPeripheralManager(delegate: self, queue: .main) }
        else if manager?.state == .poweredOn { publish() }
        timer = Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { [weak self] _ in
            guard let self else { return }
            if !self.connected && Date().timeIntervalSince(self.pinTime) > 600 { self.rotatePIN() }
            if self.connected && Date().timeIntervalSince(self.authorizationTime) > 43200 {
                self.release(); self.connected = false; self.authorized = nil; self.subscriber = nil
                self.rotatePIN(); self.status = "Session expired. Reconnect from the computer."
            }
            if self.buttons != 0 && Date().timeIntervalSince(self.lastInput) > 2 { self.release() }
            self.enqueue(.heartbeat)
        }
    }
    func stop() {
        release(); flush(); timer?.invalidate(); timer = nil; enabled = false
        manager?.stopAdvertising(); manager?.removeAllServices()
        events = nil; authorized = nil; subscriber = nil; connected = false; queue.removeAll()
        status = "Bluetooth stopped. Tap Enable Bluetooth to reconnect."
    }
    func peripheralManagerDidUpdateState(_ peripheral: CBPeripheralManager) {
        guard enabled else { return }
        if peripheral.state == .poweredOn { publish() }
        else {
            connected = false; authorized = nil; subscriber = nil; buttons = 0; queue.removeAll(); events = nil
            switch peripheral.state {
            case .poweredOff: status = "Turn on Bluetooth in Settings."
            case .unauthorized: status = "Allow Bluetooth access in Settings → BrainMouse."
            case .unsupported: status = "Bluetooth LE peripheral mode is unavailable."
            default: status = "Waiting for Bluetooth…"
            }
        }
    }
    private func publish() {
        guard enabled, manager?.state == .poweredOn, events == nil else { return }
        let event = CBMutableCharacteristic(type: CBUUID(string: BLEProtocol.events),
            properties: [.notify, .notifyEncryptionRequired], value: nil, permissions: [])
        let auth = CBMutableCharacteristic(type: CBUUID(string: BLEProtocol.auth),
            properties: [.write], value: nil, permissions: [.writeEncryptionRequired])
        events = event
        let service = CBMutableService(type: CBUUID(string: BLEProtocol.service), primary: true)
        service.characteristics = [event, auth]; manager?.add(service)
    }
    func peripheralManager(_ peripheral: CBPeripheralManager, didAdd service: CBService, error: Error?) {
        guard enabled else { return }
        if let error { status = "Bluetooth service failed: \(error.localizedDescription)"; events = nil; return }
        peripheral.startAdvertising([CBAdvertisementDataLocalNameKey: "BrainMouse iPhone",
            CBAdvertisementDataServiceUUIDsKey: [CBUUID(string: BLEProtocol.service)]])
    }
    func peripheralManagerDidStartAdvertising(_ peripheral: CBPeripheralManager, error: Error?) {
        status = error.map { "Advertising failed: \($0.localizedDescription)" }
            ?? "Ready. Scan for this iPhone on your computer’s BrainMouse dashboard."
    }
    func peripheralManager(_ peripheral: CBPeripheralManager, didReceiveWrite requests: [CBATTRequest]) {
        for request in requests {
            guard enabled, request.characteristic.uuid == CBUUID(string: BLEProtocol.auth), request.offset == 0,
                  let value = request.value, value.count == 6 else {
                peripheral.respond(to: request, withResult: .invalidAttributeValueLength); continue
            }
            if Date().timeIntervalSince(attemptTime) > 60 { attemptTime = Date(); attempts = 0 }
            attempts += 1
            guard attempts <= 5, Date().timeIntervalSince(pinTime) <= 600,
                  String(data: value, encoding: .ascii) == pin,
                  authorized == nil || authorized == request.central.identifier else {
                peripheral.respond(to: request, withResult: .insufficientAuthorization); continue
            }
            authorized = request.central.identifier; authorizationTime = Date(); buttons = 0
            sequence = 0; queue.removeAll(); remainderX = 0; remainderY = 0; remainderWheel = 0
            peripheral.respond(to: request, withResult: .success)
            status = "Computer authenticated. Waiting for input subscription…"
        }
    }
    func peripheralManager(_ peripheral: CBPeripheralManager, central: CBCentral, didSubscribeTo characteristic: CBCharacteristic) {
        guard characteristic.uuid == CBUUID(string: BLEProtocol.events), central.identifier == authorized else { return }
        subscriber = central; connected = true; status = "Connected over encrypted Bluetooth."
        manager?.stopAdvertising(); release()
    }
    func peripheralManager(_ peripheral: CBPeripheralManager, central: CBCentral, didUnsubscribeFrom characteristic: CBCharacteristic) {
        guard central.identifier == authorized else { return }
        connected = false; authorized = nil; subscriber = nil; buttons = 0; queue.removeAll(); rotatePIN()
        status = "Computer disconnected. Scan again to reconnect."
        if enabled { peripheral.startAdvertising([CBAdvertisementDataLocalNameKey: "BrainMouse iPhone",
            CBAdvertisementDataServiceUUIDsKey: [CBUUID(string: BLEProtocol.service)]]) }
    }
    func peripheralManagerIsReady(toUpdateSubscribers peripheral: CBPeripheralManager) { flush() }

    private func enqueue(_ kind: BLEProtocol.Kind, dx: Int = 0, dy: Int = 0) {
        guard connected else { return }
        let packet = BLEProtocol.packet(kind, sequence: sequence, dx: dx, dy: dy, buttons: buttons)
        sequence &+= 1
        if queue.count >= 32 {
            buttons = 0; queue.removeAll()
            queue.append(Pending(data: BLEProtocol.packet(.release, sequence: sequence), time: Date(), critical: true)); sequence &+= 1
            status = "Bluetooth congested. Buttons released; slow down."
        } else { queue.append(Pending(data: packet, time: Date(), critical: kind == .buttons || kind == .release)) }
        flush()
    }
    private func flush() {
        guard connected, let manager, let events, let subscriber else { return }
        while let pending = queue.first {
            let age = Date().timeIntervalSince(pending.time)
            if age > 0.15 && !pending.critical { queue.removeFirst(); continue }
            if age > 1 {
                queue.removeAll(); buttons = 0
                queue.append(Pending(data: BLEProtocol.packet(.release, sequence: sequence), time: Date(), critical: true)); sequence &+= 1
                continue
            }
            guard pending.data.count <= subscriber.maximumUpdateValueLength else { connected = false; stop(); return }
            if !manager.updateValue(pending.data, for: events, onSubscribedCentrals: [subscriber]) { return }
            queue.removeFirst()
        }
    }
    func move(_ dx: Double, _ dy: Double) {
        guard connected, dx.isFinite, dy.isFinite else { return }
        remainderX += max(-160, min(160, dx)); remainderY += max(-160, min(160, dy))
        let x = Int(remainderX), y = Int(remainderY); remainderX -= Double(x); remainderY -= Double(y)
        if x != 0 || y != 0 { lastInput = Date(); enqueue(.move, dx: x, dy: y) }
    }
    func scroll(_ delta: Double) {
        guard connected, delta.isFinite else { return }
        remainderWheel += delta; let amount = Int(remainderWheel); remainderWheel -= Double(amount)
        if amount != 0 { lastInput = Date(); enqueue(.scroll, dy: max(-360, min(360, amount))) }
    }
    func button(_ bit: UInt8, down: Bool) {
        guard connected else { buttons = 0; return }
        buttons = down ? buttons | bit : buttons & ~bit; lastInput = Date(); enqueue(.buttons)
    }
    func click(_ bit: UInt8 = 1) {
        button(bit, down: true)
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.035) { [weak self] in self?.button(bit, down: false) }
    }
    func release() { buttons = 0; remainderX = 0; remainderY = 0; remainderWheel = 0; enqueue(.release) }
}
