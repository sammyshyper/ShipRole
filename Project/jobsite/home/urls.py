from django.urls import path
from . import views
urlpatterns = [
    path('', views.index, name='home.index'),
    path('jobs/', views.find_jobs, name='home.find_jobs'),
    path('jobs/map/', views.job_map, name='home.job_map'),
    path('jobs/location-search/', views.search_job_location, name='home.search_job_location'),
    # Recruiter pages for managing and creating posts.
    path('jobs/mine/', views.my_jobs, name='home.my_jobs'),
    path('jobs/new/', views.create_job, name='home.create_job'),
    # Job IDs select the role to view or edit.
    path('jobs/<int:job_id>/', views.job_detail, name='home.job_detail'),
    path('jobs/<int:job_id>/edit/', views.edit_job, name='home.edit_job'),
    path('jobs/<int:job_id>/analytics/', views.analytics_job, name='home.analytics_job'), # added /analytics path user comp #5 
    path('jobs/<int:job_id>/apply/', views.apply_to_job, name='home.apply_to_job'),
    path('jobs/<int:job_id>/report/', views.report_job, name='home.report_job'),
    # Recruiter bumps their job posting to the top of the list
    path('jobs/<int:job_id>/bump/', views.bump_job, name='home.bump_job'),
    path('jobs/<int:job_id>/auto_bump/', views.auto_bump, name='home.auto_bump'),
]
