from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import (
    Http404,
    HttpResponseBadRequest,
    HttpResponseForbidden,
    JsonResponse,
)
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from accounts.models import AccountInfo
from home.models import Job, JobApplication
from profiles.location import geocode_profile_location

from .forms import ApplicationForm


def _is_jobseeker(user):
    # AccountInfo is the project's source of truth for role-based access.
    return AccountInfo.objects.filter(user=user, type="jobseeker").exists()


def _is_recruiter(user):
    # Keeping this check in one helper makes recruiter-only views consistent.
    return AccountInfo.objects.filter(user=user, type="recruiter").exists()


@login_required
def apply_to_job(request, job_id):
    # Applying is limited to job seekers, while the lookup below ensures that
    # closed or removed jobs cannot receive new applications.
    if not _is_jobseeker(request.user):
        return HttpResponseForbidden("Only job seekers can apply to jobs.")

    job = get_object_or_404(Job, id=job_id, status=Job.JobStatus.OPEN)
    existing_application = JobApplication.objects.filter(
        job=job,
        applicant=request.user,
    ).first()

    if request.method == "POST" and existing_application:
        # Treat a repeated submission as success and show the original record.
        return redirect("applications:confirmation", application_id=existing_application.id)

    if request.method == "POST":
        form = ApplicationForm(request.POST)
        if form.is_valid():
            try:
                # The database uniqueness constraint is the final safeguard
                # against two simultaneous requests creating duplicates.
                with transaction.atomic():
                    application = form.save(commit=False)
                    application.job = job
                    application.applicant = request.user
                    application.save()
            except IntegrityError:
                # If another request won the race, reuse its application.
                application = JobApplication.objects.get(
                    job=job,
                    applicant=request.user,
                )
            return redirect(
                "applications:confirmation",
                application_id=application.id,
            )
    else:
        form = ApplicationForm()

    return render(
        request,
        "applications/apply.html",
        {
            "job": job,
            "form": form,
            "existing_application": existing_application,
        },
    )


@login_required
def my_applications(request):
    if not _is_jobseeker(request.user):
        return HttpResponseForbidden("Only job seekers can view their applications.")

    # Filtering by applicant keeps every seeker limited to their own records.
    applications = JobApplication.objects.filter(
        applicant=request.user
    ).select_related("job", "job__recruiter__accountinfo")

    application_status = JobApplication.ApplicationStatus

    # Search by job title or company, narrow to one stage, and pick a sort order.
    keyword = request.GET.get("q", "").strip()
    if keyword:
        applications = applications.filter(
            Q(job__title__icontains=keyword)
            | Q(job__recruiter__accountinfo__company_name__icontains=keyword)
        )
    stage = request.GET.get("stage", "")
    if stage in application_status.values:
        applications = applications.filter(status=stage)
    else:
        stage = ""
    sort_options = {
        "newest": "-applied_at",
        "oldest": "applied_at",
        "title": "job__title",
        "title_desc": "-job__title",
    }
    sort = request.GET.get("sort", "newest")
    if sort not in sort_options:
        sort = "newest"
    applications = applications.order_by(sort_options[sort])

    # Offer and Closed (shown as Rejected) are the two possible final outcomes,
    # so the timeline is a straight line that ends in a fork.
    steps = [
        (application_status.APPLIED, "Applied"),
        (application_status.REVIEW, "Review"),
        (application_status.INTERVIEW, "Interview"),
    ]
    order = [
        application_status.APPLIED,
        application_status.REVIEW,
        application_status.INTERVIEW,
        application_status.OFFER,
        application_status.CLOSED,
    ]
    rows = []
    for application in applications:
        current = order.index(application.status)
        rows.append(
            {
                "application": application,
                "timeline": [
                    {"label": label, "reached": index <= current}
                    for index, (_value, label) in enumerate(steps)
                ],
                "outcomes": [
                    {"label": "Offer", "reached": application.status == application_status.OFFER},
                    {"label": "Rejected", "reached": application.status == application_status.CLOSED},
                ],
                "can_withdraw": application.status in (application_status.APPLIED, application_status.REVIEW),
            }
        )

    return render(
        request,
        "applications/my_applications.html",
        {
            "rows": rows,
            "keyword": keyword,
            "stage": stage,
            "stage_choices": application_status.choices,
            "sort": sort,
            "is_filtered": bool(keyword or stage),
            "template_data": {"title": "My Applications"},
        },
    )


@login_required
def application_confirmation(request, application_id):
    # Filtering by applicant prevents users from viewing another person's
    # confirmation page by guessing an application ID.
    application = get_object_or_404(
        JobApplication.objects.select_related("job", "applicant"),
        id=application_id,
        applicant=request.user,
    )
    return render(
        request,
        "applications/confirmation.html",
        {"application": application},
    )


