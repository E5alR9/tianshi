const fs = require('fs');
function unpackMesh(block, size, checksum) {
  const lanes = new Uint8Array(size), out = new Uint8Array(size);
  let src = 0, dst = 0;
  const invalid = () => { throw Error('Invalid packed mesh'); };
  function length(n) { if (n === 15) { let extra; do { if (src >= block.length) invalid(); extra = block[src++]; n += extra; } while (extra === 255); } return n; }
  while (src < block.length) {
    const token = block[src++], literals = length(token >>> 4);
    if (src + literals > block.length || dst + literals > size) invalid();
    lanes.set(block.subarray(src, src + literals), dst); src += literals; dst += literals;
    if (src === block.length) break;
    if (src + 2 > block.length) invalid();
    const offset = block[src++] | block[src++] << 8, match = length(token & 15) + 4;
    if (!offset || offset > dst || dst + match > size) invalid();
    for (let j = 0; j < match; j++, dst++) lanes[dst] = lanes[dst - offset];
  }
  if (dst !== size || size < 20) invalid();
  const view = new DataView(lanes.buffer), n = view.getUint32(0, true), indices = view.getUint32(4, true);
  const indexStride = (size - 20 - 12 * n) / indices;
  if (indexStride !== 2 && indexStride !== 4) invalid();
  out.set(lanes.subarray(0, 20)); src = 20;
  for (const [start, count, stride] of [[20, n, 12], [20 + 12 * n, indices, indexStride]])
    for (let lane = 0; lane < stride; lane++) {
      let previous = 0;
      for (let j = start + lane; j < start + count * stride; j += stride) {
        out[j] = lanes[src++] + previous;
        if (stride !== 12) previous = out[j];
      }
    }
  let hash = 2166136261;
  for (let j = 0; j < size; j++) hash = Math.imul(hash ^ out[j], 16777619);
  if ((hash >>> 0) !== checksum) invalid();
  return out;
}

const packedPath = process.argv[2];
const rawPath = process.argv[3];
const packed = new Uint8Array(fs.readFileSync(packedPath));
const expected = fs.readFileSync(rawPath);
let h = 2166136261;
for (let j = 0; j < expected.length; j++) h = Math.imul(h ^ expected[j], 16777619);
const fnv = h >>> 0;
const decoded = unpackMesh(packed, expected.length, fnv);
const ok = Buffer.from(decoded).equals(expected);
console.log(JSON.stringify({ unpack_ok: ok, decoded_len: decoded.length, packed_len: packed.length, fnv1a: fnv }));
if (!ok) process.exit(1);
