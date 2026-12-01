// Bounded rasterizer for a single original PDF page. No temporary images.
import CoreGraphics
import Foundation
import ImageIO

func fail(_ reason: String) -> Never {
    FileHandle.standardOutput.write(Data(reason.utf8))
    exit(1)
}

guard CommandLine.arguments.count == 2,
      let number = Int(CommandLine.arguments[1]), (1...500).contains(number)
else { fail("ocr_page_limit") }
let data = FileHandle.standardInput.readData(ofLength: 50 * 1024 * 1024 + 1)
guard data.count <= 50 * 1024 * 1024,
      let provider = CGDataProvider(data: data as CFData),
      let pdf = CGPDFDocument(provider), !pdf.isEncrypted,
      let page = pdf.page(at: number)
else { fail("ocr_render_failed") }

let box = page.getBoxRect(.mediaBox)
let rotated = page.rotationAngle % 180 != 0
let w = rotated ? box.height : box.width
let h = rotated ? box.width : box.height
guard w.isFinite, h.isFinite, w >= 1, h >= 1, w <= 20000, h <= 20000
else { fail("ocr_pixel_limit") }
let scale = min(3.0, 2400 / max(w, h))
let width = Int(ceil(w * scale))
let height = Int(ceil(h * scale))
guard width * height <= 5_760_000,
      let context = CGContext(data: nil, width: width, height: height,
                             bitsPerComponent: 8, bytesPerRow: 0,
                             space: CGColorSpaceCreateDeviceRGB(),
                             bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)
else { fail("ocr_pixel_limit") }
let rect = CGRect(x: 0, y: 0, width: width, height: height)
context.setFillColor(red: 1, green: 1, blue: 1, alpha: 1)
context.fill(rect)
context.concatenate(page.getDrawingTransform(.mediaBox, rect: rect,
                                            rotate: 0, preserveAspectRatio: true))
context.drawPDFPage(page)
let png = NSMutableData()
guard let image = context.makeImage(),
      let dest = CGImageDestinationCreateWithData(png, "public.png" as CFString, 1, nil)
else { fail("ocr_render_failed") }
CGImageDestinationAddImage(dest, image, nil)
guard CGImageDestinationFinalize(dest) else { fail("ocr_render_failed") }
FileHandle.standardOutput.write(png as Data)
