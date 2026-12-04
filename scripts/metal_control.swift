import Darwin
import Metal

let bytes = 256 * 1024 * 1024
guard let device = MTLCreateSystemDefaultDevice(),
      let buffer = device.makeBuffer(length: bytes, options: .storageModeShared) else {
    fatalError("Could not allocate the Metal control buffer")
}
memset(buffer.contents(), 42, bytes)
print("buffer_bytes=\(bytes) currentAllocatedSize=\(device.currentAllocatedSize)")
fflush(stdout)
withExtendedLifetime(buffer) {
    _ = usleep(650_000)
}
