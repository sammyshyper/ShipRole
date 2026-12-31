import * as maplibregl from 'https://unpkg.com/maplibre-gl@6.16.0/dist/maplibre-gl.mjs';

const mapElement = document.getElementById('applicant-map');
const dataElement = document.getElementById('applicant-map-data');

if (mapElement && dataElement) {
  const applicants = JSON.parse(dataElement.textContent);
  const placeholder = document.getElementById('applicant-map-placeholder');
  const map = new maplibregl.Map({
    container: mapElement,
    style: 'https://tiles.openfreemap.org/styles/liberty',
    center: [-98.35, 39.5],
    zoom: 3.5,
    maxZoom: 18,
  });

  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-left');

  const features = applicants.map((applicant) => ({
    type: 'Feature',
    geometry: {
      type: 'Point',
      coordinates: [applicant.longitude, applicant.latitude],
    },
    properties: {
      name: applicant.name,
      username: applicant.username,
      location: applicant.location,
      stage: applicant.stage,
      profileUrl: applicant.profile_url,
    },
  }));

  map.on('load', () => {
    placeholder.hidden = features.length > 0;
    if (!features.length) return;

    map.addSource('applicants', {
      type: 'geojson',
      data: { type: 'FeatureCollection', features },
      cluster: true,
      clusterMaxZoom: 14,
      clusterRadius: 55,
    });
    map.addLayer({
      id: 'applicant-clusters',
      type: 'circle',
      source: 'applicants',
      filter: ['has', 'point_count'],
      paint: {
        'circle-color': ['step', ['get', 'point_count'], '#70a1bf', 10, '#35678d', 30, '#124066'],
        'circle-radius': ['step', ['get', 'point_count'], 20, 10, 26, 30, 33],
        'circle-stroke-color': '#ffffff',
        'circle-stroke-width': 2,
      },
    });
    map.addLayer({
      id: 'applicant-cluster-count',
      type: 'symbol',
      source: 'applicants',
      filter: ['has', 'point_count'],
      layout: {
        'text-field': ['get', 'point_count_abbreviated'],
        'text-size': 13,
      },
      paint: { 'text-color': '#ffffff' },
    });
    map.addLayer({
      id: 'individual-applicants',
      type: 'circle',
      source: 'applicants',
      filter: ['!', ['has', 'point_count']],
      paint: {
        'circle-color': '#124066',
        'circle-radius': 8,
        'circle-stroke-color': '#ffffff',
        'circle-stroke-width': 2,
      },
    });

    const bounds = new maplibregl.LngLatBounds();
    features.forEach((feature) => bounds.extend(feature.geometry.coordinates));
    if (features.length === 1) {
      map.jumpTo({ center: features[0].geometry.coordinates, zoom: 9 });
    } else {
      map.fitBounds(bounds, { padding: 60, maxZoom: 10 });
    }
  });

  map.on('click', 'applicant-clusters', async (event) => {
    const feature = map.queryRenderedFeatures(event.point, { layers: ['applicant-clusters'] })[0];
    if (!feature) return;
    const source = map.getSource('applicants');
    const zoom = await source.getClusterExpansionZoom(feature.properties.cluster_id);
    map.easeTo({ center: feature.geometry.coordinates, zoom });
  });

  map.on('click', 'individual-applicants', (event) => {
    const feature = event.features[0];
    const popup = document.createElement('div');
    const name = document.createElement('strong');
    const details = document.createElement('p');
    const link = document.createElement('a');

    name.textContent = feature.properties.name;
    details.className = 'small mb-2';
    details.textContent = `${feature.properties.location} · ${feature.properties.stage}`;
    link.href = feature.properties.profileUrl;
    link.textContent = 'View profile';
    popup.append(name, details, link);

    new maplibregl.Popup({ offset: 12 })
      .setLngLat(feature.geometry.coordinates)
      .setDOMContent(popup)
      .addTo(map);
  });

  for (const layer of ['applicant-clusters', 'individual-applicants']) {
    map.on('mouseenter', layer, () => { map.getCanvas().style.cursor = 'pointer'; });
    map.on('mouseleave', layer, () => { map.getCanvas().style.cursor = ''; });
  }

  map.on('error', () => {
    if (!map.isStyleLoaded()) {
      placeholder.hidden = false;
      placeholder.textContent = 'The street map is temporarily unavailable.';
    }
  });
}
