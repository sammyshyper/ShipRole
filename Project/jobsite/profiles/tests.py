from django.test import TestCase

# Create your tests here.
# Libraries for User Story #5 tests
from django.urls import reverse
from django.contrib.auth.models import User
from accounts.models import AccountInfo
from django.core import mail
from home.models import Job
from .models import Profile, Project, Education, Experience, Link, Message, SavedSearch
from .recommendations import parse_skills, candidate_match
from .location import geocode_profile_location
from decimal import Decimal
from unittest.mock import patch


class ProfileLocationTests(TestCase):
    @patch('profiles.location.geocode_city')
    def test_profile_coordinates_are_saved_from_city_and_state(self, geocode_city):
        geocode_city.return_value = (Decimal('33.748997'), Decimal('-84.387985'))
        seeker = User.objects.create_user(username='mapped-seeker', password='pass12345')
        AccountInfo.objects.create(
            user=seeker,
            type='jobseeker',
            city='Atlanta',
            state='ga',
            zip_code='30332',
        )
        profile = Profile.objects.create(user=seeker)

        mapped = geocode_profile_location(profile)

        profile.refresh_from_db()
        self.assertTrue(mapped)
        geocode_city.assert_called_once_with('Atlanta', 'GA')
        self.assertEqual(profile.latitude, Decimal('33.748997'))
        self.assertEqual(profile.longitude, Decimal('-84.387985'))

    @patch('profiles.location.geocode_city')
    def test_missing_location_is_not_sent_to_geocoder(self, geocode_city):
        seeker = User.objects.create_user(username='unmapped-seeker', password='pass12345')
        AccountInfo.objects.create(user=seeker, type='jobseeker', city='', state='')
        profile = Profile.objects.create(user=seeker)

        self.assertFalse(geocode_profile_location(profile))
        geocode_city.assert_not_called()

# User Story #5 tests (privacy settings )
class PrivacySettingsTests(TestCase):
    # Create a job seeker with a profile and a recruiter before each test
    def setUp(self):
        self.seeker = User.objects.create_user(username='seeker')
        # vulnerability sonarqube "password"
        AccountInfo.objects.create(user=self.seeker, type='jobseeker')
        self.profile = Profile.objects.create(user=self.seeker, headline='Python Dev', skills='Django, SQL')
        self.recruiter = User.objects.create_user(username='recruiter')
        # sonarqube vulnerability "password"
        AccountInfo.objects.create(user=self.recruiter, type='recruiter')

    # testing if the settings work
    def test_settings_persist(self):
        self.client.force_login(self.seeker) 
        # sonarqube vulnerability "password"
        self.client.post(reverse('privacy_settings'), {'is_public': 'on', 'show_headline': 'on'})
        self.profile.refresh_from_db()
        self.assertTrue(self.profile.show_headline)
        self.assertFalse(self.profile.show_skills)

    # test sections the seeker turned off are left out of what the recruiter sees
    def test_hidden_fields_not_shown_to_recruiter(self):
        self.profile.show_skills = False
        self.profile.save()
        self.client.force_login(self.recruiter)
        # sonarqube vulnerability "password"
        response = self.client.get(reverse('public_profile', args=['seeker']))
        self.assertContains(response, 'Python Dev')
        self.assertNotContains(response, 'Django, SQL')


