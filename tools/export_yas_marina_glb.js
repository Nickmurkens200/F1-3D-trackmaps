#!/usr/bin/env node
/**
 * Export the finished Yas Marina Circuit (2026 layout) Three.js scene from web/index.html#abu-dhabi
 * into a standalone, universal, glTF 2.0 binary (.glb) + 3D centerline/pitlane JSON package under:
 *   exports/yas-marina-2026/
 *
 * Completely separated from all other 23 circuits.
 * Compatible with Blender, Unity, Unreal Engine, Godot, Three.js, Reality Composer / USDZ converters.
 *
 * Units: 1.0 = 1 metre (true 1:1 scale), Y-up, -Z = north, XZ centered at (0, 0).
 */
const { chromium } = require('playwright-core');
const http = require('http');
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const WEB = path.join(ROOT, 'web');
const OUT_DIR = path.join(ROOT, 'exports', 'yas-marina-2026');
const OUT_GLB = path.join(OUT_DIR, 'yas-marina-2026.glb');
const OUT_CENTERLINE = path.join(OUT_DIR, 'centerline.json');
const OUT_PITLANE = path.join(OUT_DIR, 'pitlane.json');
const OUT_META = path.join(OUT_DIR, 'metadata.json');

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.bin': 'application/octet-stream',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.css': 'text/css',
};

function startServer() {
  const srv = http.createServer((req, res) => {
    const clean = req.url.split('?')[0];
    const fp = path.join(WEB, clean === '/' ? 'index.html' : clean);
    if (!fs.existsSync(fp) || fs.statSync(fp).isDirectory()) {
      res.writeHead(404);
      res.end('Not found');
      return;
    }
    res.writeHead(200, { 'Content-Type': MIME[path.extname(fp)] || 'application/octet-stream' });
    fs.createReadStream(fp).pipe(res);
  });
  return new Promise(resolve => srv.listen(0, '127.0.0.1', () => resolve(srv)));
}

function pad4(buf, padByte = 0) {
  const rem = buf.length % 4;
  if (rem === 0) return buf;
  return Buffer.concat([buf, Buffer.alloc(4 - rem, padByte)]);
}

