from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from decimal import Decimal
from unittest.mock import patch

from accounts.models import AccountInfo
from home.models import Job, JobApplication
from profiles.models import Profile


class ApplicationFlowTests(TestCase):
    def setUp(self):
        self.jobseeker_user = User.objects.create_user(
            username="jobseeker",
            password="test-password",
        )
        AccountInfo.objects.create(
            user=self.jobseeker_user,
            type="jobseeker",
            city="Atlanta",
            state="GA",
            zip_code="30332",
        )
        self.recruiter_user = User.objects.create_user(
            username="recruiter",
            password="test-password",
        )
        AccountInfo.objects.create(
            user=self.recruiter_user,
            type="recruiter",
            city="Atlanta",
            state="GA",
            zip_code="30332",
        )
        self.job = Job.objects.create(
            recruiter=self.recruiter_user,
            title="Junior Software Engineer",
            description="Build and maintain Django applications.",
            status=Job.JobStatus.OPEN,
        )

    def apply_url(self, job=None):
        return reverse("applications:apply", args=[(job or self.job).id])

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(self.apply_url())

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts.login"), response.url)

    def test_jobseeker_can_apply_with_a_tailored_note(self):
        self.client.force_login(self.jobseeker_user)

        response = self.client.post(
            self.apply_url(),
            {"note": "My Django experience is a strong match."},
        )

        application = JobApplication.objects.get()
        self.assertRedirects(
            response,
            reverse("applications:confirmation", args=[application.id]),
        )
        self.assertEqual(application.applicant, self.jobseeker_user)
        self.assertEqual(application.note, "My Django experience is a strong match.")
        self.assertEqual(
            application.status,
            JobApplication.ApplicationStatus.APPLIED,
        )

    def test_get_request_does_not_create_an_application(self):
        self.client.force_login(self.jobseeker_user)

        response = self.client.get(self.apply_url())

        self.assertEqual(response.status_code, 200)
        self.assertFalse(JobApplication.objects.exists())

    def test_application_form_displays_accessible_character_counter(self):
        self.client.force_login(self.jobseeker_user)

        response = self.client.get(self.apply_url())

        self.assertContains(response, 'id="note-character-count"')
        self.assertContains(response, 'aria-live="polite"')
        self.assertContains(response, 'maxlength="2000"')
        self.assertContains(response, "0 / 2,000 characters")

    def test_job_detail_links_to_tailored_application_form(self):
        self.client.force_login(self.jobseeker_user)

        response = self.client.get(reverse("home.job_detail", args=[self.job.id]))

        self.assertContains(response, self.apply_url())

    def test_recruiter_can_see_the_tailored_note(self):
        JobApplication.objects.create(
            job=self.job,
            applicant=self.jobseeker_user,
            note="I have two years of relevant Django experience.",
        )
        self.client.force_login(self.recruiter_user)

        response = self.client.get(reverse("home.job_detail", args=[self.job.id]))

        self.assertContains(response, "I have two years of relevant Django experience.")
        self.assertContains(response, "Applied")

    def test_duplicate_application_is_not_created(self):
        existing = JobApplication.objects.create(
            job=self.job,
            applicant=self.jobseeker_user,
        )
        self.client.force_login(self.jobseeker_user)

        response = self.client.post(self.apply_url(), {"note": "Duplicate"})

        self.assertRedirects(
            response,
            reverse("applications:confirmation", args=[existing.id]),
        )
        self.assertEqual(JobApplication.objects.count(), 1)

    def test_recruiter_cannot_apply(self):
        self.client.force_login(self.recruiter_user)

        response = self.client.post(self.apply_url(), {"note": "Not allowed"})

        self.assertEqual(response.status_code, 403)
        self.assertFalse(JobApplication.objects.exists())

    def test_inactive_job_rejects_application(self):
        self.job.status = Job.JobStatus.CLOSED
        self.job.save()
        self.client.force_login(self.jobseeker_user)

        response = self.client.post(self.apply_url(), {"note": "Too late"})

        self.assertEqual(response.status_code, 404)
        self.assertFalse(JobApplication.objects.exists())

    def test_note_longer_than_limit_is_rejected(self):
        self.client.force_login(self.jobseeker_user)

        response = self.client.post(self.apply_url(), {"note": "x" * 2001})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ensure this value has at most 2000 characters")
        self.assertFalse(JobApplication.objects.exists())

    def test_user_cannot_view_another_users_confirmation(self):
        other_user = User.objects.create_user(username="other", password="test-password")
        AccountInfo.objects.create(
            user=other_user,
            type="jobseeker",
            city="Atlanta",
            state="GA",
            zip_code="30332",
        )
        application = JobApplication.objects.create(job=self.job, applicant=other_user)
        self.client.force_login(self.jobseeker_user)

        response = self.client.get(
            reverse("applications:confirmation", args=[application.id])
        )

        self.assertEqual(response.status_code, 404)


