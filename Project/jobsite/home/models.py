from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MaxLengthValidator

# User Story #20: Manage job post: add, delete, open, close, remove. # 

class Job(models.Model):
    # Only open jobs appear in the public listing.
    class JobStatus(models.TextChoices):
        OPEN = 'open'
        CLOSED = 'closed'
        REMOVED = 'removed' 

    class JobType(models.TextChoices): # user story 2 fields for work type
        ONSITE = 'onsite', 'Onsite'
        REMOTE = 'remote', 'Remote'
        HYBRID = 'hybrid', 'Hybrid'
       
    status = models.CharField(max_length=20, choices=JobStatus.choices, default='closed')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    title = models.CharField(max_length=100)
    description = models.TextField()
    # Ownership limits editing and applicant access to the posting recruiter.
    # Null keeps jobs created before recruiter ownership was added readable.
    recruiter = models.ForeignKey(User, on_delete=models.CASCADE, related_name='posted_jobs', null=True, blank=True)
    flagged = models.BooleanField(default=False)
    skills = models.TextField(blank=True)  # skills field in the job posting
    # City and state identify the job's general work area.
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=2, blank=True)
    # Recruiters may share a specific office address with candidates.
    office_address = models.CharField(max_length=255, blank=True)
    # Coordinates place the job on both public maps.
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    # Added attributes below for story 2: salary_min, salary_max, work_type, sponsored
    salary_min = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    salary_max = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    sponsored = models.BooleanField(default=False)
    work_type = models.CharField(max_length=15, choices=JobType.choices, default=JobType.ONSITE)
    # False means the coordinates only approximate the city.
    office_pin_confirmed = models.BooleanField(default=False)
    # Complementary User Story #6 Bumping
    last_bumped = models.DateTimeField(null=True, blank=True)
    auto_bump_selection = models.PositiveIntegerField(null=True, blank=True)
    views = models.PositiveBigIntegerField(default=0) # comp 5, view count for a job
    unique_views = models.PositiveBigIntegerField(default=0) # added unique views, superflous and nice to have
    impressions = models.PositiveBigIntegerField(default=0) # comp 5, impressions

    @property
    def company_name(self):
        # The company is stored on the recruiter's account, not each job.
        info = getattr(self.recruiter, 'accountinfo', None)
        return info.company_name if info else ''

    def __str__(self):
        return self.title

#  End of User Story #20 models  

class JobApplication(models.Model):
    # The application connects one job seeker to one posted role.
    class ApplicationStatus(models.TextChoices):
        APPLIED = 'applied', 'Applied'
        REVIEW = 'review', 'Review'
        INTERVIEW = 'interview', 'Interview'
        OFFER = 'offer', 'Offer'
        CLOSED = 'closed', 'Closed'

    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='applications')
    applicant = models.ForeignKey(User, on_delete=models.CASCADE, related_name='job_applications')
    note = models.TextField(blank=True, validators=[MaxLengthValidator(2000)])
    status = models.CharField(
        max_length=20,
        choices=ApplicationStatus.choices,
        default=ApplicationStatus.APPLIED,
    )
    applied_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        # Enforce one application per seeker and job at the database level.
        constraints = [models.UniqueConstraint(fields=['job', 'applicant'], name='unique_job_applicant')]

    def __str__(self):
        return f'{self.applicant.username} - {self.job.title}'

# Complementary Story 2: seekers report scam postings for admin review 

class JobReport(models.Model):
    class Reason(models.TextChoices):
        SCAM = 'scam', 'Looks like a scam'
        MISLEADING = 'misleading', 'Misleading or fake listing'
        SPAM = 'spam', 'Spam'
        OTHER = 'other', 'Other'

    class ReportStatus(models.TextChoices):
        PENDING = 'pending', 'Pending'
        ACTIONED = 'actioned', 'Job removed'
        DISMISSED = 'dismissed', 'Dismissed'

    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='reports')
    reporter = models.ForeignKey(User, on_delete=models.CASCADE, related_name='job_reports')
    reason = models.CharField(max_length=20, choices=Reason.choices, default=Reason.SCAM)
    details = models.TextField(blank=True, validators=[MaxLengthValidator(1000)])
    status = models.CharField(max_length=20, choices=ReportStatus.choices, default=ReportStatus.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        # A seeker reports a given posting once.
        constraints = [models.UniqueConstraint(fields=['job', 'reporter'], name='unique_job_reporter')]
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.reporter.username} reported {self.job.title}'

class AutoBumpScheduler(models.Model):
    last_auto_bump = models.DateTimeField(null=True, blank=True)