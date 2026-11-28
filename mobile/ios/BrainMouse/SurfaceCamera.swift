import Foundation
import Combine
import AVFoundation
import CoreVideo

final class SurfaceCamera: NSObject, ObservableObject, AVCaptureVideoDataOutputSampleBufferDelegate {
    @Published private(set) var running = false
    @Published private(set) var status = "Camera is off"
    @Published private(set) var confidence = 0.0
    var motion: ((Double, Double) -> Void)?
    private let queue = DispatchQueue(label: "BrainMouse.camera", qos: .userInitiated)
    private var session: AVCaptureSession?
    private var device: AVCaptureDevice?
    private var previous: [UInt8]?
    private var lastFrame = 0.0
    private var generation = 0
    private var captureGeneration = 0

    func start() {
        generation += 1; let expected = generation
        AVCaptureDevice.requestAccess(for: .video) { [weak self] allowed in
            DispatchQueue.main.async {
                guard let self, expected == self.generation else { return }
                guard allowed else { self.status = "Allow camera access in Settings → BrainMouse."; return }
                self.running = true; self.status = "Starting rear camera…"
                self.queue.async { [weak self] in self?.configure(expected) }
            }
        }
    }
    private func configure(_ expected: Int) {
        captureGeneration = expected
        do {
            let session = AVCaptureSession(); session.beginConfiguration(); session.sessionPreset = .vga640x480
            guard let device = AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: .back) else {
                throw NSError(domain: "BrainMouse", code: 1, userInfo: [NSLocalizedDescriptionKey: "No rear camera found"])
            }
            let input = try AVCaptureDeviceInput(device: device)
            guard session.canAddInput(input) else { throw NSError(domain: "BrainMouse", code: 2) }
            session.addInput(input)
            let output = AVCaptureVideoDataOutput(); output.alwaysDiscardsLateVideoFrames = true
            output.videoSettings = [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_420YpCbCr8BiPlanarFullRange]
            output.setSampleBufferDelegate(self, queue: queue)
            guard session.canAddOutput(output) else { throw NSError(domain: "BrainMouse", code: 3) }
            session.addOutput(output); session.commitConfiguration()
            self.session = session; self.device = device; previous = nil; lastFrame = 0
            session.startRunning()
            DispatchQueue.main.async { [weak self] in
                guard let self, expected == self.generation else { return }
                self.status = "Camera ready · hold to move"
            }
        } catch {
            DispatchQueue.main.async { [weak self] in
                guard let self, expected == self.generation else { return }
                self.running = false; self.status = "Camera unavailable: \(error.localizedDescription)"
            }
        }
    }
    func stop() {
        generation += 1; running = false; status = "Camera is off"; confidence = 0
        queue.async { [weak self] in
            guard let self else { return }
            if let device = self.device, device.hasTorch {
                do { try device.lockForConfiguration(); device.torchMode = .off; device.unlockForConfiguration() }
                catch { /* Capture shutdown still proceeds if the torch is unavailable. */ }
            }
            self.session?.stopRunning(); self.session = nil; self.device = nil; self.previous = nil
        }
    }
    func toggleLight() {
        queue.async { [weak self] in
            guard let self, let device = self.device, device.hasTorch, device.isTorchAvailable else { return }
            do { try device.lockForConfiguration(); defer { device.unlockForConfiguration() }
                device.torchMode = device.torchMode == .on ? .off : .on
            } catch { DispatchQueue.main.async { self.status = "This camera cannot change its light." } }
        }
    }
    func captureOutput(_ output: AVCaptureOutput, didOutput sampleBuffer: CMSampleBuffer, from connection: AVCaptureConnection) {
        let now = CMSampleBufferGetPresentationTimeStamp(sampleBuffer).seconds
        guard now - lastFrame >= 0.05, let buffer = CMSampleBufferGetImageBuffer(sampleBuffer) else { return }
        lastFrame = now
        CVPixelBufferLockBaseAddress(buffer, .readOnly)
        defer { CVPixelBufferUnlockBaseAddress(buffer, .readOnly) }
        guard let base = CVPixelBufferGetBaseAddressOfPlane(buffer, 0) else { return }
        let width = CVPixelBufferGetWidthOfPlane(buffer, 0), height = CVPixelBufferGetHeightOfPlane(buffer, 0)
        let stride = CVPixelBufferGetBytesPerRowOfPlane(buffer, 0), bytes = base.assumingMemoryBound(to: UInt8.self)
        var frame = [UInt8](repeating: 0, count: 96 * 72)
        for y in 0..<72 { for x in 0..<96 { frame[y * 96 + x] = bytes[(y * height / 72) * stride + x * width / 96] } }
        let result = OpticalFlow.estimate(previous: previous, current: frame); previous = frame
        let expected = captureGeneration
        DispatchQueue.main.async { [weak self] in
            guard let self, self.running, expected == self.generation else { return }
            self.status = result.reason; self.confidence = result.confidence
            if result.confidence >= 0.22 { self.motion?(-Double(result.dx), -Double(result.dy)) }
            else { self.motion?(0, 0) }
        }
    }
}
