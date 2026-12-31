from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from home.models import Job

# Handles the "auto-bumping" to check if bump duration has been met.
class Command(BaseCommand):
    help = 'Automatically bump eligible job postings'

    def handle(self, *args, **kwargs):
        now = timezone.now()
        jobs = Job.objects.filter(
            status=Job.JobStatus.OPEN,
            auto_bump_selection__isnull=False,
            last_bumped__isnull=False
        )

        for job in jobs:
            if now - job.last_bumped >= timedelta(days=job.auto_bump_selection):
                job.last_bumped = now
                job.save(update_fields=['last_bumped'])

        self.stdout.write('Automatic job bumping complete.')