import csv
from django.db.models import Count
from django.http import HttpResponse
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.models import User
from profiles.models import Profile
from home.models import Job

# this file can be broken down to 2 parts, the function for exporting and then the ways data should be formatted



# User Story #21: This will use the header and rows to format and export the csv
# For more info see:
#   https://docs.djangoproject.com/en/6.1/howto/outputting-csv/
def csv_response(filename, header, rows):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    writer = csv.writer(response)
    writer.writerow(header)
    writer.writerows(rows)
    return response

# all three below are the 3 diff options for exporting with variying types of information


# User Story #21: every user with their account type and location
# For more info see: TBD
# for this section i kinda just formatted the head and rows, most of it was based off the outputting csv page
@staff_member_required
def export_users(request):
    header = ['id', 'username', 'first_name', 'last_name', 'email', 'account_type',
              'city', 'state', 'zip_code', 'date_joined', 'last_login']
    rows = User.objects.order_by('id').values_list(
        'id', 'username', 'first_name', 'last_name', 'email', 'accountinfo__type',
        'accountinfo__city', 'accountinfo__state', 'accountinfo__zip_code', 'date_joined', 'last_login')
    return csv_response('users.csv', header, rows)

# User Story #21: every job seeker profile with counts of experience and links
# For more info see: TBD
# for this section i kinda just formatted the head and rows, most of it was based off the outputting csv page
@staff_member_required
def export_profiles(request):
    header = ['username', 'headline', 'skills', 'experience_count', 'link_count', 'is_public']
    rows = Profile.objects.order_by('id').annotate(
        experience_count=Count('experience', distinct=True), link_count=Count('link', distinct=True)
    ).values_list('user__username', 'headline', 'skills', 'experience_count', 'link_count', 'is_public')
    return csv_response('profiles.csv', header, rows)

# User Story #21: every job posting with its status and dates
# For more info see: TBD
# for this section i kinda just formatted the head and rows, most of it was based off the outputting csv page
@staff_member_required
def export_jobs(request):
    header = ['id', 'title', 'status', 'created_at', 'updated_at']
    rows = Job.objects.order_by('id').values_list('id', 'title', 'status', 'created_at', 'updated_at')
    return csv_response('jobs.csv', header, rows)
