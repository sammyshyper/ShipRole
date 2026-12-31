from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.conf import settings
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.mail import EmailMessage
from django.db.models import Q, Count
from django.http import Http404
from django.views.decorators.http import require_POST
from django.utils import timezone

from home.models import Job

from .models import Profile, Education, Experience, Link, Message, Project, SavedSearch
from .forms import (
    ProfileForm,
    EducationForm,
    ExperienceForm,
    LinkForm,
    PrivacySettingsForm,
    ProjectForm,
)
from .recommendations import (
    CandidateMatcher,
    SkillsAndProjectsStrategy,
    SkillsOnlyStrategy,
)


def _is_account_type(user, account_type):
    return (
        user.is_authenticated
        and hasattr(user, 'accountinfo')
        and user.accountinfo.type == account_type
    )

# User Story #1: Jobseeker profile page
# Displays a user's skills, experiences, and relevant links
@login_required
def profile(request):
    if request.user.accountinfo.type == 'jobseeker':
        profile = Profile.objects.get_or_create(user=request.user)[0]
        education = Education.objects.filter(profile=profile)
        experiences = Experience.objects.filter(profile=profile)
        links = Link.objects.filter(profile=profile)
        projects = Project.objects.filter(profile=profile)
        return render(request, 'profiles/profile.html', {'profile': profile, 'education': education, 'experiences': experiences, 'links': links, 'projects': projects})
    # Recruiters get a simple account page with their company details.
    return render(request, 'profiles/recruiter_profile.html', {'template_data': {'title': 'Profile'}})

# Allows users to edit their headline & skills portion of their profile
def edit_profile(request):
    if request.user.accountinfo.type == 'recruiter':
        return redirect('home.index')

    profile = Profile.objects.get_or_create(user=request.user)[0]
    if request.method == 'POST':
        form = ProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            return redirect('profile')
    else:
        form = ProfileForm(instance=profile)

    return render(request, 'profiles/edit_profile.html', {'form': form})


# Allows users to add an education to their profile
def add_education(request):
    if request.user.accountinfo.type == 'recruiter':
        return redirect('home.index')

    profile = Profile.objects.get_or_create(user=request.user)[0]
    if request.method == 'POST':
        form = EducationForm(request.POST)
        if form.is_valid():
            education = form.save(commit=False)
            education.profile = profile
            education.save()
            return redirect('profile')
    else:
        form = EducationForm()

    return render(request, 'profiles/add_education.html', {'form': form})

def edit_education(request, education_id):
    if request.user.accountinfo.type == 'recruiter':
        return redirect('home.index')

    education = Education.objects.get(id=education_id, profile__user=request.user)
    if request.method == 'POST':
        form = EducationForm(request.POST, instance=education)
        if form.is_valid():
            form.save()
            return redirect('profile')
    else:
        form = EducationForm(instance=education)

    return render(request, 'profiles/edit_education.html', {'form': form})

def delete_education(request, education_id):
    if request.user.accountinfo.type == 'recruiter':
        return redirect('home.index')

    education = Education.objects.get(id=education_id, profile__user=request.user)
    if request.method == 'POST':
        education.delete()
        return redirect('profile')
    return redirect('profile')



# Allows users to add an experience to their profile
def add_experience(request):
    if request.user.accountinfo.type == 'recruiter':
        return redirect('home.index')

    profile = Profile.objects.get_or_create(user=request.user)[0]
    if request.method == 'POST':
        form = ExperienceForm(request.POST)
        if form.is_valid():
            experience = form.save(commit=False)
            experience.profile = profile
            experience.save()
            return redirect('profile')
    else:
        form = ExperienceForm()

    return render(request, 'profiles/add_experience.html', {'form': form})

# Allows users to delete an experience from their profile
def delete_experience(request, experience_id):
    if request.user.accountinfo.type == 'recruiter':
        return redirect('home.index')

    experience = Experience.objects.get(id=experience_id, profile__user=request.user)
    if request.method == 'POST':
        experience.delete()
        return redirect('profile')
    return redirect('profile')

