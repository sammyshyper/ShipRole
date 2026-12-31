import * as maplibregl from 'https://unpkg.com/maplibre-gl@6.16.0/dist/maplibre-gl.mjs';

const element = document.getElementById('job-location-picker');
if (element) {
  // Read the form fields used to save the map point.
  const latitude = document.getElementById('id_latitude');
  const longitude = document.getElementById('id_longitude');
  const city = document.getElementById('id_city');
  const state = document.getElementById('id_state');
  const officeAddress = document.getElementById('id_office_address');
  const officePin = document.getElementById('id_office_pin_confirmed');
  const button = document.getElementById('find-job-city');
  const status = document.getElementById('job-location-status');
  const form = element.closest('form');
  // Start at the saved point when editing an existing job.
  const existing = latitude.value && longitude.value
    ? [Number(longitude.value), Number(latitude.value)] : null;
  const map = new maplibregl.Map({
    container: element,
    style: 'https://tiles.openfreemap.org/styles/liberty',
    center: existing && existing.every(Number.isFinite) ? existing : [-98.35, 39.5],
    zoom: existing && existing.every(Number.isFinite) ? 10 : 3.5,
    maxZoom: 18,
  });
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-left');
  // Keep coordinate entry usable if street tiles fail to load.
  map.on('error', () => {
    if (!map.isStyleLoaded()) status.textContent = 'Street map unavailable. You can still enter coordinates manually.';
  });

  let marker = null;
  // A map click confirms an office; a city search stays approximate.
  function place(coordinates, updateFields = true, exactOffice = true) {
    if (marker) marker.remove();
    marker = new maplibregl.Marker({ color: '#124066' }).setLngLat(coordinates).addTo(map);
    officePin.value = exactOffice ? 'true' : 'false';
    if (updateFields) {
      longitude.value = coordinates[0].toFixed(6);
      latitude.value = coordinates[1].toFixed(6);
    }
    status.textContent = exactOffice
      ? 'Office pin placed. Save the job to show candidates this exact location.'
      : 'City center found. Click the office building on the map for an exact pin.';
  }
  if (existing && existing.every(Number.isFinite)) {
    // Preserve the saved exact/approximate label on edit.
    place(existing, false, officePin.value.toLowerCase() === 'true');
  }
  // Clicking the map places the recruiter's office pin.
  map.on('click', (event) => place([event.lngLat.lng, event.lngLat.lat]));

  // Changing the city invalidates coordinates from the old city.
  function clearOldPoint() {
    latitude.value = '';
    longitude.value = '';
    officePin.value = 'false';
    if (marker) marker.remove();
    marker = null;
    status.textContent = 'Find the new city or click the map to update the pin.';
  }
  city.addEventListener('input', clearOldPoint);
  state.addEventListener('input', clearOldPoint);
  for (const field of [latitude, longitude]) {
    // Manual coordinate edits also count as an exact point.
    field.addEventListener('input', () => {
      officePin.value = latitude.value && longitude.value ? 'true' : 'false';
    });
  }

  // Search in the browser first, then retry through Django.
  async function lookupCity() {
    const cityName = city.value.trim();
    const stateCode = state.value.trim();
    if (!cityName || !/^[a-z]{2}$/i.test(stateCode)) throw new Error('Enter a city and two-letter state first.');
    const browserUrl = new URL('https://geocoding-api.open-meteo.com/v1/search');
    browserUrl.searchParams.set('name', `${cityName}, ${stateCode}`);
    browserUrl.searchParams.set('countryCode', 'US');
    browserUrl.searchParams.set('count', '1');
    try {
      const response = await fetch(browserUrl);
      if (!response.ok) throw new Error('Browser city lookup unavailable.');
      const result = await response.json();
      const match = result.results?.[0];
      if (!match) throw new Error('City not found.');
      const coordinates = [Number(match.longitude), Number(match.latitude)];
      if (!coordinates.every(Number.isFinite)) throw new Error('City location unavailable.');
      return coordinates;
    } catch (browserError) {
      // The server may have network access even when the browser does not.
      const serverUrl = new URL(button.dataset.url, document.baseURI);
      serverUrl.searchParams.set('city', cityName);
      serverUrl.searchParams.set('state', stateCode);
      const response = await fetch(serverUrl, { credentials: 'same-origin' });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || browserError.message);
      return [result.longitude, result.latitude];
    }
  }

  button.addEventListener('click', async () => {
    // Move the map to the city without marking its center exact.
    button.disabled = true;
    status.textContent = 'Finding city…';
    try {
      const coordinates = await lookupCity();
      place(coordinates, true, false);
      map.flyTo({ center: coordinates, zoom: 11 });
    } catch (error) {
      status.textContent = `${error.message} You can place the pin by clicking the map.`;
    } finally {
      button.disabled = false;
    }
  });

  let submitAfterLookup = false;
  form.addEventListener('submit', async (event) => {
    // A street address requires a confirmed office point.
    if (officeAddress.value.trim() && officePin.value.toLowerCase() !== 'true') {
      event.preventDefault();
      status.textContent = 'Click the office building on the map to confirm its exact location before saving.';
      element.scrollIntoView({ block: 'center', behavior: 'smooth' });
      return;
    }
    if (submitAfterLookup || (latitude.value && longitude.value) || !city.value.trim() || !state.value.trim()) return;
    // Find a city point before submitting jobs with no coordinates.
    event.preventDefault();
    const submitter = event.submitter;
    button.disabled = true;
    status.textContent = 'Finding the job location before saving…';
    try {
      const coordinates = await lookupCity();
      place(coordinates, true, false);
      submitAfterLookup = true;
      if (submitter) form.requestSubmit(submitter);
      else form.requestSubmit();
    } catch (error) {
      status.textContent = `${error.message} Try again, or click the map to place the pin.`;
    } finally {
      button.disabled = false;
    }
  });
}
