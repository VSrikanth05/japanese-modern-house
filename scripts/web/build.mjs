// node build.mjs <bake_dir>  -> exports/japanese_modern_house_walkable.glb + exports/walkthrough.html
import { NodeIO, PropertyType } from '@gltf-transform/core';
import { ALL_EXTENSIONS, EXTMeshoptCompression } from '@gltf-transform/extensions';
import { dedup, prune, join, flatten, quantize, reorder, textureCompress, weld } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer';
import sharp from 'sharp'; import esbuild from 'esbuild'; import fs from 'fs'; import path from 'path'; import { fileURLToPath } from 'url';

const here = path.dirname(fileURLToPath(import.meta.url)), root = path.resolve(here, '../..'), work = process.argv[2], htmlOnly = process.argv[3] === 'html';
const out = path.join(root, 'exports');
if (!htmlOnly) {
  await MeshoptEncoder.ready; await MeshoptDecoder.ready;
  const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
  const doc = await io.read(path.join(work, 'raw.glb'));
  doc.setLogger({ debug() {}, info() {}, warn: console.warn, error: console.error });
  // instanced meshes (chairs) must stay instanced: join() skips meshes used by several nodes
  await doc.transform(dedup({ propertyTypes: [PropertyType.TEXTURE, PropertyType.MATERIAL, PropertyType.ACCESSOR] }), flatten(), join({ keepMeshes: false, keepNamed: false }), weld(), prune({ keepAttributes: true }),
    textureCompress({ encoder: sharp, targetFormat: 'webp', resize: [1024, 1024], quality: 82, pattern: /^(?!gravel).*$/ }),
    textureCompress({ encoder: sharp, targetFormat: 'webp', resize: [4096, 4096], quality: 80, pattern: /^gravel/ }),
    reorder({ encoder: MeshoptEncoder }), quantize({ pattern: /^(NORMAL|TEXCOORD_1|_IRRAD)$/, quantizeNormal: 10, quantizeTexcoord: 16, quantizeGeneric: 12 }));
  doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE });
  let tris = 0, prims = 0;
  for (const n of doc.getRoot().listNodes()) for (const p of n.getMesh()?.listPrimitives() ?? []) { prims++; tris += p.getIndices().getCount() / 3; }
  await io.write(path.join(out, 'japanese_modern_house_walkable.glb'), doc);
  console.log('glb', (fs.statSync(path.join(out, 'japanese_modern_house_walkable.glb')).size / 1e6).toFixed(1), 'MB  draw prims', prims, 'tris', tris, 'textures', doc.getRoot().listTextures().length);
}
const lm = await sharp(path.join(work, 'lightmap.png')).webp({ quality: 92 }).toBuffer();
const js = (await esbuild.build({ entryPoints: [path.join(here, 'viewer.js')], bundle: true, minify: true, format: 'iife', write: false, target: 'es2022', define: {
  __SCENE__: fs.readFileSync(path.join(work, 'scene.json'), 'utf8'), __COLLISION__: fs.readFileSync(path.join(out, 'collision.json'), 'utf8'), __LIGHTMAP__: JSON.stringify('data:image/webp;base64,' + lm.toString('base64')) } })).outputFiles[0].text;
fs.writeFileSync(path.join(out, 'walkthrough.html'), fs.readFileSync(path.join(here, 'template.html'), 'utf8').replace('/*BUNDLE*/', () => js.replaceAll('</script', '<\\/script')));
console.log('html', (fs.statSync(path.join(out, 'walkthrough.html')).size / 1e6).toFixed(2), 'MB');
