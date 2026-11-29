---
name: pebble-watchface
description: Generate complete Pebble smartwatch watchfaces, watchapps (games, tools, touch/mic/speaker/web-API apps), and phone-side Plugins (data sources, complications, actions, bundled configPage), in C/C++ or Alloy (JavaScript), build PBW artifacts (Manifest v2, waf or CMake), and test in QEMU emulator. Produces ready-to-install PBW files and verifies them visually in the emulator.
compatibility: Requires the Pebble SDK (4.44 or later) and pebble-tool (5.1.0+ for plugins/mic/Manifest v2, 5.2.0+ for CMake, 5.3.0+ for flexible apps and pebble doctor), Python 3 with Pillow for icon and GIF scripts
metadata:
  author: coredevices
  sdk-version: "4.44"
  pebble-tool-version: "5.3.0"
  source: https://github.com/coredevices/pebble-watchface-agent-skill
---

# Pebble Watchface, Watchapp & Plugin Generator

Generate complete, buildable Pebble watchfaces, watchapps, and phone-side plugins with Manifest Version 2 permissions, full PBW artifact output, and QEMU/pypkjs testing.

**Default target platform: Emery (Pebble Time 2, 200x228 color rectangular display, 128 KiB app memory).**

## Step 0: Choose Project Type and Language

Two decisions before anything else:

### Watchface, Watchapp, or Plugin?

| | Watchface | Watchapp | Plugin (Phone-Side) |
|---|---|---|---|
| package.json | `"watchapp": {"watchface": true}` | `"watchapp": {"watchface": false}` | `"projectType": "plugin"` + `"plugin": {...}` (or bundle `"plugin"` inside a face/app) |
| Purpose | Passive time + complications display | Interactive: games, tools, viewers, voice/touch apps | Expose reusable data **sources** and **actions** to any watchface, watchapp, or Index 01 |
| Input | **No buttons or touch** (Up/Down = timeline, Select = launcher). Accel tap only | Full buttons + Touch (`emery`/`gabbro`) + Mic (`emery`/`flint`/`gabbro`) + Speaker (`flint`/`emery`) | Bundled `configPage` (live messaging), `pluginAction` on pins/notifications, action calls |
| Update driver | Tick timer (`MINUTE_UNIT`) + plugin subscriptions | Clicks, touch, `AppTimer` loops, plugin subscriptions/actions | Runs on demand per subscription refresh, action call, or open `configPage` |

- If the request involves buttons, menus, touch, microphone, games, or multiple screens -> **watchapp**. Read [references/watchapp-guide.md](references/watchapp-guide.md) first.
- If the request consumes weather/calendar/phone/complications OR exposes a reusable service/data source/action -> read [references/plugins-guide.md](references/plugins-guide.md) first. If an app fetches external service data, consider shipping a **plugin + watchapp/face in one `.pbw`** so every other watchface and Index 01 can reuse the data.

### C/C++ or Alloy (JavaScript)?

**Alloy runs JS on the watch (Moddable XS). It supports ONLY `emery` and `gabbro`.** Read [references/alloy-guide.md](references/alloy-guide.md) before implementing anything in Alloy.

| Prefer Alloy when... | Prefer C/C++ when... |
|---|---|
| Target is `emery`/`gabbro` only (the default) | Any older/B&W platform needed (`aplite`/`basalt`/`chalk`/`diorite`/`flint`) or flexible multi-platform builds |
| App uses direct web APIs (`fetch()` via `pebbleproxy`) or rapid UI iteration | Consuming Pebble Plugins cleanly via PKJS + C, or building games/animations needing max performance |
| Modern JS ergonomics wanted (`async/await`, `localStorage`, `Date`) | Needs `MenuLayer`/`ActionBarLayer`, Microphone API, Speaker API, App Glances, timeline, background workers |
| | Needs C++ (SDK 4.44 supports static constructors/destructors and `atexit()`) |

Note: Plugins are currently consumed from **PebbleKit JS** (`src/pkjs/index.js`); there is no direct watch-side C or Alloy plugin API yet. Both C and Alloy projects can pair with PKJS to subscribe to plugins and forward readings over `AppMessage` / `pebble/message`.

Default guidance: **standard watchfaces and web-API apps -> Alloy (or C + PKJS when using Plugins/Complications); plugin-powered faces, games, mic/speaker/menu apps, and multi-platform apps -> C; standalone data providers/integrations -> Plugin (`projectType: "plugin"`).** If the user names a language or type, use it.

## CRITICAL: End-to-End Delivery

This skill MUST produce a final `.pbw` file, test it, AND visually verify it looks correct.

Every watchface request follows this complete flow:

1. **Research** → [SUBAGENT] Gather requirements, study samples and tutorials
2. **Design** → [SUBAGENT] Plan architecture and visuals
3. **Implement** → Write ALL project files
4. **Build** → Run `pebble build` to generate PBW
5. **Test** → Run in QEMU, capture screenshot, visually verify with Read tool
6. **Iterate** → Fix issues until screenshot looks good
7. **Generate Assets** → Capture screenshots and rollover GIFs using `pebble screenshot`
8. **Deliver** → Report PBW location with verified screenshots and GIFs
9. **Publish** → (Optional) Publish to Pebble App Store with `pebble publish`

**Never stop until:**
- PBW is built successfully
- Screenshots captured from QEMU for emery platform
- Visual verification confirms it looks correct
- User receives the final artifacts

## Verify Your Work

Run this loop after every code change. Details for each step are in Phase 4 and Phase 5.

```bash
pebble build                                                  # compile; fix errors before going on
pebble install --emulator emery                               # boots the emulator if needed, installs, launches
pebble screenshot --no-open --emulator emery shot.png         # then view shot.png with the Read tool
pebble emu-button click select --emulator emery               # press a button (back, up, select, down)
pebble logs --emulator emery                                  # streams APP_LOG output; run in background, see Phase 5 Step 0
```

