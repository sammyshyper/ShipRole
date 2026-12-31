import * as maplibregl from 'https://unpkg.com/maplibre-gl@6.16.0/dist/maplibre-gl.mjs';

const mapElement = document.getElementById('job-map');
if (mapElement) {
  // The server renders all open jobs; this module only changes their presentation.
  // Keep each card's original position so clearing the filter restores the list.
  const status = document.getElementById('job-map-status');
  const count = document.getElementById('job-map-count');
  const empty = document.getElementById('job-map-empty');
  const placeholder = document.getElementById('job-map-placeholder');
  const distance = document.getElementById('distance-filter');
  const nearButton = document.getElementById('find-near-me');
  const allButton = document.getElementById('show-all-jobs');
  const results = document.getElementById('job-map-results');
  const sortLabel = document.getElementById('job-map-sort-label');
  const entries = [...document.querySelectorAll('.job-map-result')].map((element, index) => {
    const latitude = Number(element.dataset.latitude);
    const longitude = Number(element.dataset.longitude);
    // Empty coordinate attributes are not valid pins, even though Number('') is 0.
    const hasCoordinates = element.dataset.latitude && element.dataset.longitude;
    return {
      element,
      coordinates: hasCoordinates && Number.isFinite(latitude) && Number.isFinite(longitude)
        ? [longitude, latitude]
        : null,
      marker: null,
      visible: true,
      index,
      miles: null,
      badge: element.querySelector('.job-map-distance'),
    };
  });
  const mapped = entries.filter((entry) => entry.coordinates);
  // Location stays in browser memory; it is never sent to the Django server.
  // A null value means the candidate is browsing without a distance filter.
  let userCoordinates = null;
  let userMarker = null;

  const map = new maplibregl.Map({
    container: mapElement,
    style: 'https://tiles.openfreemap.org/styles/liberty',
    center: [-98.35, 39.5],
    zoom: 3.5,
    maxZoom: 18,
  });
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-left');
  map.addControl(new maplibregl.ScaleControl({ unit: 'imperial' }), 'bottom-left');
  // Wait for the map style before moving the camera to the initial job bounds.
  map.on('load', () => {
    placeholder.hidden = mapped.length > 0;
    if (!mapped.length) placeholder.textContent = 'No open jobs have map locations yet.';
    if (mapped.length > 1) fitJobs();
    else if (mapped.length === 1) map.jumpTo({ center: mapped[0].coordinates, zoom: 10 });
  });
  map.on('error', () => {
    // The list remains useful when map tiles are unavailable.
    if (!map.isStyleLoaded()) placeholder.textContent = 'Street map unavailable. You can still browse jobs in the list.';
  });

  /** Frame all jobs with valid coordinates in the unfiltered map. */
  function fitJobs() {
    const bounds = new maplibregl.LngLatBounds();
    mapped.forEach((entry) => bounds.extend(entry.coordinates));
    map.fitBounds(bounds, { padding: 45, maxZoom: 10 });
  }

  // Cards without coordinates stay in the full list but do not get map markers.
  // Selecting a marker highlights the matching card for easier scanning.
  for (const entry of mapped) {
    const popup = document.createElement('div');
    const title = document.createElement('strong');
    title.textContent = entry.element.querySelector('h3').textContent;
    popup.append(title, document.createElement('br'));
    if (entry.element.dataset.officeAddress) {
      // Exact office addresses appear in pin popups.
      const address = document.createElement('span');
      address.textContent = entry.element.dataset.officeAddress;
      popup.append(address, document.createElement('br'));
    }
    popup.append(entry.element.querySelector('a').cloneNode(true));
    const marker = new maplibregl.Marker({ color: '#124066' })
      .setLngLat(entry.coordinates)
      .setPopup(new maplibregl.Popup({ offset: 25 }).setDOMContent(popup))
      .addTo(map);
    marker.getElement().addEventListener('click', () => {
      document.querySelectorAll('.job-map-result.is-selected').forEach((item) => {
        item.classList.remove('is-selected');
      });
      entry.element.classList.add('is-selected');
      entry.element.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    });
    entry.element.addEventListener('click', (event) => {
      if (event.target.closest('a')) return;
      map.flyTo({ center: entry.coordinates, zoom: Math.max(map.getZoom(), 10) });
      marker.togglePopup();
    });
    entry.marker = marker;
  }

  /**
   * Return great-circle distance in miles for [longitude, latitude] pairs.
   * This is an approximate radius, not a driving or transit distance.
   */
  function milesBetween(a, b) {
    const radians = (degrees) => degrees * Math.PI / 180;
    const latDelta = radians(b[1] - a[1]);
    const lonDelta = radians(b[0] - a[0]);
    const arc = Math.sin(latDelta / 2) ** 2 +
      Math.cos(radians(a[1])) * Math.cos(radians(b[1])) * Math.sin(lonDelta / 2) ** 2;
    return 3958.8 * 2 * Math.atan2(Math.sqrt(arc), Math.sqrt(1 - arc));
  }

  /** Keep a job's distance badge in sync with its card. */
  function updateDistanceBadge(entry, show) {
    // The badge is meaningful only while a nearby search is active.
    entry.badge.hidden = !userCoordinates || !show;
    if (entry.miles !== null) {
      const amount = entry.miles < 1 ? 'Less than 1' : Math.round(entry.miles);
      const unit = entry.miles < 1 ? 'mile' : 'miles';
      entry.badge.textContent = `${amount} ${unit} away`;
    }
  }

  /** Keep marker visibility aligned with the card's visibility. */
  function updateMarker(entry, show) {
    if (entry.marker && entry.visible !== show) {
      if (show) entry.marker.addTo(map);
      else entry.marker.remove();
    }
  }

  /** Jobs without coordinates cannot qualify for a distance-limited search. */
  function updateEntry(entry, radius) {
    entry.miles = userCoordinates && entry.coordinates
      ? milesBetween(userCoordinates, entry.coordinates)
      : null;
    const show = !userCoordinates || (entry.miles !== null && entry.miles <= radius);
    entry.element.hidden = !show;
    updateDistanceBadge(entry, show);
    updateMarker(entry, show);
    entry.visible = show;
    return show;
  }

  /** Sort the existing DOM cards without fetching jobs or location data. */
  function sortResults() {
    // Entries lacking coordinates sort after mapped jobs while filtering.
    // The original server order returns when the candidate clears the filter.
    const ordered = [...entries].sort((a, b) => userCoordinates
      ? (a.miles ?? Infinity) - (b.miles ?? Infinity)
      : a.index - b.index);
    ordered.forEach((entry) => results.append(entry.element));
  }

  /** Update the count and messages after filtering. */
  function updateSummary(visible, radius) {
    count.textContent = `${visible} ${visible === 1 ? 'job' : 'jobs'}`;
    empty.hidden = !userCoordinates || visible !== 0;
    sortLabel.hidden = !userCoordinates || visible === 0;
    if (userCoordinates) {
      status.textContent = `Showing ${visible} ${visible === 1 ? 'job' : 'jobs'} within ${radius} miles of your location.`;
    }
  }

  /** Apply the radius to cards and markers, then update the result summary. */
  function updateResults() {
    const radius = Number(distance.value);
    let visible = 0;
    for (const entry of entries) {
      if (updateEntry(entry, radius)) visible++;
    }
    sortResults();
    updateSummary(visible, radius);
  }

  /** Keep the candidate and all qualifying job pins in the map viewport. */
  function frameNearbyJobs() {
    const nearby = mapped.filter((entry) => entry.visible);
    if (!nearby.length) {
      map.flyTo({ center: userCoordinates, zoom: 9 });
      return;
    }
    const bounds = new maplibregl.LngLatBounds();
    bounds.extend(userCoordinates);
    nearby.forEach((entry) => bounds.extend(entry.coordinates));
    map.fitBounds(bounds, { padding: 70, maxZoom: 11 });
  }

  // Ask for location only after an explicit click on the button.
  nearButton.addEventListener('click', () => {
    if (!navigator.geolocation) {
      status.textContent = 'Your browser does not support location. You can still explore the map and job list.';
      return;
    }
    nearButton.disabled = true;
    status.textContent = 'Finding your location…';
    navigator.geolocation.getCurrentPosition(
      (position) => {
        // MapLibre expects longitude first, while geolocation provides named fields.
        userCoordinates = [position.coords.longitude, position.coords.latitude];
        if (userMarker) userMarker.remove();
        userMarker = new maplibregl.Marker({ color: '#d9363e' }).setLngLat(userCoordinates).addTo(map);
        distance.disabled = false;
        allButton.hidden = false;
        nearButton.disabled = false;
        updateResults();
        frameNearbyJobs();
      },
      (error) => {
        nearButton.disabled = false;
        status.textContent = error.code === 1
          ? 'Location permission was denied. Allow location access in your browser to filter nearby jobs.'
          : 'Your location could not be found. You can still explore all jobs on the map.';
      },
      // Coarse location is sufficient for these mile-based ranges.
      { enableHighAccuracy: false, timeout: 10000 }
    );
  });
  distance.addEventListener('change', () => {
    updateResults();
    frameNearbyJobs();
  });
  // Clearing the filter removes the user marker and restores every card and pin.
  allButton.addEventListener('click', () => {
    userCoordinates = null;
    if (userMarker) userMarker.remove();
    userMarker = null;
    distance.disabled = true;
    allButton.hidden = true;
    status.textContent = 'Showing all open jobs.';
    updateResults();
    if (mapped.length > 1) fitJobs();
    else if (mapped.length === 1) map.flyTo({ center: mapped[0].coordinates, zoom: 10 });
  });
  updateResults();
}