@login_required
def pipeline(request):
    if not _is_recruiter(request.user):
        return HttpResponseForbidden("Only recruiters can view applicant pipelines.")

    # Recruiters may organize applications only for jobs they own.
    jobs = Job.objects.filter(recruiter=request.user).order_by("-created_at")
    requested_job_id = request.GET.get("job")
    if requested_job_id:
        try:
            requested_job_id = int(requested_job_id)
        except (TypeError, ValueError):
            raise Http404("Job not found.")
        selected_job = get_object_or_404(jobs, id=requested_job_id)
    else:
        selected_job = jobs.first()

    # Initialize every stage so empty Kanban columns remain visible.
    applications_by_status = {
        value: [] for value, _label in JobApplication.ApplicationStatus.choices
    }
    if selected_job:
        applications = selected_job.applications.select_related("applicant").order_by(
            "applied_at"
        )
        # Group each application into the column matching its current status.
        for application in applications:
            applications_by_status[application.status].append(application)

    columns = [
        {
            "value": value,
            "label": label,
            "applications": applications_by_status[value],
        }
        for value, label in JobApplication.ApplicationStatus.choices
    ]
    return render(
        request,
        "applications/pipeline.html",
        {
            "jobs": jobs,
            "selected_job": selected_job,
            "columns": columns,
            "status_choices": JobApplication.ApplicationStatus.choices,
            "template_data": {"title": "Applicant Pipeline"},
        },
    )


@login_required
def applicant_map(request, job_id):
    if not _is_recruiter(request.user):
        return HttpResponseForbidden("Only recruiters can view applicant maps.")

    # Filtering by recruiter prevents a recruiter from viewing another
    # recruiter's applicants by changing the job ID in the URL.
    job = get_object_or_404(Job, id=job_id, recruiter=request.user)
    applications = job.applications.filter(
        applicant__accountinfo__type="jobseeker",
        applicant__profile__is_public=True,
        applicant__profile__show_location=True,
    ).select_related(
        "applicant",
        "applicant__accountinfo",
        "applicant__profile",
    ).order_by("applicant__username")

    applicant_points = []
    for application in applications:
        profile = application.applicant.profile
        # Profiles created before Story 18 receive coordinates the first time
        # their recruiter opens a map. Hidden locations are never geocoded here.
        if profile.latitude is None or profile.longitude is None:
            geocode_profile_location(profile)
        if profile.latitude is None or profile.longitude is None:
            continue

        account = application.applicant.accountinfo
        applicant_points.append({
            "latitude": float(profile.latitude),
            "longitude": float(profile.longitude),
            "name": application.applicant.get_full_name() or application.applicant.username,
            "username": application.applicant.username,
            "location": ", ".join(part for part in (account.city, account.state) if part),
            "stage": application.get_status_display(),
            "profile_url": reverse("public_profile", args=[application.applicant.username]),
        })

    return render(
        request,
        "applications/applicant_map.html",
        {
            "job": job,
            "applicant_points": applicant_points,
            "mapped_count": len(applicant_points),
            "template_data": {"title": f"Applicant Map - {job.title}"},
        },
    )


@login_required
@require_POST
def update_application_status(request, application_id):
    if not _is_recruiter(request.user):
        return HttpResponseForbidden("Only recruiters can update application stages.")

    # Ownership is enforced in the query so another recruiter's application
    # cannot be moved by submitting a hand-crafted request.
    application = get_object_or_404(
        JobApplication.objects.select_related("job"),
        id=application_id,
        job__recruiter=request.user,
    )
    new_status = request.POST.get("status")
    valid_statuses = dict(JobApplication.ApplicationStatus.choices)
    # Drag-and-drop sends AJAX and expects JSON; the fallback form uses a
    # regular POST and is redirected back to the selected job's board.
    wants_json = request.headers.get("X-Requested-With") == "XMLHttpRequest"

    if new_status not in valid_statuses:
        if wants_json:
            return JsonResponse({"error": "Invalid application status."}, status=400)
        return HttpResponseBadRequest("Invalid application status.")

    application.status = new_status
    application.save(update_fields=["status"])

    if wants_json:
        return JsonResponse(
            {
                "application_id": application.id,
                "status": application.status,
                "status_label": application.get_status_display(),
            }
        )

    pipeline_url = reverse("applications:pipeline")
    return redirect(f"{pipeline_url}?job={application.job_id}")


@login_required
@require_POST
def withdraw_application(request, application_id):
    if not _is_jobseeker(request.user):
        return HttpResponseForbidden("Only job seekers can withdraw applications.")

    # https://docs.djangoproject.com/en/stable/topics/http/shortcuts/#get-object-or-404
    application = get_object_or_404(
        JobApplication,
        id=application_id,
        applicant=request.user,
    )
    if application.status not in (
        JobApplication.ApplicationStatus.APPLIED,
        JobApplication.ApplicationStatus.REVIEW,
    ):
        return HttpResponseForbidden(
            "Only applications in Applied or Review can be withdrawn."
        )

    # https://docs.djangoproject.com/en/stable/ref/models/instances/#deleting-objects
    application.delete()
    return redirect("applications:my_applications")
