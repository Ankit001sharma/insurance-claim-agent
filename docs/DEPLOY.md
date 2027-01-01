# Deploy to Google Cloud Run

The whole app (the web pages and the API) is one container (`Dockerfile`). It runs on Cloud Run, in
its own new Google Cloud project (not shared with MecroTech projects), region `asia-south1` (Mumbai).
Every command below is for **PowerShell**, run from the repository root.

> **Storage warning.** Cloud Run's disk is wiped whenever the app stops or restarts. With
> `--min-instances 0` it stops after a while without visitors, so **cases on the deployed demo
> are temporary** unless you add a Postgres database (step 7, optional, costs money every month).
> The Settings page says which one is in use. Use only synthetic test data there, and without
> Postgres download any approved letter you want to keep.

> **Privacy: test papers only, until the model is on a paid key.** Before each model call, code hides names,
> phone numbers, email addresses, ID / policy / claim numbers, dates of birth and addresses
> (`backend/core/privacy.py`). Langfuse gets no case text. The medical details still go to Gemini, and
> on the free tier Google may use what it is sent to improve its products (check Google's current Gemini
> API terms). A name typed without a label or title ("my husband Ramesh") is caught only if it is the
> patient's or the client's name given on the new case form. The client's phone and email are caught too, however
> the phone is spaced.
> Before real patients' papers: use a paid Gemini key (or another provider that does not train on what it
> is sent), and leave `TRACE_CONTENT` unset.

What you need: the Google Cloud CLI (`gcloud`, already installed), a billing account, and the
search index (`data/processed/`, in git; rebuilt with `python scripts/build_index.py` only after a source
PDF changes). The index is uploaded with the source; `.gcloudignore` makes sure of that and keeps `.env`, `data/app/` and
`data/raw/` out of the upload.

## 0. Try the container locally (optional, needs Docker Desktop running)

```powershell
docker build -t claim-fighter .
$secret = python -c "import secrets; print(secrets.token_hex(32))"
docker run --rm -p 8080:8080 -e AGENTS_FAKE=1 -e ADMIN_EMAIL=me@example.com -e ADMIN_PASSWORD=try-me-locally `
  -e SESSION_SECRET=$secret claim-fighter
```

Open http://localhost:8080, sign in with `me@example.com` and `try-me-locally`, create a case. Ctrl+C stops it (its cases are
gone with it). Without `ADMIN_EMAIL`, `ADMIN_PASSWORD` and `SESSION_SECRET` the app
refuses to start, on purpose.

## 1. Names used below (set these in every new PowerShell window)

```powershell
$PROJECT = "claim-fighter-ankit"     # must be unique across Google Cloud; change if taken
$REGION  = "asia-south1"
$REPO    = "claim-fighter"
$IMAGE   = "$REGION-docker.pkg.dev/$PROJECT/$REPO/app"
$RUN_SA  = "claim-fighter-run@$PROJECT.iam.gserviceaccount.com"
```

## 2. New project, billing, services (once)

```powershell
gcloud auth login
gcloud projects create $PROJECT --name "Claim Fighter"
gcloud billing accounts list                                   # copy the ACCOUNT_ID
gcloud billing projects link $PROJECT --billing-account XXXXXX-XXXXXX-XXXXXX
gcloud config set project $PROJECT
gcloud services enable run.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com cloudbuild.googleapis.com compute.googleapis.com
gcloud artifacts repositories create $REPO --repository-format docker --location $REGION
```

(`compute` only creates the default service account that Cloud Build runs as; no virtual machines
are made.) Let that account read the upload, push
the image and write logs (new projects do not always grant this):

```powershell
$NUMBER = gcloud projects describe $PROJECT --format "value(projectNumber)"
$BUILD_SA = "$NUMBER-compute@developer.gserviceaccount.com"
foreach ($role in "roles/artifactregistry.writer", "roles/storage.objectViewer", "roles/logging.logWriter") {
  gcloud projects add-iam-policy-binding $PROJECT --member "serviceAccount:$BUILD_SA" --role $role --condition None
}
```

## 3. Secrets (once)

Secrets go to Secret Manager, never into the image or the command line history. This helper
writes a value to a temporary file without a trailing newline (a piped value would get one):

```powershell
function New-AppSecret($name, $value) {
  $file = New-TemporaryFile
  [IO.File]::WriteAllText($file, $value)
  gcloud secrets create $name --data-file $file --replication-policy automatic
  Remove-Item $file
}

