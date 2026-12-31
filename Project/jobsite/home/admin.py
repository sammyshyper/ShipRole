from django.contrib import admin
from .models import Job, JobReport

# ----- User Story #20 toggle flagging for jobs ----- #
@admin.action(description='Flag/Unflag selected jobs')
def flag_job_action(modeladmin, request, queryset):
    if queryset.filter(flagged=False):
        queryset.update(flagged=True)
    else:
        queryset.update(flagged=False)

class JobReportInline(admin.TabularInline):
    model = JobReport
    extra = 0
    readonly_fields = ['reporter', 'reason', 'details', 'status', 'created_at']
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

class JobAdmin(admin.ModelAdmin):
# ----- User story #20: list_display shows all the fields below per job ----- #
    list_display = ['title', 'status', 'created_at', 'updated_at', 'recruiter', 'flagged']
    list_filter = ['status', 'flagged']
    actions = [flag_job_action]
    inlines = [JobReportInline]

admin.site.register(Job, JobAdmin)

# ----- End of User Story #20 ----- #

# ----- Complementary Story 2: admin review of job reports ----- #

def _refresh_flag(job):
    # A job stays flagged only while it has unresolved reports.
    job.flagged = job.reports.filter(status=JobReport.ReportStatus.PENDING).exists()
    job.save(update_fields=['flagged'])

@admin.action(description='Remove reported job(s) and mark reports as actioned')
def remove_reported_jobs(modeladmin, request, queryset):
    for job in Job.objects.filter(reports__in=queryset).distinct():
        job.status = Job.JobStatus.REMOVED
        job.save(update_fields=['status'])
        job.reports.filter(status=JobReport.ReportStatus.PENDING).update(status=JobReport.ReportStatus.ACTIONED)
        _refresh_flag(job)

@admin.action(description='Dismiss selected reports')
def dismiss_reports(modeladmin, request, queryset):
    jobs = list(Job.objects.filter(reports__in=queryset).distinct())
    queryset.filter(status=JobReport.ReportStatus.PENDING).update(status=JobReport.ReportStatus.DISMISSED)
    for job in jobs:
        _refresh_flag(job)

class JobReportAdmin(admin.ModelAdmin):
    list_display = ['job', 'reporter', 'reason', 'status', 'job_status', 'created_at']
    list_filter = ['status', 'reason']
    search_fields = ['job__title', 'reporter__username', 'details']
    readonly_fields = ['job', 'reporter', 'reason', 'details', 'created_at']
    actions = [remove_reported_jobs, dismiss_reports]

    @admin.display(description='Job status')
    def job_status(self, obj):
        return obj.job.get_status_display()

    def has_add_permission(self, request):
        return False

admin.site.register(JobReport, JobReportAdmin)
