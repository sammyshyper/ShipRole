"""Resolve a posting's city once, when a recruiter saves it."""

import json
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.cache import cache


def geocode_city(city, state):
    # Use a normalized key so repeated city lookups share results.
    key = 'job-location:' + sha256(f'{city.casefold()}|{state.casefold()}'.encode()).hexdigest()
    cached = cache.get(key)
    if cached is not None:
        return cached

    # Keep concurrent saves from flooding the public lookup service.
    # One lookup per save at most. The shared cache avoids repeating successful lookups.
    if not cache.add('job-location:request-in-progress', True, timeout=1):
        return None
    params = urlencode({'city': city, 'state': state, 'country': 'USA', 'countrycodes': 'us', 'format': 'jsonv2', 'limit': 1})
    # The URL is configurable for development and deployment.
    request = Request(
        f'{settings.JOB_GEOCODING_URL}?{params}',
        headers={'User-Agent': 'CS2340-Team7-Jobsite/1.0 (job posting location lookup)'},
    )
    try:
        with urlopen(request, timeout=3) as response:
            results = json.load(response)
        if not results:
            return None
        # Store decimal coordinates to match the Job model fields.
        latitude = Decimal(str(results[0]['lat']))
        longitude = Decimal(str(results[0]['lon']))
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            return None
        coordinates = (latitude, longitude)
        # Reuse successful results for the next month.
        cache.set(key, coordinates, timeout=60 * 60 * 24 * 30)
        return coordinates
    except (OSError, ValueError, KeyError, TypeError, InvalidOperation):
        return None