class CandidateSearchTests(TestCase):
    def setUp(self):
        self.recruiter = User.objects.create_user(username='recruiter-search')
        # sonarqube vulnerability, removed password
        AccountInfo.objects.create(
            user=self.recruiter,
            type='recruiter',
            city='Atlanta',
            state='GA',
            zip_code='30332',
        )
        self.seeker = User.objects.create_user(username='searchable-seeker')
        # sonarqube vulnerability, removed password 
        AccountInfo.objects.create(
            user=self.seeker,
            type='jobseeker',
            city='Decatur',
            state='GA',
            zip_code='30030',
        )
        self.profile = Profile.objects.create(
            user=self.seeker,
            headline='Backend Developer',
            skills='Python, Django, SQL',
        )
        self.project = Project.objects.create(
            profile=self.profile,
            name='Campus Jobs Portal',
            description='A Django recruiting platform',
            url='https://example.com/jobs',
        )
    
        self.client.force_login(self.recruiter)
        # sonarqube vulnerability password removed

    def test_recruiter_can_search_visible_skills(self):
        response = self.client.get(reverse('candidate_search'), {'skills': 'Django'})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'searchable-seeker')
        self.assertContains(response, 'Python, Django, SQL')

    def test_hidden_skills_are_not_searchable_or_displayed(self):
        self.profile.show_skills = False
        self.profile.save(update_fields=['show_skills'])

        response = self.client.get(reverse('candidate_search'), {'skills': 'Django'})

        self.assertNotContains(response, 'searchable-seeker')
        self.assertNotContains(response, 'Python, Django, SQL')

    def test_location_search_respects_location_privacy(self):
        response = self.client.get(reverse('candidate_search'), {'location': 'Decatur'})
        self.assertContains(response, 'searchable-seeker')

        self.profile.show_location = False
        self.profile.save(update_fields=['show_location'])
        response = self.client.get(reverse('candidate_search'), {'location': 'Decatur'})
        self.assertNotContains(response, 'searchable-seeker')

    def test_project_search_respects_project_privacy(self):
        response = self.client.get(reverse('candidate_search'), {'projects': 'Campus'})
        self.assertContains(response, 'searchable-seeker')
        self.assertContains(response, 'Campus Jobs Portal')

        self.profile.show_projects = False
        self.profile.save(update_fields=['show_projects'])
        response = self.client.get(reverse('candidate_search'), {'projects': 'Campus'})
        self.assertNotContains(response, 'searchable-seeker')
        self.assertNotContains(response, 'Campus Jobs Portal')

    def test_private_profile_is_not_searchable(self):
        self.profile.is_public = False
        self.profile.save(update_fields=['is_public'])

        response = self.client.get(reverse('candidate_search'), {'skills': 'Django'})

        self.assertNotContains(response, 'searchable-seeker')

    def test_profile_with_all_searchable_fields_hidden_is_not_listed(self):
        self.profile.show_skills = False
        self.profile.show_location = False
        self.profile.show_projects = False
        self.profile.save(update_fields=['show_skills', 'show_location', 'show_projects'])

        response = self.client.get(reverse('candidate_search'))

        self.assertNotContains(response, 'searchable-seeker')

    def test_non_recruiters_are_blocked(self):
        self.client.logout()

        self.client.force_login(self.seeker)
        # sonarqube vulnerability password removed

        response = self.client.get(reverse('candidate_search'))

        self.assertEqual(response.status_code, 403)

    def test_anonymous_users_are_sent_to_login(self):
        self.client.logout()

        response = self.client.get(reverse('candidate_search'))

        self.assertEqual(response.status_code, 302)
        self.assertIn('/accounts/login/', response.url)

    def test_job_seeker_can_add_project(self):
        self.client.logout()
        self.client.force_login(self.seeker)
        # sonarqube vulnerability, removed password

        response = self.client.post(reverse('add_project'), {
            'name': 'Portfolio Site',
            'description': 'Personal project showcase',
            'url': 'https://example.com/portfolio',
        })

        self.assertRedirects(response, reverse('profile'))
        self.assertTrue(Project.objects.filter(profile=self.profile, name='Portfolio Site').exists())


