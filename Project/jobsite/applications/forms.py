from django import forms

from home.models import JobApplication


class ApplicationForm(forms.ModelForm):
    # The job and applicant are assigned by the view instead of exposed as
    # form fields. This prevents a user from applying as somebody else or
    # submitting an application for a different job through modified HTML.
    class Meta:
        model = JobApplication
        fields = ("note",)
        widgets = {
            "note": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "placeholder": "Tell the recruiter why you are a strong fit (optional)",
                    "rows": 6,
                    # Keep the browser limit synchronized with the model's
                    # maximum so users receive feedback before submission.
                    "maxlength": 2000,
                }
            )
        }
        labels = {"note": "Tailored note"}
        help_texts = {"note": "Optional. Maximum 2,000 characters."}
