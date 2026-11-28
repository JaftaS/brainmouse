import SwiftUI
import UIKit

struct Touchpad: UIViewRepresentable {
    let move: (Double, Double) -> Void
    let scroll: (Double) -> Void
    let click: (Bool) -> Void
    func makeUIView(context: Context) -> PadView { PadView(move: move, scroll: scroll, click: click) }
    func updateUIView(_ view: PadView, context: Context) { view.move = move; view.scroll = scroll; view.click = click }
    final class PadView: UIView {
        var move: (Double, Double) -> Void, scroll: (Double) -> Void, click: (Bool) -> Void
        private var points: [ObjectIdentifier: CGPoint] = [:]
        private let ownershipPan = UIPanGestureRecognizer(target: nil, action: nil)
        private var last = CGPoint.zero, started = 0.0, distance = 0.0, maxPointers = 0
        init(move: @escaping (Double, Double) -> Void, scroll: @escaping (Double) -> Void, click: @escaping (Bool) -> Void) {
            self.move = move; self.scroll = scroll; self.click = click
            super.init(frame: .zero); isMultipleTouchEnabled = true
            backgroundColor = UIColor(red: 0.13, green: 0.19, blue: 0.125, alpha: 1)
            layer.cornerRadius = 16; layer.borderWidth = 1
            layer.borderColor = UIColor(red: 0.3, green: 0.4, blue: 0.27, alpha: 1).cgColor
            accessibilityLabel = "Mouse touchpad. One finger points, two fingers scroll, tap to click."
            isAccessibilityElement = true; accessibilityTraits = [.allowsDirectInteraction]
            // Claim pad drags before the enclosing SwiftUI ScrollView scrolls.
            // Raw touches still perform motion; this recognizer only owns the gesture.
            ownershipPan.minimumNumberOfTouches = 1; ownershipPan.maximumNumberOfTouches = 2
            ownershipPan.cancelsTouchesInView = false; addGestureRecognizer(ownershipPan)
        }
        required init?(coder: NSCoder) { fatalError("init(coder:) is not supported") }
        override func didMoveToWindow() {
            super.didMoveToWindow()
            var parent = superview
            while let view = parent {
                if let scrollView = view as? UIScrollView {
                    scrollView.delaysContentTouches = false
                    scrollView.panGestureRecognizer.require(toFail: ownershipPan)
                    break
                }
                parent = view.superview
            }
        }
        private func center() -> CGPoint {
            guard !points.isEmpty else { return .zero }
            let n = CGFloat(points.count)
            return CGPoint(x: points.values.reduce(0) { $0 + $1.x } / n, y: points.values.reduce(0) { $0 + $1.y } / n)
        }
        override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent?) {
            if points.isEmpty { started = event?.timestamp ?? touches.first?.timestamp ?? 0; distance = 0; maxPointers = 0 }
            for touch in touches { points[ObjectIdentifier(touch)] = touch.location(in: self) }
            maxPointers = max(maxPointers, points.count); last = center()
        }
        override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent?) {
            for touch in touches { points[ObjectIdentifier(touch)] = touch.location(in: self) }
            let next = center(), dx = Double(next.x - last.x), dy = Double(next.y - last.y)
            distance += hypot(dx, dy); last = next
            if points.count == 2 { scroll(dy) }
            else if points.count == 1 && maxPointers == 1 { move(dx, dy) }
        }
        override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent?) {
            for touch in touches { points.removeValue(forKey: ObjectIdentifier(touch)) }
            if points.isEmpty {
                let ended = event?.timestamp ?? touches.first?.timestamp ?? started
                if ended - started < 0.26 && distance < 9 && maxPointers <= 2 { click(maxPointers == 2) }
            } else { last = center() }
        }
        override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent?) { points.removeAll(); maxPointers = 0 }
    }
}

struct HoldButton: UIViewRepresentable {
    let title: String
    let down: () -> Void
    let up: () -> Void
    func makeCoordinator() -> Coordinator { Coordinator(down: down, up: up) }
    func makeUIView(context: Context) -> UIButton {
        let button = UIButton(type: .system)
        button.setTitle(title, for: .normal); button.titleLabel?.font = .systemFont(ofSize: 16, weight: .medium)
        button.backgroundColor = UIColor(red: 0.17, green: 0.23, blue: 0.17, alpha: 1)
        button.tintColor = UIColor(red: 0.76, green: 0.97, blue: 0.42, alpha: 1); button.layer.cornerRadius = 10
        button.addTarget(context.coordinator, action: #selector(Coordinator.press), for: .touchDown)
        button.addTarget(context.coordinator, action: #selector(Coordinator.liftFinger), for: [.touchUpInside, .touchUpOutside, .touchCancel])
        return button
    }
    func updateUIView(_ view: UIButton, context: Context) { context.coordinator.down = down; context.coordinator.up = up }
    final class Coordinator: NSObject {
        var down: () -> Void, up: () -> Void
        init(down: @escaping () -> Void, up: @escaping () -> Void) { self.down = down; self.up = up }
        @objc func press() { down() }
        @objc func liftFinger() { up() }
    }
}
