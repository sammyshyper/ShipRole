from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.db.models import Q # citing from Django docs "Making Queries", section "Complex lookups with Q objects"
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.utils import timezone
from datetime import timedelta
from profiles.models import Profile
from bookmark.models import Bookmark
from .forms import JobForm, JobReportForm, JobSearchForm
from .models import Job, JobApplication, JobReport
from .location import geocode_city
from django.db.models import F # using for comp 5, enables atomic counting directly in db

PER_PAGE_OPTIONS = ('5', '10', '20', '50')

def is_account_type(user, account_type):
    # Some users, such as admins, may not have an AccountInfo row.
    return hasattr(user, 'accountinfo') and user.accountinfo.type == account_type

def index(request):
    # Recruiters land on their dashboard; everyone else sees the job list.
    if is_account_type(request.user, 'recruiter'):
        return recruiter_home(request)
    return find_jobs(request)

def recruiter_home(request):
    # Summarize the recruiter's open roles and incoming applicants.
    open_jobs = Job.objects.filter(recruiter=request.user, status=Job.JobStatus.OPEN).order_by('-last_bumped', '-created_at')
    applications = JobApplication.objects.filter(job__recruiter=request.user).select_related('job', 'applicant')
    return render(request, 'home/recruiter_home.html', {
        'open_jobs': open_jobs[:5],
        'open_job_count': open_jobs.count(),
        'applicant_count': applications.count(),
        'new_applicant_count': applications.filter(status=JobApplication.ApplicationStatus.APPLIED).count(),
        'interview_count': applications.filter(status=JobApplication.ApplicationStatus.INTERVIEW).count(),
        'recent_applications': applications.order_by('-applied_at')[:5],
        'template_data': {'title': 'Recruiter Homepage'},
    })

