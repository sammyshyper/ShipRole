from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from decimal import Decimal
from unittest.mock import patch

from accounts.models import AccountInfo
import json
from datetime import timedelta
from io import BytesIO, StringIO
from unittest.mock import MagicMock
from django.core.cache import cache
from django.core.management import call_command
from django.utils import timezone
from profiles.models import Profile
from .forms import JobForm, JobSearchForm
from .location import geocode_city
from .models import Job, JobApplication


class JobPostingTests(TestCase):
    def setUp(self):
        self.recruiter = User.objects.create_user(username='recruiter')
        self.other_recruiter = User.objects.create_user(username='other')
        self.seeker = User.objects.create_user(username='seeker')
        # sonarqube vulnerabilites removed: "password=<some password>"
        for user, account_type in (
            (self.recruiter, 'recruiter'),
            (self.other_recruiter, 'recruiter'),
            (self.seeker, 'jobseeker'),
        ):
            AccountInfo.objects.create(user=user, type=account_type)

    def test_recruiter_can_post_and_edit_own_job(self):
        self.client.force_login(self.recruiter)
        response = self.client.post(reverse('home.create_job'), {
            'title': 'Engineer', 'description': 'Build things', 'status': 'open', 'work_type': 'onsite',
        })
        self.assertRedirects(response, reverse('home.my_jobs'))
        job = Job.objects.get(title='Engineer')
        self.assertEqual(job.recruiter, self.recruiter)
        self.assertContains(self.client.get(reverse('home.index')), 'Engineer')

        response = self.client.post(reverse('home.edit_job', args=[job.id]), {
            'title': 'Senior Engineer', 'description': 'Lead projects', 'status': 'closed', 'work_type': 'onsite',
        })
        self.assertRedirects(response, reverse('home.my_jobs'))
        job.refresh_from_db()
        self.assertEqual((job.title, job.description, job.status), ('Senior Engineer', 'Lead projects', 'closed'))
        self.assertNotContains(self.client.get(reverse('home.index')), 'Senior Engineer')

    def test_only_owner_can_edit(self):
        job = Job.objects.create(title='Engineer', description='Build things', status='open', recruiter=self.recruiter)
        self.client.force_login(self.other_recruiter)
        self.assertEqual(self.client.get(reverse('home.edit_job', args=[job.id])).status_code, 404)
        self.assertEqual(self.client.post(reverse('home.edit_job', args=[job.id]), {
            'title': 'Changed', 'description': 'Changed', 'status': 'closed', 'work_type': 'onsite',
        }).status_code, 404)
        job.refresh_from_db()
        self.assertEqual(job.title, 'Engineer')

    def test_job_seeker_cannot_post_or_edit(self):
        job = Job.objects.create(title='Engineer', description='Build things', status='open', recruiter=self.recruiter)
        self.client.force_login(self.seeker)
        self.assertEqual(self.client.get(reverse('home.create_job')).status_code, 403)
        self.assertEqual(self.client.post(reverse('home.create_job'), {
            'title': 'Fake', 'description': 'Fake', 'status': 'open', 'work_type': 'onsite',
        }).status_code, 403)
        self.assertEqual(self.client.get(reverse('home.edit_job', args=[job.id])).status_code, 403)

    def test_application_is_once_per_seeker_and_only_on_open_jobs(self):
        job = Job.objects.create(title='Engineer', description='Build things', status='open', recruiter=self.recruiter)
        apply_url = reverse('home.apply_to_job', args=[job.id])
        self.client.force_login(self.seeker)
        self.assertRedirects(self.client.post(apply_url), reverse('home.job_detail', args=[job.id]))
        self.client.post(apply_url)
        self.assertEqual(JobApplication.objects.filter(job=job, applicant=self.seeker).count(), 1)
        job.status = 'closed'
        job.save()
        self.assertEqual(self.client.post(apply_url).status_code, 404)

    def test_recruiter_cannot_apply(self):
        job = Job.objects.create(title='Engineer', description='Build things', status='open', recruiter=self.other_recruiter)
        self.client.force_login(self.recruiter)
        self.assertEqual(self.client.post(reverse('home.apply_to_job', args=[job.id])).status_code, 403)

    def test_map_shows_only_open_jobs_and_location(self):
        visible = Job.objects.create(title='Nearby Engineer', description='Build', status='open',
                                     recruiter=self.recruiter, city='Atlanta', state='GA',
                                     latitude=Decimal('33.748997'), longitude=Decimal('-84.387985'))
        Job.objects.create(title='Closed Engineer', description='Build', status='closed', recruiter=self.recruiter)
        response = self.client.get(reverse('home.job_map'))
        self.assertContains(response, 'Nearby Engineer')
        self.assertContains(response, '33.748997')
        self.assertContains(response, reverse('home.job_detail', args=[visible.id]))
        self.assertNotContains(response, 'Closed Engineer')

    @patch('home.views.geocode_city', return_value=(Decimal('33.748997'), Decimal('-84.387985')))
    def test_post_and_edit_location_updates_map_coordinates(self, geocode):
        self.client.force_login(self.recruiter)
        self.client.post(reverse('home.create_job'), {
            'title': 'Engineer', 'description': 'Build things', 'status': 'open', 'work_type': 'onsite',
            'city': 'Atlanta', 'state': 'ga',
        })
        job = Job.objects.get(title='Engineer')
        self.assertEqual((job.city, job.state), ('Atlanta', 'GA'))
        self.assertEqual(job.latitude, Decimal('33.748997'))
        geocode.assert_called_once_with('Atlanta', 'GA')

        geocode.return_value = (Decimal('34.052235'), Decimal('-118.243683'))
        self.client.post(reverse('home.edit_job', args=[job.id]), {
            'title': 'Engineer', 'description': 'Build things', 'status': 'open', 'work_type': 'onsite',
            'city': 'Los Angeles', 'state': 'CA',
        })
        job.refresh_from_db()
        self.assertEqual((job.latitude, job.longitude), (Decimal('34.052235'), Decimal('-118.243683')))
        geocode.assert_called_with('Los Angeles', 'CA')

    def test_location_requires_city_and_state_together(self):
        self.client.force_login(self.recruiter)
        response = self.client.post(reverse('home.create_job'), {
            'title': 'Engineer', 'description': 'Build things', 'status': 'open', 'work_type': 'onsite', 'city': 'Atlanta',
        })
        self.assertContains(response, 'Enter both city and state')
        self.assertFalse(Job.objects.exists())

    @patch('home.views.geocode_city')
    def test_recruiter_can_place_any_city_pin_manually(self, geocode):
        self.client.force_login(self.recruiter)
        response = self.client.post(reverse('home.create_job'), {
            'title': 'Engineer', 'description': 'Build things', 'status': 'open', 'work_type': 'onsite',
            'city': 'Roswell', 'state': 'GA', 'latitude': '34.023200', 'longitude': '-84.361600',
        })
        self.assertRedirects(response, reverse('home.my_jobs'))
        job = Job.objects.get(title='Engineer')
        self.assertEqual((job.latitude, job.longitude), (Decimal('34.023200'), Decimal('-84.361600')))
        geocode.assert_not_called()

    @patch('home.views.geocode_city', return_value=(Decimal('34.023200'), Decimal('-84.361600')))
    def test_recruiter_can_search_city_location(self, geocode):
        self.client.force_login(self.recruiter)
        response = self.client.get(reverse('home.search_job_location'), {'city': 'Roswell', 'state': 'ga'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'latitude': 34.0232, 'longitude': -84.3616})
        geocode.assert_called_once_with('Roswell', 'GA')

    def test_job_seeker_cannot_search_job_location(self):
        self.client.force_login(self.seeker)
        self.assertEqual(self.client.get(reverse('home.search_job_location'), {'city': 'Atlanta', 'state': 'GA'}).status_code, 403)

    @patch('home.views.geocode_city')
    def test_recruiter_office_pin_appears_on_candidate_job_page(self, geocode):
        self.client.force_login(self.recruiter)
        response = self.client.post(reverse('home.create_job'), {
            'title': 'Office Engineer', 'description': 'Build things', 'status': 'open', 'work_type': 'onsite',
            'city': 'Atlanta', 'state': 'GA', 'office_address': '123 Main St, Suite 400',
            'latitude': '33.749001', 'longitude': '-84.388001', 'office_pin_confirmed': 'true',
        })
        self.assertRedirects(response, reverse('home.my_jobs'))
        job = Job.objects.get(title='Office Engineer')
        self.assertTrue(job.office_pin_confirmed)
        self.assertEqual(job.office_address, '123 Main St, Suite 400')
        geocode.assert_not_called()

        self.client.force_login(self.seeker)
        detail = self.client.get(reverse('home.job_detail', args=[job.id]))
        self.assertContains(detail, 'Office location')
        self.assertContains(detail, '123 Main St, Suite 400')
        self.assertContains(detail, '33.749001')
        self.assertContains(detail, 'job_detail_map.js')
        self.assertContains(self.client.get(reverse('home.job_map')), 'Office pin')

        self.client.force_login(self.recruiter)
        response = self.client.post(reverse('home.edit_job', args=[job.id]), {
            'title': 'Office Engineer', 'description': 'Build things', 'status': 'open', 'work_type': 'onsite',
            'city': 'Atlanta', 'state': 'GA', 'office_address': '456 Peachtree St',
            'latitude': '33.750000', 'longitude': '-84.390000', 'office_pin_confirmed': 'true',
        })
        self.assertRedirects(response, reverse('home.my_jobs'))
        job.refresh_from_db()
        self.assertEqual((job.latitude, job.longitude), (Decimal('33.750000'), Decimal('-84.390000')))
        self.assertEqual(job.office_address, '456 Peachtree St')
        geocode.assert_not_called()

    def test_office_address_requires_confirmed_pin(self):
        self.client.force_login(self.recruiter)
        response = self.client.post(reverse('home.create_job'), {
            'title': 'Office Engineer', 'description': 'Build things', 'status': 'open', 'work_type': 'onsite',
            'city': 'Atlanta', 'state': 'GA', 'office_address': '123 Main St',
        })
        self.assertContains(response, 'Place an exact office pin')
        self.assertFalse(Job.objects.exists())

    @patch('home.views.geocode_city', return_value=(Decimal('33.749000'), Decimal('-84.388000')))
    def test_city_lookup_is_not_labeled_as_office_pin(self, geocode):
        self.client.force_login(self.recruiter)
        self.client.post(reverse('home.create_job'), {
            'title': 'City Engineer', 'description': 'Build things', 'status': 'open', 'work_type': 'onsite',
            'city': 'Atlanta', 'state': 'GA',
        })
        job = Job.objects.get(title='City Engineer')
        self.assertFalse(job.office_pin_confirmed)
        detail = self.client.get(reverse('home.job_detail', args=[job.id]))
        self.assertContains(detail, 'Approximate city location')

    def test_changing_city_requires_moving_existing_office_pin(self):
        job = Job.objects.create(
            title='Office Engineer', description='Build things', status='open', recruiter=self.recruiter,
            city='Atlanta', state='GA', office_address='123 Main St',
            latitude=Decimal('33.749001'), longitude=Decimal('-84.388001'), office_pin_confirmed=True,
        )
        self.client.force_login(self.recruiter)
        response = self.client.post(reverse('home.edit_job', args=[job.id]), {
            'title': 'Office Engineer', 'description': 'Build things', 'status': 'open', 'work_type': 'onsite',
            'city': 'Roswell', 'state': 'GA', 'office_address': '123 Main St',
            'latitude': '33.749001', 'longitude': '-84.388001', 'office_pin_confirmed': 'true',
        })
        self.assertContains(response, 'Move the office pin to the new location')
        job.refresh_from_db()
        self.assertEqual(job.city, 'Atlanta')