class ProfileSectionTests(TestCase):
    def setUp(self):
        self.seeker = User.objects.create_user(username='seeker')
        AccountInfo.objects.create(user=self.seeker, type='jobseeker')
        self.profile = Profile.objects.create(user=self.seeker)
        self.recruiter = User.objects.create_user(username='recruiter')
        AccountInfo.objects.create(user=self.recruiter, type='recruiter', company_name='Acme')
        self.client.force_login(self.seeker)

    # profile pages load for both account types
    def test_profile_pages_load(self):
        self.assertEqual(self.client.get(reverse('profile')).status_code, 200)
        for name in ('edit_profile', 'add_education', 'add_experience', 'add_link', 'add_project', 'privacy_settings'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)
        self.client.force_login(self.recruiter)
        self.assertEqual(self.client.get(reverse('profile')).status_code, 200)

    # recruiters are sent home from the seeker edit pages
    def test_recruiter_redirected_from_seeker_pages(self):
        self.client.force_login(self.recruiter)
        for name in ('edit_profile', 'add_education', 'add_experience', 'add_link', 'privacy_settings'):
            self.assertRedirects(self.client.get(reverse(name)), reverse('home.index'), fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse('add_project')).status_code, 403)

    # headline and skills can be edited
    def test_edit_profile(self):
        response = self.client.post(reverse('edit_profile'), {'headline': 'Dev', 'skills': 'Python'})
        self.assertRedirects(response, reverse('profile'))
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.headline, 'Dev')

    # education can be added, edited, and deleted
    def test_education_crud(self):
        data = {'school': 'Tech', 'major': 'CS', 'start_date': '2024', 'end_date': '2028'}
        self.assertRedirects(self.client.post(reverse('add_education'), data), reverse('profile'))
        education = Education.objects.get(profile=self.profile)
        self.assertEqual(self.client.get(reverse('edit_education', args=[education.id])).status_code, 200)
        data['major'] = 'Math'
        self.client.post(reverse('edit_education', args=[education.id]), data)
        education.refresh_from_db()
        self.assertEqual(education.major, 'Math')
        self.assertIn('Math', str(education))
        self.client.post(reverse('delete_education', args=[education.id]))
        self.assertFalse(Education.objects.exists())

    # experience can be added, edited, and deleted
    def test_experience_crud(self):
        data = {'title': 'Intern', 'company': 'Acme', 'desc': 'Coding', 'start_date': '2025', 'end_date': ''}
        self.assertRedirects(self.client.post(reverse('add_experience'), data), reverse('profile'))
        experience = Experience.objects.get(profile=self.profile)
        self.assertEqual(self.client.get(reverse('edit_experience', args=[experience.id])).status_code, 200)
        data['title'] = 'Engineer'
        self.client.post(reverse('edit_experience', args=[experience.id]), data)
        experience.refresh_from_db()
        self.assertEqual(experience.title, 'Engineer')
        self.assertTrue(str(experience))
        self.client.post(reverse('delete_experience', args=[experience.id]))
        self.assertFalse(Experience.objects.exists())

    # links can be added, edited, and deleted
    def test_link_crud(self):
        data = {'site': 'GitHub', 'url': 'https://github.com/seeker'}
        self.assertRedirects(self.client.post(reverse('add_link'), data), reverse('profile'))
        link = Link.objects.get(profile=self.profile)
        self.assertEqual(self.client.get(reverse('edit_link', args=[link.id])).status_code, 200)
        data['site'] = 'Portfolio'
        self.client.post(reverse('edit_link', args=[link.id]), data)
        link.refresh_from_db()
        self.assertEqual(link.site, 'Portfolio')
        self.assertTrue(str(link))
        self.client.post(reverse('delete_link', args=[link.id]))
        self.assertFalse(Link.objects.exists())

    # projects can be edited and deleted
    def test_project_edit_and_delete(self):
        project = Project.objects.create(profile=self.profile, name='App', description='A web app')
        self.assertEqual(self.client.get(reverse('edit_project', args=[project.id])).status_code, 200)
        self.client.post(reverse('edit_project', args=[project.id]), {'name': 'New App', 'description': '', 'url': ''})
        project.refresh_from_db()
        self.assertEqual(project.name, 'New App')
        self.assertTrue(str(project))
        self.client.post(reverse('delete_project', args=[project.id]))
        self.assertFalse(Project.objects.exists())

    # owners and recruiters can view a public profile, other seekers cannot
    def test_public_profile_access(self):
        url = reverse('public_profile', args=['seeker'])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.force_login(self.recruiter)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.profile.is_public = False
        self.profile.save()
        self.assertEqual(self.client.get(url).status_code, 200)
        other = User.objects.create_user(username='other')
        AccountInfo.objects.create(user=other, type='jobseeker')
        self.client.force_login(other)
        self.assertRedirects(self.client.get(url), reverse('home.index'), fetch_redirect_response=False)

    # a recruiter message shows up in both inboxes
    def test_send_message_and_inbox(self):
        self.client.force_login(self.recruiter)
        url = reverse('send_message', args=[self.seeker.id])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertRedirects(self.client.post(url, {'content': 'Hello there'}), reverse('inbox'))
        message = Message.objects.get()
        self.assertEqual(message.recipient, self.seeker)
        self.assertTrue(str(message))
        self.assertContains(self.client.get(reverse('inbox')), 'Hello there')
        self.client.force_login(self.seeker)
        self.assertContains(self.client.get(reverse('inbox')), 'Hello there')

    # recruiters can email a job seeker
    def test_send_email(self):
        self.seeker.email = 'seeker@example.com'
        self.seeker.save()
        self.client.force_login(self.recruiter)
        url = reverse('send_email', args=[self.seeker.id])
        self.assertEqual(self.client.get(url).status_code, 200)
        response = self.client.post(url, {'subject': 'Hi', 'content': 'Interested?'})
        self.assertRedirects(response, url)
        self.assertEqual(len(mail.outbox), 1)


