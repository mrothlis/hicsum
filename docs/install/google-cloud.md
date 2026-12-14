# Install Hicsum on Google Cloud

There are two good ways to run Hicsum on Google Cloud.

| Way | Choose it when | Guide |
|---|---|---|
| **A Compute Engine virtual machine** running Ubuntu | You want the most tested path, with built-in backups, checks and updates, and the registrar's nightly roster files | Create the VM below, then follow the [Linux server with Docker](linux-docker.md) guide |
| **Cloud Run** with Cloud SQL for PostgreSQL | You'd rather not manage a server: Google runs the app and the database | [This guide, from step 1](#1-before-you-start) |

> **Testing status.** The Cloud Run steps use Google's documented commands,
> and the Hicsum container is tested the way Cloud Run runs it (port from
> `PORT`, settings only from the environment, database elsewhere, health
> check at `/healthz`). The commands have **not yet been run on a real
> Google Cloud project**. Try them in a test project first and report
> anything that differs on the project's GitHub page.

Google charges for what these create. Check the
[Google Cloud pricing calculator](https://cloud.google.com/products/calculator)
and your institution's approval process for cloud services first. Hicsum
holds confidential student records: use a project and region your security
office has approved for confidential student data.

## The virtual machine way

1. In the [Google Cloud console](https://console.cloud.google.com), open
   **Compute Engine, VM instances**, then **Create instance**.
2. **Machine type**: `e2-medium` (2 vCPU, 4 GB). **Boot disk**: Ubuntu 24.04
   LTS, 40 GB. **Firewall**: tick **Allow HTTP traffic** and **Allow HTTPS
   traffic**.
3. After it's created, note its **External IP**, and ask IT to point your
   web address at it. (Reserve the address under **VPC network, IP
   addresses** so it never changes.)
4. Connect with the **SSH** button next to the VM (it opens a terminal in
   your browser), and follow the [Linux server with Docker](linux-docker.md)
   guide from Part 2.

## 1. Before you start

You need a Google Cloud **project** with billing turned on, where you have
the **Owner** or **Editor** role (ask IT). Every command runs in **Cloud
Shell**, a terminal in your browser, so nothing is installed on your
computer.

Cloud Run has no folder for the registrar's nightly roster files, so on this
setup **instructors upload their own rosters** ([Rosters](../rosters.md)).

## 2. Open Cloud Shell and choose names

1. Open the [Google Cloud console](https://console.cloud.google.com) and pick
   your project at the top.
2. Choose **Activate Cloud Shell** (the `>_` button, top right).
3. Paste these lines and press **Enter**. Change `us-east1` to the region
   your IT department uses, and `America/New_York` to your time zone.

   ```bash
   PROJECT=$(gcloud config get-value project)
   REGION=us-east1
   TZ_NAME=America/New_York
   DB_PASSWORD=$(openssl rand -hex 16)
   ADMIN_USER=itadmin
   ADMIN_PASSWORD=$(openssl rand -base64 18)
   echo "Project: $PROJECT"
   echo "Admin login: $ADMIN_USER / $ADMIN_PASSWORD"
   ```

   **Copy the admin login somewhere safe now.** If Cloud Shell closes before
   you finish, run these lines again, except the two `PASSWORD` lines (the
   passwords are already stored, in step 4), then set `CONNECTION`, `SA`,
   `URL` and `HOST` again with the lines from steps 4 and 5.

## 3. Turn on the services and create the database

```bash
gcloud services enable run.googleapis.com sqladmin.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com secretmanager.googleapis.com cloudscheduler.googleapis.com
gcloud sql instances create hicsum-db --database-version=POSTGRES_17 \
  --edition=ENTERPRISE --tier=db-g1-small --region=$REGION \
  --backup --backup-start-time=06:00
gcloud sql databases create hicsum --instance=hicsum-db
gcloud sql users create hicsum --instance=hicsum-db --password=$DB_PASSWORD
```

Creating the database takes 5 to 15 minutes. **You should see** `Created
[...hicsum-db]` and then the database and user created, with no `ERROR`.
(`db-g1-small` is a small shared-core size, enough to start; you can make
it bigger later in the console.)

## 4. Store the secrets

```bash
CONNECTION=$(gcloud sql instances describe hicsum-db --format='value(connectionName)')
printf 'postgres://hicsum:%s@%%2Fcloudsql%%2F%s/hicsum' "$DB_PASSWORD" "$CONNECTION" | \
  gcloud secrets create hicsum-database-url --data-file=-
openssl rand -hex 32 | tr -d '\n' | gcloud secrets create hicsum-secret-key --data-file=-
printf '%s' "$ADMIN_PASSWORD" | gcloud secrets create hicsum-admin-password --data-file=-
SA=$(gcloud projects describe $PROJECT --format='value(projectNumber)')-compute@developer.gserviceaccount.com
for s in hicsum-database-url hicsum-secret-key hicsum-admin-password; do
  gcloud secrets add-iam-policy-binding $s --member=serviceAccount:$SA --role=roles/secretmanager.secretAccessor >/dev/null
done
gcloud projects add-iam-policy-binding $PROJECT --member=serviceAccount:$SA --role=roles/cloudsql.client >/dev/null
echo done
```

**You should see** three `Created version [1]` lines and `done`. The
database address uses the Cloud SQL connector's private path
(`/cloudsql/...`), written in URL form; don't change it.

## 5. Build and start Hicsum

```bash
git clone https://github.com/mrothlis/hicsum.git
cd hicsum
gcloud run deploy hicsum --source . --region=$REGION --allow-unauthenticated \
  --add-cloudsql-instances=$CONNECTION --min-instances=1 --max-instances=1 --memory=1Gi \
  --set-secrets=DATABASE_URL=hicsum-database-url:latest,DJANGO_SECRET_KEY=hicsum-secret-key:latest,DJANGO_SUPERUSER_PASSWORD=hicsum-admin-password:latest \
  --set-env-vars=DJANGO_SUPERUSER_USERNAME=$ADMIN_USER,DJANGO_BEHIND_HTTPS_PROXY=true,DJANGO_SSL_REDIRECT=true,TIME_ZONE=$TZ_NAME,DJANGO_ALLOWED_HOSTS=localhost
```

If it asks to create an Artifact Registry repository, answer `Y`. Google
builds Hicsum from the project's `Dockerfile` (3 to 8 minutes), then starts
it. **You should see** `Service URL: https://hicsum-...run.app`.

Now tell Hicsum its own address:

```bash
URL=$(gcloud run services describe hicsum --region=$REGION --format='value(status.url)')
HOST=${URL#https://}
gcloud run services update hicsum --region=$REGION \
  --update-env-vars=DJANGO_ALLOWED_HOSTS=$HOST,DJANGO_CSRF_TRUSTED_ORIGINS=$URL,HICSUM_SITE_URL=$URL
echo "Hicsum: $URL"
```

Open that address: **you should see** the Hicsum sign-in page with a
padlock. Open it followed by `/healthz`: **you should see** `ok`. Sign in
with the admin login from step 2.

Then stop handing the admin password to the app (it's no longer needed):

```bash
gcloud run services update hicsum --region=$REGION --remove-secrets=DJANGO_SUPERUSER_PASSWORD
```

> `--min-instances=1` keeps one copy always running, so the first check-in
> of the morning doesn't wait for the app to start (it costs a little more
> than letting it sleep). `--max-instances=1` keeps database changes on
> updates simple; several copies also work.

## 6. Use your own web address

Ask whoever runs your DNS and web services which they prefer:

- **Cloud Run domain mapping**: in the console, open Cloud Run, then
  **Manage custom domains**, and follow the steps (available in some
  regions). Google issues the certificate.
- **A Google Cloud load balancer** with a managed certificate, in front of
  Cloud Run (works everywhere; your IT department may already have one).

Then add the address to Hicsum's settings, and make it the one in the
check-in QR code:

```bash
gcloud run services update hicsum --region=$REGION \
  --update-env-vars="^|^DJANGO_ALLOWED_HOSTS=attendance.example.edu,$HOST|DJANGO_CSRF_TRUSTED_ORIGINS=https://attendance.example.edu,$URL|HICSUM_SITE_URL=https://attendance.example.edu"
```

(The `^|^` at the start tells `gcloud` that `|` separates the settings, so
the commas stay inside each value.)

## 7. Set it up for your institution

Follow **[Set up Hicsum for your institution](set-up.md)** (skip its step 1:
your admin login exists). Where it says `python manage.py`, see
[Running a command](#running-a-command); to change a setting:

```bash
gcloud run services update hicsum --region=$REGION --update-env-vars=SETTING=value
```

For a secret value (such as the SSO client secret), store it in Secret
Manager as in step 4 and add it with
`--update-secrets=SETTING=secret-name:latest`. Each change restarts Hicsum
(avoid class hours).

### Running a command

Cloud Run has no terminal, so commands run as a **job**: a one-time copy of
Hicsum that runs one command and stops. Create the job once:

```bash
IMAGE=$(gcloud run services describe hicsum --region=$REGION --format='value(spec.template.spec.containers[0].image)')
gcloud run jobs create hicsum-manage --image=$IMAGE --region=$REGION \
  --set-cloudsql-instances=$CONNECTION --task-timeout=1h --max-retries=0 \
  --set-secrets=DATABASE_URL=hicsum-database-url:latest,DJANGO_SECRET_KEY=hicsum-secret-key:latest \
  --set-env-vars=TIME_ZONE=$TZ_NAME,RUN_MIGRATIONS=false --args=python,manage.py,check
```

Then run any command, with its words separated by commas:

```bash
gcloud run jobs execute hicsum-manage --region=$REGION --wait --args=python,manage.py,purge_expired_terms,--dry-run
```

Its output is in the job's log: open the link the command prints, or in the
console open Cloud Run, **Jobs**, **hicsum-manage**, **Logs**. Commands that
ask questions (such as `createsuperuser`) can't run this way; use the
`DJANGO_SUPERUSER_USERNAME` and `DJANGO_SUPERUSER_PASSWORD` settings instead
(step 5).

**The job needs the same record and email settings as the app.** Whenever
you set `RETENTION_DAYS_AFTER_TERM`, `ABSENCE_EMAILS`,
`ABSENCE_EMAILS_TO_ADVISORS`, `HICSUM_SITE_URL` or any `EMAIL_*` setting on
the service, set it on the job too
(`gcloud run jobs update hicsum-manage --region=$REGION --update-env-vars=...`).

## 8. The nightly jobs

Run Hicsum's nightly jobs at 2:30 AM: absence alert emails (if turned on),
clearing "one check-in per phone" records, and the retention purge (if
set).

```bash
gcloud scheduler jobs create http hicsum-nightly --location=$REGION \
  --schedule="30 2 * * *" --time-zone=$TZ_NAME \
  --uri="https://run.googleapis.com/v2/projects/$PROJECT/locations/$REGION/jobs/hicsum-manage:run" \
  --http-method=POST --oauth-service-account-email=$SA \
  --message-body='{"overrides":{"containerOverrides":[{"args":["python","manage.py","run_nightly"]}]}}'
gcloud projects add-iam-policy-binding $PROJECT --member=serviceAccount:$SA --role=roles/run.invoker >/dev/null
```

To run it now: `gcloud scheduler jobs run hicsum-nightly --location=$REGION`,
then look at the `hicsum-manage` job's logs.

## 9. Backups

Cloud SQL backs up the database every day (`--backup` above) and keeps seven
by default. To restore, open the instance in the console, then **Backups**,
and choose **Restore** on one. Keep a copy of the passwords from step 2 in
your institution's password vault. Backups hold student records too: keep
the retention no longer than your records schedule allows.

## 9a. Security settings for this setup

Most of the hardening is already in place:

- **Encrypted data.** Google encrypts the Cloud SQL database and its backups
  at rest, and the app reaches it through the Cloud SQL connector, which
  encrypts the connection.
- **The app runs as an ordinary user** inside its container, not as an
  administrator.
- **Logs.** Everything Hicsum writes, including its audit trail (every
  attendance change, report view and download), goes to **Cloud Logging**.
  In the console open **Cloud Run, hicsum, Logs**. Your security office can
  forward those logs to their log system with a log sink. For one JSON
  object per line, add `LOG_FORMAT=json`:

  ```bash
  gcloud run services update hicsum --region=$REGION --update-env-vars=LOG_FORMAT=json
  ```

- **Secrets** live in Secret Manager (step 4), not in the image.

Once everything works over HTTPS, turn on **HSTS**, so browsers refuse
plain HTTP to this address. Start small, then raise it to `31536000` (a
year) after a week with no problems:

```bash
gcloud run services update hicsum --region=$REGION --update-env-vars=DJANGO_HSTS_SECONDS=3600
```

## 9b. Absence alert emails (optional)

Ask IT for a mail relay that accepts **port 587 with a login** (cloud
platforms block port 25): your institution relay, Microsoft 365 or Google
Workspace SMTP relay, or similar, plus an approved sender address. Store
the relay's password, then give the settings to the app and to the
`hicsum-manage` job, which sends the emails (change the values to yours):

```bash
printf '%s' 'the-password-IT-gave-you' | gcloud secrets create hicsum-email-password --data-file=-
gcloud secrets add-iam-policy-binding hicsum-email-password --member=serviceAccount:$SA --role=roles/secretmanager.secretAccessor >/dev/null
EMAIL_VARS=ABSENCE_EMAILS=true,EMAIL_HOST=smtp.example.edu,EMAIL_PORT=587,EMAIL_USE_TLS=true,EMAIL_HOST_USER=svc-attendance,DEFAULT_FROM_EMAIL=attendance-noreply@example.edu
gcloud run services update hicsum --region=$REGION --update-env-vars=$EMAIL_VARS --update-secrets=EMAIL_HOST_PASSWORD=hicsum-email-password:latest
gcloud run jobs update hicsum-manage --region=$REGION --update-env-vars=$EMAIL_VARS --update-secrets=EMAIL_HOST_PASSWORD=hicsum-email-password:latest
```

Each instructor then turns alerts on for their own section.

## 10. Updating

Pick a time with no classes. In Cloud Shell, from the `hicsum` folder:

```bash
git pull
gcloud run deploy hicsum --source . --region=$REGION
IMAGE=$(gcloud run services describe hicsum --region=$REGION --format='value(spec.template.spec.containers[0].image)')
gcloud run jobs update hicsum-manage --region=$REGION --image=$IMAGE
```

Your settings are kept. Database changes apply when the new version starts.

## Troubleshooting

| Problem | What to do |
|---|---|
| See Hicsum's log | Console: Cloud Run, **hicsum**, **Logs**. Or `gcloud run services logs read hicsum --region=$REGION --limit=50` |
| "Bad Request (400)" | `DJANGO_ALLOWED_HOSTS` doesn't include the address you used (step 5 or 6). |
| The QR code opens the `run.app` address, not yours | Set `HICSUM_SITE_URL` (step 6). |
| `healthz` says `database unavailable`, or the log says `could not connect` | Check the service has the Cloud SQL connection (`--add-cloudsql-instances`) and that the service account has **Cloud SQL Client** (step 4). |
| Deploy fails with a permission error | Your account needs Owner or Editor; Cloud Build's service account may also need **Cloud Run Admin** (the error names it). Ask IT. |
| A command was "not found" | Make sure every word of the command is separated by commas in `--args`. |

## Removing it

Keep an export first if your retention schedule requires the records. This
deletes the service, job, schedule, secrets and the database:

```bash
gcloud scheduler jobs delete hicsum-nightly --location=$REGION --quiet
gcloud run jobs delete hicsum-manage --region=$REGION --quiet
gcloud run services delete hicsum --region=$REGION --quiet
gcloud sql instances delete hicsum-db --quiet
for s in hicsum-database-url hicsum-secret-key hicsum-admin-password hicsum-email-password; do
  gcloud secrets delete $s --quiet 2>/dev/null
done
```