New-AppSecret gemini-api-key (Read-Host "Gemini API key")
New-AppSecret admin-email (Read-Host "Your email (the first admin account)")
New-AppSecret admin-password (Read-Host "Password for that account (12 characters or more)")
New-AppSecret session-secret (python -c "import secrets; print(secrets.token_hex(32))")
# Optional, for Langfuse traces:
New-AppSecret langfuse-public-key (Read-Host "Langfuse public key")
New-AppSecret langfuse-secret-key (Read-Host "Langfuse secret key")
```

The app runs as its own service account that can read these secrets and nothing else:

```powershell
gcloud iam service-accounts create claim-fighter-run --display-name "Claim Fighter (Cloud Run)"
foreach ($s in "gemini-api-key", "admin-email", "admin-password", "session-secret", "langfuse-public-key", "langfuse-secret-key") {
  gcloud secrets add-iam-policy-binding $s --member "serviceAccount:$RUN_SA" --role roles/secretmanager.secretAccessor
}
```

(Skip the two Langfuse names in the loop if you did not create them.)

## 4. Build the image with Cloud Build

```powershell
gcloud builds submit --tag "${IMAGE}:v1"
```

This uploads the repository (minus `.gcloudignore`), builds the `Dockerfile` in Google Cloud and
stores the image. A few minutes.

## 5. Deploy (first time: fake agents, no model calls)

```powershell
gcloud run deploy claim-fighter --image "${IMAGE}:v1" --region $REGION `
  --service-account $RUN_SA --allow-unauthenticated `
  --min-instances 0 --max-instances 1 --memory 2Gi --cpu 1 --no-cpu-throttling --timeout 3600 `
  --set-env-vars "AGENTS_FAKE=1,ALLOW_SIMULATED_TODAY=0,TRACING=off,LLM_MIN_INTERVAL_SECONDS=5,MAX_COST_PER_CASE_USD=0.50" `
  --set-secrets "GEMINI_API_KEY=gemini-api-key:latest,ADMIN_EMAIL=admin-email:latest,ADMIN_PASSWORD=admin-password:latest,SESSION_SECRET=session-secret:latest"
