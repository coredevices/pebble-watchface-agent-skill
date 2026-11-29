/**
 * PebbleKit JS Weather Template (Direct Open-Meteo Fallback)
 *
 * Use templates/pkjs-weather.js (Pebble Plugins `weather/location`) by default.
 * Use this direct-HTTP template only when you specifically need custom Open-Meteo
 * fields not exposed by the weather plugin or must support pre-2.0 mobile apps.
 *
 * Requires package.json to have (Manifest Version 2, SDK 4.44+):
 *   "enableMultiJS": true,
 *   "capabilities": ["location"],
 *   "messageKeys": ["TEMPERATURE", "CONDITIONS", "REQUEST_WEATHER"],
 *   "usesPermissions": [
 *     { "name": "Location", "reason": "To look up weather where you are", "required": true },
 *     {
 *       "name": "Internet",
 *       "parameters": { "domains": ["api.open-meteo.com"] },
 *       "reason": "To fetch weather from Open-Meteo",
 *       "required": true
 *     }
 *   ]
 *
 * Place this file at: src/pkjs/index.js
 */

function weatherCodeToCondition(code) {
  if (code === 0) return 'Clear';
  if (code <= 3) return 'Cloudy';
  if (code <= 48) return 'Fog';
  if (code <= 55) return 'Drizzle';
  if (code <= 57) return 'Fz. Drizzle';
  if (code <= 65) return 'Rain';
  if (code <= 67) return 'Fz. Rain';
  if (code <= 75) return 'Snow';
  if (code <= 77) return 'Snow Grains';
  if (code <= 82) return 'Showers';
  if (code <= 86) return 'Snow Shwrs';
  if (code <= 99) return 'T-Storm';
  return 'Unknown';
}

function locationSuccess(pos) {
  var url = 'https://api.open-meteo.com/v1/forecast?' +
    'latitude=' + pos.coords.latitude +
    '&longitude=' + pos.coords.longitude +
    '&current=temperature_2m,weather_code';

  fetch(url)
    .then(function (resp) {
      if (!resp.ok) throw new Error('HTTP ' + resp.status);
      return resp.json();
    })
    .then(function (json) {
      var dictionary = {
        TEMPERATURE: Math.round(json.current.temperature_2m),
        CONDITIONS: weatherCodeToCondition(json.current.weather_code),
      };
      Pebble.sendAppMessage(
        dictionary,
        function () { console.log('Weather info sent to Pebble successfully!'); },
        function (e) { console.log('Error sending weather info: ' + JSON.stringify(e)); }
      );
    })
    .catch(function (err) {
      console.log('Open-Meteo fetch failed: ' + err);
    });
}

function locationError(err) {
  console.log('Error requesting location: ' + (err && err.message));
}

function getWeather() {
  navigator.geolocation.getCurrentPosition(
    locationSuccess,
    locationError,
    { timeout: 15000, maximumAge: 60000 }
  );
}

Pebble.addEventListener('ready', function () {
  console.log('PebbleKit JS ready!');
  getWeather();
});

Pebble.addEventListener('appmessage', function (e) {
  if (e.payload && e.payload.REQUEST_WEATHER) {
    getWeather();
  }
});
