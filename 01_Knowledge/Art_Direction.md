# Art Direction

## Environment
Stylized low-poly night-time Manhattan-like city block. Not photoreal.
Reference: blue-toned aerial skyline (cool, glowing windows, high density)
and painted Spider-Verse-style rooftop-street view (moody sky, neon
reflections). Buildings are modular kit pieces (see
`02_Standards/Geometry_Standards.md`), lighting is baked, not real-time.

## Character — original design, IP-safe
**This is a hard constraint, not a preference.** The avatar must be
visually distinct from Spider-Man at first glance:
- **Silhouette/mask:** different eye shape and head silhouette than the
  Spider-Man mask (no large white lens shapes on a fully red head).
- **Costume pattern:** no web-pattern texture across the body. Use a
  panel/circuit or geometric pattern instead — ties naturally to a
  "NightWatch" tech/vigilante theme.
- **Palette:** NightWatch blue/cyan + dark charcoal, not red/blue. This
  also visually unifies the character with the UI hologram color.
- **Name:** referred to only as "the NightWatch avatar" or a original name
  the project owner chooses — never "Spider-Man" in code, assets, or copy.
- **Movement reference only:** wall-crawling/swinging *motion* (weight,
  timing, silhouette-in-motion) is fine to reference for animation feel —
  motion style is not copyrightable the way a character design is. The
  *look* of the character must still be original.

## Hologram UI
Cyan/teal, semi-transparent, scanline + Fresnel glow treatment (see
`05_Specifications/05_UI_Hologram.md` for the exact shader approach).
Powers on with a short beep + flicker; powers off with a CRT-style
horizontal-line collapse — never a plain fade, that breaks the sci-fi read.
