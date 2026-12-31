from django.utils import timezone
from django.core.management import call_command
from datetime import timedelta
from .models import AutoBumpScheduler

class AutoBump:
    def __init__(self, get_response):
        self.get_response = get_response

    # Checks if our last auto bump was done longer than a day ago. If so, then perform auto bumps.
    def __call__(self, request):
        schedule, _ = AutoBumpScheduler.objects.get_or_create(id=1)

        if (schedule.last_auto_bump is None or timezone.now() - schedule.last_auto_bump >= timedelta(days=1)):
            call_command('auto_bump')
            schedule.last_auto_bump = timezone.now()
            schedule.save(update_fields=['last_auto_bump'])

        return self.get_response(request)