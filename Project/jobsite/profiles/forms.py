from django import forms
from .models import Education, Experience, Link, Profile, Project

class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ['headline', 'skills']

# form for the privacy settings sections, where a job seeker
# goal: chooses which parts of their profile recruiters can see
class PrivacySettingsForm(forms.ModelForm):
    # class for the Profile privacy fields and the label shown next to each checkbox
    class Meta:
        model = Profile
        fields = [
            'is_public',
            'show_headline',
            'show_skills',
            'show_experience',
            'show_links',
            'show_email',
            'show_location',
            'show_projects',
        ]
        labels = {
            'is_public': 'Let recruiters view my profile',
            'show_headline': 'Show my headline',
            'show_skills': 'Show my skills',
            'show_experience': 'Show my work experience',
            'show_links': 'Show my links',
            'show_email': 'Show my email address',
            'show_location': 'Show my city and state',
            'show_projects': 'Show my projects',
        }
    # form-check-input class so each checkbox lines up with its label
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-check-input'

class EducationForm(forms.ModelForm):
    class Meta:
        model = Education
        fields = [
            'school',
            'major',
            'start_date',
            'end_date',
        ]
        widgets = {
            'start_date': forms.TextInput(attrs={'placeholder': 'e.g. Mar 2025'}),
            'end_date': forms.TextInput(attrs={'placeholder': 'graduation or anticipated date'}),
        }

class ExperienceForm(forms.ModelForm):
    class Meta:
        model = Experience
        fields = [
            'title',
            'company',
            'desc',
            'start_date',
            'end_date',
        ]
        widgets = {
            'start_date': forms.TextInput(attrs={'placeholder': 'e.g. Mar 2025'}),
            'end_date': forms.TextInput(attrs={'placeholder': 'e.g. Mar 2026, or leave blank if current'}),
        }

class LinkForm(forms.ModelForm):
    class Meta:
        model = Link
        fields = ['site', 'url']


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ['name', 'description', 'url']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Campus Jobs Portal',
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Briefly describe what you built and the tools you used',
            }),
            'url': forms.URLInput(attrs={
                'class': 'form-control',
                'placeholder': 'https://example.com/project',
            }),
        }
        help_texts = {
            'url': 'Optional. Link to a demo, repository, or project page.',
        }

