import secrets

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import AccountInfo

HOME_URL = 'home.index'


class AccountPageTests(TestCase):
    def setUp(self):
        self.seeker = User.objects.create_user(username='seeker')
        AccountInfo.objects.create(user=self.seeker, type='jobseeker')

    # the public account pages load for anonymous users
    def test_public_pages_load(self):
        for name in ('accounts.login', 'accounts.signup', 'accounts.jobseeker_signup', 'accounts.recruiter_signup'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    # logout confirm page loads, and logging out sends the user home
    def test_logout(self):
        self.client.force_login(self.seeker)
        self.assertEqual(self.client.get(reverse('accounts.logout_confirm')).status_code, 200)
        self.assertRedirects(self.client.get(reverse('accounts.logout')), reverse(HOME_URL))

    # logged out users are sent to login instead of the delete page
    def test_delete_account_requires_login(self):
        response = self.client.get(reverse('delete_account'))
        self.assertEqual(response.status_code, 302)

    # job seekers can see the delete account page
    def test_delete_account_page_loads(self):
        self.client.force_login(self.seeker)
        self.assertEqual(self.client.get(reverse('delete_account')).status_code, 200)

    # str shows the username
    def test_account_info_str(self):
        self.assertIn('seeker', str(self.seeker.accountinfo))


class SignupLoginTests(TestCase):
    def setUp(self):
        # generated at runtime so no credential is hardcoded
        self.secret = secrets.token_urlsafe(16)

    def signup_data(self, username):
        return {
            'username': username, 'first_name': 'Test', 'last_name': 'User', 'email': f'{username}@example.com',
            'city': '', 'state': '', 'zip_code': '', 'password1': self.secret, 'password2': self.secret,
        }

    # a job seeker signup creates the account and a profile
    def test_jobseeker_signup(self):
        response = self.client.post(reverse('accounts.jobseeker_signup'), self.signup_data('newseeker'))
        self.assertRedirects(response, reverse(HOME_URL), fetch_redirect_response=False)
        user = User.objects.get(username='newseeker')
        self.assertEqual(user.accountinfo.type, 'jobseeker')
        self.assertTrue(hasattr(user, 'profile'))

    # a recruiter signup saves the company name
    def test_recruiter_signup(self):
        data = self.signup_data('newrecruiter')
        data['company_name'] = 'Acme'
        response = self.client.post(reverse('accounts.recruiter_signup'), data)
        self.assertRedirects(response, reverse(HOME_URL), fetch_redirect_response=False)
        self.assertEqual(User.objects.get(username='newrecruiter').accountinfo.company_name, 'Acme')

    # invalid signups show the form again
    def test_invalid_signups_rerender(self):
        self.assertEqual(self.client.post(reverse('accounts.jobseeker_signup'), {}).status_code, 200)
        self.assertEqual(self.client.post(reverse('accounts.recruiter_signup'), {}).status_code, 200)

    # correct credentials log in, wrong ones show an error
    def test_login(self):
        User.objects.create_user(username='member', password=self.secret)
        response = self.client.post(reverse('accounts.login'), {'username': 'member', 'password': self.secret})
        self.assertRedirects(response, reverse(HOME_URL), fetch_redirect_response=False)
        self.client.logout()
        response = self.client.post(reverse('accounts.login'), {'username': 'member', 'password': 'wrong'})
        self.assertContains(response, 'incorrect')

    # deleting with the right password removes the account
    def test_delete_account(self):
        user = User.objects.create_user(username='leaving', password=self.secret)
        AccountInfo.objects.create(user=user, type='jobseeker')
        self.client.force_login(user)
        response = self.client.post(reverse('delete_account'), {'password': 'wrong'})
        self.assertContains(response, 'Incorrect password')
        response = self.client.post(reverse('delete_account'), {'password': self.secret})
        self.assertRedirects(response, reverse(HOME_URL), fetch_redirect_response=False)
        self.assertFalse(User.objects.filter(username='leaving').exists())
