from django.urls import path
from . import views

urlpatterns = [
    path('users.csv', views.export_users, name='reports.export_users'),
    path('profiles.csv', views.export_profiles, name='reports.export_profiles'),
    path('jobs.csv', views.export_jobs, name='reports.export_jobs'),
]