`pebble screenshot --all-platforms` builds and screenshots every platform in `targetPlatforms`; use it before publishing a multi-platform app. `--scale N` (integer upscale, also applied to GIF output) exists in pebble-tool releases that include https://github.com/coredevices/pebble-tool/pull/89; older versions reject it, so if the flag errors, use `--no-open` alone.

If the emulator misbehaves, `pebble kill` stops it and `pebble wipe` clears its stored data; then run `pebble install --emulator emery` again.

## API Documentation

Do not write API calls from memory. [references/live-docs.md](references/live-docs.md) lists the Markdown URL for every API area used by this skill; fetch the page when you need a signature, enum, or platform note. The full index is https://developer.repebble.com/llms.txt, and any page on developer.repebble.com has a Markdown twin at the same URL with `.md` appended.

## CRITICAL: Battery Efficiency

**ALWAYS use `MINUTE_UNIT` for `tick_timer_service_subscribe()`.** NEVER use `SECOND_UNIT` unless the user explicitly requests a seconds display. `SECOND_UNIT` causes the watchface to redraw every second, which drastically reduces battery life. Design all watchfaces to update on minute boundaries.

For animated watchfaces that use `app_timer_register()`, only run animations briefly (e.g., on a tap event or for a few seconds after minute change), then stop the timer. Continuous animation is acceptable only when the user explicitly requests it.

---

## Platform Reference

| Platform | Model | Resolution | Shape | Colors | App RAM | Extra Hardware (Watchapps) |
|----------|-------|------------|-------|--------|---------|----------------------------|
| **emery** | **Pebble Time 2** | **200x228** | **Rect** | **64-color** | **128 KiB** | Touch, Mic API, Speaker, HRM |
| gabbro | Pebble Round 2 | 260x260 | Round | 64-color | 128 KiB | Touch, Mic API |
| flint | Pebble 2 Duo | 144x168 | Rect | **B&W** | 64 KiB | Mic API, Speaker |
| basalt | Pebble Time / Steel | 144x168 | Rect | 64-color | 64 KiB | Dictation mic only |
| chalk | Pebble Time Round | 180x180 | Round | 64-color | 64 KiB | Dictation mic only |
| diorite | Pebble 2 | 144x168 | Rect | B&W | 64 KiB | Dictation mic, HRM (non-SE) |
| aplite | Pebble Classic / Steel | 144x168 | Rect | B&W | 24 KiB | — |

**Emery is the default target.** If the user wants multi-platform or `gabbro` (round) support, do it as a second pass after the emery version is finalized.
- Apps >64 KiB on `emery`/`gabbro` require firmware 4.40+ (SDK 4.44 uses 24-bit app headers).
- In `pebble-tool` 5.3.0+, `targetPlatforms` also accepts capability selectors (e.g. `"round"`, `"color~rect"`, `"rect~mic"`) and C projects can enable `"flexible": true` for display-independent flexible builds (`pebble doctor` checks C sources for platform lock-in).

## Manifest Version 2 & Permissions (SDK 4.44+)

`pebble build` builds **Manifest Version 2** by default. Legacy `manifestVersion: 1` apps **cannot use plugins, `usesPermissions`, `configPage`, or the Microphone API** (and `pebble build` fails if `manifestVersion: 1` is combined with them). Upgrade older projects with `pebble convert-manifest`.

- Declare all required permissions in `package.json` under `pebble.usesPermissions` with a short user-facing `reason` and `"required": true|false`:
  - `Location` — weather plugin (`weather/location`), `preferences/weather_location`, or `navigator.geolocation`
  - `Internet` (scoped by `parameters.domains`) — any external HTTP/WS host reached by PKJS, a plugin, or `configPage`
  - `LocalNetwork` — LAN devices (plugin/PKJS only; not available to `configPage`)
  - `WatchMicrophone` — `mic_capture_start()` / `mic_stream_to_phone_start()`
  - `Health` — `health_service_*` (C) or `pebble/health` (Alloy)
  - `Calendar`, `Contacts`, `Timeline`, `ShowNotifications`, `ReadMusic`/`ControlMusic`, `Notifications` (optionally per Android package), `LaunchApps`, `ReadApps`, `ReadFiles`/`WriteFiles`
- **No external CDNs in `configPage`** unless the domain is declared in `Internet` — bundle CSS/JS inline in your local `config.html`.
- See [references/plugins-guide.md](references/plugins-guide.md) for the full permissions model, custom `definesPermissions`, and `Pebble.permissions.query()`.

---

## Phase 1: Research [USE SUBAGENT — complex projects only]

**Skip subagents for simple projects.** If the request is covered by a template plus one reference doc (basic digital/analog face, single-screen app), read the template and relevant reference file directly and go straight to implementation. Spawn subagents only for complex projects: multi-screen apps, games with novel mechanics, heavy custom graphics, or unfamiliar API combinations.

**For complex projects, spawn a research subagent** using Agent tool with `subagent_type: "Explore"` to:

### Gather Requirements
Ask the user (use AskUserQuestion if unclear):
- **Type**: Digital, analog, animated, or artistic?
- **Elements**: Time, date, battery, weather, custom graphics?
- **Animation**: Static, subtle, or complex animations?
- **Weather/Web data**: Does it need weather or other internet data?

### Study Existing Code
The subagent should read and analyze:
- [templates/animated-watchface.c](templates/animated-watchface.c) — animated watchface patterns
- https://developer.repebble.com/tutorials/watchface-tutorial/part1.md — basic time + date
- https://developer.repebble.com/tutorials/watchface-tutorial/part4.md — weather via AppMessage + pkjs

Key patterns to extract:
- Data structures for animated elements
- Animation loop structure
- Drawing functions
- Memory management patterns
- Battery-aware throttling
- Weather/AppMessage communication (if needed)

