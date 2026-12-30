"""Packs the scanned surfaces (Poly Haven, CC0) for the city shader.

    blender -b --factory-startup -P build_surfaces.py

The runtime cuts each file into the layers of one texture array, so the whole
city still draws with a single material. Layer k belongs to surface id k + 1
of city_core.py. Layers are stacked top to bottom:

    city-color.webp    sqrt(ratio / 4), ratio = scan * AO / its own mean, so a
                       brick wall keeps the paint and the light of the bake
    city-normal.webp   normal x, normal y (up), roughness

`-low` files hold 512 px layers instead of 1024.
"""

import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "source", "surfaces")
OUT = os.path.join(HERE, "..", "..", "project", "public", "textures")
LAYERS = ["grey_plaster", "red_brick_03", "brick_wall_006", "concrete_wall_008", "granite_tile", "painted_metal_shutter",
          "corrugated_iron", "rusty_metal_02", "concrete_floor_worn_001", "asphalt_02", "pavement_02"]


def read(name, size):
    im = bpy.data.images.load(os.path.join(SRC, name))
    im.colorspace_settings.name = "Non-Color"
    w, h = im.size
    px = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    bpy.data.images.remove(im)
    k = w // size
    return px.reshape(size, k, size, k, 4).mean(axis=(1, 3))[..., :3]


def linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def save(px, name, quality):
    h, w = px.shape[:2]
    im = bpy.data.images.new(name, w, h, is_data=True)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(px, 0, 1)
    im.pixels.foreach_set(rgba.ravel())
    im.file_format = "WEBP"
    im.filepath_raw = os.path.abspath(os.path.join(OUT, name))
    im.save(quality=quality)
    bpy.data.images.remove(im)
    print(f"{name} {w}x{h} {os.path.getsize(os.path.join(OUT, name)) / 1e6:.2f} MB")


def main():
    colors, normals = [], []
    for name in LAYERS:
        c = linear(read(name + "_color.jpg", 1024))
        arm = read(name + "_arm.jpg", 1024)
        c = c * (0.35 + 0.65 * arm[..., :1])
        ratio = c / np.maximum(c.mean(axis=(0, 1), keepdims=True), 1e-4)
        colors.append(np.sqrt(np.clip(ratio, 0, 4) / 4))
        n = read(name + "_normal.jpg", 1024)
        normals.append(np.concatenate([n[..., :2], arm[..., 1:2]], axis=2))
        print(name, "mean", np.round(c.mean(axis=(0, 1)), 3), "roughness", round(float(arm[..., 1].mean()), 2))
        sys.stdout.flush()
    # Blender stores the bottom row first, so the first layer goes last
    colors, normals = np.concatenate(colors[::-1]), np.concatenate(normals[::-1])
    save(colors, "city-color.webp", 76)
    save(normals, "city-normal.webp", 80)

    def half(a):
        h, w, d = a.shape
        return a.reshape(h // 2, 2, w // 2, 2, d).mean(axis=(1, 3))
    save(half(colors), "city-color-low.webp", 74)
    save(half(normals), "city-normal-low.webp", 78)


main()