```

Why these flags:
- `--allow-unauthenticated`: browsers can reach the page; the app's own sign-in protects every
  `/api` route (only `/api/health`, the sign-in and the reminder run, which checks its own token, are open).
  Sign-in is rate-limited: 5 wrong passwords from one address, or for one email, lock it out for 15 minutes, and 50 in an hour
  lock everyone out for the rest of that hour. The address is the last X-Forwarded-For entry, which Google's
  front end adds. If you ever put a load balancer in front of Cloud Run, that entry becomes the balancer's
  address, so change `_client` in backend/api/routes/signin.py first.
- Two pages are public on purpose: `/welcome` (the front page; `/` sends visitors there) and `/demo`, a
  read-only sample built into the page from synthetic data (`scripts/make_demo_case.py`). Neither calls
  `/api`, so they show nothing from the app's cases.
- Leave `SIMULATED_TODAY` out of the service's settings: Cloud Run ignores it anyway (the app uses India's date).
- `--max-instances 1`: one copy of the app. Assessments run one at a time, the free-tier model rate
  limits are per key, and SQLite has a single writer. Keep it at 1 with Postgres too: a copy that
  starts marks every unfinished assessment as failed.
- `--min-instances 0`: nothing runs (or costs) while nobody uses it; the first visit after a pause
  takes a few seconds to start, and starts with no cases (see the storage warning).
- `--no-cpu-throttling`: an assessment keeps running after the "create case" request has
  answered. Without this flag Cloud Run slows the CPU to almost nothing between requests and the
  assessment stalls. It is billed for the whole time the instance is up, not only during requests.
- `--memory 2Gi`: reading a scanned page peaks near 700 MB before the real agents are loaded, and on Cloud
  Run the SQLite files count as memory too.
- `--timeout 3600`: the live "what the agents are doing" view is one long request.

Get the address:

```powershell
gcloud run services describe claim-fighter --region $REGION --format "value(status.url)"
```

**First check:** open the URL in a private window: it shows the welcome page, and "See a sample case" opens
the sample without a password. Then sign in with the admin email and password, open Settings (it should say "Fake agents", "Temporary"
storage and "Password protected"), then create a case and follow it to its drafts.

## 6. One real case (uses the model quota)

```powershell
gcloud run services update claim-fighter --region $REGION --update-env-vars AGENTS_FAKE=0
```

Create one case. It makes real model calls (shared with your eval runs on the same key). Switch back
to fake agents afterwards if the demo is left open to others:

```powershell
gcloud run services update claim-fighter --region $REGION --update-env-vars AGENTS_FAKE=1
```

Langfuse traces (optional, after creating the two Langfuse secrets):

```powershell
gcloud run services update claim-fighter --region $REGION `
  --update-env-vars "TRACING=on,LANGFUSE_BASE_URL=https://cloud.langfuse.com" `
  --update-secrets "LANGFUSE_PUBLIC_KEY=langfuse-public-key:latest,LANGFUSE_SECRET_KEY=langfuse-secret-key:latest"
```

## 7. Keep cases: a Postgres database (optional, costs money)

With `POSTGRES_URL` set, cases, events and drafts live in Postgres and survive restarts and new
versions. **A Cloud SQL database is billed all the time, also while nobody uses the app** (Cloud Run
stops, the database does not). Check the price of `db-f1-micro` in `asia-south1` first:
https://cloud.google.com/sql/pricing. Any other Postgres works too: put its address in the secret and
leave out the `--add-cloudsql-instances` parts.

Create the database (about 10 minutes). Needs the names from step 1:

```powershell
$DB = "${PROJECT}:${REGION}:claims"          # the "connection name" Cloud Run uses
gcloud services enable sqladmin.googleapis.com
gcloud sql instances create claims --database-version POSTGRES_17 --edition enterprise `
  --tier db-f1-micro --region $REGION --storage-size 10 --no-storage-auto-increase `
  --backup-start-time 20:30 --deletion-protection
gcloud sql databases create claims --instance claims
```

(20:30 UTC is 2 am in India.) Create its user with a random password, and store the whole address as
a secret. `New-AppSecret` is the helper from step 3; paste it again in a new window:

```powershell
$DB_PASSWORD = python -c "import secrets; print(secrets.token_hex(24))"
gcloud sql users create app --instance claims --password $DB_PASSWORD
New-AppSecret postgres-url "postgresql://app:$DB_PASSWORD@/claims?host=/cloudsql/$DB"
Remove-Variable DB_PASSWORD
gcloud secrets add-iam-policy-binding postgres-url --member "serviceAccount:$RUN_SA" --role roles/secretmanager.secretAccessor
gcloud projects add-iam-policy-binding $PROJECT --member "serviceAccount:$RUN_SA" --role roles/cloudsql.client --condition None
```

Connect the app:

```powershell
gcloud run services update claim-fighter --region $REGION `
  --add-cloudsql-instances $DB --update-secrets "POSTGRES_URL=postgres-url:latest"
```

The app creates its own tables when it starts, and refuses to start if it cannot reach the database
(see Logs below). **Check:** Settings says "Saved in a Postgres database". Create a case, then restart
the app (`gcloud run services update claim-fighter --region $REGION --update-env-vars RESTARTED=1`):
the case is still there. Cases made before this step are not copied over.

