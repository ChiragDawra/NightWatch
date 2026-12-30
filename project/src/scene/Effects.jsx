import { useEffect, useMemo } from 'react';
import { HalfFloatType, Source } from 'three';
import { useFrame, useThree } from '@react-three/fiber';
import { BloomEffect, EffectComposer, EffectPass, RenderPass } from 'postprocessing';
import { ComicEffect } from '../shaders/comicEffect.js';
import { G, damp } from '../game/runtime.js';

/** Render pass, then bloom and the finishing chain merged into one more pass. */
export function Effects({ tier }) {
  const { gl, scene, camera, size, viewport } = useThree();
  const s = useMemo(() => {
    const composer = new EffectComposer(gl, { frameBufferType: HalfFloatType, multisampling: Math.min(tier.msaa, gl.capabilities.maxSamples || 0) });
    const bloom = new BloomEffect({ mipmapBlur: true, intensity: 0.72, luminanceThreshold: 0.9, luminanceSmoothing: 0.4, radius: tier.name === 'high' ? 0.7 : 0.82, levels: tier.name === 'high' ? 7 : 3 });
    const comic = new ComicEffect();
    comic.uniforms.get('uAberration').value = tier.aberration;
    composer.addPass(new RenderPass(scene, camera));
    composer.addPass(new EffectPass(camera, bloom, comic));
    // postprocessing clones one DepthTexture for its three depth buffers, and
    // three r169 maps clones that share a Source onto a single GL texture. The
    // composer then blits depth onto itself. Separate sources, separate textures.
    for (const rt of [composer.outputBuffer, composer.depthRenderTarget]) {
      if (rt?.depthTexture) rt.depthTexture.source = new Source({ width: rt.width, height: rt.height });
    }
    return { composer, comic };
  }, [gl, scene, camera, tier]);

  useEffect(() => () => s.composer.dispose(), [s]);
  useEffect(() => {
    s.composer.setSize(size.width, size.height);
    s.comic.uniforms.get('uScale').value = Math.max(1, (size.height * viewport.dpr) / 900);
  }, [s, size, viewport.dpr]);

  useFrame((_, dt) => {
    const u = s.comic.uniforms;
    const fx = G.fx;
    u.get('uSpeed').value = G.reduced ? 0 : fx.speed;
    u.get('uBlur').value = fx.blur;
    u.get('uFocus').value = fx.focus;
    u.get('uAperture').value = tier.name === 'high' && fx.aperture > 0.02 ? fx.aperture : 0;
    fx.flash = damp(fx.flash, 0, 7, dt);
    u.get('uFlash').value = G.reduced ? 0 : fx.flash;
    u.get('uFade').value = fx.fade;
    s.composer.render(dt);
  }, 1);
  return null;
}
