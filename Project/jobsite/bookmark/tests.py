from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from accounts.models import AccountInfo
from home.models import Job
from .models import Bookmark

ADD_URL = 'bookmark.add'


class BookmarkTests(TestCase):
    def setUp(self):
        self.seeker = User.objects.create_user(username='seeker')
        AccountInfo.objects.create(user=self.seeker, type='jobseeker')
        self.job = Job.objects.create(title='Engineer', description='Build things', status='open')

    # posting once bookmarks the job, posting again removes it
    def test_bookmark_toggles(self):
        self.client.force_login(self.seeker)
        url = reverse(ADD_URL, args=[self.job.id])
        response = self.client.post(url)
        self.assertRedirects(response, reverse('home.job_detail', args=[self.job.id]), fetch_redirect_response=False)
        self.assertTrue(Bookmark.objects.filter(user=self.seeker, job=self.job).exists())
        self.client.post(url)
        self.assertFalse(Bookmark.objects.filter(user=self.seeker, job=self.job).exists())

    # bookmarking only accepts POST
    def test_get_not_allowed(self):
        self.client.force_login(self.seeker)
        self.assertEqual(self.client.get(reverse(ADD_URL, args=[self.job.id])).status_code, 405)

    # logged out users cannot bookmark
    def test_requires_login(self):
        self.client.post(reverse(ADD_URL, args=[self.job.id]))
        self.assertFalse(Bookmark.objects.exists())

    # str names the user and the job
    def test_str(self):
        bookmark = Bookmark.objects.create(user=self.seeker, job=self.job)
        self.assertEqual(str(bookmark), 'seeker bookmarked Engineer')
