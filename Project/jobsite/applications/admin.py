from django.contrib import admin

from home.models import JobApplication


@admin.register(JobApplication)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ("applicant", "job", "status", "applied_at")
    list_filter = ("status",)
    search_fields = ("applicant__username", "job__title")