def find_jobs(request):
    # Visitors and candidates see only jobs accepting applications.
    jobs = Job.objects.filter(status=Job.JobStatus.OPEN).select_related('recruiter__accountinfo').order_by('-last_bumped', '-created_at')
    search_form = JobSearchForm(request.GET or None)
    # story # 2 :
    # initial if else and syntax derived from Copilot suggestions and Django doc "Making Queries" 
    # I then applied the logic across skills, location, etc. Citing the sources because the material isn't in the course content.
    if search_form.is_valid():
        filters = search_form.cleaned_data # cleaned data from the form used to filter the query
        if filters['title']:
            jobs = jobs.filter(title__icontains=filters['title'])
        if filters['skills']:
            jobs = jobs.filter(skills__icontains=filters['skills'])
        if filters['location']:
            jobs = jobs.filter(Q(city__icontains=filters['location']) | Q(state__icontains=filters['location'])
            )
        if filters['salary_min'] is not None:
            jobs = jobs.filter(Q(salary_max__gte=filters['salary_min']) | Q(salary_max__isnull=True))
        if filters['salary_max'] is not None:
            jobs = jobs.filter(Q(salary_min__lte=filters['salary_max']) | Q(salary_min__isnull=True))
        if filters['work_type']:
            jobs = jobs.filter(work_type=filters['work_type'])
        if filters['sponsored'] == 'yes':
            jobs = jobs.filter(sponsored=True)
        elif filters['sponsored'] == 'no':
            jobs = jobs.filter(sponsored=False)
    

    # Keyword search bar, sort, and page size for the job seeker home layout.
    keyword = request.GET.get('q', '').strip()
    if keyword:
        jobs = jobs.filter(Q(title__icontains=keyword) | Q(description__icontains=keyword) | Q(skills__icontains=keyword))
    sort = request.GET.get('sort', 'newest')
    if sort == 'title':
        jobs = jobs.order_by('title')
    per_page = request.GET.get('per_page', '10')
    if per_page not in PER_PAGE_OPTIONS:
        per_page = '10'

    # Only jobseekers get recommendations; guests and recruiters see every job in the main list.
    is_seeker = is_account_type(request.user, 'jobseeker')
    user_skills = set()
    if is_seeker:
        profile = Profile.objects.get_or_create(user=request.user)[0]
        user_skills = {
            skill.strip().lower()
            for skill in profile.skills.split(',')
            if skill.strip()
        }

    # "View bookmarks" is on by default. The sidebar sends a hidden "off" before the
    # checkbox's "on", so an unchecked box still tells us the seeker turned it off.
    bookmark_values = request.GET.getlist('bookmarks')
    show_bookmarks = is_seeker and ('on' in bookmark_values or not bookmark_values)
    bookmarked_ids = set()
    if show_bookmarks:
        bookmarked_ids = set(Bookmark.objects.filter(user=request.user).values_list('job_id', flat=True))

    for job in jobs:
        job_skills = {
            skill.strip().lower()
            for skill in job.skills.split(',')
            if skill.strip()
        }
        job.is_recommended = len(user_skills & job_skills) >= 2  # Recommend if at least 2 skills match
        job.is_bookmarked = job.pk in bookmarked_ids

    # Recommended jobs get their own side panel, so the main list shows the rest.
    # Bookmarked jobs always stay in the main list and are moved to the front.
    recommended_jobs = [job for job in jobs if job.is_recommended]
    other_jobs = [job for job in jobs if job.is_bookmarked or not job.is_recommended]
    other_jobs.sort(key=lambda job: not job.is_bookmarked)  # stable, so the chosen sort still applies within each group
    page = Paginator(other_jobs, int(per_page)).get_page(request.GET.get('page'))

    displayed_ids = [job.pk for job in page.object_list]
    displayed_ids += [job.pk for job in recommended_jobs] # grabs the id of every job visible

    if displayed_ids:
        Job.objects.filter(pk__in=displayed_ids).update(impressions = F('impressions') + 1)
    # incrementing impressions every time a job is displayed. similar to linkedin post impressions - 
    # - the metric shows how many people reached the general job listing page

    # Each active filter becomes a chip whose link drops just that filter.
    params = request.GET.copy()
    params.pop('page', None)
    chips = []
    for name in ['q'] + list(search_form.fields):
        if params.get(name, '').strip():
            remaining = params.copy()
            remaining.pop(name)
            chips.append({'label': params[name], 'remove': remaining.urlencode()})

    return render(request, 'home/index.html', {
        'jobs': page,
        'search_form': search_form, # search form added for story 2
        'template_data': {'title': 'Job Openings'}, # expanded the parameters for readability 
        'user_skills': user_skills,
        'recommended_jobs': recommended_jobs,
        'is_seeker': is_seeker,
        'show_bookmarks': show_bookmarks,
        'chips': chips,
        'keyword': keyword,
        'sort': sort,
        'per_page': per_page,
        'per_page_options': PER_PAGE_OPTIONS,
        'querystring': params.urlencode(),
    })

def job_map(request):
    # The map lists the same open jobs as the main public page.
    jobs = Job.objects.filter(status=Job.JobStatus.OPEN).select_related('recruiter__accountinfo').order_by('-last_bumped', '-created_at')
    return render(request, 'home/job_map.html', {'jobs': jobs, 'template_data': {'title': 'Jobs on a Map'}})

@login_required
def search_job_location(request):
    # Only recruiters can use the server's city lookup endpoint.
    if not is_account_type(request.user, 'recruiter'):
        raise PermissionDenied
    city = request.GET.get('city', '').strip()
    state = request.GET.get('state', '').strip().upper()
    # Limit input before sending it to the geocoding service.
    if not city or len(city) > 100 or len(state) != 2 or not state.isalpha():
        return JsonResponse({'error': 'Enter a city and two-letter state.'}, status=400)
    coordinates = geocode_city(city, state)
    if not coordinates:
        return JsonResponse({'error': 'Could not find that city. You can place the pin on the map.'}, status=503)
    return JsonResponse({'latitude': float(coordinates[0]), 'longitude': float(coordinates[1])})

def save_job_location(job, previous_location=None, previous_coordinates=None):
    # Missing city data removes any previously saved map point.
    location = (job.city, job.state)
    if not all(location):
        job.latitude = job.longitude = None
        job.office_pin_confirmed = False
    elif job.latitude is not None and job.longitude is not None and (
        previous_coordinates is None or (job.latitude, job.longitude) != previous_coordinates
        or location == previous_location
    ):
        pass  # Preserve a point selected on the map or entered by the recruiter.
    else:
        # Fall back to an approximate city point when no new pin exists.
        coordinates = geocode_city(*location)
        job.latitude, job.longitude = coordinates if coordinates else (None, None)
        job.office_pin_confirmed = False
    return job.latitude is not None and job.longitude is not None

