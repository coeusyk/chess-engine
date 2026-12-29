# a sound header whose symbol pairs form one chain as long as the format allows
N = 4095
out = bytearray((0x5d23e871).to_bytes(4, "little"))
out.append(1)
out += bytes([0x00, 6 | 6 << 4, 5 | 5 << 4, 14 | 14 << 4])
if len(out) & 1: out.append(0)
for side in range(2):
    out += bytes([0, 6, 6, 0]) + (1).to_bytes(4, "little") + bytes([1, 1])
    out += (0).to_bytes(2, "little") + N.to_bytes(2, "little")
    for i in range(N):
        if i == N - 1:
            left, right = 2, 0x0FFF
        else:
            left, right = i + 1, i + 1
        out += bytes([left & 255, (left >> 8) & 15 | (right & 15) << 4, right >> 4])
    if N & 1: out.append(0)
out += bytes(8000)
while len(out) % 64: out.append(0)
out += bytes(16)
open("deep/KQvK.rtbw", "wb").write(bytes(out))
print(len(out))
