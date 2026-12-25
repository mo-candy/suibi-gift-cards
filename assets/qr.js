/* Lightweight ISO/IEC 18004 QR Code encoder (Byte mode, ECC Level M, Versions 1-10)
 * Exposes window.TinyQR.encode(text) -> { size, modules: boolean[][] }
 * and window.TinyQR.draw(ctx, text, x, y, pxSize, fg, bg)
 */
(function (root) {
  'use strict';

  // Version 1..10 tables for ECC Level M: [totalCodewords, ecPerBlock, numBlocksGroup1, dataPerBlockG1, numBlocksG2, dataPerBlockG2]
  const VER_M = [
    null,
    [26, 10, 1, 16, 0, 0],
    [44, 16, 1, 28, 0, 0],
    [70, 26, 1, 44, 0, 0],
    [100, 18, 2, 32, 0, 0],
    [134, 24, 2, 43, 0, 0],
    [172, 16, 4, 27, 0, 0],
    [196, 18, 4, 31, 0, 0],
    [242, 22, 2, 38, 2, 39],
    [292, 22, 3, 36, 2, 37],
    [346, 26, 4, 43, 1, 44],
  ];

  const ALIGN_POS = [
    null,
    [],
    [6, 18],
    [6, 22],
    [6, 26],
    [6, 30],
    [6, 34],
    [6, 22, 38],
    [6, 24, 42],
    [6, 26, 46],
    [6, 28, 50],
  ];

  // GF(256) with primitive poly 0x11d
  const EXP = new Uint8Array(512);
  const LOG = new Uint8Array(256);
  for (let i = 0, v = 1; i < 255; i++) {
    EXP[i] = v;
    LOG[v] = i;
    v <<= 1;
    if (v & 0x100) v ^= 0x11d;
  }
  for (let i = 255; i < 512; i++) EXP[i] = EXP[i - 255];

  function gfMul(a, b) {
    return a === 0 || b === 0 ? 0 : EXP[LOG[a] + LOG[b]];
  }

  function rsGenerator(deg) {
    let poly = [1];
    for (let i = 0; i < deg; i++) {
      const next = new Array(poly.length + 1).fill(0);
      const factor = EXP[i];
      for (let j = 0; j < poly.length; j++) {
        next[j] ^= poly[j];
        next[j + 1] ^= gfMul(poly[j], factor);
      }
      poly = next;
    }
    return poly;
  }

  function rsCompute(data, ecLen) {
    const gen = rsGenerator(ecLen);
    const rem = new Uint8Array(ecLen);
    for (let i = 0; i < data.length; i++) {
      const factor = data[i] ^ rem[0];
      for (let j = 0; j < ecLen - 1; j++) rem[j] = rem[j + 1];
      rem[ecLen - 1] = 0;
      for (let j = 0; j < ecLen; j++) rem[j] ^= gfMul(gen[j + 1], factor);
    }
    return rem;
  }

  function utf8Bytes(str) {
    if (typeof TextEncoder !== 'undefined') return Array.from(new TextEncoder().encode(str));
    const out = [];
    for (let i = 0; i < str.length; i++) {
      let c = str.charCodeAt(i);
      if (c < 0x80) out.push(c);
      else if (c < 0x800) out.push(0xc0 | (c >> 6), 0x80 | (c & 63));
      else out.push(0xe0 | (c >> 12), 0x80 | ((c >> 6) & 63), 0x80 | (c & 63));
    }
    return out;
  }

  function makeFormatBits(mask) {
    // ECC Level M = 00 (2 bits), mask = 3 bits -> 5-bit data
    const data = (0b00 << 3) | (mask & 7);
    let rem = data << 10;
    for (let i = 14; i >= 10; i--) {
      if (rem & (1 << i)) rem ^= 0x537 << (i - 10);
    }
    return ((data << 10) | rem) ^ 0x5412;
  }

  function makeVersionBits(ver) {
    let rem = ver << 12;
    for (let i = 17; i >= 12; i--) {
      if (rem & (1 << i)) rem ^= 0x1f25 << (i - 12);
    }
    return (ver << 12) | rem;
  }

  function encode(text) {
    const bytes = utf8Bytes(String(text));
    let ver = 0;
    for (let v = 1; v <= 10; v++) {
      const [, , g1n, g1d, g2n, g2d] = VER_M[v];
      const capBytes = g1n * g1d + g2n * g2d;
      const countBits = v <= 9 ? 8 : 16;
      const neededBits = 4 + countBits + bytes.length * 8;
      if (neededBits <= capBytes * 8) {
        ver = v;
        break;
      }
    }
    if (!ver) throw new Error('QR payload too long for TinyQR (max ~210 bytes)');

    const [, ecPerBlock, g1n, g1d, g2n, g2d] = VER_M[ver];
    const capBytes = g1n * g1d + g2n * g2d;
    const bits = [];
    const pushBits = (val, len) => {
      for (let i = len - 1; i >= 0; i--) bits.push((val >> i) & 1);
    };
    pushBits(0b0100, 4); // Byte mode
    pushBits(bytes.length, ver <= 9 ? 8 : 16);
    for (const b of bytes) pushBits(b, 8);
    // Terminator + pad to byte boundary
    const maxBits = capBytes * 8;
    const term = Math.min(4, maxBits - bits.length);
    for (let i = 0; i < term; i++) bits.push(0);
    while (bits.length % 8 !== 0) bits.push(0);

    const dataCw = [];
    for (let i = 0; i < bits.length; i += 8) {
      let b = 0;
      for (let j = 0; j < 8; j++) b = (b << 1) | bits[i + j];
      dataCw.push(b);
    }
    let padToggle = true;
    while (dataCw.length < capBytes) {
      dataCw.push(padToggle ? 0xec : 0x11);
      padToggle = !padToggle;
    }

    // Split into blocks & compute Reed-Solomon EC
    const blocks = [];
    const ecs = [];
    let offset = 0;
    for (let i = 0; i < g1n; i++) {
      const blk = dataCw.slice(offset, offset + g1d);
      offset += g1d;
      blocks.push(blk);
      ecs.push(rsCompute(blk, ecPerBlock));
    }
    for (let i = 0; i < g2n; i++) {
      const blk = dataCw.slice(offset, offset + g2d);
      offset += g2d;
      blocks.push(blk);
      ecs.push(rsCompute(blk, ecPerBlock));
    }

    // Interleave data codewords, then EC codewords
    const finalCw = [];
    const maxDataLen = Math.max(g1d, g2d);
    for (let i = 0; i < maxDataLen; i++) {
      for (const blk of blocks) if (i < blk.length) finalCw.push(blk[i]);
    }
    for (let i = 0; i < ecPerBlock; i++) {
      for (const ec of ecs) finalCw.push(ec[i]);
    }

    const size = ver * 4 + 17;
    const isFunc = Array.from({ length: size }, () => new Uint8Array(size));
    const grid = Array.from({ length: size }, () => new Uint8Array(size));

    function setFunc(r, c, dark) {
      if (r < 0 || r >= size || c < 0 || c >= size) return;
      grid[r][c] = dark ? 1 : 0;
      isFunc[r][c] = 1;
    }

    // Finder patterns + separators
    function drawFinder(cr, cc) {
      for (let dr = -4; dr <= 4; dr++) {
        for (let dc = -4; dc <= 4; dc++) {
          const r = cr + dr, c = cc + dc;
          if (r < 0 || r >= size || c < 0 || c >= size) continue;
          const dist = Math.max(Math.abs(dr), Math.abs(dc));
          setFunc(r, c, dist !== 2 && dist !== 4);
        }
      }
    }
    drawFinder(3, 3);
    drawFinder(3, size - 4);
    drawFinder(size - 4, 3);

    // Alignment patterns
    const pos = ALIGN_POS[ver];
    for (let i = 0; i < pos.length; i++) {
      for (let j = 0; j < pos.length; j++) {
        const cr = pos[i], cc = pos[j];
        if ((i === 0 && j === 0) || (i === 0 && j === pos.length - 1) || (i === pos.length - 1 && j === 0)) continue;
        for (let dr = -2; dr <= 2; dr++) {
          for (let dc = -2; dc <= 2; dc++) {
            setFunc(cr + dr, cc + dc, Math.max(Math.abs(dr), Math.abs(dc)) !== 1);
          }
        }
      }
    }

    // Timing patterns
    for (let i = 8; i < size - 8; i++) {
      if (!isFunc[6][i]) setFunc(6, i, i % 2 === 0);
      if (!isFunc[i][6]) setFunc(i, 6, i % 2 === 0);
    }

    // Reserve format areas + dark module
    for (let i = 0; i <= 8; i++) {
      if (i !== 6) {
        if (!isFunc[8][i]) setFunc(8, i, false);
        if (!isFunc[i][8]) setFunc(i, 8, false);
      }
    }
    for (let i = 0; i < 8; i++) {
      setFunc(8, size - 1 - i, false);
      if (i < 7) setFunc(size - 1 - i, 8, false);
    }
    setFunc(size - 8, 8, true); // Dark module

    // Version info for >= 7
    if (ver >= 7) {
      const vb = makeVersionBits(ver);
      for (let i = 0; i < 18; i++) {
        const bit = ((vb >> i) & 1) === 1;
        const a = size - 11 + (i % 3);
        const b = Math.floor(i / 3);
        setFunc(a, b, bit);
        setFunc(b, a, bit);
      }
    }

    // Place data bits in zigzag
    let bitIdx = 0;
    const totalBits = finalCw.length * 8;
    for (let right = size - 1; right >= 1; right -= 2) {
      if (right === 6) right = 5;
      for (let vert = 0; vert < size; vert++) {
        const upward = ((right + 1) & 2) === 0;
        const r = upward ? size - 1 - vert : vert;
        for (let j = 0; j < 2; j++) {
          const c = right - j;
          if (!isFunc[r][c]) {
            let dark = 0;
            if (bitIdx < totalBits) {
              dark = (finalCw[bitIdx >> 3] >> (7 - (bitIdx & 7))) & 1;
            }
            grid[r][c] = dark;
            bitIdx++;
          }
        }
      }
    }

    function applyFormat(mat, mask) {
      const fb = makeFormatBits(mask);
      for (let i = 0; i <= 5; i++) mat[8][i] = (fb >> (14 - i)) & 1;
      mat[8][7] = (fb >> 8) & 1;
      mat[8][8] = (fb >> 7) & 1;
      mat[7][8] = (fb >> 6) & 1;
      for (let i = 9; i < 15; i++) mat[14 - i][8] = (fb >> (14 - i)) & 1;
      for (let i = 0; i < 8; i++) mat[8][size - 1 - i] = (fb >> i) & 1;
      for (let i = 8; i < 15; i++) mat[size - 15 + i][8] = (fb >> i) & 1;
    }

    function maskBit(m, r, c) {
      switch (m) {
        case 0: return (r + c) % 2 === 0;
        case 1: return r % 2 === 0;
        case 2: return c % 3 === 0;
        case 3: return (r + c) % 3 === 0;
        case 4: return (Math.floor(r / 2) + Math.floor(c / 3)) % 2 === 0;
        case 5: return ((r * c) % 2 + (r * c) % 3) === 0;
        case 6: return (((r * c) % 2 + (r * c) % 3) % 2) === 0;
        case 7: return (((r + c) % 2 + (r * c) % 3) % 2) === 0;
      }
      return false;
    }

    function penalty(mat) {
      let score = 0;
      // Run lengths
      for (let r = 0; r < size; r++) {
        let run = 1, runC = 1;
        for (let i = 1; i < size; i++) {
          if (mat[r][i] === mat[r][i - 1]) { run++; if (run === 5) score += 3; else if (run > 5) score++; } else run = 1;
          if (mat[i][r] === mat[i - 1][r]) { runC++; if (runC === 5) score += 3; else if (runC > 5) score++; } else runC = 1;
        }
      }
      // 2x2 blocks
      for (let r = 0; r < size - 1; r++) {
        for (let c = 0; c < size - 1; c++) {
          const v = mat[r][c];
          if (v === mat[r][c + 1] && v === mat[r + 1][c] && v === mat[r + 1][c + 1]) score += 3;
        }
      }
      // Balance
      let dark = 0;
      for (let r = 0; r < size; r++) for (let c = 0; c < size; c++) dark += mat[r][c];
      score += Math.floor(Math.abs(dark * 20 - size * size * 10) / (size * size)) * 10;
      return score;
    }

    let bestMat = null, bestScore = Infinity;
    for (let m = 0; m < 8; m++) {
      const mat = grid.map((row, r) => row.map((v, c) => (isFunc[r][c] ? v : (v ^ (maskBit(m, r, c) ? 1 : 0)))));
      applyFormat(mat, m);
      const sc = penalty(mat);
      if (sc < bestScore) { bestScore = sc; bestMat = mat; }
    }

    return { size, modules: bestMat.map(row => Array.from(row, v => v === 1)) };
  }

  function draw(ctx, text, x, y, pxSize, fg = '#1e1918', bg = '#ffffff') {
    const qr = encode(text);
    const quiet = 2;
    const total = qr.size + quiet * 2;
    const cell = pxSize / total;
    ctx.save();
    if (bg) {
      ctx.fillStyle = bg;
      ctx.fillRect(x, y, pxSize, pxSize);
    }
    ctx.fillStyle = fg;
    for (let r = 0; r < qr.size; r++) {
      for (let c = 0; c < qr.size; c++) {
        if (qr.modules[r][c]) {
          ctx.fillRect(
            Math.floor(x + (c + quiet) * cell),
            Math.floor(y + (r + quiet) * cell),
            Math.ceil(cell),
            Math.ceil(cell)
          );
        }
      }
    }
    ctx.restore();
    return qr;
  }

  const api = { encode, draw };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.TinyQR = api;
})(typeof window !== 'undefined' ? window : globalThis);
