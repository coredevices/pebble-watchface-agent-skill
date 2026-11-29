/**
 * PebbleKit JS Weather Template (Plugins API — Recommended, SDK 4.44+)
 *
 * Reads live weather from whichever weather plugin the user configured in the
 * Pebble mobile app (`weather/location`), honoring their chosen provider,
 * saved locations, and temperature units without needing any API key or polling.
 *
 * Requires package.json to have (Manifest Version 2, default in SDK 4.44+):
 *   "enableMultiJS": true,
 *   "messageKeys": ["TEMPERATURE", "CONDITIONS", "REQUEST_WEATHER"],
 *   "usesPermissions": [
 *     { "name": "Location", "reason": "To show the weather where you are", "required": true }
 *   ]
 *
 * Place this file at: src/pkjs/index.js
 */

var latestWeather = null;

function toCelsius(reading) {
  if (reading.unit === '°F') {
    return (reading.value - 32) * 5 / 9;
  }
  return reading.value;
}

function sendWeather() {
  if (!latestWeather) {
    return;
  }
  Pebble.sendAppMessage(
    latestWeather,
    function () { console.log('Weather info sent to Pebble successfully!'); },
    function (e) { console.log('Error sending weather info: ' + JSON.stringify(e)); }
  );
}

function subscribeToWeather() {
  Pebble.subscribeToSource({
    category: 'weather',
    item: 'location',
    properties: ['temperature', 'condition'],
    onData: function (envelope) {
      var here = envelope.instances[0];
      if (!here) {
        return;
      }
      // Any property or shape can be missing; always check before reading.
      var temp = here.properties.temperature && here.properties.temperature.numericValue;
      var cond = here.properties.condition && here.properties.condition.shortText;
      if (!temp || !cond) {
        return;
      }
      latestWeather = {
        TEMPERATURE: Math.round(toCelsius(temp)),
        CONDITIONS: cond.text,
      };
      sendWeather();
    },
    onError: function (err) {
      console.log('Weather unavailable: ' + err.code + ' ' + err.message);
    },
  });
}

Pebble.addEventListener('ready', function () {
  console.log('PebbleKit JS ready!');
  subscribeToWeather();
});

// Resend latest cached reading when the watch requests a refresh.
Pebble.addEventListener('appmessage', function (e) {
  if (e.payload && e.payload.REQUEST_WEATHER) {
    sendWeather();
  }
});