Also have subagent read relevant reference docs:
- `references/live-docs.md` — URLs of the live API pages; fetch the ones the project needs
- `references/plugins-guide.md` — if consuming or writing Plugins, Complications, `usesPermissions`, or bundled `configPage`
- `references/animation-patterns.md`
- `references/drawing-guide.md`
- `references/watchapp-guide.md` — if building a watchapp (buttons, touch, microphone, speaker, menus, window stack, game loop)
- `references/alloy-guide.md` — if building in Alloy (JS)

---

## Phase 2: Design [USE SUBAGENT — complex projects only]

For simple projects, do the layout math below inline (it is mandatory either way). **For complex projects, spawn a planning subagent** using Agent tool with `subagent_type: "Plan"` to:

### Create Design Specification
- Screen layout for **emery (200x228)** rectangular display
- Element positions and sizes
- Animation behavior and timing (intervals, speeds)
- Color scheme (64-color palette)
- Data structures needed
- Layer hierarchy
- Whether weather/web data is needed (requires pkjs)

### CRITICAL: Layout Planning to Prevent Cropping
**You MUST calculate exact pixel positions to ensure nothing is cropped.**

For emery (200x228):
```
Available space: X: 0-199, Y: 0-227
Safe margins: 2-5 pixels from edges
```

For each visual element, calculate:
1. **Y position**: Where does it start vertically?
2. **Element height**: How tall is it?
3. **Bottom edge**: Y_position + height must be < 228 (with margin)

Example layout calculation for emery:
```
SCREEN_WIDTH = 200, SCREEN_HEIGHT = 228
Time text:     Y=60,  height=50  → bottom at 110 ✓
Date text:     Y=115, height=26  → bottom at 141 ✓
Weather:       Y=145, height=24  → bottom at 169 ✓
Battery bar:   Y=0,   height=3   → bottom at 3   ✓
```

**FAIL CONDITIONS to check in design:**
- Element bottom edge >= SCREEN_HEIGHT (228 for emery)
- Element right edge >= SCREEN_WIDTH (200 for emery)
- GPath points with negative offsets that extend beyond anchor point
- Elements positioned relative to SCREEN_HEIGHT without accounting for element size

### GPath Positioning Guide
GPaths use **relative coordinates from an anchor point**. Calculate carefully:

```c
// GPath points are RELATIVE to where you move_to
static GPoint castle_points[] = {
    {-35, 0},    // 35px LEFT of anchor, AT anchor Y
    {-35, -40},  // 35px left, 40px ABOVE anchor
    {35, 0},     // 35px RIGHT of anchor
};

// Anchor positioning calculation:
// If castle_points go from Y=0 to Y=-40 (40px tall, extending UP)
// And you want bottom of castle at Y=223 (5px margin from 228)
// Then anchor Y = 223 (the base of the castle)
gpath_move_to(castle_path, GPoint(SCREEN_WIDTH/2, 223));
```

### Architecture Planning
- What structs are needed?
- How many animated elements?
- Update interval (MINUTE_UNIT for tick, 50ms for brief animations)
- Memory pre-allocation strategy
- Does it need pkjs for weather/web data?

---

## Phase 3: Implementation

**Do this directly** (not a subagent) — write all files:

### Create Project Directory
```bash
mkdir -p /path/to/watchface-name/src/c
mkdir -p /path/to/watchface-name/resources
```

### Write ALL Required Files

**1. package.json** (REQUIRED — Manifest Version 2)
```json
{
  "name": "watchface-name",
  "author": "Author Name",
  "version": "1.0.0",
  "keywords": ["pebble-app"],
  "private": true,
  "dependencies": {},
  "pebble": {
    "displayName": "Watchface Display Name",
    "uuid": "GENERATE-NEW-UUID-HERE",
    "sdkVersion": "3",
    "enableMultiJS": true,
    "targetPlatforms": ["emery"],
    "watchapp": { "watchface": true },
    "usesPermissions": [],
    "resources": { "media": [] }
  }
}
```
Generate UUID: `python3 -c "import uuid; print(uuid.uuid4())"`

**If using the Weather Plugin (recommended)**, add to the `pebble` section:
```json
{
  "messageKeys": ["TEMPERATURE", "CONDITIONS", "REQUEST_WEATHER"],
  "usesPermissions": [
    { "name": "Location", "reason": "To show the weather where you are", "required": true }
  ]
}
```
**If calling an external web API directly** (instead of a plugin), declare every host in `usesPermissions` under `Internet` (`"parameters": { "domains": ["api.open-meteo.com"] }`). **If bundling a settings page**, add `"configPage": "src/config.html"` (see [references/plugins-guide.md](references/plugins-guide.md)).

**2. wscript or CMakeLists.txt** (REQUIRED — `wscript` works on every SDK; `CMakeLists.txt` is supported in `pebble-tool` 5.2.0+ and generated by default on newer SDKs; `pebble convert-project` ports `wscript` -> `CMakeLists.txt`; `PEBBLE_USE_WAF=1` forces waf)
```python
import os.path

top = '.'
out = 'build'

def options(ctx):
    ctx.load('pebble_sdk')

def configure(ctx):
    ctx.load('pebble_sdk')

def build(ctx):
    ctx.load('pebble_sdk')
    build_worker = os.path.exists('worker_src')
    binaries = []
    cached_env = ctx.env
    for platform in ctx.env.TARGET_PLATFORMS:
        ctx.env = ctx.all_envs[platform]
        ctx.set_group(ctx.env.PLATFORM_NAME)
        app_elf = '{}/pebble-app.elf'.format(ctx.env.BUILD_DIR)
        ctx.pbl_build(source=ctx.path.ant_glob('src/c/**/*.c'),
                      target=app_elf, bin_type='app')
        if build_worker:
            worker_elf = '{}/pebble-worker.elf'.format(ctx.env.BUILD_DIR)
            binaries.append({'platform': platform, 'app_elf': app_elf,
                             'worker_elf': worker_elf})
            ctx.pbl_build(source=ctx.path.ant_glob('worker_src/c/**/*.c'),
                          target=worker_elf, bin_type='worker')
        else:
            binaries.append({'platform': platform, 'app_elf': app_elf})
    ctx.env = cached_env
    ctx.set_group('bundle')
    ctx.pbl_bundle(binaries=binaries,
                   js=ctx.path.ant_glob(['src/pkjs/**/*.js',
                                         'src/pkjs/**/*.json']),
                   js_entry_file='src/pkjs/index.js')
```