@login_required
def my_jobs(request):
    # The management page is reserved for recruiter accounts.
    if not is_account_type(request.user, 'recruiter'):
        raise PermissionDenied
    # Scope the list to the signed-in recruiter.
    jobs = Job.objects.filter(recruiter=request.user).order_by('-last_bumped', '-created_at')
    return render(request, 'home/my_jobs.html', {'jobs': jobs, 'template_data': {'title': 'My Job Posts'}})

@login_required
def create_job(request):
    # A job seeker cannot post a recruiter role.
    if not is_account_type(request.user, 'recruiter'):
        raise PermissionDenied
    # New roles start open unless the recruiter chooses closed.
    account = request.user.accountinfo
    form = JobForm(request.POST or None, initial={
        'status': Job.JobStatus.OPEN,
        'city': account.city,
        'state': account.state,
    })
    if request.method == 'POST' and form.is_valid():
        # Resolve a map point before writing the new job.
        # Set the owner from the session rather than submitted form data.
        job = form.save(commit=False)
        job.recruiter = request.user
        mapped = save_job_location(job)
        job.last_bumped = timezone.now()
        job.save()
        messages.success(request, 'Job posted successfully.')
        if job.city and not mapped:
            messages.warning(request, 'The location could not be placed on the map. Edit this job to retry.')
        return redirect('home.my_jobs')
    return render(request, 'home/job_form.html', {'form': form, 'editing': False, 'template_data': {'title': 'Post a Job'}})

@login_required
def edit_job(request, job_id):
    # Reject non-recruiters before loading a job for editing.
    if not is_account_type(request.user, 'recruiter'):
        raise PermissionDenied
    # A recruiter can edit only their own posting, and not one an admin removed.
    job = get_object_or_404(Job.objects.exclude(status=Job.JobStatus.REMOVED), pk=job_id, recruiter=request.user)
    # Binding the existing instance updates it instead of adding a new row.
    form = JobForm(request.POST or None, instance=job)
    if request.method == 'POST' and form.is_valid():
        # Compare the saved point before deciding whether to geocode again.
        previous_location = Job.objects.filter(pk=job.pk).values_list('city', 'state').get()
        previous_coordinates = Job.objects.filter(pk=job.pk).values_list('latitude', 'longitude').get()
        job = form.save(commit=False)
        mapped = save_job_location(job, previous_location, previous_coordinates)
        job.save()
        messages.success(request, 'Job updated successfully.')
        if job.city and not mapped:
            messages.warning(request, 'The location could not be placed on the map. Edit this job to retry.')
        return redirect('home.my_jobs')
    return render(request, 'home/job_form.html', {'form': form, 'editing': True, 'job': job, 'template_data': {'title': 'Edit Job'}})

def analytics_job(request, job_id): # analytics function for user comp #5
    if not is_account_type(request.user, 'recruiter'):
        raise PermissionDenied
    # don't let non-recruiters see job analytics
    job = get_object_or_404(Job, pk=job_id, recruiter=request.user)
    application_count = job.applications.count()
    return render(request, 'home/analytics_job.html', {'job': job, 'application_count' : application_count})

