# Pebble Plugins, Complications & Permissions Guide

> Verified against SDK 4.44, `pebble-tool` 5.3.0, `pypkjs` 3.1.0, Pebble mobile app 2.0.0+, and real examples in [coredevices/pebble-apps](https://github.com/coredevices/pebble-apps).
> Live docs:
> - Overview: https://developer.repebble.com/guides/plugins.md
> - Using & Writing Plugins: https://developer.repebble.com/guides/plugins/preview.md
> - Publishing & OAuth: https://developer.repebble.com/guides/plugins/publishing-plugins.md

A **plugin** is JavaScript inside a `.pbw` that runs **on the phone inside the Pebble mobile app**. It can ship alongside a watchface/watchapp in the same `.pbw`, or standalone as a **plugin-only** `.pbw` (`"projectType": "plugin"`, no watch binary).

A plugin exposes two things to watchfaces, watchapps, other plugins, and the Index 01 assistant:
- **Sources** — live data any app can read or subscribe to (e.g. weather, stocks, phone battery, Hue lights).
- **Actions** — operations with JSON Schema arguments any app can invoke (e.g. toggle a light, create a task, launch an app).

**Requirements:** SDK `4.44+`, `pebble-tool` `5.1.0+`, Pebble mobile app `2.0.0+`, and **Manifest Version 2** (default since SDK 4.44; legacy `manifestVersion: 1` apps receive `PERMISSION_DENIED` on all plugin calls).

---

## 1. Data Model: Categories, Items, Instances, Properties & Shapes

Sources are addressed semantically rather than by vendor:

```text
category (e.g. "home")
  item (e.g. "room_lights")
    instance (stable instanceId, e.g. "3"; display label in `name` property)
      property (e.g. "brightness")
        shape (e.g. numericValue -> { value: 64, unit: "%", min: 0, max: 100 })
```

Apps subscribe to `category` + `item` (e.g. `weather/location`), **not** a specific plugin. The Pebble app routes to the user's preferred plugin for that item (Settings -> Plugins -> Preferred sources), falling back to a built-in plugin or first by name. Pass `plugin: "<uuid>"` only when you intentionally depend on a specific plugin (such as your own `.pbw`'s plugin).

### Shapes

Every property exposes one or more standardized **shapes** representing the same reading so UIs can design around slots instead of specific data providers:

| Shape | Purpose | Payload |
|-------|---------|---------|
| `shortText` | Short label (~7 chars) | `{ text: "72°F" }` |
| `longText` | Single line of text | `{ text: "Partly cloudy" }` |
| `numericValue` | Number + optional unit/range | `{ value: 84, unit: "%", min: 0, max: 100 }` |
| `timestamp` | Epoch seconds UTC | `{ value: 1716940800 }` |
| `boolean` | On/off state | `{ value: true }` |
| `icon` | Monochrome 4-bpp bitmap | `{ pixels, palette, width, height }` (base64) |
| `image` | Color 4-bpp bitmap | `{ pixels, palette, width, height }` (base64) |

- Always null-check properties and shapes before using them — a missing property/shape means the plugin cannot serve it right now.
- `icon` and `image` are **only generated when the subscriber passes `iconPixelSize: { w, h }`** (capped at `260x260`).

### Series

Time-indexed or multi-point properties (like hourly/daily forecasts) use `series`:

```javascript
// Declared in manifest as: "hourly_temperature": ["series.numericValue", "series.shortText"]
hourly_temperature: {
  series: {
    start: 1729468800,   // epoch seconds UTC of values[0] (optional, paired with stepSec)
    stepSec: 3600,       // 3600 for hourly_*, 86400 for daily_*
    numericValue: { values: [14, 15, null, 16], unit: "°C" },
    shortText: { values: ["14°C", "15°C", null, "16°C"] }
  }
}
```

- **Never assume `values[0]` is "now"** — weather series start at local midnight. Compute the current/next slot from `start` and `stepSec`:
  ```javascript
  function nextIndexIn(series) {
    if (!series || series.start === undefined) return 0;
    return Math.floor((Date.now() / 1000 - series.start) / series.stepSec) + 1;
  }
  ```

---

## 2. Built-in Plugins & Standard Categories

Reuse standard category/item/property names whenever they fit so plugins remain swappable:

| Category | Items | Built-in / Notes |
|----------|-------|------------------|
| `weather` | `location` | Built-in (or user's chosen weather plugin). Needs `Location`. |
| `calendar` | `event` | Built-in. Default next 10 events (`limit` up to 200); includes `description` (`longText`, <=300 chars). Needs `Calendar`. |
| `phone` | `phone_state`, `find_my_phone` | Built-in. On iOS, `battery_level` steps in 5% increments. |
| `music` | `track` | Built-in (Android). Needs `ReadMusic` / `ControlMusic`. |
| `notifications` | `notification` | Built-in (Android). Needs `Notifications` (can be narrowed to specific packages). OTP codes arrive as `"Sensitive content"`. |
| `watch` | `switch_setting`, `number_setting`, `text_setting`, `app_setting`, `app` | Built-in. `watch/app` needs `ReadApps`; actions `launch_app` (`{ uuid }`) and `launch_previous_app` need `LaunchApps`. |
| `preferences` | `units`, `complications`, `weather_location` | Built-in. `units` and `complications` need no permission; `weather_location` needs `Location`. |
| `home` | `home_lights`, `room_lights`, `light` | Community/demo convention (e.g. Hue). |
| `finance` | `stock` | Community/demo convention (e.g. Stocks). |
| `notes` / `reminders` / `agent` | `destination`/`list`/`chats`, `configured` | Index 01 destinations (`create_note`, `create_reminder`, `send_to_agent`). |

### Standard `weather/location` Properties

One instance per saved location in the user's preferred order (`instances[0]` is primary), using the same `instanceId`s as `preferences/weather_location`:

- **Current/daily scalars:** `name`, `temperature`, `feels_like`, `high`, `low` (`shortText`/`longText`/`numericValue` in `°C` or `°F`), `condition`, `condition_code` (`sun`, `partly_cloudy`, `cloudy`, `light_rain`, `heavy_rain`, `light_snow`, `heavy_snow`, `rain_and_snow`, `unknown`; plus `icon`/`image` if `iconPixelSize` given), `uv_index`, `precipitation` (chance %), `humidity` (%), `wind_speed`, `wind_direction`, `utc_offset` (minutes east of UTC), `sunrise`/`sunset` (`timestamp`).
- **Series (local midnight start):** `hourly_temperature`, `hourly_condition`, `hourly_condition_code`, `hourly_precipitation` (%), `hourly_precipitation_amount` (mm); `daily_high`, `daily_low`, `daily_condition`, `daily_condition_code`, `daily_precipitation`, `daily_sunrise`, `daily_sunset`.
- To serve as the **watch's system weather provider** (Settings -> Weather), a weather plugin must provide at least `temperature`, `condition_code`, `utc_offset`, and today+tomorrow `daily_high`, `daily_low`, `daily_condition_code`, `daily_sunrise`, `daily_sunset`.

### Built-in `preferences` Sources

- **`preferences/units`** (no permission): single instance, all `shortText`: `locale` (e.g. `en-GB`), `temperature` (`°C`/`°F`), `distance` (`km`/`mi`), `wind_speed` (`km/h`/`mph`/`m/s`/`knots`), `pressure` (`hPa`/`inHg`), `precipitation` (`mm`/`in`), `clock` (`12h`/`24h`).
- **`preferences/complications`** (no permission): up to 5 user-ordered favorite readings configured in **Settings -> Plugins -> Complications**. Each instance has `category`, `item`, `property` (`shortText`) and `index` (`numericValue`). Subscribe to `category/item` and read `envelope.instances[index].properties[property]`.

---

## 3. Consuming Plugins from Watchfaces & Watchapps (PKJS)

> Currently, plugins are consumed from **PebbleKit JS** (`src/pkjs/index.js`) and forwarded to the watch via `AppMessage`. (Alloy apps can also pair with a PKJS file and forward plugin readings via `pebble/message`.)

### Three Integration Patterns

1. **Fixed source** — Hardcode `category`/`item` (e.g. `weather/location`). Works automatically with whichever provider the user installed.
2. **User-picked slots** — Call `Pebble.enumeratePlugins()` to inspect installed plugins, sources, properties, and declared shapes; let the user assign readings on your `configPage`.
3. **Zero-config complications** — Subscribe to `preferences/complications`, inspect declared shapes via `Pebble.enumeratePlugins()`, and fill your face's slots automatically with zero per-face setup.

### Subscribing to a Source

```javascript
var sub = Pebble.subscribeToSource({
  category: 'weather',
  item: 'location',
  properties: ['name', 'temperature', 'condition'], // optional hint
  iconPixelSize: { w: 48, h: 48 },                  // optional; omit if not drawing bitmaps
  limit: 10,                                        // optional; max instances (up to 200)
  onData: function (envelope) {
    // envelope: { pluginUuid, validUntilMs, instances: [{ instanceId, properties }] }
    var here = envelope.instances[0];
    if (!here) return;
    var temp = here.properties.temperature && here.properties.temperature.shortText;
    if (temp) Pebble.sendAppMessage({ TEMPERATURE: temp.text });
  },
  onError: function (err) {
    // err.code: PLUGIN_UNAVAILABLE | PERMISSION_DENIED | RATE_LIMITED | TIMEOUT | INVALID_REQUEST | UNKNOWN
    // Errors do NOT end the subscription; later updates can succeed.
    console.log('Weather error: ' + err.code + ' ' + err.message);
  },
});

// Call sub.unsubscribe() when re-subscribing or changing options.
```

### Invoking an Action

`plugin` (the target plugin's UUID) is **required** — actions never silently fall back to another plugin:

```javascript
const result = await Pebble.invokeAction({
  plugin: '<plugin-app-uuid>',
  action: 'set_on',
  args: { item: 'light', instanceId: '3', on: false },
});
// Success: { ok: true, text: "Kitchen off.", refreshed: ["home/light"] }
// Error:   { ok: false, code: "AUTH_REQUIRED" | "INVALID_ARGS" | "PERMISSION_DENIED" | ..., message: "..." }
```

### Sending 4-bpp Plugin Bitmaps (`icon` / `image`) to C

Nothing on the watch scales bitmaps, so follow the official `weather-face` / `complication-face` handshake pattern:
1. On PKJS `ready`, send a `{ hello: 1 }` ping; watch replies with its computed slot size (e.g. `imageSize: 40`).
2. PKJS subscribes with `iconPixelSize: { w: size, h: size }`, deduplicates by `bitmap.pixels`, and converts base64 `palette` and `pixels` to byte arrays via `atob()`.
3. On C, open a sufficiently large AppMessage inbox (`app_message_open(app_message_inbox_size_maximum(), 64)`) and decode the 4-bpp palettized bitmap row by row:

```c
static GBitmap *decode_plugin_bitmap(const Tuple *w_t, const Tuple *h_t,
                                     const Tuple *pal_t, const Tuple *pix_t) {
  GSize size = GSize(w_t->value->int32, h_t->value->int32);
  if (size.w <= 0 || size.h <= 0 || size.w > 64 || size.h > 64) return NULL;
  uint8_t *owned_palette = malloc(pal_t->length);
  if (!owned_palette) return NULL;
  memcpy(owned_palette, pal_t->value->data, pal_t->length);
  GBitmap *bmp = gbitmap_create_blank_with_palette(
      size, GBitmapFormat4BitPalette, (GColor *)owned_palette, true);
  if (!bmp) { free(owned_palette); return NULL; }

  uint16_t wire_stride = (size.w + 1) / 2;       // 4-bpp wire packing
  uint16_t mem_stride = gbitmap_get_bytes_per_row(bmp);
  uint8_t *dst = gbitmap_get_data(bmp);
  for (int row = 0; row < size.h; row++) {
    uint32_t offset = row * wire_stride;
    if (offset + wire_stride > pix_t->length) break;
    memcpy(dst + row * mem_stride, pix_t->value->data + offset, wire_stride);
  }
  return bmp;
}
// Draw with GCompOpSet so transparent background is preserved:
// graphics_context_set_compositing_mode(ctx, GCompOpSet);
// graphics_draw_bitmap_in_rect(ctx, bmp, frame);
```

---

## 4. Manifest Version 2 & Permissions

Since SDK 4.44, `pebble build` produces **Manifest Version 2** by default. Do **not** set `"manifestVersion": 1` (it is deprecated and fails the build if combined with `plugin`, `usesPermissions`, or `configPage`). Upgrade legacy projects with `pebble convert-manifest`.

### Declaring `usesPermissions` in `package.json`

Declare every permission your app/plugin/settings page needs under `pebble.usesPermissions` with a concise user-facing `reason` (<=2 lines) and `required` flag:

```json
"pebble": {
  "usesPermissions": [
    {
      "name": "Location",
      "reason": "To show the weather where you are",
      "required": true
    },
    {
      "name": "Internet",
      "parameters": { "domains": ["api.example.com"] },
      "reason": "To fetch your forecast",
      "required": true
    },
    {
      "name": "Internet",
      "parameters": { "domains": ["radar.example.com"] },
      "reason": "To show the optional rain radar",
      "required": false
    }
  ]
}
```

- **Built-in permissions:** `Internet` (scoped by `domains`; covers subdomains), `LocalNetwork` (LAN HTTP/WS), `Location`, `WatchMicrophone`, `Notifications` (optionally scoped by Android `packages`), `Calendar`, `Contacts`, `Timeline`, `ShowNotifications`, `ReadWatchSettings`, `WriteWatchSettings`, `ReadMusic`, `ControlMusic`, `LaunchApps`, `ReadApps`, `FindMyPhone`, `ReadFiles`, `WriteFiles`, `LegacyPebbleKit`, `Health`.
- **Apps that cannot exfiltrate data** (no network/companion permissions) can generally read sources without nagging; apps with `Internet`/`LocalNetwork` prompt on install for `required: true` permissions and on first use for `required: false`.
- **Custom plugin permissions:** A plugin can define its own under `plugin.definesPermissions`:
  ```json
  "definesPermissions": [
    { "name": "HomeControl", "label": "Control your lights", "kind": "write" }
  ]
  ```
  `kind` is `read`, `write`, `exfiltrating`, or `dangerous` (always prompted). Callers declare `{ "name": "HomeControl", "plugin": "<uuid>", "reason": "...", "required": true }` plus `InvokeAction` if the plugin can send data off-phone.
- **Runtime permission checks:**
  ```javascript
  const state = await Pebble.permissions.query('Internet/api.example.com');
  // "granted" | "prompt" | "denied" (does not trigger a prompt)
  ```
  Blocked `fetch()` calls reject with `err.name === 'NotAllowedError'`.

---

## 5. Writing a Plugin

Scaffold with `pebble new-project --plugin <name>`, or create the files directly (see `templates/plugin-*`).

### Project Layout (Plugin-Only)

```text
my-plugin/
├── package.json          # "projectType": "plugin", "plugin": {...}, "configPage": "src/config.html"
├── wscript               # minimal: ctx.pbl_bundle(binaries=[]) — or CMakeLists.txt
└── src/
    ├── plugin/index.js   # Pebble.registerSourceHandler / registerActionHandler / registerConfigHandler
    └── config.html       # optional bundled settings page
```

You can also **bundle a plugin inside a watchface or watchapp** (omit `"projectType": "plugin"`, keep `"watchapp": {...}`, and add the `"plugin": {...}` block to `package.json`). Your watchapp can read its own plugin with `plugin: "<your-uuid>"` while letting every other watchface and Index 01 reuse the same data.

### Manifest (`package.json` `pebble.plugin` block)

```json
"plugin": {
  "description": "What this plugin provides (also read by Index 01).",
  "script": "src/plugin/index.js",
  "sources": [
    {
      "category": "finance",
      "items": ["stock"],
      "properties": {
        "name": ["shortText"],
        "price": ["shortText", "longText", "numericValue"]
      },
      "supportsMultiple": true,
      "callerPermissions": [],
      "suggestedRefreshIntervalSec": 60
    }
  ],
  "actions": [
    {
      "name": "add_stock",
      "description": "Start tracking a ticker symbol.",
      "parameters": {
        "type": "object",
        "properties": { "symbol": { "type": "string", "minLength": 1 } },
        "required": ["symbol"],
        "additionalProperties": false
      },
      "targets": ["finance/stock"],
      "destructive": false,
      "requiresConfirmation": false,
      "callerPermissions": []
    }
  ],
  "oauth": { "myservice": {} }
}
```

### Plugin Runtime & APIs

- **Stateless / on-demand:** A plugin only runs during a source request, action invocation, or while its `configPage` is open. **Do not keep persistent state in JS globals** — use `localStorage` (shared with PKJS) or `Pebble.secureStorage` (encrypted in phone keystore, private to the plugin, async `getItem`/`setItem`/`removeItem`).
- **Source handler:**
  ```javascript
  Pebble.registerSourceHandler(async function (request, respond) {
    // request: { category, item, properties?, iconPixelSize?, limit?, first?, trigger? }
    // Use request.first to answer quickly from cache on initial open if needed.
    respond.data({
      validUntilMs: Date.now() + 60_000,
      instances: [/* { instanceId, properties: { ... } } */],
    });
  });
  ```
  *Strict validation:* Any undeclared or malformed shape is dropped and logged in `pebble logs`.
- **Action handler:**
  ```javascript
  Pebble.registerActionHandler(async function (request, respond) {
    // request: { action, args }
    respond.ok({ text: 'Done.', refreshed: ['finance/stock'] }); // triggers immediate re-read
  });
  ```
- **Chaining other plugins:** `await Pebble.readSource(req)` and `Pebble.subscribeSource(req)` (up to 8; re-call on each run; require at least the same `callerPermissions` of your own callers).
- **Push refresh after config change:** `Pebble.refreshSources(['finance/stock'])`.
- **Networking & sensors:** `fetch()`, short-lived `WebSocket`, `navigator.geolocation` (no WebView DOM APIs).
- **Appstore-brokered OAuth:** Declare `"oauth": { "<slug>": {} }`, register redirect URI via `pebble publish`, then `await Pebble.oauth.authorize("<slug>")` / `Pebble.oauth.refresh("<slug>", refreshToken)` and store tokens in `Pebble.secureStorage`. Client secrets never ship in the `.pbw`.
- **Phone file access (`ReadFiles`/`WriteFiles`):** Pick files/folders in `configPage` via `Pebble.showOpenFilePicker()` / `Pebble.showDirectoryPicker({ mode: 'readwrite' })`, pass the grant `id` to plugin, and access via `await Pebble.fileSystem.getHandle(id)` (standard File System Access API).
- **Timeline pins & watch notifications:** `Pebble.insertTimelinePin(pin)`, `Pebble.deleteTimelinePin(id)` (`Timeline`), `Pebble.showNotification({ layout, actions })` (`ShowNotifications`). Actions on pins/notifications can be `{ title: "Done", type: "pluginAction", action: "complete", args: { id: "42" }, inputArg: "text", replies: ["Yes", "No"] }`.

---

## 6. Bundled Settings Pages (`configPage`)

Instead of hosting a static page or using Clay's URL-hash close round-trip, bundle an HTML file right inside the `.pbw`:

```json
"pebble": {
  "configPage": "src/config.html"
}
```

- **Live two-way messaging while open:**
  ```javascript
  // In src/config.html (wait for ready before sending):
  Pebble.addEventListener('ready', async (e) => {
    // e.target is 'plugin' or 'pkjs'
    const state = await Pebble.sendMessage(e.target, { type: 'load' });
  });

  // In src/plugin/index.js:
  Pebble.registerConfigHandler((msg, respond) => respond({ ok: true }));

  // In src/pkjs/index.js:
  Pebble.addEventListener('configmessage', (e) => e.respond({ ok: true }));
  ```
- **Strict domain sandbox:** Everything `configPage` loads (scripts, CSS, fonts, images, `fetch`, WS) must be bundled locally or on a declared, allowed `Internet` domain — **never load external CDNs** without declaring them. (`LocalNetwork` does not apply to settings pages; proxy LAN calls through your plugin/PKJS.)
- **External links & appstore deep links:** Use `await Pebble.openUrl('https://...')` to open browser links safely. Links to `https://apps.repebble.com/<slug_id>` or `pebble://appstore/<id>` open directly inside the Pebble app.

---

## 7. Emulator Testing & Publishing Plugins

`pypkjs` 3.0+ hosts sideloaded plugins, built-in plugin fixtures (including Weather and Preferences in 3.0.4+), bundled `configPage`, and `Pebble.oauth` in the emulator:

```bash
pebble build                                   # packs plugin + configPage + validates manifest v2
pebble install --emulator emery                # sideloads app or plugin into emulator
pebble plugins                                 # list installed and built-in emulator plugins
pebble plugins remove <name-or-uuid>           # remove a sideloaded emulator plugin
pebble emu-app-config                          # open running app's OR current plugin project's configPage
pebble emu-set-location --lat 37.77 --lon -122.42  # set emulator GPS location
pebble emu-permission Location --deny          # test permission denial (--grant / --reset)
pebble logs --emulator emery                   # shows labelled plugin + PKJS + watch logs
pebble publish                                 # publish plugin (no screenshots needed; configures OAuth connectors)
```