**3. src/c/main.c** (REQUIRED)
Write complete watchface code following the design from Phase 2.

Use templates as starting points:
- [templates/animated-watchface.c](templates/animated-watchface.c) — animated watchfaces
- [templates/static-watchface.c](templates/static-watchface.c) — static/analog watchfaces
- [templates/weather-watchface.c](templates/weather-watchface.c) — watchfaces with weather data

**4. src/pkjs/index.js** (REQUIRED if consuming Plugins, Complications, or external web data)
Use [templates/pkjs-weather.js](templates/pkjs-weather.js) for the modern **Pebble Plugins** weather flow (recommended), or [templates/pkjs-weather-openmeteo.js](templates/pkjs-weather-openmeteo.js) if you specifically need direct Open-Meteo HTTP.

The PKJS file runs on the phone (QuickJS-ng in `pypkjs` 3.0+) and handles:
- Subscribing to Pebble Plugins via `Pebble.subscribeToSource()` (weather, complications, calendar, phone state, etc.)
- Discovering installed plugins/shapes via `Pebble.enumeratePlugins()` and invoking actions via `Pebble.invokeAction()`
- Handling live bundled `configPage` messages via `Pebble.addEventListener('configmessage', ...)`
- Direct `fetch()` / `XMLHttpRequest` to declared `Internet` domains when no plugin exists
- Sending/receiving watch messages via `Pebble.sendAppMessage()` and `appmessage` event

### Code Requirements
- `#include <pebble.h>`
- Implement `main()`, `init()`, `deinit()`
- Window with load/unload handlers
- `tick_timer_service_subscribe(MINUTE_UNIT, tick_handler)` — **ALWAYS MINUTE_UNIT**
- For brief animations: `app_timer_register()` with 50ms interval
- Pre-allocate GPath in window_load
- Destroy all resources in unload handlers
- Fixed-point math only (sin_lookup/cos_lookup)
- Use `layer_get_bounds()` for screen dimensions — don't hardcode sizes
- Register AppMessage callbacks BEFORE calling `app_message_open()`

### Watchapp Differences (C)

For watchapps (`"watchface": false`), see [references/watchapp-guide.md](references/watchapp-guide.md). Deltas from the watchface flow:
- Add `window_set_click_config_provider()` — buttons work
- Multi-screen: one Window per screen, push/pop on the window stack
- Games: AppTimer loop at ~33ms calling `layer_mark_dirty()`, raw click subscriptions for held buttons, cancel timer in window disappear
- MenuLayer/ScrollLayer call their own `*_set_click_config_onto_window()`
- Save state with `persist_*` in window disappear
- No MINUTE_UNIT constraint — apps redraw on input/timer, but still cancel timers when idle

### Alloy Implementation (instead of C)

For Alloy projects, see [references/alloy-guide.md](references/alloy-guide.md) — read it fully before writing files. Files:

```
project/
├── package.json          # from templates/alloy-package.json.template — "projectType": "moddable"
├── wscript               # SAME stock wscript as C projects (templates/wscript.template)
├── src/c/mdbl.c          # verbatim from templates/alloy-mdbl.c — never modify
├── src/embeddedjs/
│   ├── main.js           # all watch logic — start from templates/alloy-watchface.js
│   └── manifest.json     # from templates/alloy-manifest.json; register extra modules/fonts here
└── src/pkjs/index.js     # ONLY if networking (pebbleproxy) or Clay settings
```

Key rules:
- `targetPlatforms` must be `["emery"]` or `["emery", "gabbro"]` — nothing else
- Watchface: `watch.addEventListener("minutechange", draw)` — fires immediately on registration, no separate initial draw
- Watchapp buttons: `import Button from "pebble/button"` (apps only)
- Networking: `pebble package install @moddable/pebbleproxy` + 3-line pkjs shim, then watch-side `fetch()` works
- Animation: `setInterval(draw, 33)` for ~30fps; stop when done
- Extra JS module files MUST be registered in manifest.json `modules`

### Plugin Implementation (Phone-Side Data Sources & Actions)

For standalone plugins (`"projectType": "plugin"`) or plugins bundled inside a watchface/watchapp, read [references/plugins-guide.md](references/plugins-guide.md) fully before writing files. Scaffold with `pebble new-project --plugin <name>` or `scripts/create_project.py <name> --plugin`.

```text
my-plugin/
├── package.json          # from templates/plugin-package.json.template ("projectType": "plugin")
├── wscript               # from templates/plugin-wscript.template (binaries=[]) — or CMakeLists.txt
└── src/
    ├── plugin/index.js   # from templates/plugin-index.js (registerSourceHandler / ActionHandler / ConfigHandler)
    └── config.html       # from templates/plugin-config.html (bundled configPage, live Pebble.sendMessage)
```

Key plugin rules:
- Stateless on-demand runtime: never keep persistent state in globals — store config in `localStorage`, tokens/API keys in encrypted `Pebble.secureStorage`.
- Reuse standard categories (`weather/location`, `finance/stock`, `home/light`, `reminders/list`, `notes/destination`, `agent/chats`) and declare every returned shape in `package.json` (undeclared shapes are dropped).
- Bundle all `configPage` CSS/JS locally or declare every external domain in `usesPermissions` (`Internet`).
- Test in emulator with `pebble build && pebble install --emulator emery`, `pebble plugins`, `pebble emu-app-config`, `pebble emu-set-location`, `pebble emu-permission`, and `pebble logs`.

