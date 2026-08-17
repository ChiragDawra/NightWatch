/**
 * TASK-003 — mark exported city materials as unlit.
 *
 * 02_Standards/Materials_Standards.md requires baked/unlit materials, and
 * 02_Standards/Performance_Budgets.md caps real-time lights at 0 on mobile.
 * A standard PBR material with no light in the scene renders black, so the
 * baked vertex colours would be invisible.
 *
 * glTF has no vertex-colour emission channel — COLOR_0 multiplies baseColor
 * only. KHR_materials_unlit makes baseColor * COLOR_0 the final shaded
 * result, which is exactly the baked look, with zero lights.
 *
 * Usage: node scripts/make_unlit.mjs <file.glb> [...]
 */
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, KHRMaterialsUnlit } from '@gltf-transform/extensions';
import draco3d from 'draco3dgltf';

const io = new NodeIO()
  .registerExtensions(ALL_EXTENSIONS)
  .registerDependencies({
    'draco3d.decoder': await draco3d.createDecoderModule(),
    'draco3d.encoder': await draco3d.createEncoderModule(),
  });

const files = process.argv.slice(2);
if (files.length === 0) {
  console.error('usage: node scripts/make_unlit.mjs <file.glb> [...]');
  process.exit(1);
}

for (const path of files) {
  const doc = await io.read(path);
  const unlit = doc.createExtension(KHRMaterialsUnlit).setRequired(false);

  let n = 0;
  for (const mat of doc.getRoot().listMaterials()) {
    mat.setExtension('KHR_materials_unlit', unlit.createUnlit());
    // baseColorFactor must stay white so the baked COLOR_0 is not
    // multiplied down a second time.
    mat.setBaseColorFactor([1, 1, 1, 1]);
    mat.setEmissiveFactor([0, 0, 0]);
    mat.setRoughnessFactor(1);
    mat.setMetallicFactor(0);
    n++;
  }

  await io.write(path, doc);
  console.log(`  ${path.split('/').pop()}: ${n} material(s) marked unlit`);
}
