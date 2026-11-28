import Foundation

enum OpticalFlow {
    struct Result { let dx: Int; let dy: Int; let confidence: Double; let reason: String }
    static func estimate(previous: [UInt8]?, current: [UInt8], width: Int = 96, height: Int = 72) -> Result {
        guard let previous, previous.count == current.count, current.count == width * height else {
            return Result(dx: 0, dy: 0, confidence: 0, reason: "Collecting frames")
        }
        var sum = 0.0, squared = 0.0, count = 0
        for y in stride(from: 12, to: height - 12, by: 3) {
            for x in stride(from: 12, to: width - 12, by: 3) {
                let value = Double(previous[y * width + x]); sum += value; squared += value * value; count += 1
            }
        }
        guard count > 0, squared / Double(count) - pow(sum / Double(count), 2) >= 90 else {
            return Result(dx: 0, dy: 0, confidence: 0, reason: "Find a textured surface")
        }
        var best = Double.greatestFiniteMagnitude, bx = 0, by = 0
        var candidates: [(Int, Int, Double)] = []
        for dy in -7...7 {
            for dx in -7...7 {
                var error = 0.0
                for y in stride(from: 12, to: height - 12, by: 3) {
                    for x in stride(from: 12, to: width - 12, by: 3) {
                        error += Double(abs(Int(previous[y * width + x]) - Int(current[(y + dy) * width + x + dx])))
                    }
                }
                error /= Double(count); candidates.append((dx, dy, error))
                if error < best { best = error; bx = dx; by = dy }
            }
        }
        guard abs(bx) < 7, abs(by) < 7 else { return Result(dx: 0, dy: 0, confidence: 0, reason: "Move more slowly") }
        let other = candidates.filter { abs($0.0 - bx) > 1 || abs($0.1 - by) > 1 }.map { $0.2 }.min() ?? best
        let confidence = max(0, min(1, (other - best) / max(1, other) * 2.5)) * max(0, 1 - best / 40)
        return confidence < 0.22 ? Result(dx: 0, dy: 0, confidence: confidence, reason: "Tracking weak · reposition")
            : Result(dx: bx, dy: by, confidence: confidence, reason: "Surface locked")
    }
}
