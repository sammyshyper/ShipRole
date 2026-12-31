from django.db import models
from django.contrib.auth.models import User

# Stores information about a user's account
# Includes account type as well as locations
class AccountInfo(models.Model):
    acc_type = [
        ('jobseeker', 'Jobseeker'),
        ('recruiter', 'Recruiter'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE)
    type = models.CharField(max_length=20, choices=acc_type)

    city = models.CharField(max_length=100)
    state = models.CharField(max_length=2)
    zip_code = models.CharField(max_length=10)
    # Only used for recruiters
    company_name = models.CharField(max_length=100, blank=True)

    def __str__(self):
        return self.type