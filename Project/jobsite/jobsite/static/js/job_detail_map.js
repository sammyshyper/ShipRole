import * as maplibregl from 'https://unpkg.com/maplibre-gl@6.16.0/dist/maplibre-gl.mjs';

const element = document.getElementById('job-detail-map');
if (element) {
  // The job page supplies the saved point through data attributes.
  const status = document.getElementById('job-detail-map-status');
  const latitude = Number(element.dataset.latitude);
  const longitude = Number(element.dataset.longitude);
  const coordinates = [longitude, latitude];
  const map = new maplibregl.Map({
    container: element,
    style: 'https://tiles.openfreemap.org/styles/liberty',
    center: coordinates,
    zoom: element.dataset.exact === 'true' ? 15 : 10,
    maxZoom: 18,
  });
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-left');
  // Label the popup according to the pin's precision.
  const popup = document.createElement('div');
  const title = document.createElement('strong');
  title.textContent = element.dataset.exact === 'true' ? 'Office location' : 'Approximate city location';
  popup.append(title);
  if (element.dataset.address) {
    const address = document.createElement('p');
    address.className = 'mb-0';
    address.textContent = element.dataset.address;
    popup.append(address);
  }
  // Keep the posting's location visible as a clickable pin.
  new maplibregl.Marker({ color: '#124066' })
    .setLngLat(coordinates)
    .setPopup(new maplibregl.Popup({ offset: 25 }).setDOMContent(popup))
    .addTo(map);
  map.on('load', () => { status.hidden = true; });
  map.on('error', () => {
    if (!map.isStyleLoaded()) status.textContent = 'Street map unavailable. Use the directions link to view the location.';
  });
}
