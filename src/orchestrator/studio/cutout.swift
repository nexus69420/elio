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

/// Two looks at every frame, each on its own (following from frame to frame carries mistakes along):
/// the person, sharp down to the curls but now and then with a hat on the wall, and the thing in front, whole but with
/// a coarse outline. Only what both agree on is kept.
func cut(_ image: CVPixelBuffer) -> CIImage? {
    let person = VNGeneratePersonSegmentationRequest(), front = VNGenerateForegroundInstanceMaskRequest()
    person.qualityLevel = .accurate
    person.outputPixelFormat = kCVPixelFormatType_OneComponent8
    let look = VNImageRequestHandler(cvPixelBuffer: image)
    try? look.perform([person])
    try? look.perform([front])
    guard let mask = person.results?.first?.pixelBuffer else { return nil }
    let fine = fitted(mask)
    guard let found = front.results?.first, let whole = try? found.generateScaledMaskForImage(forInstances: found.allInstances, from: look) else { return fine }
    let room = fitted(whole).clampedToExtent().applyingFilter("CIMorphologyMaximum", parameters: ["inputRadius": size.width / 200]).cropped(to: fine.extent)
    let both = fine.applyingFilter("CIDarkenBlendMode", parameters: ["inputBackgroundImage": room])
    return amount(both) > amount(fine) * 0.6 ? both : fine // the thing in front was not the person
}

func fitted(_ mask: CVPixelBuffer) -> CIImage {
    let picture = CIImage(cvPixelBuffer: mask)
    return picture.transformed(by: CGAffineTransform(scaleX: size.width / picture.extent.width, y: size.height / picture.extent.height))
}

/// How much of the frame a mask covers.
func amount(_ mask: CIImage) -> Float {
    var pixel = [Float](repeating: 0, count: 4)
    let mean = mask.applyingFilter("CIAreaAverage", parameters: ["inputExtent": CIVector(cgRect: mask.extent)])
    context.render(mean, toBitmap: &pixel, rowBytes: 16, bounds: CGRect(x: 0, y: 0, width: 1, height: 1), format: .RGBAf, colorSpace: nil)
    return pixel[0]
}

while let sample = out.copyNextSampleBuffer() {
    autoreleasepool {
        guard let image = CMSampleBufferGetImageBuffer(sample), let mask = cut(image), let pool = adaptor.pixelBufferPool else { return }
        var buffer: CVPixelBuffer?
        CVPixelBufferPoolCreatePixelBuffer(nil, pool, &buffer)
        guard let target = buffer else { return }
        context.render(mask, to: target, bounds: CGRect(origin: .zero, size: size), colorSpace: CGColorSpaceCreateDeviceRGB())
        while !input.isReadyForMoreMediaData { usleep(2000) }
        adaptor.append(target, withPresentationTime: CMSampleBufferGetPresentationTimeStamp(sample))
    }
}
input.markAsFinished()
let done = DispatchSemaphore(value: 0)
writer.finishWriting { done.signal() }
done.wait()
if writer.status != .completed { fail("the mask was not written: \(writer.error?.localizedDescription ?? "unknown")") }