---

## Phase 4: Build PBW

### Run the Build
```bash
cd /path/to/watchface-name
pebble build
```

### Verify Build Success
```bash
ls -la build/*.pbw
```

### Handle Build Errors
If build fails:
1. Read error message
2. Fix C code (syntax, types, missing includes)
3. Run `pebble build` again
4. Repeat until successful

---

## Phase 5: Test in QEMU Emulator

**REQUIRED** — Must test AND visually verify before delivering.

### Step 0: Start Log Capture (before install)

`pebble logs` attached after launch misses startup output, streams forever, and block-buffers when redirected. Correct recipe — start BEFORE installing:

```bash
PYTHONUNBUFFERED=1 pebble logs --emulator emery > pebble-logs.txt 2>&1 &
echo $! > .pebble-logs.pid
```

When done testing, kill it: `kill $(cat .pebble-logs.pid)` — otherwise the streamer leaks and later runs write into a truncated file alongside the old process, corrupting logs.

Notes: an empty log file is normal for an app that doesn't log — it does not mean the attach failed. If this command boots the emulator, wait ~20s before `pebble install` (racing it causes `FileExistsError` on the emulator dir). Crash logs may only appear after relaunching the app.

### Step 1: Launch Emulator and Install
```bash
# Primary test - emery (Pebble Time 2, 200x228 color)
pebble install --emulator emery
```

Wait a few seconds for the watchface to load and render.

### Emulator Hygiene (common failure modes)

- **Screenshot shows a different app, an old watchface, or a crash dialog** → stale emulator state. Run `pebble kill && pebble wipe`, then reinstall. Do NOT debug your code based on a screenshot of someone else's app.
- **Install on an already-running emulator can land on the launcher** with your app highlighted but not launched — looks like a crash but isn't. Fix: `pebble emu-button click select --emulator emery`.
- **A crashed app also lands on the launcher** with the app highlighted. Distinguish by relaunching (click select) and watching the log file.
- **`libpebble2.exceptions.TimeoutError` on install/screenshot** after a crash → emulator wedged. `pebble kill && pebble wipe`, reinstall.

### Step 2: Capture Screenshot (MANDATORY)
```bash
pebble screenshot --no-open --emulator emery screenshot_emery.png
```

For a multi-platform project, `pebble screenshot --no-open --all-platforms` builds, installs and screenshots every platform in `targetPlatforms` in one run.

`pebble screenshot` does NOT create directories — `mkdir -p` any output dir first or you get a raw `FileNotFoundError` traceback.

### Step 3: Visual Verification (MANDATORY)

**Use the Read tool to view the screenshot image:**
```
Read tool: screenshot_emery.png
```

**CRITICAL: Perform thorough visual verification using this detailed checklist.**

#### A. Cropping Check (FAIL if any element is cut off)
- [ ] **All visual elements fully visible** — No element should be cut off at screen edges
- [ ] **Key graphics not clipped** — Main visual elements must be 100% within 200x228 bounds
- [ ] **No overflow at bottom** — Elements near y=228 must have margin
- [ ] **No overflow at sides** — Elements near x=0 or x=200 must have margin
- [ ] **Text not truncated** — All text fits within its designated area

#### B. Positioning Check (FAIL if layout doesn't match design)
- [ ] **Time in correct position** — Matches the designed location
- [ ] **Visual elements properly placed** — Each element appears where designed
- [ ] **Proportional spacing** — Elements have appropriate margins
- [ ] **Center alignment** — Centered elements are actually centered (x=100 center)

#### C. Color Scheme Check (FAIL if colors don't match design)
- [ ] **Primary colors correct** — Main colors match design spec
- [ ] **Contrast sufficient** — Text and elements are readable

#### D. Design Intent Check (FAIL if doesn't match user request)
- [ ] **Theme recognizable** — Watchface represents the requested theme
- [ ] **Key features prominent** — Main visual features are visible
- [ ] **Overall composition balanced** — Layout looks intentional

**STOP AND FIX if ANY check fails.** Do not proceed to delivery with visual issues.

### Step 4: Fix Issues and Re-test

If visual verification fails:

#### Fixing Cropping Issues
- **Bottom cropping**: Reduce Y coordinates, use `bounds.size.h - H - margin` formula
- **Side cropping**: Use `bounds.size.w / 2 - element_width / 2` for centering
- **Common mistake**: Hardcoding 144x168 values instead of using `layer_get_bounds()`

#### Iteration Process:
1. Identify which check(s) failed
2. Apply the specific fix
3. Rebuild: `pebble build`
4. Reinstall: `pebble install --emulator emery`
5. New screenshot: `pebble screenshot --no-open --emulator emery screenshot_emery.png`
6. Re-verify with Read tool
7. **Repeat until ALL checks pass**

### Step 5: Check Logs for Errors

Read the log file captured in Step 0 (`pebble-logs.txt`). Don't run bare `pebble logs` — it streams forever and blocks.

Look for:
- APP_LOG errors
- Crashes or exceptions
- Memory warnings

---

## Phase 6: Generate Assets

After the watchface passes visual verification, generate marketing assets.

### Capture Screenshots
```bash
pebble screenshot --no-open --emulator emery screenshot_emery.png
```

### Generate App Icons
```bash
python3 /path/to/skills/pebble-watchface/scripts/create_app_icons.py .
```

Creates `icon_80x80.png` and `icon_144x144.png` from the screenshot.

### Generate Preview GIFs (for animated watchfaces)
```bash
python3 /path/to/skills/pebble-watchface/scripts/create_preview_gif.py . --frames 8 --delay 400
```

Creates `preview_emery.gif` (and other platforms if their emulators are running).

