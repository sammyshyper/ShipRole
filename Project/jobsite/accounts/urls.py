from django.urls import path
from . import views

urlpatterns = [
    path('signup', views.signup, name='accounts.signup'),
    path('signup/jobseeker', views.jobseeker_signup, name='accounts.jobseeker_signup'),
    path('signup/recruiter', views.recruiter_signup, name='accounts.recruiter_signup'),
    path('login/', views.login, name='accounts.login'),
    path('logout/', views.logout, name='accounts.logout'),
    path('logout/confirm/', views.logout_confirm, name='accounts.logout_confirm'),

	# Path for Complementary User Story #3: delete account
    path('delete-account', views.delete_account, name='delete_account')
]