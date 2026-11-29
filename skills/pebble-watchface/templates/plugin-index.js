/**
 * Pebble Plugin Starter (src/plugin/index.js)
 *
 * Runs on demand inside the Pebble mobile app (v2.0.0+) and pypkjs (v3.0+).
 * Do not persist state in module globals — store state in localStorage (or
 * Pebble.secureStorage for tokens/secrets).
 */

var STORE_KEY = 'plugin_config_v1';
var SOURCES = ['custom/status'];

function loadConfig() {
  try {
    return JSON.parse(localStorage.getItem(STORE_KEY)) || { label: 'Status', value: 42 };
  } catch (e) {
    return { label: 'Status', value: 42 };
  }
}

function saveConfig(cfg) {
  localStorage.setItem(STORE_KEY, JSON.stringify(cfg));
}

Pebble.registerSourceHandler(async function (request, respond) {
  if (request.category !== 'custom' || request.item !== 'status') {
    respond.error('PLUGIN_UNAVAILABLE');
    return;
  }

  var cfg = loadConfig();
  var text = String(cfg.value);

  respond.data({
    validUntilMs: Date.now() + 300 * 1000,
    instances: [
      {
        instanceId: 'default',
        properties: {
          name: { shortText: { text: cfg.label } },
          value: {
            shortText: { text: text },
            longText: { text: cfg.label + ': ' + text },
            numericValue: { value: Number(cfg.value) || 0, min: 0, max: 100 },
          },
        },
      },
    ],
  });
});

Pebble.registerActionHandler(async function (request, respond) {
  respond.error('INVALID_REQUEST', 'Unknown action: ' + request.action);
});

Pebble.registerConfigHandler(async function (message, respond) {
  switch (message && message.type) {
    case 'load':
      respond({ config: loadConfig() });
      return;
    case 'save': {
      var next = {
        label: String(message.label || 'Status').slice(0, 24),
        value: Number(message.value) || 0,
      };
      saveConfig(next);
      Pebble.refreshSources(SOURCES);
      respond({ ok: true, config: next });
      return;
    }
    default:
      respond({ error: 'Unknown message type' });
  }
});
