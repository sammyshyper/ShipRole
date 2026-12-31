import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('home', '0002_job_recruiter_jobapplication_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='jobapplication',
            name='note',
            field=models.TextField(
                blank=True,
                validators=[django.core.validators.MaxLengthValidator(2000)],
            ),
        ),
        migrations.AddField(
            model_name='jobapplication',
            name='status',
            field=models.CharField(
                choices=[
                    ('applied', 'Applied'),
                    ('review', 'Review'),
                    ('interview', 'Interview'),
                    ('offer', 'Offer'),
                    ('closed', 'Closed'),
                ],
                default='applied',
                max_length=20,
            ),
        ),
    ]