**GIF caveats:**
- The script captures **every running emulator**, including stale ones from other projects — kill emulators for platforms you don't target first (`pebble kill` and reinstall on your target), and delete any GIFs for non-target platforms.
- A MINUTE_UNIT face produces a 1-frame static GIF (8 frames × 400ms never crosses a minute boundary; identical frames dedupe). That's expected — skip the GIF for static faces.
- For games/interactive apps, start gameplay first (`pebble emu-button click select`) so frames capture live play, not the menu.

---

## Phase 7: Deliver

### Report to User
After successful build AND visual verification:

1. **PBW Location**: `build/watchface-name.pbw`

2. **Verified Screenshots**: Show the captured screenshots
   - `screenshot_emery.png` — Primary emery display

3. **Preview GIFs** (if animated): `preview_emery.gif` in project root

4. **Visual Confirmation**: Describe what the watchface shows

5. **Install Commands**:
   - Emulator: `pebble install --emulator emery`
   - Device: `pebble install --cloudpebble`

6. **Publish**: Offer to publish to the Pebble App Store (see Phase 8)

7. **Gabbro support**: Suggest a second pass for round display (260x260) if the user wants it

---

## Phase 8: Publish to Pebble App Store (Optional)

If the user wants to publish, use the built-in `pebble publish` command.

### Prerequisites
```bash
# Login first (opens browser for Firebase OAuth)
pebble login

# Check login status
pebble login --status
```

### Interactive Publish (Recommended)
```bash
pebble publish
```

This will:
1. Build the PBW
2. Prompt for screenshot/GIF capture method
3. For new apps: prompt for name, description, category, icons
4. Upload to the Pebble App Store

### Non-Interactive Publish (CI)
```bash
pebble publish --non-interactive \
  --description "Your watchface description" \
  --release-notes "Initial release"
```

### Publish Flags
| Flag | Description |
|------|-------------|
| `--release-notes TEXT` | Release notes for this version |
| `--is-published` | Make release immediately visible |
| `--gif-all-platforms` | Capture rollover GIFs before upload (default: on) |
| `--no-gif-all-platforms` | Skip GIF capture |
| `--non-interactive` | No prompts, use flags/defaults |
| `--name NAME` | App name (new apps only) |
| `--description DESC` | Short description (required for new non-interactive) |
| `--category CAT` | Category: daily, tools, notifications, remotes, health, games |

---

## Weather, Complications & External Data Architecture

### 1. Recommended: Pebble Plugins (`weather/location`, `preferences/complications`, `preferences/units`)

Prefer **Pebble Plugins** over hardcoding weather APIs or location lookups. The Pebble mobile app already fetches weather from the user's chosen provider/locations and manages user-selected complications — your watchface works out of the box with zero API keys and no polling timer:

```text
Watch (C/Alloy) ←AppMessage→ Phone (PKJS) ←subscribeToSource→ Pebble App Plugin (weather / complications / custom)
```

- **Weather:** Subscribe to `weather/location` (`temperature`, `condition`, `condition_code`, `high`, `low`, `uv_index`, `precipitation`, `hourly_*`, `daily_*`). Declare `Location` in `usesPermissions` (see [templates/pkjs-weather.js](templates/pkjs-weather.js)).
- **Zero-config complications:** Subscribe to `preferences/complications` (up to 5 user-ordered favorite readings) + `preferences/units` (`°C`/`°F`, `12h`/`24h`, `locale`) — neither requires permissions! Inspect shapes via `Pebble.enumeratePlugins()`.
- **4-bpp plugin bitmaps (`icon`/`image`):** Request `iconPixelSize: { w, h }`, send bytes over `AppMessage` (open inbox with `app_message_inbox_size_maximum()`), and decode with `gbitmap_create_blank_with_palette(..., GBitmapFormat4BitPalette, ...)` — full code in [references/plugins-guide.md](references/plugins-guide.md).
- **Emulator:** `pypkjs` 3.0+ serves built-in Weather and Preferences fixtures automatically and grants declared permissions unless toggled with `pebble emu-permission`.

See https://developer.repebble.com/tutorials/watchface-tutorial/part4.md and [references/plugins-guide.md](references/plugins-guide.md).

### 2. Fallback: Direct HTTP (Custom APIs / Open-Meteo)

When you need a custom web API that has no plugin (or custom fields not in `weather/location`), fetch directly from `src/pkjs/index.js` (or `fetch()` in Alloy via `@moddable/pebbleproxy`) and **declare every domain in `usesPermissions`**:

```json
{
  "pebble": {
    "enableMultiJS": true,
    "capabilities": ["location"],
    "messageKeys": ["TEMPERATURE", "CONDITIONS", "REQUEST_WEATHER"],
    "usesPermissions": [
      { "name": "Location", "reason": "To look up weather where you are", "required": true },
      { "name": "Internet", "parameters": { "domains": ["api.open-meteo.com"] }, "reason": "To fetch weather from Open-Meteo", "required": true }
    ]
  }
}
```

See [templates/pkjs-weather-openmeteo.js](templates/pkjs-weather-openmeteo.js).

### C Side Pattern (AppMessage)
```c
// In init(), register callbacks BEFORE opening:
app_message_register_inbox_received(inbox_received_callback);
app_message_open(app_message_inbox_size_maximum(), 128);

// Receive weather data:
static void inbox_received_callback(DictionaryIterator *iterator, void *context) {
    Tuple *temp_tuple = dict_find(iterator, MESSAGE_KEY_TEMPERATURE);
    Tuple *cond_tuple = dict_find(iterator, MESSAGE_KEY_CONDITIONS);
    // Update display...
}

// Optional: ask PKJS to resend latest cached reading on demand (e.g. startup):
DictionaryIterator *iter;
if (app_message_outbox_begin(&iter) == APP_MSG_OK) {
    dict_write_uint8(iter, MESSAGE_KEY_REQUEST_WEATHER, 1);
    app_message_outbox_send();
}
```

