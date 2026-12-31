"""Store an approximate map point for a job seeker's city and state."""

from home.location import geocode_city


def geocode_profile_location(profile):
    """Resolve and save a profile's AccountInfo city/state coordinates."""
    account = getattr(profile.user, 'accountinfo', None)
    if not account or not account.city.strip() or not account.state.strip():
        return False

    coordinates = geocode_city(account.city.strip(), account.state.strip().upper())
    if not coordinates:
        return False

    profile.latitude, profile.longitude = coordinates
    profile.save(update_fields=['latitude', 'longitude'])
    return True
