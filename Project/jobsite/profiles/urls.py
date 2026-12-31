from django.urls import path
from . import views

urlpatterns = [
    # These paths are for User Story 1: profiles
    path('', views.profile, name='profile'),
    path('edit/', views.edit_profile, name='edit_profile'),
    path('education/add/', views.add_education, name='add_education'),
    path('education/edit/<int:education_id>/', views.edit_education, name='edit_education'),
    path('education/delete/<int:education_id>/', views.delete_education, name='delete_education'),
    path('experience/add/', views.add_experience, name='add_experience'),
    path('experience/delete/<int:experience_id>/', views.delete_experience, name='delete_experience'),
    path('experience/edit/<int:experience_id>/', views.edit_experience, name='edit_experience'),
    path('link/add/', views.add_link, name='add_link'),
    path('link/delete/<int:link_id>/', views.delete_link, name='delete_link'),
    path('link/edit/<int:link_id>/', views.edit_link, name='edit_link'),
    path('project/add/', views.add_project, name='add_project'),
    path('project/edit/<int:project_id>/', views.edit_project, name='edit_project'),
    path('project/delete/<int:project_id>/', views.delete_project, name='delete_project'),

    # User Story 11: recruiter candidate search.
    path('candidates/', views.candidate_search, name='candidate_search'),
    # User Story 16: candidates recommended for recruiter-owned jobs.
    path('candidates/recommendations/', views.candidate_recommendations, name='candidate_recommendations'),

    # These paths are for User Story 5: privacy setting
    path('privacy/', views.privacy_settings, name='privacy_settings'),
    path('view/<str:username>/', views.public_profile, name='public_profile'),

    # These paths are for User Story 13, 14: messaging/emailing
    path('message/<int:user_id>/', views.send_message, name='send_message'),
    path('email/<int:user_id>/', views.send_email, name='send_email'),
    path('inbox/', views.inbox, name='inbox'),
]
