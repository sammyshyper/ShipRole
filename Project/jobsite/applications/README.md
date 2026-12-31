# 3 job application flow

This app implements the job-seeker application form and confirmation flow using
the shared `home.Job` and `home.JobApplication` models from story 10.

The story 3 additions to `JobApplication` are:

- an optional tailored note with a 2,000-character limit;
- an initial `Applied` status; and
- the shared status choices used by stories 4 and 12.

The existing story 10 uniqueness constraint ensures that a job seeker can apply
to each job only once.
