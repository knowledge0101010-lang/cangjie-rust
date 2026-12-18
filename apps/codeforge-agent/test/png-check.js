'use strict';
/* Sanity-check the smoke screenshot PNG (pure node, no deps). */
const fs = require('node:fs');

const buf = fs.readFileSync('smoke-ui.png');

// PNG signature
if (buf.subarray(0, 8).toString('hex') !== '89504e470d0a1a0a') {
  console.error('NOT A PNG');
  process.exit(1);
}

// IHDR: width/height at bytes 16..23
const width = buf.readUInt32BE(16);
const height = buf.readUInt32BE(20);
console.log('dimensions:', width + 'x' + height);

// Bit depth + color type
console.log('bit depth:', buf[24], 'color type:', buf[25]);

// Compressed payload size (IDAT chunks) — a blank window compresses to a few KB
let idat = 0;
let off = 8;
while (off < buf.length) {
  const len = buf.readUInt32BE(off);
  const type = buf.subarray(off + 4, off + 8).toString('ascii');
  if (type === 'IDAT') idat += len;
  off += 12 + len;
}
console.log('IDAT compressed bytes:', idat);
console.log(idat > 20000 ? 'RICH CONTENT (likely full UI rendered)' : 'SUSPICIOUSLY SMALL (may be blank)');
