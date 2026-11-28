import Foundation

enum BLEProtocol {
    static let service = "9E2A0001-3C1A-4B2A-A0E5-8C3107B31F10"
    static let events = "9E2A0002-3C1A-4B2A-A0E5-8C3107B31F10"
    static let auth = "9E2A0003-3C1A-4B2A-A0E5-8C3107B31F10"
    enum Kind: UInt8 { case move = 1, buttons = 2, scroll = 3, release = 4, heartbeat = 5 }
    static func packet(_ kind: Kind, sequence: UInt16, dx: Int = 0, dy: Int = 0, buttons: UInt8 = 0) -> Data {
        let x = UInt16(bitPattern: Int16(clamping: dx)), y = UInt16(bitPattern: Int16(clamping: dy))
        return Data([1, kind.rawValue, UInt8(truncatingIfNeeded: sequence), UInt8(truncatingIfNeeded: sequence >> 8),
                     UInt8(truncatingIfNeeded: x), UInt8(truncatingIfNeeded: x >> 8),
                     UInt8(truncatingIfNeeded: y), UInt8(truncatingIfNeeded: y >> 8), buttons & 3, 0])
    }
}
