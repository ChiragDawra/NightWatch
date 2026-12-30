# project/

The NightWatch web app: Vite, React and React Three Fiber.

```bash
npm install
npm run dev        # http://localhost:5173
npm run build      # static site in dist/
npm run preview    # serve dist/ on http://localhost:4173
```

## Where things are

| Folder | What it holds |
|---|---|
| `src/content.js` | Every word a visitor can read |
| `src/game/` | Movement, collision, street objects, traffic, weather, camera, sound |
| `src/scene/` | What gets drawn |
| `src/shaders/` | City, glass, street and avatar materials |
| `src/ui/` | HUD, guide app, panels, touch controls, text edition |
| `src/exhibits/` | The displays inside the buildings |
| `public/` | Models, textures and data written by `assets/blender/` |

## Address options

| Option | Effect |
|---|---|
| `?skip=1` | Start on the street, without the opening |
| `?quality=high` or `low` | Fix the graphics tier |
| `?text=1` | The whole portfolio as a plain page. Shown by itself when the browser has no WebGL 2; "Read as text" in the game goes to The Grand Wanderer instead (`TEXT_SITE` in `src/content.js`) |

## Project videos

1. Put the recording in `public/videos/` (H.264 `.mp4`, 1280 x 720 or 1920 x 1080).
2. Write its path under the project in `public/data/media.json`, for example
   `"video": "videos/sentinel-ops.mp4"`. `poster` and `captions` are optional.

The video then plays inside that project's building. Without one, visitors see
the display and the text, never an empty player.

## Tests

```bash
npx playwright test
```

Set `NW_BROWSER` to the path of an installed Chromium browser if Playwright has
none of its own.
