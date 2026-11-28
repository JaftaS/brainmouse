import XCTest
@testable import BrainMouse

final class BrainMouseTests: XCTestCase {
    func testWirePacket() {
        XCTAssertEqual(Array(BLEProtocol.packet(.move, sequence: 65535, dx: -3, dy: 258, buttons: 1)),
            [1, 1, 255, 255, 253, 255, 2, 1, 1, 0])
        XCTAssertEqual(BLEProtocol.packet(.release, sequence: 0).count, 10)
    }
    func testFlatAndTranslatedFrames() {
        let w = 96, h = 72
        var seed: UInt32 = 837123
        var frame = [UInt8](repeating: 0, count: w * h)
        for i in frame.indices { seed = 1664525 &* seed &+ 1013904223; frame[i] = UInt8(truncatingIfNeeded: seed >> 24) }
        for (dx, dy) in [(0, 0), (3, -2), (-4, 5)] {
            var shifted = [UInt8](repeating: 0, count: w * h)
            for y in 0..<h { for x in 0..<w {
                let sx = x - dx, sy = y - dy
                if sx >= 0 && sx < w && sy >= 0 && sy < h { shifted[y * w + x] = frame[sy * w + sx] }
            } }
            let result = OpticalFlow.estimate(previous: frame, current: shifted)
            XCTAssertEqual(result.dx, dx); XCTAssertEqual(result.dy, dy); XCTAssertGreaterThan(result.confidence, 0.9)
        }
        let flat = [UInt8](repeating: 128, count: w * h)
        XCTAssertEqual(OpticalFlow.estimate(previous: flat, current: flat).confidence, 0)
    }
}