class CandidateSearchTests(TestCase):
    def setUp(self):
        self.recruiter = User.objects.create_user(username='recruiter')
        AccountInfo.objects.create(user=self.recruiter, type='recruiter')
        seeker = User.objects.create_user(username='seeker')
        AccountInfo.objects.create(user=seeker, type='jobseeker', city='Atlanta', state='GA')
        self.profile = Profile.objects.create(user=seeker, skills='Python, Django')
        Project.objects.create(profile=self.profile, name='Robot', description='Python robot')
        self.client.force_login(self.recruiter)

    # filters find the matching candidate
    def test_search_filters(self):
        response = self.client.get(reverse('candidate_search'), {'skills': 'Python', 'location': 'Atlanta', 'projects': 'Robot'})
        self.assertContains(response, 'seeker')

    # a search can be saved, reopened, and needs a name
    def test_saved_search(self):
        data = {'action': 'save', 'name': 'Python devs', 'skills': 'Python', 'location': 'GA', 'projects': 'Robot'}
        self.assertContains(self.client.post(reverse('candidate_search'), data), 'Search saved!')
        search = SavedSearch.objects.get()
        self.assertTrue(str(search))
        response = self.client.get(reverse('candidate_search'), {'saved_search': search.id})
        self.assertEqual(response.status_code, 200)
        data['name'] = ''
        self.assertContains(self.client.post(reverse('candidate_search'), data), 'Enter a valid name')

    # job seekers cannot search candidates
    def test_seeker_forbidden(self):
        self.client.force_login(self.profile.user)
        self.assertEqual(self.client.get(reverse('candidate_search')).status_code, 403)
        self.assertEqual(self.client.get(reverse('candidate_recommendations')).status_code, 403)

    # recommendations rank candidates whose skills match the job
    def test_recommendations(self):
        job = Job.objects.create(title='Dev', description='Code', skills='Python, Go', recruiter=self.recruiter)
        response = self.client.get(reverse('candidate_recommendations'), {'job': job.id})
        self.assertContains(response, 'seeker')
        self.assertEqual(self.client.get(reverse('candidate_recommendations'), {'job': 'abc'}).status_code, 404)


class RecommendationHelperTests(TestCase):
    # skills are split, trimmed, and deduplicated
    def test_parse_skills(self):
        self.assertEqual(parse_skills('Python, python; Django\nSQL'), ['Python', 'Django', 'SQL'])
        self.assertEqual(parse_skills(None), [])

    # the score is the percent of job skills the candidate shows
    def test_candidate_match(self):
        user = User.objects.create_user(username='seeker')
        profile = Profile.objects.create(user=user, skills='Python')
        Project.objects.create(profile=profile, name='API', description='Built with Django')
        job = Job(title='Dev', description='Code', skills='Python, Django, Go')
        matched, score = candidate_match(job, profile)
        self.assertEqual(matched, ['Python', 'Django'])
        self.assertEqual(score, 67)
        self.assertEqual(candidate_match(Job(skills=''), profile), ([], 0))
