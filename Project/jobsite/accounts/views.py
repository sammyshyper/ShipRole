from django.shortcuts import render, redirect
from .forms import CustomUserCreationForm, RecruiterUserCreationForm
from django.contrib.auth import login as auth_login, authenticate, logout as auth_logout
from django.contrib.auth.decorators import login_required
from .models import AccountInfo
from profiles.models import Profile
from profiles.location import geocode_profile_location

SIGNUP_TITLE = 'Sign Up'

# Logs a user out of their account (have to be logged in first)
@login_required
def logout(request):
    auth_logout(request)
    return redirect('home.index')

# Confirmation page before logging out; its button posts to logout
@login_required
def logout_confirm(request):
    return render(request, 'accounts/logout-confirm.html', {'template_data': {'title': 'Log Out'}})

# Redirects user to login screen
# Allows users to login with correct username & password
def login(request):
    template_data = {}
    template_data['title'] = 'Login'
    if request.method == 'GET':
        return render(request, 'accounts/login.html', {'template_data': template_data})
    elif request.method == 'POST':
        user = authenticate(request, username=request.POST['username'], password=request.POST['password'])
        if user is None:
            template_data['error'] = 'The username or password is incorrect.'
            return render(request, 'accounts/login.html', {'template_data': template_data})
        else:
            auth_login(request, user)
            return redirect('home.index')

# Redirects users to a signup account type decision screen
def signup(request):
    return render(request, 'accounts/signup.html', {'template_data': {'title': SIGNUP_TITLE}})

# Redirects users to a jobseeker signup screen
# Uses a custom sign up form to gain additional information specifically for jobseekers
def jobseeker_signup(request):
    template_data = {}
    template_data['title'] = SIGNUP_TITLE
    if request.method == 'GET':
        template_data['form'] = CustomUserCreationForm()
        return render(request, 'accounts/jobseeker-signup.html', {'template_data': template_data})
    elif request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            AccountInfo.objects.create(
                user=user,
                type='jobseeker',
                city=form.cleaned_data['city'],
                state=form.cleaned_data['state'],
                zip_code=form.cleaned_data['zip_code']
            )
            profile = Profile.objects.create(user=user)
            # Save an approximate city point for recruiter applicant maps.
            geocode_profile_location(profile)
            return redirect('home.index')
        else:
            template_data['form'] = form
            return render(request, 'accounts/jobseeker-signup.html', {'template_data': template_data})

# Redirects users to a recruiter signup screen
# Uses a custom sign up form to gain additional informations specifically for recruiters
def recruiter_signup(request):
    template_data = {}
    template_data['title'] = SIGNUP_TITLE
    if request.method == 'GET':
        template_data['form'] = RecruiterUserCreationForm()
        return render(request, 'accounts/recruiter-signup.html', {'template_data': template_data})
    elif request.method == 'POST':
        form = RecruiterUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            AccountInfo.objects.create(
                user=user,
                type='recruiter',
                city=form.cleaned_data['city'],
                state=form.cleaned_data['state'],
                zip_code=form.cleaned_data['zip_code'],
                company_name=form.cleaned_data['company_name']
            )
            return redirect('home.index')
        else:
            template_data['form'] = form
            return render(request, 'accounts/recruiter-signup.html', {'template_data': template_data})


# Fulfills complementary user story #3: User account deletion
# Requires a user to enter their password to confirm account deletion
# User is logged out, and their account is deleted on confirmation
@login_required
def delete_account(request):
    if request.user.accountinfo.type == 'recruiter':
        return redirect('home.index')

    if request.method == 'POST':
        password = request.POST.get('password', '')
        if request.user.check_password(password):
            user = request.user
            logout(request)
            user.delete()
            return redirect('home.index')
        return render(request, 'accounts/delete-account.html', {'error': 'Incorrect password.'})

    return render(request, 'accounts/delete-account.html')
