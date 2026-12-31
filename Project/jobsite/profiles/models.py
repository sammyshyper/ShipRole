from django.db import models
from django.contrib.auth.models import User
# Profile model: holds user's skills, headline, and name
class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)

    headline = models.CharField(max_length=200, blank=True)
    skills = models.TextField(blank=True)

    # Privacy settings 
    # goal is to be able to modify which things recruters see
    is_public = models.BooleanField(default=True)
    show_headline = models.BooleanField(default=True)
    show_skills = models.BooleanField(default=True)
    show_experience = models.BooleanField(default=True)
    show_links = models.BooleanField(default=True)
    show_email = models.BooleanField(default=False)
    show_location = models.BooleanField(default=True)
    show_projects = models.BooleanField(default=True)

    # Approximate city-level coordinates support the recruiter applicant map.
    # They remain private unless show_location is enabled.
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.user.username

# Education model: holds education experiences
class Education(models.Model):
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE)
    school = models.CharField(max_length=100)
    major = models.CharField(max_length=100)
    start_date = models.CharField(max_length=50)
    end_date = models.CharField(max_length=50)

    def __str__(self):
        return f"{self.major} at {self.school}"

# Experience model: holds relevant work experiences
class Experience(models.Model):
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE)
    title = models.CharField(max_length=100)
    company = models.CharField(max_length=100)
    desc = models.TextField(blank=True)
    start_date = models.CharField(max_length=50)
    end_date = models.CharField(max_length=50, null=True, blank=True)

    def __str__(self):
        return f"{self.title} at {self.company}"

# Link model: holds relevant links to sites
class Link(models.Model):
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE)
    site = models.CharField(max_length=100)
    url = models.URLField()

    def __str__(self):
        return self.site

# Message model: stores related message data

class Project(models.Model):
    profile = models.ForeignKey(
        Profile,
        on_delete=models.CASCADE,
        related_name='projects',
    )
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    url = models.URLField(blank=True)

    def __str__(self):
        return self.name


class Message(models.Model):
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_messages')
    content = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.sender} to {self.recipient}'


class SavedSearch(models.Model):
    recruiter = models.ForeignKey(User, on_delete=models.CASCADE, related_name='saved_searches')
    name = models.CharField(max_length=100)
    skills = models.CharField(max_length=200, blank=True)
    location = models.CharField(max_length=200, blank=True)
    projects = models.CharField(max_length=200, blank=True)
    last_checked = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