### JS Side Pattern (src/pkjs/index.js — Weather Plugin)
```javascript
Pebble.addEventListener('ready', function () {
  Pebble.subscribeToSource({
    category: 'weather',
    item: 'location',
    properties: ['temperature', 'condition'],
    onData: function (envelope) {
      var here = envelope.instances[0];
      if (!here) return;
      var temp = here.properties.temperature && here.properties.temperature.numericValue;
      var cond = here.properties.condition && here.properties.condition.shortText;
      if (!temp || !cond) return;
      var c = temp.unit === '°F' ? (temp.value - 32) * 5 / 9 : temp.value;
      Pebble.sendAppMessage({ TEMPERATURE: Math.round(c), CONDITIONS: cond.text });
    },
    onError: function (err) { console.log('Weather error: ' + err.code); }
  });
});
```

### Visual Weather Reactions (C Side)

For visual weather reactions (sky color, particles, icons), either read `condition_code` directly from the weather plugin (`sun`, `partly_cloudy`, `cloudy`, `light_rain`, `heavy_rain`, `light_snow`, `heavy_snow`, `rain_and_snow`, `unknown`), request a plugin-rendered 4-bpp bitmap via `iconPixelSize`, or map condition strings on the C side:

```c
static int s_weather_code = -1;  // -1 = no data yet

// In inbox_received_callback, after reading CONDITIONS:
const char *c = cond_tuple->value->cstring;
if (strcmp(c, "Clear") == 0) s_weather_code = 0;
else if (strcmp(c, "Cloudy") == 0) s_weather_code = 2;
else if (strcmp(c, "Rain") == 0 || strcmp(c, "Showers") == 0) s_weather_code = 63;
else if (strcmp(c, "Snow") == 0) s_weather_code = 73;
else if (strcmp(c, "Fog") == 0) s_weather_code = 45;
else if (strcmp(c, "T-Storm") == 0) s_weather_code = 95;
else s_weather_code = 2;

// Then in draw functions, branch on s_weather_code:
if (s_weather_code == 0) { /* draw sun, blue sky */ }
else if (s_weather_code >= 61) { /* draw rain drops */ }
else if (s_weather_code >= 71) { /* draw snowflakes, white ground */ }
```

### Battery-Efficient Visual Variety

Even with `MINUTE_UNIT` updates (no animation timer), you can create visual variety by using deterministic math tied to the minute counter. Each minute tick increments a frame counter, and drawing functions use it to offset positions:

```c
static int s_frame = 0;  // incremented in tick_handler

// In draw function — "animated" rain/snow without a timer:
int rx = (i * 37 + s_frame * 7) % bounds.size.w;
int ry = 40 + (i * 23 + s_frame * 11) % sky_height;
```

This gives a different scene each minute without burning battery on sub-second redraws.

---

## Tutorial Reference

The C watchface tutorial is at https://developer.repebble.com/tutorials/watchface-tutorial/part1.md through `part6.md`:

| Part | What It Teaches |
|------|-----------------|
| part1 | Basic time + date display with system fonts |
| part4 | Weather via Pebble Plugins (`weather/location`) + PebbleKit JS + AppMessage |
| part6 | User settings via Clay configuration framework (for new projects, also consider bundled `configPage`) |