function buildGlb(sceneData) {
  const binChunks = [];
  let binLen = 0;
  const bufferViews = [];
  const accessors = [];
  const images = [];
  const samplers = [];
  const textures = [];
  const materials = [];
  const meshes = [];
  const nodes = [];

  function pushBin(buf, target = undefined) {
    const pad = (4 - (binLen % 4)) % 4;
    if (pad) {
      binChunks.push(Buffer.alloc(pad, 0));
      binLen += pad;
    }
    const byteOffset = binLen;
    binChunks.push(buf);
    binLen += buf.length;
    const bv = { buffer: 0, byteOffset, byteLength: buf.length };
    if (target !== undefined) bv.target = target;
    bufferViews.push(bv);
    return bufferViews.length - 1;
  }

  // 1. Textures & Samplers
  const samplerCache = new Map();
  function getSampler(wrapS, wrapT) {
    const glWrap = w => (w === 1000 ? 10497 : w === 1002 ? 33648 : 33071); // Repeat / Mirrored / Clamp
    const ws = glWrap(wrapS), wt = glWrap(wrapT);
    const key = `${ws}_${wt}`;
    if (samplerCache.has(key)) return samplerCache.get(key);
    samplers.push({
      magFilter: 9729, // LINEAR
      minFilter: 9987, // LINEAR_MIPMAP_LINEAR
      wrapS: ws,
      wrapT: wt,
    });
    const idx = samplers.length - 1;
    samplerCache.set(key, idx);
    return idx;
  }

  for (const tex of sceneData.textures) {
    const imgBuf = Buffer.from(tex.b64, 'base64');
    const bvIdx = pushBin(imgBuf);
    images.push({ bufferView: bvIdx, mimeType: tex.mime });
    const imgIdx = images.length - 1;
    const sampIdx = getSampler(tex.wrapS, tex.wrapT);
    textures.push({ sampler: sampIdx, source: imgIdx });
  }

  // 2. Materials + Meshes + Nodes
  const childIndices = [];
  let totalTris = 0;
  let totalVerts = 0;

  for (const layer of sceneData.layers) {
    const posBuf = Buffer.from(layer.posB64, 'base64');
    const nrmBuf = Buffer.from(layer.nrmB64, 'base64');
    const idxBuf = Buffer.from(layer.idxB64, 'base64');
    const uvBuf = layer.uvB64 ? Buffer.from(layer.uvB64, 'base64') : null;
    const colBuf = layer.colB64 ? Buffer.from(layer.colB64, 'base64') : null;

    const vCount = posBuf.length / 12;
    const iCount = idxBuf.length / 4;
    if (vCount === 0 || iCount === 0) continue;

    totalVerts += vCount;
    totalTris += iCount / 3;

    // Position accessor with exact min/max
    const posF32 = new Float32Array(posBuf.buffer, posBuf.byteOffset, vCount * 3);
    const minP = [Infinity, Infinity, Infinity];
    const maxP = [-Infinity, -Infinity, -Infinity];
    for (let i = 0; i < vCount; i++) {
      const x = posF32[i * 3], y = posF32[i * 3 + 1], z = posF32[i * 3 + 2];
      if (x < minP[0]) minP[0] = x; if (x > maxP[0]) maxP[0] = x;
      if (y < minP[1]) minP[1] = y; if (y > maxP[1]) maxP[1] = y;
      if (z < minP[2]) minP[2] = z; if (z > maxP[2]) maxP[2] = z;
    }

    const posBv = pushBin(posBuf, 34962); // ARRAY_BUFFER
    accessors.push({ bufferView: posBv, componentType: 5126, count: vCount, type: 'VEC3', min: minP, max: maxP });
    const posAcc = accessors.length - 1;

    const nrmBv = pushBin(nrmBuf, 34962);
    accessors.push({ bufferView: nrmBv, componentType: 5126, count: vCount, type: 'VEC3' });
    const nrmAcc = accessors.length - 1;

    const attributes = { POSITION: posAcc, NORMAL: nrmAcc };

    if (uvBuf) {
      const uvBv = pushBin(uvBuf, 34962);
      accessors.push({ bufferView: uvBv, componentType: 5126, count: vCount, type: 'VEC2' });
      attributes.TEXCOORD_0 = accessors.length - 1;
    }

    if (colBuf) {
      const colBv = pushBin(colBuf, 34962);
      accessors.push({ bufferView: colBv, componentType: 5126, count: vCount, type: 'VEC3' });
      attributes.COLOR_0 = accessors.length - 1;
    }

    // Use UNSIGNED_SHORT when vCount <= 65535 for compact size!
    let idxAcc;
    if (vCount <= 65535) {
      const src = new Uint32Array(idxBuf.buffer, idxBuf.byteOffset, iCount);
      const dst = new Uint16Array(iCount);
      for (let i = 0; i < iCount; i++) dst[i] = src[i];
      const u16Buf = Buffer.from(dst.buffer, dst.byteOffset, dst.byteLength);
      const idxBv = pushBin(u16Buf, 34963); // ELEMENT_ARRAY_BUFFER
      accessors.push({ bufferView: idxBv, componentType: 5123, count: iCount, type: 'SCALAR' });
      idxAcc = accessors.length - 1;
    } else {
      const idxBv = pushBin(idxBuf, 34963);
      accessors.push({ bufferView: idxBv, componentType: 5125, count: iCount, type: 'SCALAR' });
      idxAcc = accessors.length - 1;
    }

    // Material
    const m = layer.material;
    const pbr = {
      baseColorFactor: [m.color[0], m.color[1], m.color[2], m.opacity],
      roughnessFactor: m.roughness,
      metallicFactor: m.metallic,
    };
    if (m.texIdx >= 0) {
      pbr.baseColorTexture = { index: m.texIdx };
    }
    const gltfMat = {
      name: `${layer.name}_Mat`,
      pbrMetallicRoughness: pbr,
      doubleSided: !!m.doubleSided,
    };
    if (m.alphaTest > 0) {
      gltfMat.alphaMode = 'MASK';
      gltfMat.alphaCutoff = m.alphaTest;
    } else if (m.transparent && m.opacity < 0.999) {
      gltfMat.alphaMode = 'BLEND';
    } else {
      gltfMat.alphaMode = 'OPAQUE';
    }
    if (m.emissive && (m.emissive[0] > 0.001 || m.emissive[1] > 0.001 || m.emissive[2] > 0.001)) {
      gltfMat.emissiveFactor = m.emissive.map(v => Math.max(0, Math.min(1, v)));
    }
    materials.push(gltfMat);
    const matIdx = materials.length - 1;

    meshes.push({
      name: layer.name,
      primitives: [{ attributes, indices: idxAcc, material: matIdx, mode: 4 }],
    });
    const meshIdx = meshes.length - 1;

    nodes.push({ name: layer.name, mesh: meshIdx });
    childIndices.push(nodes.length - 1);
  }

  // Root node wrapping all named layers cleanly
  const rootNodeIdx = nodes.length;
  nodes.push({ name: 'YasMarina_2026', children: childIndices });

  const binBuffer = pad4(Buffer.concat(binChunks), 0);

  const gltf = {
    asset: {
      version: '2.0',
      generator: 'F1-3D-trackmaps Yas Marina 2026 Standalone Exporter',
      copyright: '2026 Yas Marina Circuit 3D Track Map (OpenF1 / OpenStreetMap / Architectural Miniature)',
    },
    scene: 0,
    scenes: [{ name: 'YasMarina_2026_Scene', nodes: [rootNodeIdx] }],
    nodes,
    meshes,
    materials,
    textures: textures.length ? textures : undefined,
    images: images.length ? images : undefined,
    samplers: samplers.length ? samplers : undefined,
    accessors,
    bufferViews,
    buffers: [{ byteLength: binBuffer.length }],
  };

  const jsonBuf = pad4(Buffer.from(JSON.stringify(gltf), 'utf8'), 0x20);
  const totalLen = 12 + 8 + jsonBuf.length + 8 + binBuffer.length;

  const header = Buffer.alloc(12);
  header.writeUInt32LE(0x46546c67, 0); // "glTF"
  header.writeUInt32LE(2, 4);
  header.writeUInt32LE(totalLen, 8);

  const jsonHdr = Buffer.alloc(8);
  jsonHdr.writeUInt32LE(jsonBuf.length, 0);
  jsonHdr.writeUInt32LE(0x4e4f534a, 4); // "JSON"

  const binHdr = Buffer.alloc(8);
  binHdr.writeUInt32LE(binBuffer.length, 0);
  binHdr.writeUInt32LE(0x004e4942, 4); // "BIN\0"

  const glb = Buffer.concat([header, jsonHdr, jsonBuf, binHdr, binBuffer]);
  return { glb, totalVerts, totalTris, layerCount: childIndices.length, textureCount: textures.length };
}