class RecruiterPipelineTests(TestCase):
    def setUp(self):
        self.recruiter = self.create_account("recruiter", "recruiter")
        self.other_recruiter = self.create_account("other-recruiter", "recruiter")
        self.jobseeker = self.create_account("candidate", "jobseeker")
        self.other_candidate = self.create_account("other-candidate", "jobseeker")

        self.job = Job.objects.create(
            recruiter=self.recruiter,
            title="Software Engineer",
            description="Build software.",
            status=Job.JobStatus.OPEN,
        )
        self.other_job = Job.objects.create(
            recruiter=self.other_recruiter,
            title="Private Role",
            description="Another recruiter's role.",
            status=Job.JobStatus.OPEN,
        )
        self.application = JobApplication.objects.create(
            job=self.job,
            applicant=self.jobseeker,
            note="Experienced with Django.",
        )
        JobApplication.objects.create(
            job=self.other_job,
            applicant=self.other_candidate,
        )

    def create_account(self, username, account_type):
        user = User.objects.create_user(username=username, password="test-password")
        AccountInfo.objects.create(
            user=user,
            type=account_type,
            city="Atlanta",
            state="GA",
            zip_code="30332",
        )
        return user

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(reverse("applications:pipeline"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts.login"), response.url)

    def test_jobseeker_cannot_view_pipeline(self):
        self.client.force_login(self.jobseeker)

        response = self.client.get(reverse("applications:pipeline"))

        self.assertEqual(response.status_code, 403)

    def test_pipeline_only_shows_recruiters_own_applications(self):
        self.client.force_login(self.recruiter)

        response = self.client.get(reverse("applications:pipeline"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "candidate")
        self.assertContains(response, "Experienced with Django.")
        self.assertNotContains(response, "other-candidate")
        self.assertEqual(response.context["selected_job"], self.job)

    def test_recruiter_cannot_select_another_recruiters_job(self):
        self.client.force_login(self.recruiter)

        response = self.client.get(
            reverse("applications:pipeline"),
            {"job": self.other_job.id},
        )

        self.assertEqual(response.status_code, 404)

    def test_invalid_job_selection_returns_not_found(self):
        self.client.force_login(self.recruiter)

        response = self.client.get(
            reverse("applications:pipeline"),
            {"job": "not-a-job"},
        )

        self.assertEqual(response.status_code, 404)

    def test_recruiter_can_move_application_to_valid_stage(self):
        self.client.force_login(self.recruiter)
        update_url = reverse(
            "applications:update_status",
            args=[self.application.id],
        )

        response = self.client.post(
            update_url,
            {"status": JobApplication.ApplicationStatus.INTERVIEW},
        )

        expected_url = f'{reverse("applications:pipeline")}?job={self.job.id}'
        self.assertRedirects(response, expected_url)
        self.application.refresh_from_db()
        self.assertEqual(
            self.application.status,
            JobApplication.ApplicationStatus.INTERVIEW,
        )

    def test_drag_and_drop_request_returns_json(self):
        self.client.force_login(self.recruiter)

        response = self.client.post(
            reverse("applications:update_status", args=[self.application.id]),
            {"status": JobApplication.ApplicationStatus.OFFER},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "offer")

    def test_invalid_stage_is_rejected(self):
        self.client.force_login(self.recruiter)

        response = self.client.post(
            reverse("applications:update_status", args=[self.application.id]),
            {"status": "invalid"},
        )

        self.assertEqual(response.status_code, 400)
        self.application.refresh_from_db()
        self.assertEqual(
            self.application.status,
            JobApplication.ApplicationStatus.APPLIED,
        )

    def test_recruiter_cannot_update_another_recruiters_application(self):
        other_application = JobApplication.objects.get(job=self.other_job)
        self.client.force_login(self.recruiter)

        response = self.client.post(
            reverse("applications:update_status", args=[other_application.id]),
            {"status": JobApplication.ApplicationStatus.INTERVIEW},
        )

        self.assertEqual(response.status_code, 404)
        other_application.refresh_from_db()
        self.assertEqual(
            other_application.status,
            JobApplication.ApplicationStatus.APPLIED,
        )

    def test_status_update_rejects_get_requests(self):
        self.client.force_login(self.recruiter)

        response = self.client.get(
            reverse("applications:update_status", args=[self.application.id])
        )

        self.assertEqual(response.status_code, 405)


class ApplicantMapTests(TestCase):
    def setUp(self):
        self.recruiter = self.create_account("map-recruiter", "recruiter")
        self.other_recruiter = self.create_account("other-map-recruiter", "recruiter")
        self.visible_seeker = self.create_account("visible-applicant", "jobseeker")
        self.hidden_seeker = self.create_account("hidden-applicant", "jobseeker")
        self.other_seeker = self.create_account("other-job-applicant", "jobseeker")

        self.visible_profile = Profile.objects.create(
            user=self.visible_seeker,
            latitude=Decimal("33.748997"),
            longitude=Decimal("-84.387985"),
        )
        Profile.objects.create(
            user=self.hidden_seeker,
            show_location=False,
            latitude=Decimal("34.052235"),
            longitude=Decimal("-118.243683"),
        )
        Profile.objects.create(
            user=self.other_seeker,
            latitude=Decimal("40.712776"),
            longitude=Decimal("-74.005974"),
        )

        self.job = Job.objects.create(
            recruiter=self.recruiter,
            title="Mapped Role",
            description="Map these applicants.",
            status=Job.JobStatus.OPEN,
        )
        self.other_job = Job.objects.create(
            recruiter=self.other_recruiter,
            title="Another Recruiter's Role",
            description="Not visible to this recruiter.",
            status=Job.JobStatus.OPEN,
        )
        JobApplication.objects.create(job=self.job, applicant=self.visible_seeker)
        JobApplication.objects.create(job=self.job, applicant=self.hidden_seeker)
        JobApplication.objects.create(job=self.other_job, applicant=self.other_seeker)

    def create_account(self, username, account_type):
        user = User.objects.create_user(username=username, password="test-password")
        AccountInfo.objects.create(
            user=user,
            type=account_type,
            city="Atlanta",
            state="GA",
            zip_code="30332",
        )
        return user

    def map_url(self, job=None):
        return reverse("applications:applicant_map", args=[(job or self.job).id])

    def test_recruiter_sees_only_visible_applicants_for_owned_job(self):
        self.client.force_login(self.recruiter)

        response = self.client.get(self.map_url())

        self.assertEqual(response.status_code, 200)
        usernames = [point["username"] for point in response.context["applicant_points"]]
        self.assertEqual(usernames, ["visible-applicant"])
        self.assertNotContains(response, "hidden-applicant")
        self.assertNotContains(response, "other-job-applicant")

    def test_private_profile_is_not_mapped(self):
        self.visible_profile.is_public = False
        self.visible_profile.save(update_fields=["is_public"])
        self.client.force_login(self.recruiter)

        response = self.client.get(self.map_url())

        self.assertEqual(response.context["applicant_points"], [])

    def test_recruiter_cannot_view_another_recruiters_map(self):
        self.client.force_login(self.recruiter)

        response = self.client.get(self.map_url(self.other_job))

        self.assertEqual(response.status_code, 404)

    def test_jobseeker_cannot_view_applicant_map(self):
        self.client.force_login(self.visible_seeker)

        response = self.client.get(self.map_url())

        self.assertEqual(response.status_code, 403)

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(self.map_url())

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts.login"), response.url)

    @patch("applications.views.geocode_profile_location")
    def test_missing_coordinates_are_geocoded_and_added(self, geocode):
        self.visible_profile.latitude = None
        self.visible_profile.longitude = None
        self.visible_profile.save(update_fields=["latitude", "longitude"])

        def add_coordinates(profile):
            profile.latitude = Decimal("33.748997")
            profile.longitude = Decimal("-84.387985")
            return True

        geocode.side_effect = add_coordinates
        self.client.force_login(self.recruiter)

        response = self.client.get(self.map_url())

        geocode.assert_called_once_with(self.visible_profile)
        self.assertEqual(response.context["mapped_count"], 1)
        self.assertEqual(response.context["applicant_points"][0]["username"], "visible-applicant")


class SeekerStoryTests(TestCase):
    # Story 4, comp 2 and 4 stuff
    def setUp(self):
        self.seeker = User.objects.create_user("seeker")
        AccountInfo.objects.create(user=self.seeker, type="jobseeker")
        recruiter = User.objects.create_user("recruiter")
        # security vulnerability containing "password" triggers sonarqube despite insignificant password
        AccountInfo.objects.create(user=recruiter, type="recruiter")
        self.job = Job.objects.create(recruiter=recruiter, title="Engineer", description="d", status=Job.JobStatus.OPEN)
        self.application = JobApplication.objects.create(job=self.job, applicant=self.seeker)
        self.client.force_login(self.seeker)
        self.withdraw = reverse("applications:withdraw", args=[self.application.id])

    def test_my_applications_shows_current_status(self):
        JobApplication.objects.update(status=JobApplication.ApplicationStatus.INTERVIEW)
        self.assertContains(self.client.get(reverse("applications:my_applications")), "Interview")

    def test_seeker_can_withdraw_applied_application(self):
        self.client.post(self.withdraw)
        self.assertFalse(JobApplication.objects.exists())

    def test_cannot_withdraw_after_interview(self):
        JobApplication.objects.update(status=JobApplication.ApplicationStatus.INTERVIEW)
        self.assertEqual(self.client.post(self.withdraw).status_code, 403)
        self.assertTrue(JobApplication.objects.exists())

    def test_report_flags_job_and_cannot_repeat(self):
        url = reverse("home.report_job", args=[self.job.id])
        self.client.post(url, {"reason": "scam"})
        self.client.post(url, {"reason": "spam"})
        self.job.refresh_from_db()
        self.assertTrue(self.job.flagged)
        self.assertEqual(self.job.reports.count(), 1)
