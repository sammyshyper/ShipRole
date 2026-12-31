from django import forms

from .models import Job, JobReport

class JobForm(forms.ModelForm):
    # Recruiters can publish a role or close it to new applicants.
    status = forms.ChoiceField(choices=[
        (Job.JobStatus.OPEN, 'Open'),
        (Job.JobStatus.CLOSED, 'Closed'),
    ], widget=forms.Select(attrs={'class': 'form-select'}))

    class Meta:
        # Ownership is assigned by the view, so it is not user-editable.
        model = Job
        fields = [
            'title', 'description', 'skills', 'city', 'state', 'office_address',
            'latitude', 'longitude', 'office_pin_confirmed', 'status', # these fields are prior stories
            'salary_min', 'salary_max', 'work_type', 'sponsored', # added fields for story 2
        ]
        # Use the same Bootstrap form styling as the rest of the site.
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Software Engineer'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 8, 'placeholder': 'Describe the role and requirements'}),
            'skills': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'List required skills, e.g. Python, Django, React'}),
            'city': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Atlanta'}),
            'state': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. GA', 'maxlength': 2}),
            'office_address': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 123 Main St, Suite 400'}),
            'latitude': forms.NumberInput(attrs={'class': 'form-control', 'step': 'any', 'placeholder': 'Optional latitude'}),
            'longitude': forms.NumberInput(attrs={'class': 'form-control', 'step': 'any', 'placeholder': 'Optional longitude'}),
            # added below widgets for story 2:
            'status': forms.Select(attrs={'class': 'form-select'}), 
            'salary_min': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'placeholder': 'Minimum salary'}),
            'salary_max': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'placeholder': 'Maximum salary'}),
            'work_type': forms.Select(attrs={'class': 'form-select'}, choices=[('', 'Select work type')] + list(Job.JobType.choices)),
            'sponsored': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'office_pin_confirmed': forms.HiddenInput(),
        }

    def clean(self):
        cleaned = super().clean()
        # Normalize the location before validating or saving it.
        city = (cleaned.get('city') or '').strip()
        state = (cleaned.get('state') or '').strip().upper()
        # A partial city/state pair cannot be mapped reliably.
        if bool(city) != bool(state):
            self.add_error('city' if not city else 'state', 'Enter both city and state for a map location.')
        if state and (len(state) != 2 or not state.isalpha()):
            self.add_error('state', 'Enter a two-letter state abbreviation.')
        latitude = cleaned.get('latitude')
        longitude = cleaned.get('longitude')
        # Map coordinates must be supplied as a pair.
        if (latitude is None) != (longitude is None):
            self.add_error('latitude' if latitude is None else 'longitude', 'Enter both coordinates, or leave both blank.')
        if latitude is not None and not city:
            self.add_error('city', 'Enter a city and state for this map pin.')
        # Reject coordinates outside the earth's valid ranges.
        if latitude is not None and not -90 <= latitude <= 90:
            self.add_error('latitude', 'Latitude must be between -90 and 90.')
        if longitude is not None and not -180 <= longitude <= 180:
            self.add_error('longitude', 'Longitude must be between -180 and 180.')
        office_pin_confirmed = cleaned.get('office_pin_confirmed', False)
        # An exact office pin needs usable coordinates.
        if office_pin_confirmed and (latitude is None or longitude is None):
            self.add_error('latitude', 'Place the office pin on the map or enter both coordinates.')
        if self.instance.pk and office_pin_confirmed:
            # A moved city must not keep its old confirmed pin.
            old_location = (self.instance.city, self.instance.state)
            old_coordinates = (self.instance.latitude, self.instance.longitude)
            if (city, state) != old_location and (latitude, longitude) == old_coordinates:
                self.add_error('latitude', 'Move the office pin to the new location.')
        if cleaned.get('office_address') and not office_pin_confirmed:
            # An address should never point to an approximate city center.
            self.add_error('office_address', 'Place an exact office pin on the map for this address.')
        cleaned['city'] = city
        cleaned['state'] = state
        return cleaned

class JobSearchForm(forms.Form): # this class defines the fields user could use to filter jobs
    title = forms.CharField(required=False, widget=forms.TextInput(attrs={
        'class': 'form-control', 'placeholder': 'Job title', # citation: initially asked (in ask mode) for the proper structure of the field title using Copilot
        # Then I manually applied that logic to the other fields below; regarding citation, included it for good practice but it wasn't necessary as prior art are enough to know how to structure form fields
    })) # title required isn't necessary, so we set to false and replace it with Job title default
    skills = forms.CharField(required=False, widget=forms.TextInput(attrs={
        'class': 'form-control', 'placeholder': 'Skills',
    })) # applied the logic as above, but for skills, location, salary_min, salary_max
    location = forms.CharField(required=False, widget=forms.TextInput(attrs={
        'class': 'form-control', 'placeholder': 'City or state',
    }))
    salary_min = forms.DecimalField(required=False, min_value=0, widget=forms.NumberInput(attrs={
        'class': 'form-control', 'step': '0.01', 'placeholder': 'Minimum salary',
    }))
    salary_max = forms.DecimalField(required=False, min_value=0, widget=forms.NumberInput(attrs={
        'class': 'form-control', 'step': '0.01', 'placeholder': 'Maximum salary',
    })) # slightly different from above. I included choices for work_type and sponsored
    work_type = forms.ChoiceField(required=False,
        choices=[('', 'Any work arrangement')] + list(Job.JobType.choices),
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    sponsored = forms.ChoiceField(required=False,
        choices=[('', 'Visa sponsorship: Any'), ('yes', 'Visa sponsorship: Yes'), ('no', 'Visa sponsorship: No')],
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    # clean validates the fields for salary_min/max; inspired by logic from JobForm.clean() and modified for the search form 
    def clean(self):
        cleaned = super().clean()
        salary_min = cleaned.get('salary_min')
        salary_max = cleaned.get('salary_max')
        if salary_min is not None and salary_max is not None and salary_min > salary_max:
            self.add_error('salary_max', 'Maximum salary must be at least the minimum salary.')
        return cleaned
    
class JobReportForm(forms.ModelForm):
    class Meta:
        model = JobReport
        fields = ['reason', 'details']
        widgets = {
            'reason': forms.Select(attrs={'class': 'form-select'}),
            'details': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'maxlength': 1000}),
        }