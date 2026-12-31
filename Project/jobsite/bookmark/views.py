from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect
from home.models import Job
from django.views.decorators.http import require_POST
from .models import Bookmark


@login_required
@require_POST
def add(request, id):
    job = get_object_or_404(Job, id=id)
    bookmark, created = Bookmark.objects.get_or_create(user=request.user, job=job)
    # here we assign the request to a  bookmark and created db variable 
    # changed to use db storage instead of session, i previously used request.session...
    if not created: # if created, user made the job, other wise they didnt
        bookmark.delete()
        messages.info(request, 'You have unbookmarked this job.')
    else:
        messages.success(request, 'Job bookmarked.')

    return redirect('home.job_detail', job_id=id)