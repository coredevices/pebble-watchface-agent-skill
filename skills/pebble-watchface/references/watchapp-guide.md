# Watchapp Guide (C)

> API signatures below are a working subset. For the full API, fetch the live pages listed in [live-docs.md](live-docs.md) (start at https://developer.repebble.com/docs/c/User_Interface/Clicks/index.md).

Watchapps differ from watchfaces in one config flag plus interaction model. Build, wscript, emulator flow all identical.

## Config Difference

package.json: `"watchapp": { "watchface": false }`. That's it. Same `main()`/`init()`/`deinit()`/`app_event_loop()` skeleton.

| | Watchface | Watchapp |
|---|---|---|
| Launch | System (default face) | Launcher, Quick Launch, phone, wakeup, timeline action, worker |
| Exit | System (user presses button to leave) | BACK pops windows; app exits when stack empties; long-press BACK force-quits (not overridable) |
| Buttons | **None** — use accel taps | Full ClickHandler API |
| Status bar | Never | Optional StatusBarLayer |

`launch_reason()` → `APP_LAUNCH_USER/PHONE/WAKEUP/WORKER/QUICK_LAUNCH/TIMELINE_ACTION/...`
`exit_reason_set(APP_EXIT_ACTION_PERFORMED_SUCCESSFULLY)` before exit → returns user to watchface instead of launcher (one-shot action apps).

## Button Input

```c
static void select_click_handler(ClickRecognizerRef recognizer, void *context) { }

static void click_config_provider(void *context) {
  window_single_click_subscribe(BUTTON_ID_SELECT, select_click_handler);
  window_single_repeating_click_subscribe(BUTTON_ID_UP, 100, up_repeat_handler);  // fires while held
  window_long_click_subscribe(BUTTON_ID_DOWN, 500, long_down_handler, NULL);
  window_multi_click_subscribe(BUTTON_ID_SELECT, 2, 2, 300, true, double_click_handler);
  window_raw_click_subscribe(BUTTON_ID_UP, down_handler, up_handler, NULL);       // raw down/up for games
}

// in window setup:
window_set_click_config_provider(window, click_config_provider);
```

- Buttons: `BUTTON_ID_BACK/UP/SELECT/DOWN`.
- BACK: single-click overridable; no repeating/long handlers; long-press always terminates.
- `click_recognizer_get_button_id(recognizer)`, `click_number_of_clicks_counted(recognizer)` inside handlers.

## Window Stack (multi-screen apps)

```c
window_stack_push(window, true);     // animated slide
window_stack_pop(true);
window_stack_pop_all(true);
window_stack_get_top_window();
```

Each screen = one Window with own load/unload + click config provider. Push detail window on select; BACK pops automatically; app exits when stack empties.

## UI Components

### MenuLayer (scrolling list)

```c
static uint16_t get_num_rows(MenuLayer *ml, uint16_t section, void *ctx) { return 5; }
static void draw_row(GContext *ctx, const Layer *cell, MenuIndex *idx, void *data) {
  menu_cell_basic_draw(ctx, cell, "Title", "Subtitle", NULL);  // NULL = no icon
}
static void select_cb(MenuLayer *ml, MenuIndex *idx, void *ctx) { /* push detail window */ }

// window load:
s_menu = menu_layer_create(layer_get_bounds(window_get_root_layer(window)));
menu_layer_set_callbacks(s_menu, NULL, (MenuLayerCallbacks) {
  .get_num_rows = get_num_rows, .draw_row = draw_row, .select_click = select_cb,
});
menu_layer_set_click_config_onto_window(s_menu, window);   // wires UP/DOWN/SELECT
layer_add_child(window_get_root_layer(window), menu_layer_get_layer(s_menu));
// unload: menu_layer_destroy(s_menu);
```

### Menu → Detail data passing (standard idiom)

One reusable detail Window + a static selected-index; select stores the index and pushes; detail's load/update reads it:

```c
static int s_selected;
static Window *s_detail_window;

static void select_cb(MenuLayer *ml, MenuIndex *idx, void *ctx) {
  s_selected = idx->row;
  window_stack_push(s_detail_window, true);        // create once in init, reuse
}
// detail window .appear handler (fires every push):
static void detail_appear(Window *w) {
  text_layer_set_text(s_name_layer, ITEMS[s_selected].name);
  layer_mark_dirty(s_drawing_layer);               // update proc reads s_selected
}
```

Use `.appear` (not `.load`) for per-selection refresh — `.load` only fires on first push of a reused window.

### SimpleMenuLayer (static lists — less boilerplate)

`simple_menu_layer_create(frame, window, sections, num_sections, ctx)` with static (long-lived) `SimpleMenuSection{title, items, num_items}` / `SimpleMenuItem{title, subtitle, icon, callback}` arrays.

### ActionBarLayer (right-edge icon bar)

```c
s_action_bar = action_bar_layer_create();
action_bar_layer_set_icon(s_action_bar, BUTTON_ID_UP, s_icon_up);
action_bar_layer_set_click_config_provider(s_action_bar, click_config_provider);
action_bar_layer_add_to_window(s_action_bar, window);
// Content layers: width = bounds.size.w - ACTION_BAR_WIDTH (30 std, 34 emery/gabbro, 40 chalk)
```

### StatusBarLayer

```c
s_status_bar = status_bar_layer_create();   // STATUS_BAR_LAYER_HEIGHT (16 on rect)
status_bar_layer_set_colors(s_status_bar, GColorBlack, GColorWhite);
layer_add_child(window_layer, status_bar_layer_get_layer(s_status_bar));
// Content below: GRect(0, STATUS_BAR_LAYER_HEIGHT, w, h - STATUS_BAR_LAYER_HEIGHT)
```

### ScrollLayer

`scroll_layer_create(frame)` + `scroll_layer_set_content_size(sl, GSize(w, content_h))` (manual!) + `scroll_layer_add_child` + `scroll_layer_set_click_config_onto_window` (UP/DOWN auto-scroll).

### ActionMenu (hierarchical action picker)

`action_menu_level_create(n)` → `action_menu_level_add_action(level, "Label", cb, data)` → `action_menu_open(&(ActionMenuConfig){.root_level=..., .colors={...}})`. Destroy hierarchy with `action_menu_hierarchy_destroy`.

### Dialogs

No Dialog API. Pattern: Window + TextLayer (+ BitmapLayer icon), dismissed via BACK or AppTimer. `NumberWindow` is the only prebuilt input window.

## Game Loop Pattern

```c
#define FRAME_MS 33   // ~30fps

static void game_tick(void *data) {
  update_game_state();               // physics, read held-button flags
  layer_mark_dirty(s_game_layer);    // schedules redraw of LayerUpdateProc
  s_timer = app_timer_register(FRAME_MS, game_tick, NULL);
}

// drawing:
static void game_draw(Layer *layer, GContext *ctx) { /* graphics_* calls */ }
layer_set_update_proc(s_game_layer, game_draw);

// input: raw clicks set/clear flags read by game_tick
static void up_down(ClickRecognizerRef r, void *ctx) { s_up_held = true; }
static void up_up(ClickRecognizerRef r, void *ctx) { s_up_held = false; }
window_raw_click_subscribe(BUTTON_ID_UP, up_down, up_up, NULL);

// start in window appear; STOP in window disappear/unload:
app_timer_cancel(s_timer);
```

Tweens (non-game): `PropertyAnimation` via `property_animation_create_layer_frame(layer, &from, &to)` + `animation_schedule()`; custom via `AnimationImplementation.update` receiving 0..65535 progress.

Drawing note: the SDK has **no ellipse primitive**. Rings: `graphics_fill_circle` then punch out with a background-color fill_circle (or `graphics_draw_circle` for 1px outline). Tilted/elliptical shapes (e.g. Saturn's ring): GPath polygon, or stacked 1px horizontal lines with per-row width.

## App-Only Capabilities

### Persistent storage

```c
persist_write_int(KEY_SCORE, score);
int score = persist_read_int(KEY_SCORE);         // 0 if unset
persist_exists(KEY); persist_write_string/data/bool(...); persist_delete(KEY);
```

256 B max per value (`PERSIST_DATA_MAX_LENGTH`), ~4 KB total per app. Save game state in window disappear. (Also works in watchfaces.)

### Wakeup (scheduled app launches)

```c
WakeupId id = wakeup_schedule(timestamp, cookie, true);
wakeup_service_subscribe(wakeup_handler);        // if app running when it fires
// at launch: if (launch_reason() == APP_LAUNCH_WAKEUP) wakeup_get_launch_event(&id, &cookie);
```

Max 8 scheduled; since firmware 4.44, `wakeup_schedule()` only returns `E_RANGE` if within 1 minute of **the calling app's own** wakeups (other apps no longer block slots), and wakeups firing during stationary low-power mode now properly wake vibration and backlight. Store WakeupIds in persist.

### App Glances (launcher subtitle)

```c
app_glance_reload(glance_reload_cb, NULL);   // in window unload / before exit
// in cb: app_glance_add_slice(session, (AppGlanceSlice){
//   .layout = {.icon = ..., .subtitle_template_string = "..."},
//   .expiration_time = APP_GLANCE_SLICE_NO_EXPIRATION});
```

Not on aplite.

### Background workers

`worker_src/c/worker.c` with `#include <pebble_worker.h>`, own `main()` + `worker_event_loop()`. **10.5 kB limit**, no UI/AppMessage/resources/Microphone. `app_worker_launch()/kill()`, AppWorkerMessage for live comms, shared persist storage.

### Touch & Gesture Recognizers (`emery`, `gabbro` — watchapps only)

Watchfaces cannot receive touch input. Always check `touch_service_is_enabled()` (covers both non-touch hardware and user-disabled touch in Settings -> Display -> Touch) or guard compile-time code with `#ifdef PBL_TOUCH`:

```c
// Raw touch stream (subscribe in appear, unsubscribe in disappear for battery):
if (touch_service_is_enabled()) {
  touch_service_subscribe(touch_handler, NULL);  // TouchEvent_Touchdown / PositionUpdate / Liftoff
}
// Unsubscribe when screen disappears:
touch_service_unsubscribe();
```

For higher-level gestures (pan/drag/swipe/tap), disable the system touch bridge and attach recognizers to the window (the window owns and destroys them on unload):

```c
window_set_touch_bridge_disabled(window, true);
Recognizer *pan = pan_recognizer_create(pan_handler, NULL, PanAxis_Vertical);
window_attach_recognizer(window, pan);
```

`MenuLayer` already supports touch scrolling/selection when touch navigation is enabled. See https://developer.repebble.com/guides/events-and-services/touch.md.

### Microphone API (`emery`, `flint`, `gabbro` — foreground watchapps only, SDK 4.44+ / fw 4.44.3+)

Requires `"WatchMicrophone"` in `package.json` `usesPermissions` (Manifest v2). Not available on `basalt`/`chalk`/`diorite` even though they define `PBL_MICROPHONE` for dictation — check `#if defined(PBL_MICROPHONE) && !defined(PBL_SDK_FROZEN)`.

- **Stream to phone (PKJS):** `mic_stream_to_phone_start(handlers, ctx)` / `mic_stream_to_phone_stop()` / `mic_stream_to_phone_is_active()`. Delivers 16 kHz, 16-bit mono PCM to PKJS via `audiostreamstart`, `audiostream`, and `audiostreamstop` events.
- **Capture on watch:** `mic_capture_start(handlers, ctx)` / `mic_capture_stop()` / `mic_capture_is_active()`. Delivers 16 kHz (`MIC_CAPTURE_SAMPLE_RATE`) 16-bit mono PCM in 20 ms frames on-watch (e.g. level meters, tuners, clap detection).
- **Listening indicator:** Shrinks unobstructed area while active — lay out with `layer_get_unobstructed_bounds(layer)`. Use `layer_get_mic_accessory_bounds(layer, &rect)` on `emery` (~160x38) / `flint` (~114x30) to draw status next to the shrunk indicator (always `false` on `gabbro`).
- **Emulator testing:** `pebble emu-mic [--tone 1000 | --noise | --file speech.wav | --live]` and `pebble emu-permission WatchMicrophone --grant|--deny|--reset`.

### Speaker API (`flint`, `emery`)

Guard with `#ifdef PBL_SPEAKER` or check boolean return values (returns `false` on watches without a speaker or when busy). Prefer short tones/sequences over PCM streams for battery:

```c
speaker_play_tone(440, 250, 80, SpeakerWaveformSine);        // freq Hz, duration ms (<=10000), volume 0-100
speaker_play_notes(notes, ARRAY_LENGTH(notes), 80);          // SpeakerNote{midi_note, waveform, duration_ms, velocity}
speaker_play_tracks(tracks, ARRAY_LENGTH(tracks), 80);       // up to 4 polyphonic voices (+ optional SpeakerSample)
speaker_stream_open(SpeakerPcmFormat_16kHz_16bit, 80);       // speaker_stream_write() + speaker_stream_close()
speaker_stop();
speaker_set_finish_callback(on_finished, NULL);
```

See https://developer.repebble.com/guides/events-and-services/speaker.md.

### Health Permission (`health_service_*`)

Declare `"Health"` in `package.json` `usesPermissions` whenever your watchapp, watchface, or worker uses `health_service_*` (or Alloy `pebble/health`). Modern SDK builds enforce declaring `Health` under Manifest v2.

### Plugins, Web APIs & Bundled `configPage` (PKJS + AppMessage)

- Prefer **Pebble Plugins** (`Pebble.subscribeToSource`, `Pebble.enumeratePlugins`, `Pebble.invokeAction`) over bespoke API keys whenever a plugin category fits — see [plugins-guide.md](plugins-guide.md).
- Apps commonly use bigger AppMessage buffers (required for 4-bpp plugin bitmaps): `app_message_open(app_message_inbox_size_maximum(), app_message_outbox_size_maximum())`. Register callbacks before open.
- Declare all `Internet` domains, `Location`, `LocalNetwork`, etc. in `usesPermissions` (Manifest v2).

## Memory Limits (code + heap) & C++ Support

| Platform | Limit | Notes |
|---|---|---|
| aplite | 24 KB | |
| basalt / chalk / diorite / flint | 64 KB | `flint` is B&W (144x168) |
| emery / gabbro | **128 KB** | Apps >64 KiB require firmware 4.40+ (SDK 4.44 24-bit app headers) |
| background worker | 10.5 KB | |

- **C++ support (SDK 4.44+):** C++ static constructors/destructors, `__attribute__((constructor))`/`__attribute__((destructor))`, and `atexit()` handlers run automatically (constructors before `main()`, destructors/`atexit()` after `main()` returns).
- **Firmware 4.44 UI fixes:** `layer_get_unobstructed_bounds()` now accounts for non-zero layer origins; Supplementary PUA-A (U+F0000–U+FFFFD, e.g. Nerd Fonts) renders in custom fonts.
- Use `heap_bytes_free()` when debugging. Per-platform code: `PBL_IF_ROUND_ELSE()`, `PBL_IF_COLOR_ELSE()`, `#ifdef PBL_PLATFORM_EMERY`. Always use `ACTION_BAR_WIDTH`/`STATUS_BAR_LAYER_HEIGHT` macros, never hardcode. Run `pebble doctor` (`pebble-tool` 5.3.0+) to spot platform/display lock-in.
