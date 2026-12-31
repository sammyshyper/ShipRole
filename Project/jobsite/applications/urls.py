from django.urls import path

from . import views

app_name = "applications"

urlpatterns = [
    path("mine/", views.my_applications, name="my_applications"),
    path("pipeline/", views.pipeline, name="pipeline"),
    path(
        "jobs/<int:job_id>/applicant-map/",
        views.applicant_map,
        name="applicant_map",
    ),
    path("jobs/<int:job_id>/apply/", views.apply_to_job, name="apply"),
    path(
        "<int:application_id>/status/",
        views.update_application_status,
        name="update_status",
    ),
    path(
        "<int:application_id>/withdraw/",
        views.withdraw_application,
        name="withdraw",
    ),
    path(
        "<int:application_id>/confirmation/",
        views.application_confirmation,
        name="confirmation",
    ),
]
