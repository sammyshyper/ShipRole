from django.test import TestCase

# Create your tests here.
# Libraries for User Story #21 tests
from django.urls import reverse
from django.contrib.auth.models import User

# User Story #21 tests (CSV export)
class ExportTests(TestCase):
    # Create an admin and a regular user before each test
    def setUp(self):
        # sonarqube password vulnerability
        self.admin = User.objects.create_user(username='admin', is_staff=True)
        self.regular = User.objects.create_user(username='regular')

    # test the admin gets a CSV file with the header and a row for each user
    def test_admin_can_export_users(self):
        # sonarqube password vulnerability
        self.client.force_login(self.admin)
        response = self.client.get(reverse('reports.export_users'))
        self.assertEqual(response['Content-Type'], 'text/csv')
        content = response.content.decode()
        self.assertIn('username', content)
        self.assertIn('regular', content)

    # test non-admins can't download the data
    def test_non_admin_blocked(self):
        self.client.login(username='regular', password='pass12345')
        response = self.client.get(reverse('reports.export_users'))
        self.assertEqual(response.status_code, 302)