# Allows users to edit an existing experience on their profile
def edit_experience(request, experience_id):
    if request.user.accountinfo.type == 'recruiter':
        return redirect('home.index')

    experience = Experience.objects.get(id=experience_id, profile__user=request.user)
    if request.method == 'POST':
        form = ExperienceForm(request.POST, instance=experience)
        if form.is_valid():
            form.save()
            return redirect('profile')
    else:
        form = ExperienceForm(instance=experience)

    return render(request, 'profiles/edit_experience.html', {'form': form})






# Allows users to add relevant links to their profile
def add_link(request):
    if request.user.accountinfo.type == 'recruiter':
        return redirect('home.index')

    profile = Profile.objects.get_or_create(user=request.user)[0]
    if request.method == 'POST':
        form = LinkForm(request.POST)
        if form.is_valid():
            link = form.save(commit=False)
            link.profile = profile
            link.save()
            return redirect('profile')
    else:
        form = LinkForm()

    return render(request, 'profiles/add_link.html', {'form': form})

# Allows users to delete links from their profile
def delete_link(request, link_id):
    if request.user.accountinfo.type == 'recruiter':
        return redirect('home.index')

    link = Link.objects.get(id=link_id, profile__user=request.user)
    if request.method == 'POST':
        link.delete()
        return redirect('profile')
    return redirect('profile')

# Allows users to edit existing links on their profile
def edit_link(request, link_id):
    if request.user.accountinfo.type == 'recruiter':
        return redirect('home.index')

    link = Link.objects.get(id=link_id, profile__user=request.user)
    if request.method == 'POST':
        form = LinkForm(request.POST, instance=link)
        if form.is_valid():
            form.save()
            return redirect('profile')
    else:
        form = LinkForm(instance=link)

    return render(request, 'profiles/edit_link.html', {'form': form})


@login_required
def add_project(request):
    if not _is_account_type(request.user, 'jobseeker'):
        raise PermissionDenied

    profile = Profile.objects.get_or_create(user=request.user)[0]
    form = ProjectForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        project = form.save(commit=False)
        project.profile = profile
        project.save()
        return redirect('profile')

    return render(request, 'profiles/project_form.html', {'form': form, 'editing': False})


@login_required
def edit_project(request, project_id):
    if not _is_account_type(request.user, 'jobseeker'):
        raise PermissionDenied

    project = get_object_or_404(Project, id=project_id, profile__user=request.user)
    form = ProjectForm(request.POST or None, instance=project)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('profile')

    return render(request, 'profiles/project_form.html', {'form': form, 'editing': True})


@login_required
@require_POST
def delete_project(request, project_id):
    if not _is_account_type(request.user, 'jobseeker'):
        raise PermissionDenied

    project = get_object_or_404(Project, id=project_id, profile__user=request.user)
    project.delete()
    return redirect('profile')


