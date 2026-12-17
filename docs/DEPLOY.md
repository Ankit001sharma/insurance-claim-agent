# Deploy to Google Cloud Run

The whole app (the web pages and the API) is one container (`Dockerfile`). It runs on Cloud Run, in
its own new Google Cloud project (not shared with MecroTech projects), region `asia-south1` (Mumbai).
Every command below is for **PowerShell**, run from the repository root.

> **Storage warning.** Cloud Run's disk is wiped whenever the app stops or restarts. With
> `--min-instances 0` it stops after a while without visitors, so **cases on the deployed demo
> are temporary** until cases move to Postgres (backlog item 1). The Settings page says so too.
> Use only synthetic test data there, and download any approved letter you want to keep.

What you need: the Google Cloud CLI (`gcloud`, already installed), a billing account, and the
search index on disk (`data/processed/`, built by `python scripts/build_index.py`). The index is
uploaded with the source; `.gcloudignore` makes sure of that and keeps `.env`, `data/app/` and
`data/raw/` out of the upload.

## 0. Try the container locally (optional, needs Docker Desktop running)

```powershell
docker build -t claim-fighter .
$secret = python -c "import secrets; print(secrets.token_hex(32))"
docker run --rm -p 8080:8080 -e AGENTS_FAKE=1 -e APP_PASSWORD=try-me -e SESSION_SECRET=$secret claim-fighter
```

Open http://localhost:8080, sign in with `try-me`, create a case. Ctrl+C stops it (its cases are
gone with it). Without `APP_PASSWORD` and `SESSION_SECRET` the app refuses to start, on purpose.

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
New-AppSecret app-password (Read-Host "Password for the app (long; share it only with testers)")
New-AppSecret session-secret (python -c "import secrets; print(secrets.token_hex(32))")
# Optional, for Langfuse traces:
New-AppSecret langfuse-public-key (Read-Host "Langfuse public key")
New-AppSecret langfuse-secret-key (Read-Host "Langfuse secret key")
```

The app runs as its own service account that can read these secrets and nothing else:

```powershell
gcloud iam service-accounts create claim-fighter-run --display-name "Claim Fighter (Cloud Run)"
foreach ($s in "gemini-api-key", "app-password", "session-secret", "langfuse-public-key", "langfuse-secret-key") {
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
  --min-instances 0 --max-instances 1 --memory 1Gi --cpu 1 --no-cpu-throttling --timeout 3600 `
  --set-env-vars "AGENTS_FAKE=1,ALLOW_SIMULATED_TODAY=0,TRACING=off,LLM_MIN_INTERVAL_SECONDS=5,MAX_COST_PER_CASE_USD=0.50" `
  --set-secrets "GEMINI_API_KEY=gemini-api-key:latest,APP_PASSWORD=app-password:latest,SESSION_SECRET=session-secret:latest"
```

Why these flags:
- `--allow-unauthenticated`: browsers can reach the page; the app's own password protects every
  `/api` route (only `/api/health` and the sign-in are open).
- `--max-instances 1`: one copy of the app. SQLite has a single writer, assessments run one at a
  time, and the free-tier model rate limits are per key.
- `--min-instances 0`: nothing runs (or costs) while nobody uses it; the first visit after a pause
  takes a few seconds to start, and starts with no cases (see the storage warning).
- `--no-cpu-throttling`: an assessment keeps running after the "create case" request has
  answered. Without this flag Cloud Run slows the CPU to almost nothing between requests and the
  assessment stalls. It is billed for the whole time the instance is up, not only during requests.
- `--timeout 3600`: the live "what the agents are doing" view is one long request.

Get the address:

```powershell
gcloud run services describe claim-fighter --region $REGION --format "value(status.url)"
```

**First check:** open the URL, sign in, open Settings (it should say "Fake agents", "Temporary"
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

## 7. Later

New version of the code:

```powershell
gcloud builds submit --tag "${IMAGE}:v2"
gcloud run deploy claim-fighter --image "${IMAGE}:v2" --region $REGION     # keeps the other settings
```

Change the password (this also signs everyone out):

```powershell
$file = New-TemporaryFile; [IO.File]::WriteAllText($file, (Read-Host "New password"))
gcloud secrets versions add app-password --data-file $file; Remove-Item $file
gcloud run services update claim-fighter --region $REGION --update-secrets APP_PASSWORD=app-password:latest
```

Logs (start-up errors, such as a missing secret, show here):

```powershell
gcloud logging read "resource.type=cloud_run_revision AND resource.labels.service_name=claim-fighter" --limit 50 --format "value(textPayload)"
```

Stop everything: `gcloud run services delete claim-fighter --region $REGION`, or delete the whole
project with `gcloud projects delete $PROJECT`.