def job_detail(request, job_id):
    job = get_object_or_404(Job.objects.select_related('recruiter__accountinfo'), pk=job_id)
    # The owner may review a closed job after it leaves public listings.
    is_owner = request.user.is_authenticated and job.recruiter_id == request.user.id
    # Other visitors cannot inspect closed or removed roles.
    if job.status != Job.JobStatus.OPEN and not is_owner:
        raise PermissionDenied
    # Applicants see their submitted state; owners see the applicant list.
    application = JobApplication.objects.filter(job=job, applicant=request.user).first() if request.user.is_authenticated else None
    has_applied = application is not None
    applications = job.applications.select_related('applicant').order_by('-applied_at') if is_owner else None
    is_bookmarked = request.user.is_authenticated and Bookmark.objects.filter(user=request.user, job=job,).exists()
    Job.objects.filter(pk=job.pk).update(views=F('views') + 1) # increment job view on each valid applicant request
    unique_view_key = f'viewed_job_{job.pk}'
    if not request.session.get(unique_view_key):
        Job.objects.filter(pk=job.pk).update(unique_views=F('unique_views') + 1)
        request.session[unique_view_key] = True
    
    return render(request, 'home/job_detail.html', {
        'job': job,
        'is_bookmarked': is_bookmarked,
        'is_owner': is_owner,
        'can_apply': request.user.is_authenticated and is_account_type(request.user, 'jobseeker'),
        'has_applied': has_applied,
        'can_withdraw': application is not None and application.status in (JobApplication.ApplicationStatus.APPLIED, JobApplication.ApplicationStatus.REVIEW),
        'application': application,
        'can_report': request.user.is_authenticated and is_account_type(request.user, 'jobseeker'),
        'applications': applications,
        'template_data': {'title': job.title},
    })


@login_required
@require_POST
def apply_to_job(request, job_id):
    # Only job seekers can submit applications to open roles.
    if not is_account_type(request.user, 'jobseeker'):
        raise PermissionDenied
    job = get_object_or_404(Job, pk=job_id, status=Job.JobStatus.OPEN)
    # Repeated submissions reuse the existing application.
    _, created = JobApplication.objects.get_or_create(job=job, applicant=request.user)
    if created:
        messages.success(request, 'Application submitted.')
    else:
        messages.info(request, 'You have already applied to this job.')
    return redirect('home.job_detail', job_id=job.id)

@login_required
def report_job(request, job_id):
    # Only job seekers can report, and only postings that are publicly visible.
    if not is_account_type(request.user, 'jobseeker'):
        raise PermissionDenied
    job = get_object_or_404(Job, pk=job_id, status=Job.JobStatus.OPEN)
    if JobReport.objects.filter(job=job, reporter=request.user).exists():
        messages.info(request, 'You have already reported this job.')
        return redirect('home.job_detail', job_id=job.id)
    form = JobReportForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        report = form.save(commit=False)
        report.job = job
        report.reporter = request.user
        report.save()
        # Flag the job so admins can spot it in the job list.
        job.flagged = True
        job.save(update_fields=['flagged'])
        messages.success(request, 'Thanks, your report has been sent to the admins for review.')
        return redirect('home.job_detail', job_id=job.id)
    return render(request, 'home/report_job.html', {'form': form, 'job': job, 'template_data': {'title': 'Report Job'}})

# Allows the user to manually bump their job post. Limits users to 1 bump every 24 hours.
@login_required
def bump_job(request, job_id):
    job = get_object_or_404(Job, id=job_id)
    if request.user != job.recruiter:
        raise PermissionDenied
    if job.status != Job.JobStatus.OPEN:
        messages.error(request, 'Only open jobs can be bumped.')
        return redirect('home.my_jobs')
    if job.last_bumped != None and timezone.now() - job.last_bumped < timedelta(hours=24):
        messages.error(request, 'Jobs can only be bumped once every day.')
        return redirect('home.my_jobs')
    job.last_bumped = timezone.now()
    job.save()
    messages.success(request, 'Job bumped successfully.')
    return redirect('home.my_jobs')

# Allows the user to enable autobump and select the amount of days before an auto bump is performed.
@login_required
def auto_bump(request, job_id):
    job = get_object_or_404(Job, id=job_id)
    if request.user != job.recruiter:
        raise PermissionDenied
    if job.status != Job.JobStatus.OPEN:
        messages.error(request, 'Only open jobs can have auto-bump enabled.')
        return redirect('home.my_jobs')
    if request.method == 'POST':
        days = request.POST.get('auto_bump_selection')
        if days == 'disabled':
            job.auto_bump_selection = None
            job.save()
            messages.success(request, 'Successfully disabled auto-bump.')
            return redirect('home.my_jobs')
        job.auto_bump_selection = days
        job.save()
        messages.success(request, 'Successfully saved auto-bump duration settings.')
        return redirect('home.my_jobs')
    return render(request, 'home/auto_bump.html', {'job': job})
        
    