@login_required
def candidate_search(request):
    if not _is_account_type(request.user, 'recruiter'):
        raise PermissionDenied

    saved_searches = SavedSearch.objects.filter(recruiter=request.user).order_by('name')
    saved_search_id = request.GET.get('saved_search')
    selected_search = None
    
    if saved_search_id:
        selected_search = get_object_or_404(SavedSearch, id=saved_search_id, recruiter=request.user)
        skills = selected_search.skills
        location = selected_search.location
        projects = selected_search.projects
    else:
        skills = request.GET.get('skills', '').strip()
        location = request.GET.get('location', '').strip()
        projects = request.GET.get('projects', '').strip()

    saved_message = ''
    if request.method == 'POST':
        skills = request.POST.get('skills', '').strip()
        location = request.POST.get('location', '').strip()
        projects = request.POST.get('projects', '').strip()

        if request.POST.get('action') == 'save':
            name = request.POST.get('name', '').strip()
            if name != None and name != '':
                SavedSearch.objects.create(
                    recruiter = request.user,
                    name=name,
                    skills=skills,
                    location=location,
                    projects=projects,
                    last_checked=timezone.now()
                )
                saved_message = 'Search saved!'
            else:
                saved_message = 'Enter a valid name for your saved search.'

    for search in saved_searches:
        matching_candidates = Profile.objects.filter(
            is_public = True,
            user__accountinfo__type = 'jobseeker',
            created_at__gt = search.last_checked or search.created_at,
        ).filter(Q(show_skills=True) | Q(show_location=True) | Q(show_projects=True))

        if search.skills:
            matching_candidates = matching_candidates.filter(show_skills=True, skills__icontains=search.skills)
        if search.location:
            matching_candidates = matching_candidates.filter(show_location=True).filter(
                Q(user__accountinfo__city__icontains=search.location)
                | Q(user__accountinfo__state__icontains=search.location)
            )
        if search.projects:
            matching_candidates = matching_candidates.filter(show_projects=True).filter(
                Q(projects__name__icontains=search.projects)
                | Q(projects__description__icontains=search.projects)
            )

        search.new_match_count = matching_candidates.distinct().count()

    previous_last_checked = None
    if selected_search:
        previous_last_checked = selected_search.last_checked
        selected_search.last_checked = timezone.now()
        selected_search.save(update_fields=['last_checked'])
        selected_search.new_match_count = 0

    candidates = Profile.objects.filter(
        is_public=True,
        user__accountinfo__type='jobseeker',
    ).filter(
        Q(show_skills=True) | Q(show_location=True) | Q(show_projects=True)
    ).select_related('user', 'user__accountinfo').prefetch_related('projects')

    if skills:
        candidates = candidates.filter(show_skills=True, skills__icontains=skills)
    if location:
        candidates = candidates.filter(show_location=True).filter(
            Q(user__accountinfo__city__icontains=location)
            | Q(user__accountinfo__state__icontains=location)
        )
    if projects:
        candidates = candidates.filter(show_projects=True).filter(
            Q(projects__name__icontains=projects)
            | Q(projects__description__icontains=projects)
        )

    new_profile_ids = set()
    if selected_search and previous_last_checked:
        new_profile_ids = set(candidates.filter(created_at__gt=previous_last_checked).values_list('id', flat=True))

    return render(request, 'profiles/candidate_search.html', {
        'candidates': candidates.distinct().order_by('user__username'),
        'filters': {
            'skills': skills,
            'location': location,
            'projects': projects,
        },
        'saved_searches': saved_searches,
        'selected_search': selected_search,
        'saved_message': saved_message,
        'new_profile_ids': new_profile_ids,
        'template_data': {'title': 'Candidate Search'},
    })


@login_required
def candidate_recommendations(request):
    if not _is_account_type(request.user, 'recruiter'):
        raise PermissionDenied

    match_mode = request.GET.get('match', 'skills_projects')
    if match_mode == 'skills':
        strategy = SkillsOnlyStrategy()
    else:
        # Keep the original skills-and-projects algorithm as the default.
        match_mode = 'skills_projects'
        strategy = SkillsAndProjectsStrategy()
    matcher = CandidateMatcher(strategy)

    jobs = Job.objects.filter(recruiter=request.user).order_by('-created_at')
    requested_job_id = request.GET.get('job')
    if requested_job_id:
        try:
            requested_job_id = int(requested_job_id)
        except (TypeError, ValueError):
            raise Http404('Job not found.')
        selected_job = get_object_or_404(jobs, id=requested_job_id)
    else:
        selected_job = jobs.first()

    recommendations = []
    if selected_job and selected_job.skills.strip():
        candidates = Profile.objects.filter(
            is_public=True,
            user__accountinfo__type='jobseeker',
        ).filter(
            Q(show_skills=True) | Q(show_projects=True)
        ).select_related('user', 'user__accountinfo').prefetch_related('projects')

        for candidate in candidates:
            matched_skills, score = matcher.match(selected_job, candidate)
            if matched_skills:
                recommendations.append({
                    'profile': candidate,
                    'matched_skills': matched_skills,
                    'score': score,
                })

        recommendations.sort(key=lambda item: (
            -item['score'],
            item['profile'].user.username.casefold(),
        ))

    return render(request, 'profiles/candidate_recommendations.html', {
        'jobs': jobs,
        'selected_job': selected_job,
        'recommendations': recommendations,
        'match_mode': match_mode,
        'template_data': {'title': 'Candidate Recommendations'},
    })






# User Story #5: lets a job seeker view and save their privacy settings.
# Recruiters are redirected since they don't have a job seeker profile.
@login_required
def privacy_settings(request):
    # Admins have no AccountInfo, so only jobseekers get privacy settings.
    if not _is_account_type(request.user, 'jobseeker'):
        messages.info(request, 'Privacy settings are only available for job seeker accounts.')
        return redirect('home.index')

    profile = Profile.objects.get_or_create(user=request.user)[0]
    if request.method == 'POST':
        form = PrivacySettingsForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            return redirect('profile')
    else:
        form = PrivacySettingsForm(instance=profile)

    return render(request, 'profiles/privacy_settings.html', {'form': form})