(async () => {
  fs.mkdirSync(OUT_DIR, { recursive: true });
  const srv = await startServer();
  const port = srv.address().port;
  const br = await chromium.launch({
    headless: true,
    args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist'],
  });
  const pg = await br.newPage({ viewport: { width: 1280, height: 800 } });
  const errors = [];
  pg.on('pageerror', e => errors.push(e.message));
  pg.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });

  await pg.goto(`http://127.0.0.1:${port}/#abu-dhabi`, { waitUntil: 'domcontentloaded' });
  await pg.waitForFunction(() => document.getElementById('loading').classList.contains('hide'), { timeout: 60000 });
  await pg.waitForTimeout(500);

  if (errors.length) {
    throw new Error('Runtime errors loading Yas Marina: ' + errors.join('; '));
  }

  // Extract exact visible meshes, textures, centerline & pitlane directly from live Three.js world
  const extracted = await pg.evaluate(() => {
    const w = window.__f1.world;
    const grp = w.group;
    grp.updateMatrixWorld(true);

    // Center XZ cleanly on the 2026 track bounding box so origin (0,0,0) is the track center!
    const P = w.P;
    let minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;
    for (let i = 0; i < P.n; i++) {
      if (P.x[i] < minX) minX = P.x[i];
      if (P.x[i] > maxX) maxX = P.x[i];
      if (P.z[i] < minZ) minZ = P.z[i];
      if (P.z[i] > maxZ) maxZ = P.z[i];
    }
    const ox = Math.round(((minX + maxX) * 0.5) * 100) / 100;
    const oz = Math.round(((minZ + maxZ) * 0.5) * 100) / 100;

    function toB64(typedArr) {
      const bytes = new Uint8Array(typedArr.buffer, typedArr.byteOffset, typedArr.byteLength);
      let bin = '';
      const CHUNK = 0x8000;
      for (let i = 0; i < bytes.length; i += CHUNK) {
        bin += String.fromCharCode.apply(null, bytes.subarray(i, i + CHUNK));
      }
      return btoa(bin);
    }

    // Semantic layer names matching the exact 41 meshes in buildWorld() for Yas Marina (ae-2009)
    // (Skip mesh 33 = flat 2D contact drop-shadow quad under the island)
    const LAYER_NAMES = {
      0: 'MainTrack_Asphalt',
      1: 'MainTrack_WhiteLines',
      2: 'MainTrack_Kerbs',
      3: 'PitLane_Asphalt',
      4: 'PitLane_WhiteLines',
      5: 'PitLane_Walls',
      6: 'PitLane_Kerbs',
      7: 'Turn1Tunnel_PortalsAndWalls',
      8: 'Turn1Tunnel_Interior',
      9: 'StartFinish_Line',
      10: 'StartGrid_Boxes',
      11: 'StartGantry_PostLeft',
      12: 'StartGantry_PostRight',
      13: 'StartGantry_Beam',
      14: 'StartGantry_Lights',
      15: 'Floodlights_Poles',
      16: 'Floodlights_Heads',
      17: 'Terrain_Island',
      18: 'Env_Grass',
      19: 'Env_GreyRunoff',
      20: 'Env_AltTrackAsphalt',
      21: 'Env_YasBlueRunoff',
      22: 'Env_PitEntrySandGore',
      23: 'Env_Kerbs_Red',
      24: 'Env_Kerbs_White',
      25: 'Env_Kerbs_Green',
      26: 'Barriers_Concrete',
      27: 'Barriers_Armco',
      28: 'Barriers_RedTecpro',
      29: 'Barriers_WhiteTecpro',
      30: 'Barriers_CatchFencing',
      31: 'Terrain_CrustSkirt',
      32: 'Terrain_BottomCap',
      33: null, // skip 2D drop shadow quad
      34: 'Buildings_Walls',
      35: 'Buildings_Roofs',
      36: 'Buildings_Trim',
      37: 'Buildings_Glass',
      38: 'Buildings_Garages',
      39: 'PalmTrees_Trunks',
      40: 'PalmTrees_Fronds',
    };

    const textures = [];
    const texMap = new Map();

    function encodeTexture(map, maxDim = 2048, preferPng = true) {
      if (!map || !map.image) return -1;
      const key = `${map.uuid}_${maxDim}_${preferPng}`;
      if (texMap.has(key)) return texMap.get(key);
      const img = map.image;
      const w0 = img.width || img.naturalWidth;
      const h0 = img.height || img.naturalHeight;
      const scale = Math.min(1, maxDim / Math.max(w0, h0));
      const tw = Math.max(1, Math.round(w0 * scale));
      const th = Math.max(1, Math.round(h0 * scale));
      const cv = document.createElement('canvas');
      cv.width = tw;
      cv.height = th;
      const ctx = cv.getContext('2d');
      ctx.drawImage(img, 0, 0, tw, th);
      const mime = preferPng ? 'image/png' : 'image/jpeg';
      const dataUrl = preferPng ? cv.toDataURL('image/png') : cv.toDataURL('image/jpeg', 0.92);
      const b64 = dataUrl.split(',')[1];
      textures.push({
        b64,
        mime,
        w: tw,
        h: th,
        wrapS: map.wrapS,
        wrapT: map.wrapT,
      });
      const idx = textures.length - 1;
      texMap.set(key, idx);
      return idx;
    }

    // Build an alpha lookup for Terrain_Island so we drop 100% transparent off-island triangles cleanly!
    function getAlphaSampler(map) {
      const img = map.image;
      const sw = 1024, sh = 1024;
      const cv = document.createElement('canvas');
      cv.width = sw;
      cv.height = sh;
      const ctx = cv.getContext('2d');
      ctx.drawImage(img, 0, 0, sw, sh);
      const data = ctx.getImageData(0, 0, sw, sh).data;
      return (u, v) => {
        const uu = Math.max(0, Math.min(1, u));
        const vv = map.flipY ? 1 - Math.max(0, Math.min(1, v)) : Math.max(0, Math.min(1, v));
        const px = Math.min(sw - 1, Math.floor(uu * sw));
        const py = Math.min(sh - 1, Math.floor(vv * sh));
        // Check 3x3 neighborhood so boundary triangles are NEVER clipped!
        let maxA = 0;
        for (let dy = -1; dy <= 1; dy++) {
          const yy = Math.max(0, Math.min(sh - 1, py + dy));
          for (let dx = -1; dx <= 1; dx++) {
            const xx = Math.max(0, Math.min(sw - 1, px + dx));
            const a = data[(yy * sw + xx) * 4 + 3];
            if (a > maxA) maxA = a;
          }
        }
        return maxA;
      };
    }

    // Multiply 4x4 matrix (column-major Float32Array)
    function mulMat4(a, b) {
      const o = new Float32Array(16);
      for (let c = 0; c < 4; c++) {
        for (let r = 0; r < 4; r++) {
          o[c * 4 + r] =
            a[0 * 4 + r] * b[c * 4 + 0] +
            a[1 * 4 + r] * b[c * 4 + 1] +
            a[2 * 4 + r] * b[c * 4 + 2] +
            a[3 * 4 + r] * b[c * 4 + 3];
        }
      }
      return o;
    }

    function invTranspose3(m) {
      // upper 3x3 cofactor / det
      const a00 = m[0], a01 = m[4], a02 = m[8];
      const a10 = m[1], a11 = m[5], a12 = m[9];
      const a20 = m[2], a21 = m[6], a22 = m[10];
      const b01 = a22 * a11 - a12 * a21;
      const b11 = -a22 * a10 + a12 * a20;
      const b21 = a21 * a10 - a11 * a20;
      let det = a00 * b01 + a01 * b11 + a02 * b21;
      if (Math.abs(det) < 1e-10) return [1, 0, 0, 0, 1, 0, 0, 0, 1];
      det = 1 / det;
      // transpose of inverse = cofactor matrix / det (row-major for multiplying v)
      return [
        b01 * det, b11 * det, b21 * det,
        (-a22 * a01 + a02 * a21) * det, (a22 * a00 - a02 * a20) * det, (-a21 * a00 + a01 * a20) * det,
        (a12 * a01 - a02 * a11) * det, (-a12 * a00 + a02 * a10) * det, (a11 * a00 - a01 * a10) * det,
      ];
    }

    const layers = [];
    let meshIdx = 0;

    grp.traverse(o => {
      if (!o.isMesh) return;
      const myIdx = meshIdx++;
      let vis = true, p = o;
      while (p) { if (!p.visible) { vis = false; break; } p = p.parent; }
      if (!vis) return;
      const name = LAYER_NAMES[myIdx] !== undefined ? LAYER_NAMES[myIdx] : `Layer_${myIdx}`;
      if (name === null) return;

      const g = o.geometry;
      const mat = Array.isArray(o.material) ? o.material[0] : o.material;
      const posAttr = g.getAttribute('position');
      if (!posAttr || posAttr.count === 0) return;
      const nrmAttr = g.getAttribute('normal');
      const uvAttr = g.getAttribute('uv');
      const colAttr = g.getAttribute('color');
      const indexAttr = g.index;
      const map = mat.map || null;

      const isTerrainIsland = name === 'Terrain_Island';
      const texIdx = map ? encodeTexture(map, isTerrainIsland ? 2048 : 1024, isTerrainIsland || mat.transparent || mat.alphaTest > 0) : -1;

      const instCount = o.isInstancedMesh ? o.count : 1;
      const wm = o.matrixWorld.elements;
      const repX = map ? map.repeat.x : 1;
      const repY = map ? map.repeat.y : 1;
      const offX = map ? map.offset.x : 0;
      const offY = map ? map.offset.y : 0;
      const flipY = map ? map.flipY : true;

      // Special case: Terrain_Island — prune 100% transparent off-island triangles cleanly!
      if (isTerrainIsland && map && indexAttr && uvAttr) {
        const sampleA = getAlphaSampler(map);
        const rawIdx = indexAttr.array;
        const keptIdx = [];
        for (let t = 0; t < rawIdx.length; t += 3) {
          const i0 = rawIdx[t], i1 = rawIdx[t + 1], i2 = rawIdx[t + 2];
          const u0 = uvAttr.getX(i0), v0 = uvAttr.getY(i0);
          const u1 = uvAttr.getX(i1), v1 = uvAttr.getY(i1);
          const u2 = uvAttr.getX(i2), v2 = uvAttr.getY(i2);
          const maxA = Math.max(
            sampleA(u0, v0), sampleA(u1, v1), sampleA(u2, v2),
            sampleA((u0 + u1) * 0.5, (v0 + v1) * 0.5),
            sampleA((u1 + u2) * 0.5, (v1 + v2) * 0.5),
            sampleA((u2 + u0) * 0.5, (v2 + v0) * 0.5),
            sampleA((u0 + u1 + u2) / 3, (v0 + v1 + v2) / 3)
          );
          if (maxA > 4) {
            keptIdx.push(i0, i1, i2);
          }
        }
        // Compact vertices
        const remap = new Int32Array(posAttr.count).fill(-1);
        const usedVerts = [];
        const newIdx = new Uint32Array(keptIdx.length);
        for (let k = 0; k < keptIdx.length; k++) {
          const oldV = keptIdx[k];
          let nv = remap[oldV];
          if (nv === -1) {
            nv = usedVerts.length;
            remap[oldV] = nv;
            usedVerts.push(oldV);
          }
          newIdx[k] = nv;
        }
        const vc = usedVerts.length;
        const outPos = new Float32Array(vc * 3);
        const outNrm = new Float32Array(vc * 3);
        const outUv = new Float32Array(vc * 2);
        const nm = invTranspose3(wm);
        for (let i = 0; i < vc; i++) {
          const ov = usedVerts[i];
          const vx = posAttr.getX(ov), vy = posAttr.getY(ov), vz = posAttr.getZ(ov);
          outPos[i * 3]     = wm[0] * vx + wm[4] * vy + wm[8]  * vz + wm[12] - ox;
          outPos[i * 3 + 1] = wm[1] * vx + wm[5] * vy + wm[9]  * vz + wm[13];
          outPos[i * 3 + 2] = wm[2] * vx + wm[6] * vy + wm[10] * vz + wm[14] - oz;

          let nx = nrmAttr ? nrmAttr.getX(ov) : 0;
          let ny = nrmAttr ? nrmAttr.getY(ov) : 1;
          let nz = nrmAttr ? nrmAttr.getZ(ov) : 0;
          const rnx = nm[0] * nx + nm[1] * ny + nm[2] * nz;
          const rny = nm[3] * nx + nm[4] * ny + nm[5] * nz;
          const rnz = nm[6] * nx + nm[7] * ny + nm[8] * nz;
          const nl = Math.hypot(rnx, rny, rnz) || 1;
          outNrm[i * 3] = rnx / nl; outNrm[i * 3 + 1] = rny / nl; outNrm[i * 3 + 2] = rnz / nl;

          const u = uvAttr.getX(ov) * repX + offX;
          const v = uvAttr.getY(ov) * repY + offY;
          outUv[i * 2] = u;
          outUv[i * 2 + 1] = flipY ? 1.0 - v : v;
        }
        layers.push({
          name,
          posB64: toB64(outPos),
          nrmB64: toB64(outNrm),
          idxB64: toB64(newIdx),
          uvB64: toB64(outUv),
          colB64: null,
          material: {
            color: [mat.color.r, mat.color.g, mat.color.b],
            roughness: mat.roughness ?? 1,
            metallic: mat.metalness ?? 0,
            opacity: mat.opacity ?? 1,
            transparent: !!mat.transparent,
            alphaTest: mat.alphaTest || 0,
            doubleSided: mat.side === 2,
            emissive: mat.emissive ? [mat.emissive.r * (mat.emissiveIntensity ?? 1), mat.emissive.g * (mat.emissiveIntensity ?? 1), mat.emissive.b * (mat.emissiveIntensity ?? 1)] : [0, 0, 0],
            texIdx,
          },
        });
        return;
      }

      // General Mesh or InstancedMesh (bake instances cleanly into a single standard glTF mesh!)
      const baseV = posAttr.count;
      const baseI = indexAttr ? indexAttr.count : baseV;
      const totalV = baseV * instCount;
      const totalI = baseI * instCount;

      const outPos = new Float32Array(totalV * 3);
      const outNrm = new Float32Array(totalV * 3);
      const outUv = uvAttr && map ? new Float32Array(totalV * 2) : null;
      const useVertCol = !!colAttr && !!mat.vertexColors;
      const hasColor = useVertCol || !!o.instanceColor;
      const outCol = hasColor ? new Float32Array(totalV * 3) : null;
      const outIdx = new Uint32Array(totalI);

      const instArr = o.isInstancedMesh ? o.instanceMatrix.array : null;
      const instColArr = o.instanceColor ? o.instanceColor.array : null;

      for (let k = 0; k < instCount; k++) {
        const m = instArr ? mulMat4(wm, instArr.subarray(k * 16, k * 16 + 16)) : wm;
        const nm = invTranspose3(m);
        const vOff = k * baseV;
        const iOff = k * baseI;
        const icr = instColArr ? instColArr[k * 3] : 1;
        const icg = instColArr ? instColArr[k * 3 + 1] : 1;
        const icb = instColArr ? instColArr[k * 3 + 2] : 1;

        for (let i = 0; i < baseV; i++) {
          const vx = posAttr.getX(i), vy = posAttr.getY(i), vz = posAttr.getZ(i);
          const vi = (vOff + i) * 3;
          outPos[vi]     = m[0] * vx + m[4] * vy + m[8]  * vz + m[12] - ox;
          outPos[vi + 1] = m[1] * vx + m[5] * vy + m[9]  * vz + m[13];
          outPos[vi + 2] = m[2] * vx + m[6] * vy + m[10] * vz + m[14] - oz;

          const nx = nrmAttr ? nrmAttr.getX(i) : 0;
          const ny = nrmAttr ? nrmAttr.getY(i) : 1;
          const nz = nrmAttr ? nrmAttr.getZ(i) : 0;
          const rnx = nm[0] * nx + nm[1] * ny + nm[2] * nz;
          const rny = nm[3] * nx + nm[4] * ny + nm[5] * nz;
          const rnz = nm[6] * nx + nm[7] * ny + nm[8] * nz;
          const nl = Math.hypot(rnx, rny, rnz) || 1;
          outNrm[vi] = rnx / nl; outNrm[vi + 1] = rny / nl; outNrm[vi + 2] = rnz / nl;

          if (outUv) {
            const u = uvAttr.getX(i) * repX + offX;
            const v = uvAttr.getY(i) * repY + offY;
            outUv[(vOff + i) * 2] = u;
            outUv[(vOff + i) * 2 + 1] = flipY ? 1.0 - v : v;
          }
          if (outCol) {
            const cr = useVertCol ? colAttr.getX(i) : 1;
            const cg = useVertCol ? colAttr.getY(i) : 1;
            const cb = useVertCol ? colAttr.getZ(i) : 1;
            outCol[vi] = cr * icr;
            outCol[vi + 1] = cg * icg;
            outCol[vi + 2] = cb * icb;
          }
        }

        if (indexAttr) {
          for (let t = 0; t < baseI; t++) {
            outIdx[iOff + t] = indexAttr.getX(t) + vOff;
          }
        } else {
          for (let t = 0; t < baseI; t++) {
            outIdx[iOff + t] = t + vOff;
          }
        }
      }

      layers.push({
        name,
        posB64: toB64(outPos),
        nrmB64: toB64(outNrm),
        idxB64: toB64(outIdx),
        uvB64: outUv ? toB64(outUv) : null,
        colB64: outCol ? toB64(outCol) : null,
        material: {
          color: [mat.color.r, mat.color.g, mat.color.b],
          roughness: mat.roughness ?? 1,
          metallic: mat.metalness ?? 0,
          opacity: mat.opacity ?? 1,
          transparent: !!mat.transparent,
          alphaTest: mat.alphaTest || 0,
          doubleSided: mat.side === 2,
          emissive: mat.emissive ? [mat.emissive.r * (mat.emissiveIntensity ?? 1), mat.emissive.g * (mat.emissiveIntensity ?? 1), mat.emissive.b * (mat.emissiveIntensity ?? 1)] : [0, 0, 0],
          texIdx,
        },
      });
    });

    // Also export 3D centerline & pit lane in the EXACT same centered coordinate frame!
    const centerline = [];
    for (let i = 0; i < P.n; i++) {
      centerline.push([
        +(P.x[i] - ox).toFixed(3),
        +P.y[i].toFixed(3),
        +(P.z[i] - oz).toFixed(3),
      ]);
    }
    const tr = window.TRACKS['ae-2009'];
    const pitRaw = tr.pit;
    const pitPts = [];
    const tu = tr.pitTu || [];
    for (let i = 0; i < pitRaw.length; i += 2) {
      const px = pitRaw[i], pz = pitRaw[i + 1];
      const idx = i / 2;
      const inTu = tu.some(([a, b]) => idx >= a && idx <= b);
      const py = inTu ? +(w.H(px, pz) - 4.4).toFixed(3) : +w.H(px, pz).toFixed(3);
      pitPts.push([+(px - ox).toFixed(3), py, +(pz - oz).toFixed(3)]);
    }

    return {
      originOffsetXZ: [ox, oz],
      lapLengthM: +P.L.toFixed(2),
      trackWidthM: w.meta.W * 2,
      pitWidthM: tr.pitW || 8,
      pitTunnels: tu,
      elevMinM: +Math.min(...P.y).toFixed(3),
      elevMaxM: +Math.max(...P.y).toFixed(3),
      cw: !!w.cw,
      textures,
      layers,
      centerline,
      pitPts,
    };
  });

  await br.close();
  srv.close();

  const res = buildGlb(extracted);
  fs.writeFileSync(OUT_GLB, res.glb);

  fs.writeFileSync(OUT_CENTERLINE, JSON.stringify({
    circuit: 'Yas Marina Circuit',
    layout: '2026 F1 Grand Prix',
    units: 'metres',
    axes: 'Y-up, -Z=north, XZ centered at origin (0,0)',
    origin_offset_xz: extracted.originOffsetXZ,
    lap_length_m: extracted.lapLengthM,
    track_width_m: extracted.trackWidthM,
    clockwise: extracted.cw,
    elevation_min_m: extracted.elevMinM,
    elevation_max_m: extracted.elevMaxM,
    point_count: extracted.centerline.length,
    points: extracted.centerline,
  }, null, 2));

  fs.writeFileSync(OUT_PITLANE, JSON.stringify({
    circuit: 'Yas Marina Circuit',
    layout: '2026 F1 Grand Prix',
    units: 'metres',
    axes: 'Y-up, -Z=north, XZ centered at origin (0,0)',
    origin_offset_xz: extracted.originOffsetXZ,
    pit_width_m: extracted.pitWidthM,
    tunnel_index_ranges: extracted.pitTunnels,
    point_count: extracted.pitPts.length,
    points: extracted.pitPts,
  }, null, 2));

  fs.writeFileSync(OUT_META, JSON.stringify({
    circuit: 'Yas Marina Circuit',
    grand_prix: 'Abu Dhabi Grand Prix',
    layout: '2026',
    file: 'yas-marina-2026.glb',
    size_bytes: res.glb.length,
    units: 'metres (1:1 real-world scale)',
    coordinate_system: 'Right-handed glTF 2.0 (Y-up, -Z=north, XZ centered at origin)',
    origin_offset_xz: extracted.originOffsetXZ,
    lap_length_m: extracted.lapLengthM,
    elevation_range_m: +(extracted.elevMaxM - extracted.elevMinM).toFixed(2),
    triangles: res.totalTris,
    vertices: res.totalVerts,
    layers: extracted.layers.map(l => l.name),
    textures: extracted.textures.map(t => ({ w: t.w, h: t.h, mime: t.mime })),
  }, null, 2));

  console.log(`Exported ${OUT_GLB}`);
  console.log(`  Size:      ${(res.glb.length / (1024 * 1024)).toFixed(2)} MB`);
  console.log(`  Layers:    ${res.layerCount}`);
  console.log(`  Triangles: ${res.totalTris.toLocaleString()}`);
  console.log(`  Vertices:  ${res.totalVerts.toLocaleString()}`);
  console.log(`  Textures:  ${res.textureCount} (${extracted.textures.map(t => `${t.w}x${t.h} ${t.mime}`).join(', ')})`);
  console.log(`  Origin XZ: [${extracted.originOffsetXZ.join(', ')}]`);
})();
