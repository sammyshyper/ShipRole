from django.db import models
from django.contrib.auth.models import User
from home.models import Job

# created a model so bookmarks wouldnt be limited to their session
class Bookmark(models.Model): # bookmark model class, 
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='bookmarks')
    # user says who bookmarked
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='bookmarks')
    # job bookmarked 
    class Meta: # inspired prior art from other models, this avoids duplicate recrods
        constraints = [
            models.UniqueConstraint(fields=['user', 'job'], name='unique_user_job_bookmark'),
        ]

    def __str__(self):
        return f'{self.user.username} bookmarked {self.job.title}' 
