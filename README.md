# Chase & Ashley — September 2027 Wedding Website (`chaseandashley.wedding`)

Zero-backend wedding website for ~60 guests built with vanilla HTML5, CSS3, ES Modules, Google Cloud Firestore (`FIRESTORE_NATIVE`, Spark free tier), Terraform, keyless GitHub Actions Workload Identity Federation (WIF), and a Python 3.11+ Admin/Agent CLI.

- **Domain:** `https://chaseandashley.wedding` (GitHub Pages via `public/CNAME`)
- **Repository:** `chasecadet/wedding-website`

---

## Security & Public Repository Guarantees

This repository is designed to be safely hosted as a **public** GitHub repository:

1. **Zero Tokens, Keys, or Connection Details in Git:**
   - Service account JSON keys, `.env` files, `.tfstate` files, `.tfvars`, and exported guest `.csv` files are blocked by `.gitignore`.
   - GCP project IDs, state bucket names, WIF provider paths, service account emails, and Firebase Web SDK identifiers are supplied exclusively via **GitHub Actions Repository Variables** in CI and a gitignored local `.env` file during admin operations.
   - CI/CD uses **keyless OIDC Workload Identity Federation (`terraform/wif.tf`)** restricted via `attribute_condition` to `chasecadet/wedding-website`—no long-lived GCP credentials exist anywhere.
2. **Zero-Backend Firestore Protection (`firestore/firestore.rules`):**
   - Public collections (`config`, `events`, `travel`, `faqs`, `seating`) allow `read` and block all client `write` operations.
   - Guest RSVPs (`rsvps/{CODE}`) allow single-document `get` only when the caller knows an exact high-entropy household code (e.g., `PREFIX-XXXXXX`, >7.5 billion combinations), while `list`, `create`, and `delete` are strictly denied (`false`).
   - `allow update` enforces a strict field whitelist, honors `locked == true`, prevents modification of admin-seeded roster fields (`code`, `partyName`, `maxGuests`, `locked`, `invitedMembers`), verifies `invitedMembers.hasAll(attendingMembers)`, bounds string lengths, and requires `updatedAt == request.time`.
   - **Never commit real guest names or real RSVP codes to git.** Manage real households exclusively via `scripts/admin_cli.py upsert-party`.

---

## 1. One-Time GCP & Terraform Bootstrap

Copy `.env.example` to `.env` (gitignored) and populate your local values:

```bash
cp .env.example .env
```

Authenticate locally with `gcloud` and create a versioned GCS bucket for remote Terraform state:

```bash
gcloud auth login
gcloud auth application-default login
gcloud storage buckets create gs://<TFSTATE_BUCKET> \
  --project=<GCP_PROJECT_ID> \
  --location=us-central1 \
  --uniform-bucket-level-access
gcloud storage buckets update gs://<TFSTATE_BUCKET> --versioning
```

Initialize and apply Terraform locally once:

```bash
set -a && source .env && set +a
cd terraform
terraform init -backend-config="bucket=${TF_VAR_tfstate_bucket}"
terraform apply
```

---

## 2. GitHub Actions Variables & GitHub Pages

1. In **GitHub → Settings → Secrets and variables → Actions → Variables**, configure:
   - **Infrastructure / Terraform WIF (`terraform.yml`):**
     - `GCP_PROJECT_ID` — Target GCP Project ID
     - `GCP_TFSTATE_BUCKET` — GCS bucket storing Terraform state
     - `GCP_WIF_PROVIDER` — Output of `terraform output -raw wif_provider_name`
     - `GCP_DEPLOY_SA_EMAIL` — Output of `terraform output -raw deploy_service_account_email`
   - **Frontend Build Injection (`deploy.yml`, added after registering Firebase Web App):**
     - `FIREBASE_API_KEY` — Firebase Web App `apiKey`
     - `FIREBASE_APP_ID` — Firebase Web App `appId`
     - `FIREBASE_MESSAGING_SENDER_ID` — Firebase Web App `messagingSenderId`
2. *(Recommended)* In **Google Cloud Console → APIs & Services → Credentials**, restrict the Firebase Browser API key:
   - **Application restrictions (HTTP referrers):** `https://chaseandashley.wedding/*` and `http://localhost:*`
   - **API restrictions:** `Cloud Firestore API` and `Firebase Installations API`
3. In **GitHub → Settings → Pages**, set **Source** to **GitHub Actions**, and point `chaseandashley.wedding` DNS to GitHub Pages:
   - Apex `A` records: `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153`
   - Apex `AAAA` records: `2606:50c0:8000::153`, `2606:50c0:8001::153`, `2606:50c0:8002::153`, `2606:50c0:8003::153`
   - `www` `CNAME` record: `chasecadet.github.io.`
   - Enable **Enforce HTTPS** once certificate provisioning finishes.

---

## 3. Seed Public Content & Run Admin / Agent CLI

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r scripts/requirements.txt

# Seed public schedule, travel, and FAQ documents (reads GCP_PROJECT_ID from .env)
python3 scripts/seed_data.py --dry-run
python3 scripts/seed_data.py
```

Day-2 guest and seating management via `scripts/admin_cli.py`:

```bash
# Live attendance & entrée breakdown (add --json for AI agent consumption)
python3 scripts/admin_cli.py headcount
python3 scripts/admin_cli.py headcount --json

# List pending, attending, or declined households
python3 scripts/admin_cli.py list-rsvps --status pending

# Add or update an invited household (auto-generates a 6-char random code if --code omitted)
python3 scripts/admin_cli.py upsert-party \
  --party-name "The Thompson Family" \
  --members "Sarah Thompson,Mark Thompson"

# Assign guests to a reception table
python3 scripts/admin_cli.py assign-table \
  --table 2 \
  --name "Maroon Bells" \
  --capacity 8 \
  --add "Sarah Thompson,Mark Thompson"

# Export caterer CSV (gitignored via *.csv)
python3 scripts/admin_cli.py export-caterer --output caterer.csv

# Lock RSVPs after the deadline or publish/hide the seating chart
python3 scripts/admin_cli.py lock-rsvps --state lock
python3 scripts/admin_cli.py lock-rsvps --seating show
```

---

## 4. Local Frontend Preview

```bash
mkdir -p _site && cp -R src/. public/. _site/
python3 -m http.server -d _site 8000
```

Open `http://localhost:8000` (local preview mode is active automatically whenever `__FIREBASE_*__` placeholders remain unsubstituted).