The source is at [coredevices/c-watchface-tutorial](https://github.com/coredevices/c-watchface-tutorial), and a copy is in `tutorials/c-watchface-tutorial/` when this skill is used from a clone of its repository.

The Alloy equivalent is [coredevices/alloy-watchface-tutorial](https://github.com/coredevices/alloy-watchface-tutorial) (part1 basic Poco face → part2 custom fonts → part3 battery/BT → part4 weather via watch-side fetch → part5 Quick View → part6 Clay settings + localStorage). Its part1 is captured verbatim in `templates/alloy-*`.

---

## Subagent Summary

| Phase | Subagent Type | Purpose |
|-------|---------------|---------|
| Research | `Explore` | Read samples, tutorials, extract patterns |
| Design | `Plan` | Create implementation plan for emery (200x228) |
| Implement | Direct | Write all project files |
| Build | Direct | Run `pebble build` |
| Test | Direct | Run in QEMU, screenshot, verify with Read tool |
| Iterate | Direct | Fix code until screenshot looks correct |
| Assets | Direct | Run `create_app_icons.py` and `create_preview_gif.py` |
| Deliver | Direct | Report PBW + screenshots + GIFs to user |
| Publish | Direct | Run `pebble publish` if user requests |

---

## Quick Reference

### Emery Screen Dimensions (Default Target)
| Property | Value |
|----------|-------|
| Width | 200 px |
| Height | 228 px |
| Shape | Rectangular |
| Colors | 64-color |
| Center X | 100 |
| Center Y | 114 |

### All Platform Dimensions
| Platform | Resolution | Shape | Color | Max App RAM |
|----------|------------|-------|-------|-------------|
| emery    | 200x228    | Rect  | 64-color | 128 KiB |
| gabbro   | 260x260    | Round | 64-color | 128 KiB |
| flint    | 144x168    | Rect  | B&W | 64 KiB |
| basalt   | 144x168    | Rect  | 64-color | 64 KiB |
| chalk    | 180x180    | Round | 64-color | 64 KiB |
| aplite   | 144x168    | Rect  | B&W | 24 KiB |
| diorite  | 144x168    | Rect  | B&W | 64 KiB |

### Key APIs
```c
// Drawing
graphics_fill_circle(ctx, center, radius);
graphics_draw_line(ctx, start, end);
graphics_fill_rect(ctx, rect, corner_radius, corners);
graphics_draw_arc(ctx, rect, scale_mode, angle_start, angle_end);
graphics_fill_radial(ctx, rect, scale_mode, inset, angle_start, angle_end);

// Fixed-point trig (NO FLOATS!)
sin_lookup(angle);  // 0 to TRIG_MAX_ANGLE (65536)
cos_lookup(angle);  // returns -TRIG_MAX_RATIO to +TRIG_MAX_RATIO
DEG_TO_TRIGANGLE(degrees);  // macro for conversion

// Time — ALWAYS USE MINUTE_UNIT
tick_timer_service_subscribe(MINUTE_UNIT, tick_handler);

// Screen dimensions — use dynamically, don't hardcode
Layer *window_layer = window_get_root_layer(window);
GRect bounds = layer_get_bounds(window_layer);
// bounds.size.w = 200 on emery, bounds.size.h = 228 on emery

// AppMessage (for weather/web data)
app_message_register_inbox_received(callback);
app_message_open(128, 128);
```

### Build, Diagnostics & Publishing Commands (`pebble-tool` 5.1–5.3)
```bash
pebble build                                              # Build PBW (waf or CMake; Manifest v2 default)
pebble install --emulator emery                           # Test in QEMU (supports --sunlight, --force)
pebble logs --emulator emery                              # View watch, PKJS, and labelled plugin logs
pebble screenshot --no-open --emulator emery shot.png     # Capture screen (--scale N, --all-platforms)
pebble plugins                                            # List installed & built-in emulator plugins
pebble plugins remove <name-or-uuid>                      # Remove a sideloaded emulator plugin
pebble emu-app-config                                     # Open running app's or current plugin's configPage
pebble emu-set-location --lat 37.77 --lon -122.42         # Set emulator GPS location
pebble emu-permission <Perm> --grant|--deny|--reset       # Test permission prompts/denials
pebble emu-mic [--tone 1000 | --noise | --file a.wav | --live]  # Feed emulator microphone (5.1+)
pebble convert-manifest                                   # Upgrade legacy project to Manifest v2
pebble convert-project                                    # Port wscript to CMakeLists.txt (5.2+)
pebble doctor                                             # Check C sources for display/platform lock-in (5.3+)
pebble compile-commands                                   # Generate build/compile_commands.json (5.1.1+)
python3 /path/to/skills/pebble-watchface/scripts/create_preview_gif.py . --frames 8
python3 /path/to/skills/pebble-watchface/scripts/create_app_icons.py .
pebble install --cloudpebble                              # Deploy to device
pebble login                                              # Login for publishing (or GitHub Actions OIDC)
pebble publish                                            # Publish app/plugin (+ OAuth connectors, --screenshots)
```

### Emulator Interaction Commands

**Button Presses** (`pebble emu-button`):
```bash
pebble emu-button click select --emulator emery
pebble emu-button click back --duration 2000 --emulator emery
```

**Accelerometer Tap** (`pebble emu-tap`):
```bash
pebble emu-tap --emulator emery
```

---

## Constraints

1. **No Floating Point** — Use sin_lookup/cos_lookup only
2. **Pre-allocate Memory** — Create GPath in window_load for static shapes (clock hands, fixed elements). Small dynamic shapes that change position each frame (e.g. character silhouettes at computed coordinates) can use create/destroy in draw functions — this is acceptable for paths with ~3-6 points
3. **MINUTE_UNIT Only** — Never use SECOND_UNIT unless explicitly requested
4. **Clean Resources** — Destroy in unload handlers
5. **NULL Checks** — Verify pointers before use
6. **Overflow Protection** — Use modulo on counters
7. **Dynamic Bounds** — Use `layer_get_bounds()` not hardcoded screen sizes
8. **Register Before Open** — AppMessage callbacks must be registered before `app_message_open()`

---

## File Checklist

Before building (C/C++ project):
- [ ] `package.json` with valid UUID, `"targetPlatforms": ["emery"]` (or capability selectors like `"round"`, `"color~rect"`), correct `watchapp.watchface` flag, and Manifest v2 `usesPermissions` (no `"manifestVersion": 1`)
- [ ] `wscript` or `CMakeLists.txt` build config
- [ ] `src/c/main.c` with complete code (`WatchMicrophone` declared if using Mic API; `Health` declared if using HealthService)
- [ ] `src/pkjs/index.js` (if consuming Plugins, Complications, or external web APIs)
- [ ] `src/config.html` (if `"configPage"` is set — no undeclared external CDN loads)
- [ ] `resources/` directory exists

Before building (Alloy project):
- [ ] `package.json` with valid UUID, `"projectType": "moddable"`, `targetPlatforms` ⊆ `[emery, gabbro]`, correct `watchapp.watchface` flag, and Manifest v2 `usesPermissions` (for `Internet`/`Location`/`Health`)
- [ ] `wscript` or `CMakeLists.txt`
- [ ] `src/c/mdbl.c` (verbatim boilerplate)
- [ ] `src/embeddedjs/main.js` + `src/embeddedjs/manifest.json` (extra modules/fonts registered; use `*-alpha`, never `*-mask`)
- [ ] `src/pkjs/index.js` with pebbleproxy shim (if networking), plugin subscriptions (if using Plugins), and `configPage` / Clay
- [ ] `@moddable/pebbleproxy` installed via `pebble package install` (if watch-side `fetch()`)

Before building (Plugin project):
- [ ] `package.json` with valid UUID, `"projectType": "plugin"`, Manifest v2 `usesPermissions` (with `reason` and `required`), and validated `"plugin": { "script", "sources", "actions" }`
- [ ] `wscript` (`ctx.pbl_bundle(binaries=[])`) or `CMakeLists.txt` (`project(... NONE)`)
- [ ] `src/plugin/index.js` using `Pebble.registerSourceHandler` / `registerActionHandler` / `registerConfigHandler` (state in `localStorage` / `Pebble.secureStorage`, never globals)
- [ ] `src/config.html` if `"configPage"` is declared (all assets bundled locally or on declared `Internet` domains)

Build: `pebble build`
Test: `pebble install --emulator emery` (for plugins: `pebble plugins` + `pebble emu-app-config`)
Screenshot: `pebble screenshot --no-open --emulator emery`
Output: `build/[name].pbw`
