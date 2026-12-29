// Finds the speaker in a video with Apple's Vision framework, on this Mac.
//   cutout faces IN.mp4            -> JSON lines: time and face box (fractions of the frame, top-left origin)
//   cutout mask  IN.mp4 OUT.mp4    -> a greyscale video, white where the person is
import AVFoundation
import CoreImage
import Foundation
import Vision

func fail(_ text: String) -> Never { FileHandle.standardError.write((text + "\n").data(using: .utf8)!); exit(1) }

let args = CommandLine.arguments
guard args.count >= 3 else { fail("usage: cutout faces|mask IN [OUT]") }
let asset = AVURLAsset(url: URL(fileURLWithPath: args[2]))
guard let track = asset.tracks(withMediaType: .video).first, let reader = try? AVAssetReader(asset: asset) else { fail("no video in the file") }
let out = AVAssetReaderTrackOutput(track: track, outputSettings: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA])
out.alwaysCopiesSampleData = false
reader.add(out)
guard reader.startReading() else { fail("cannot read the video") }

if args[1] == "faces" {
    var next = 0.0
    while let sample = out.copyNextSampleBuffer() {
        autoreleasepool {
            let t = CMSampleBufferGetPresentationTimeStamp(sample).seconds
            guard t >= next, let image = CMSampleBufferGetImageBuffer(sample) else { return }
            next = t + 0.5
            let request = VNDetectFaceRectanglesRequest()
            try? VNImageRequestHandler(cvPixelBuffer: image).perform([request])
            guard let face = (request.results ?? []).max(by: { $0.boundingBox.width < $1.boundingBox.width }) else { return }
            let b = face.boundingBox
            print(String(format: "{\"t\":%.2f,\"x\":%.4f,\"y\":%.4f,\"w\":%.4f,\"h\":%.4f}", t, b.minX, 1 - b.maxY, b.width, b.height))
        }
    }
    exit(0)
}

guard args[1] == "mask", args.count >= 4 else { fail("mask needs an output file") }
let url = URL(fileURLWithPath: args[3])
try? FileManager.default.removeItem(at: url)
let size = track.naturalSize
guard let writer = try? AVAssetWriter(outputURL: url, fileType: .mp4) else { fail("cannot write the mask") }
let input = AVAssetWriterInput(mediaType: .video, outputSettings: [
    AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: Int(size.width), AVVideoHeightKey: Int(size.height),
    AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: 6_000_000]])
let adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input, sourcePixelBufferAttributes: [
    kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA,
    kCVPixelBufferWidthKey as String: Int(size.width), kCVPixelBufferHeightKey as String: Int(size.height)])
writer.add(input)
writer.startWriting()
writer.startSession(atSourceTime: .zero)
let context = CIContext()
let handler = VNSequenceRequestHandler()
let request = VNGeneratePersonSegmentationRequest()
request.qualityLevel = args.count > 4 && args[4] == "accurate" ? .accurate : .balanced
request.outputPixelFormat = kCVPixelFormatType_OneComponent8
while let sample = out.copyNextSampleBuffer() {
    autoreleasepool {
        guard let image = CMSampleBufferGetImageBuffer(sample) else { return }
        try? handler.perform([request], on: image)
        guard let mask = request.results?.first?.pixelBuffer, let pool = adaptor.pixelBufferPool else { return }
        var buffer: CVPixelBuffer?
        CVPixelBufferPoolCreatePixelBuffer(nil, pool, &buffer)
        guard let target = buffer else { return }
        var picture = CIImage(cvPixelBuffer: mask)
        picture = picture.transformed(by: CGAffineTransform(scaleX: size.width / picture.extent.width, y: size.height / picture.extent.height))
        context.render(picture, to: target, bounds: CGRect(origin: .zero, size: size), colorSpace: CGColorSpaceCreateDeviceRGB())
        while !input.isReadyForMoreMediaData { usleep(2000) }
        adaptor.append(target, withPresentationTime: CMSampleBufferGetPresentationTimeStamp(sample))
    }
}
input.markAsFinished()
let done = DispatchSemaphore(value: 0)
writer.finishWriting { done.signal() }
done.wait()
if writer.status != .completed { fail("the mask was not written: \(writer.error?.localizedDescription ?? "unknown")") }
