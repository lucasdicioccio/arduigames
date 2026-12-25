# usage: camexp.py auto | <exposure_absolute>
import sys, fcntl, struct
VIDIOC_S_CTRL, VIDIOC_G_CTRL = 0xC008561C, 0xC008561B
AUTO, ABS = 0x009a0901, 0x009a0902
fd = open('/dev/video0', 'rb+', buffering=0)
def s(cid, v): fcntl.ioctl(fd, VIDIOC_S_CTRL, struct.pack('Ii', cid, v))
def g(cid): return struct.unpack('Ii', fcntl.ioctl(fd, VIDIOC_G_CTRL, struct.pack('Ii', cid, 0)))[1]
print('before: auto=%d abs=%d' % (g(AUTO), g(ABS)))
if sys.argv[1] == 'auto': s(AUTO, 3)
else: s(AUTO, 1); s(ABS, int(sys.argv[1]))
print('after:  auto=%d abs=%d' % (g(AUTO), g(ABS)))