Back to temporary storage: `gcloud run services update claim-fighter --region $REGION --remove-secrets POSTGRES_URL`. The database is still billed until you delete it, **with every case
in it**: `gcloud sql instances patch claims --no-deletion-protection`, then
`gcloud sql instances delete claims`.

## 8. Email reminders before deadlines (optional, free)

Once a day Cloud Scheduler asks the app to check every open case. Each advisor gets one email, at the address of
their account, about their own cases only. `REMINDER_TO` is the fallback: it gets the cases with no active advisor
(a disabled account), so nobody misses a deadline. An email goes out when the client's own
deadline (the last day to go to the Ombudsman) is 30, 7 and 1 day away, and one when any deadline
passes. Each reminder is sent once. The email gives the case number, insurer, deadline and date, with a
link: no medical details. If one address is refused, the others still get theirs and the run answers 502.
**Use it with Postgres (step 7):** with temporary storage the cases
themselves are lost when the app stops.

**Gmail app password.** Sending uses a Gmail account's SMTP server. A separate Gmail account just for
sending is safer than your own: an app password can read and send all of that account's mail.
In that account turn on 2-Step Verification, then create an app password at
https://myaccount.google.com/apppasswords (16 letters).

Secrets (`New-AppSecret` is the helper from step 3):

```powershell
New-AppSecret smtp-password (Read-Host "Gmail app password")
New-AppSecret reminder-token (python -c "import secrets; print(secrets.token_hex(32))")
foreach ($s in "smtp-password", "reminder-token") {
  gcloud secrets add-iam-policy-binding $s --member "serviceAccount:$RUN_SA" --role roles/secretmanager.secretAccessor
}
$URL = gcloud run services describe claim-fighter --region $REGION --format "value(status.url)"
gcloud run services update claim-fighter --region $REGION `
  --update-env-vars "SMTP_USER=sender@gmail.com,REMINDER_TO=you@example.com,APP_URL=$URL" `
  --update-secrets "SMTP_PASSWORD=smtp-password:latest,REMINDER_TOKEN=reminder-token:latest"
```

(Several recipients are separated by commas, which gcloud also uses between settings; tell it to
split on `|` instead: `--update-env-vars "^|^SMTP_USER=sender@gmail.com|REMINDER_TO=a@example.com,b@example.com|APP_URL=$URL"`.)
Optional: `REMINDER_DAYS` (default `30,7,1`), `SMTP_HOST`/`SMTP_PORT` for another mail server,
`MAIL_FROM`.

**Check:** Settings > Email reminders shows no problems; press "Send a test email" and look in the
inbox (and spam) of the account you are signed in with.

The daily job, at 9 am India time:

```powershell
gcloud services enable cloudscheduler.googleapis.com
$TOKEN = gcloud secrets versions access latest --secret reminder-token
gcloud scheduler jobs create http claim-reminders --location $REGION `
  --schedule "0 9 * * *" --time-zone "Asia/Kolkata" `
  --uri "$URL/api/reminders/run" --http-method POST `
  --headers "X-Reminder-Token=$TOKEN" --attempt-deadline 120s --max-retry-attempts 2