# User Story #5: job seeker's privacy settings.
@login_required
def public_profile(request, username):
    profile = get_object_or_404(Profile, user__username=username)
    is_owner = profile.user == request.user
    is_admin = request.user.is_staff
    is_recruiter = hasattr(request.user, 'accountinfo') and request.user.accountinfo.type == 'recruiter'

    # Only recruiters, admins, and the owner can view a profile
    if not (is_owner or is_admin or is_recruiter):
        return redirect('home.index')

    # Recruiters can't see private profiles at all
    if not profile.is_public and not (is_owner or is_admin):
        return render(request, 'profiles/public_profile.html', {'profile': profile, 'hidden': True})

    # Admins see everything; everyone else sees only what the seeker allows
    show_all = is_admin and not is_owner
    context = {
        'profile': profile,
        'hidden': False,
        'is_owner': is_owner,
        'show_headline': show_all or profile.show_headline,
        'show_skills': show_all or profile.show_skills,
        'show_email': show_all or profile.show_email,
        'show_location': show_all or profile.show_location,
        'show_projects': show_all or profile.show_projects,
        'experiences': Experience.objects.filter(profile=profile) if show_all or profile.show_experience else None,
        'links': Link.objects.filter(profile=profile) if show_all or profile.show_links else None,
        'projects': Project.objects.filter(profile=profile) if show_all or profile.show_projects else None,
        'location': getattr(profile.user, 'accountinfo', None),
    }
    return render(request, 'profiles/public_profile.html', context)

# Fulfills user story #13: Messaging a jobseeker
# Allows a recruiter/jobseeker send a message with inputted content. Messages will appear in inbox
# Only recruiters can initiate a conversation, there is no UI for jobseekers to do so.
@login_required
def send_message(request, user_id):
    recipient = get_object_or_404(User, id=user_id)

    if request.method == 'POST':
        content = request.POST.get('content', '').strip()

        if content != None:
            Message.objects.create(
                sender=request.user,
                recipient=recipient,
                content=content
            )

        return redirect('inbox')

    return render(request, 'profiles/send_message.html', {'recipient': recipient})

# Fulfills user story #14: Emailing a jobseeker
# Takes in a email subject and contents and sends an email from the company email defined in jobsite/settings.py
# Reply to email is the recruiter's email they signed up with. Email also includes recruiter's full name and company for identification
@login_required
def send_email(request, user_id):
    recipient = get_object_or_404(User, id=user_id)
    if recipient.accountinfo.type != 'jobseeker':
        return redirect('home.index')

    if request.method == 'POST':
        subject = request.POST.get('subject', '').strip()
        content = request.POST.get('content', '').strip()

        if subject and content and recipient.email != None:
            email = EmailMessage(
                subject=f"{request.user.get_full_name()} @ {request.user.accountinfo.company_name} | {subject}",
                body=f"""{content}


                Sent by {request.user.get_full_name()} @ {request.user.accountinfo.company_name} using Jobsite""",
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[recipient.email],
                reply_to=[request.user.email],
            )
            email.send(fail_silently=False)

        messages.success(request, 'Email sent')
        return redirect('send_email', user_id=recipient.id)

    return render(request, 'profiles/send_email.html', {'recipient': recipient})


# Fulfills user story #13: Messaging a jobseeker
# Jobseekers and Recruiters will have a list of their incoming and outgoing messages ordered by time sent/received
@login_required
def inbox(request):
    inbox_msgs = Message.objects.filter(Q(sender=request.user) | Q(recipient=request.user)).select_related('sender', 'recipient').order_by('timestamp')
    conversations = {}
    for msg in inbox_msgs:
        other_user = (msg.recipient if msg.sender == request.user else msg.sender)
        if other_user.id not in conversations:
            conversations[other_user.id] = {
                'recruiter': other_user,
                'messages': [],
            }
        conversations[other_user.id]['messages'].append(msg)

    return render(request, 'profiles/inbox.html', {'conversations': conversations.values()})
