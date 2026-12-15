# Orbit Copter

A 3D simulator of a 1970s-style tethered toy helicopter, the kind that flies in a circle on a 21-inch arm around a battery-powered base. The toy is modelled in Blender, the page is three.js, and all the sound is synthesized live with Web Audio.

![Blender render](blender/preview.png)

## Flying it

- **POWER** (left lever) sets the motor and so the rotor speed. More speed climbs, less sinks. It springs back to off when you let go, like the real toy's.
- **PITCH** (right lever): forward flies the copter forward round the circle, centre hovers, back makes it back up.
- Keyboard: `W`/`S` power, `↑`/`↓` pitch, `Space` centres pitch, `V` changes view.
- Lower the hook through an item's loop to catch it, then set it on the cardboard landing pad. It lets go when the load touches down and the hook goes slack.

Four missions: capsule recovery (capsule and skill rings), police chase (getaway car and road block), sea rescue (life raft and stretcher) and polar supply (crate and sled).

## How the toy works (and how the simulation models it)

The motor and four D cells sit in the base, and nothing in the copter is powered. A drive spring inside the arm spins the rotor. A rod in the arm, torsionally sprung, twists the copter forward or back for pitch. The arm is hinged in a turret that spins freely, and the levers reach the base through a plastic conduit with two cables. The physics covers thrust against weight about the arm hinge, centrifugal pull at speed, rotor inflow damping, ground effect, carpet friction, motor spin-up lag and D cells that run down.

## Phone remote

- **On claude.ai:** open the artifact on the TV, then open the same link on the phone with `#remote` on the end. They pair through the artifact room.
- **Hosted here (for example GitHub Pages):** the TV shows a 6-digit code. Open `remote.html` on the phone and type it in. Pairing goes through the relay WebSocket in `link.js`, with BroadcastChannel for two windows in the same browser.

## Files

| File | What it is |
| --- | --- |
| `index.html` | The simulator and the phone remote (`#remote`) |
| `link.js` | Relay link for pairing a phone off claude.ai |
| `remote.html` | Short address for the phone remote |
| `vertibird.json` | The model as embedded glTF (JSON), loaded by the page |
| `blender/build_vertibird.py` | Builds the whole playset in Blender and exports it |
| `blender/vertibird.glb` | The same model as binary glTF |
| `tests/autopilot.mjs` | Headless check that each mission can be flown and completed |

Rebuild the model with `pip install bpy` and then:

```
python blender/build_vertibird.py blender/vertibird.glb blender/preview.png
```

To make `vertibird.json` from the `.glb`, embed its binary chunk as a base64 data URI in `buffers[0].uri`.

This is an original toy in the genre. It is not a reproduction of any manufacturer's product, name or artwork.

## Install it on a phone

The site is an installable web app (manifest, icons and a service worker), so it opens full screen like an app and works offline after the first visit.

- **iPhone / iPad (Safari):** Share button, then **Add to Home Screen**.
- **Android (Chrome):** menu (⋮), then **Install app** (or **Add to Home screen**).

The phone remote (`remote.html`) installs as its own app, **Copter Remote**.
## Seen the tour? Suggest a change

This app gets better with ideas from the people who use it.

- **Suggest a change:** tap the button in the app, or [open a suggestion](https://github.com/markplaga/vertbird/issues/new?template=suggestion.yml). Approved ideas get built, with your name on them.
- **Show what you made:** post it in [Show and tell](https://github.com/markplaga/vertbird/discussions/categories/show-and-tell), or tag Mark's Workshop on Instagram.

### Ideas from the community

<!-- Add one line per shipped suggestion: - Feature name, suggested by @username (#issue) -->
_Yours could be first._