Remove-Variable TOKEN
gcloud scheduler jobs run claim-reminders --location $REGION     # try it now
```

The job keeps a copy of the token; anyone who can read the project's scheduler jobs can see it. If
it leaks, add a new version of `reminder-token`, redeploy, and update the job's header.
A retry never sends the same reminder twice. The run answers 503 if email is not set up and 502 if
Gmail refused (the reminders are then tried again the next day); see Logs below, or the job's
"Last run" in the Cloud Scheduler page. Pause: `gcloud scheduler jobs pause claim-reminders --location $REGION`.

On your computer: put the same `SMTP_*`, `REMINDER_TO` and `APP_URL` in `.env`, then
`python -m scripts.reminders --dry-run` (shows what is due, sends nothing), `--test`, or no option to send.

## 9. Advisor accounts (needs step 7)

There is no sign-up page: you make every account. The first one, your admin, is made from `ADMIN_EMAIL` and
`ADMIN_PASSWORD` when the app starts with no admin. **Other accounts need Postgres:** with temporary storage they
are lost at the next restart (the app prints a warning about this when it starts).

An advisor sees only their own clients, cases, papers, drafts, deadlines and reminders. An admin sees every client and case, so make
admins only of people who may read every client's papers.

You run the account commands on your computer, connected to the live database through Google's Cloud SQL Auth
Proxy. Once: `gcloud components install cloud-sql-proxy`. Then, with the names from step 1, in one window
(leave it open):

```powershell
cloud-sql-proxy --gcloud-auth --port 5433 "${PROJECT}:${REGION}:claims"
```

In a second window, from the repository root (names from step 1 again, and `.venv\Scripts\activate`):

```powershell
$env:POSTGRES_URL = (gcloud secrets versions access latest --secret postgres-url) -replace '@/claims\?host=.*$', '@127.0.0.1:5433/claims'
python -m scripts.advisors list
```

**The first line printed must say `Database: Postgres, 127.0.0.1 / claims`.** If it names a file in `data/app`, you
are changing your own computer's database: delete the `POSTGRES_URL=` line from `.env` (it wins over the window's
setting) and try again. Then:

```powershell
python -m scripts.advisors add asha@example.com --name "Asha Rao" --firm "Rao Insurance" --licence "POSP-123"
python -m scripts.advisors reset-password asha@example.com     # signs them out everywhere
python -m scripts.advisors edit asha@example.com --firm "Rao and Co"   # also --name, --licence
python -m scripts.advisors disable asha@example.com            # signs them out; their cases are kept
python -m scripts.advisors enable asha@example.com             # they can sign in again, with their old password
Remove-Item Env:POSTGRES_URL                                   # when done; then Ctrl+C in the first window
```

Passwords are asked for, never typed on the command line. Give each advisor theirs in person or by phone,
and ask them to change it in the web app (Settings, Change password). `reset-password` is for a forgotten one.
`--admin` makes another admin. The last active admin cannot be disabled. An admin sees the list of accounts, with
who is disabled and when each last signed in, in the web app under Settings.

**Check it once with two accounts:** add a client and a case as one advisor, then sign in as the other in a private
window and open the first one's case address. It must say "No case CF-...". Use made-up details.

**If you deployed before 31 Dec 2026 (one shared password):** make the `admin-email` and `admin-password` secrets
(step 3, with the loop that lets the app read them), then deploy the new version with
`--update-secrets "ADMIN_EMAIL=admin-email:latest,ADMIN_PASSWORD=admin-password:latest" --remove-secrets APP_PASSWORD`,
and delete the old one: `gcloud secrets delete app-password`. The admin gets the existing cases.

## 10. Later

A new version or a restart marks an assessment that is still running as failed; press Retry on it.

New version of the code:

```powershell
gcloud builds submit --tag "${IMAGE}:v2"
gcloud run deploy claim-fighter --image "${IMAGE}:v2" --region $REGION     # keeps the other settings
```

Change a password: see "Advisor accounts" (step 9). Changing the `admin-password` secret does nothing once the admin
account exists. To sign everyone out, add a new version of `session-secret` and update the service:

```powershell
$file = New-TemporaryFile; [IO.File]::WriteAllText($file, (python -c "import secrets; print(secrets.token_hex(32))"))
gcloud secrets versions add session-secret --data-file $file; Remove-Item $file
gcloud run services update claim-fighter --region $REGION --update-secrets SESSION_SECRET=session-secret:latest
```

Logs (start-up errors, such as a missing secret, show here):

```powershell
gcloud logging read "resource.type=cloud_run_revision AND resource.labels.service_name=claim-fighter" --limit 50 --format "value(textPayload)"
```

Stop everything: `gcloud run services delete claim-fighter --region $REGION`, or delete the whole
project with `gcloud projects delete $PROJECT`.