class JobFeatureTests(TestCase):
    def setUp(self):
        self.recruiter = User.objects.create_user(username='recruiter')
        AccountInfo.objects.create(user=self.recruiter, type='recruiter', company_name='Acme')
        self.seeker = User.objects.create_user(username='seeker')
        AccountInfo.objects.create(user=self.seeker, type='jobseeker')
        Profile.objects.create(user=self.seeker, skills='Python, Django')
        self.job = Job.objects.create(
            title='Python Dev', description='Build APIs', skills='Python, Django', city='Atlanta', state='GA',
            salary_min=50000, salary_max=90000, status='open', recruiter=self.recruiter,
        )

    # every search filter runs and still finds the matching job
    def test_find_jobs_filters(self):
        self.client.force_login(self.seeker)
        params = {
            'title': 'Python', 'skills': 'Django', 'location': 'Atlanta', 'salary_min': '40000', 'salary_max': '100000',
            'work_type': 'onsite', 'sponsored': 'no', 'q': 'APIs', 'sort': 'title', 'per_page': '5',
        }
        response = self.client.get(reverse('home.find_jobs'), params)
        self.assertContains(response, 'Python Dev')
        self.assertEqual(self.client.get(reverse('home.find_jobs'), {'sponsored': 'yes'}).status_code, 200)

    # pages that only show data load for the right users
    def test_pages_load(self):
        self.assertEqual(self.client.get(reverse('home.job_map')).status_code, 200)
        self.client.force_login(self.recruiter)
        self.assertEqual(self.client.get(reverse('home.index')).status_code, 200)
        self.assertEqual(self.client.get(reverse('home.my_jobs')).status_code, 200)
        self.assertEqual(self.client.get(reverse('home.analytics_job', args=[self.job.id])).status_code, 200)
        self.assertEqual(self.client.get(reverse('home.auto_bump', args=[self.job.id])).status_code, 200)

    # job seekers cannot see analytics
    def test_analytics_forbidden_for_seeker(self):
        self.client.force_login(self.seeker)
        self.assertEqual(self.client.get(reverse('home.analytics_job', args=[self.job.id])).status_code, 403)

    # a job can be bumped once a day
    def test_bump_job(self):
        self.client.force_login(self.recruiter)
        url = reverse('home.bump_job', args=[self.job.id])
        self.assertRedirects(self.client.get(url), reverse('home.my_jobs'))
        self.job.refresh_from_db()
        self.assertIsNotNone(self.job.last_bumped)
        self.assertRedirects(self.client.get(url), reverse('home.my_jobs'))
        self.client.force_login(self.seeker)
        self.assertEqual(self.client.get(url).status_code, 403)

    # closed jobs cannot be bumped
    def test_bump_closed_job(self):
        self.job.status = 'closed'
        self.job.save()
        self.client.force_login(self.recruiter)
        self.assertRedirects(self.client.get(reverse('home.bump_job', args=[self.job.id])), reverse('home.my_jobs'))
        self.assertRedirects(self.client.get(reverse('home.auto_bump', args=[self.job.id])), reverse('home.my_jobs'))

    # auto-bump saves the selected number of days
    def test_auto_bump_setting(self):
        self.client.force_login(self.recruiter)
        response = self.client.post(reverse('home.auto_bump', args=[self.job.id]), {'auto_bump_selection': '3'})
        self.assertRedirects(response, reverse('home.my_jobs'))
        self.job.refresh_from_db()
        self.assertEqual(self.job.auto_bump_selection, 3)

    # the auto_bump command bumps jobs whose wait has passed
    def test_auto_bump_command(self):
        old = timezone.now() - timedelta(days=5)
        Job.objects.filter(pk=self.job.pk).update(auto_bump_selection=3, last_bumped=old)
        call_command('auto_bump', stdout=StringIO())
        self.job.refresh_from_db()
        self.assertGreater(self.job.last_bumped, old)

    # the search form rejects a minimum salary above the maximum
    def test_search_form_salary_range(self):
        form = JobSearchForm(data={'salary_min': '100', 'salary_max': '50'})
        self.assertFalse(form.is_valid())

    # the job form rejects bad location input
    def test_job_form_location_errors(self):
        base = {'title': 'T', 'description': 'D', 'status': 'open', 'work_type': 'onsite'}
        for extra in (
            {'city': 'Atlanta'},
            {'city': 'Atlanta', 'state': 'G1'},
            {'latitude': '33'},
            {'latitude': '95', 'longitude': '200', 'city': 'Atlanta', 'state': 'GA'},
            {'latitude': '33', 'longitude': '-84'},
            {'office_pin_confirmed': 'true'},
            {'office_address': '1 Main St'},
        ):
            self.assertFalse(JobForm(data={**base, **extra}).is_valid(), extra)


class GeocodeCityTests(TestCase):
    def setUp(self):
        cache.clear()

    def fake_response(self, body):
        response = MagicMock()
        response.__enter__.return_value = BytesIO(json.dumps(body).encode())
        return response

    # a successful lookup returns decimals and is cached
    @patch('home.location.urlopen')
    def test_lookup_success(self, urlopen):
        urlopen.return_value = self.fake_response([{'lat': '33.7', 'lon': '-84.4'}])
        self.assertEqual(geocode_city('Atlanta', 'GA'), (Decimal('33.7'), Decimal('-84.4')))
        self.assertEqual(geocode_city('Atlanta', 'GA'), (Decimal('33.7'), Decimal('-84.4')))
        self.assertEqual(urlopen.call_count, 1)

    # empty results, bad coordinates, and network errors return None
    @patch('home.location.urlopen')
    def test_lookup_failures(self, urlopen):
        for result in ([], [{'lat': '100', 'lon': '0'}]):
            cache.clear()
            urlopen.return_value = self.fake_response(result)
            self.assertIsNone(geocode_city('Nowhere', 'ZZ'))
        cache.clear()
        urlopen.side_effect = OSError
        self.assertIsNone(geocode_city('Nowhere', 'ZZ'))
