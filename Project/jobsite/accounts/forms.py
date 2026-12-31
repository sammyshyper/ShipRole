from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import AccountInfo
from django import forms

# Custom modification of sign-up form to include more user-info options
# Includes city, state, as well as zipcode on top of Django's user-info options
class CustomUserCreationForm(UserCreationForm):
    city = forms.CharField(max_length=100, required=False)
    state = forms.CharField(max_length=2, required=False)
    zip_code = forms.CharField(max_length=10, required=False)

    class Meta:
        model = User
        fields = [
            'first_name', 
            'last_name', 
            'email', 
            'city',
            'state',
            'zip_code',
            'username', 
            'password1', 
            'password2'
            ]

    def __init__(self, *args, **kwargs):
        super(CustomUserCreationForm, self).__init__(*args, **kwargs)
        for fieldname in [
            'first_name', 
            'last_name', 
            'email', 
            'city',
            'state',
            'zip_code',
            'username', 
            'password1', 
            'password2'
        ]:
            self.fields[fieldname].help_text = None
            self.fields[fieldname].widget.attrs.update({'class': 'form-control'})


# Recruiter sign-up form is the same as the sekker page but also needs recruter to fill company
class RecruiterUserCreationForm(CustomUserCreationForm):
    company_name = forms.CharField(max_length=100, required=True)

    class Meta(CustomUserCreationForm.Meta):
        fields = ['company_name'] + CustomUserCreationForm.Meta.fields

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['company_name'].widget.attrs.update({'class': 'form-control'})
