#!/usr/bin/env python3
"""Idempotent Firestore data seeder for chaseandashley.wedding (September 2027).

Reads GCP_PROJECT_ID from `--project`, environment variables, or a local gitignored `.env` file.
Never hardcodes project IDs, credentials, or real guest invite codes in source control.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
from typing import Any

import firebase_admin
from firebase_admin import credentials, firestore
import google.oauth2.credentials

CODE_PREFIXES = ("ASPEN", "PINE", "SPRUCE", "SUMMIT", "ALPINE", "CEDAR", "RIDGE")
CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


def load_local_dotenv() -> None:
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        os.environ.setdefault(key.strip(), val.strip().strip("'\""))


class GcloudTokenCredential(credentials.Base):
    """Uses an active `gcloud` CLI account access token without overwriting local ADC."""

    def __init__(self, token: str, quota_project_id: str) -> None:
        self._cred = google.oauth2.credentials.Credentials(
            token=token,
            quota_project_id=quota_project_id,
        )

    def get_credential(self) -> google.oauth2.credentials.Credentials:
        return self._cred


def resolve_gcloud_binary() -> str:
    found = shutil.which("gcloud")
    if found:
        return found
    for candidate in (
        "/opt/homebrew/share/google-cloud-sdk/bin/gcloud",
        os.path.expanduser("~/google-cloud-sdk/bin/gcloud"),
        os.path.expanduser("~/Downloads/google-cloud-sdk 2/bin/gcloud"),
    ):
        if os.path.exists(candidate):
            return candidate
    raise RuntimeError("gcloud binary not found on PATH.")


SITE_CONFIG: dict[str, Any] = {
    "coupleNames": "Chase & Ashley",
    "weddingDateDisplay": "Saturday, September 18, 2027",
    "weddingDateIso": "2027-09-18T16:00:00-06:00",
    "locationDisplay": "Colorado Rockies",
    "rsvpDeadlineDisplay": "August 1, 2027",
    "seatingPublished": False,
}

EVENTS: dict[str, dict[str, Any]] = {
    "welcome-drinks": {
        "order": 1,
        "day": "Friday, September 17, 2027",
        "title": "Welcome Drinks by the Creek",
        "time": "7:00 PM – 9:30 PM",
        "venue": "Pine Creek Terrace",
        "description": "Kick off the weekend with craft cocktails, Colorado microbrews, and wood-fired flatbreads under the string lights.",
        "attire": "Mountain Smart Casual",
    },
    "ceremony-reception": {
        "order": 2,
        "day": "Saturday, September 18, 2027",
        "title": "Ceremony, Cocktails & Reception",
        "time": "4:00 PM – 10:30 PM",
        "venue": "Aspen Ridge Overlook & Timber Barn",
        "description": "Unplugged outdoor ceremony overlooking the golden aspens, followed by sunset cocktails, dinner, toasts, and dancing.",
        "attire": "Mountain Cocktail Attire",
    },
    "farewell-brunch": {
        "order": 3,
        "day": "Sunday, September 19, 2027",
        "title": "Farewell Coffee & Pastries",
        "time": "9:30 AM – 11:30 AM",
        "venue": "Lodge Sunroom",
        "description": "Drop by on your way down the mountain for fresh espresso, warm pastries, fruit, and one last hug.",
        "attire": "Travel Comfortable",
    },
}

TRAVEL: dict[str, dict[str, Any]] = {
    "flights-and-drive": {
        "order": 1,
        "title": "Flying Into Denver (DEN)",
        "description": "Denver International Airport is a scenic 1 hr 45 min drive west along I-70. Rental cars and mountain shuttles depart from the main terminal hourly.",
        "linkLabel": "DEN Airport Ground Transit",
        "linkUrl": "https://www.flydenver.com/",
    },
    "lodging-block": {
        "order": 2,
        "title": "Alpine Ridge Lodge Room Block",
        "description": "We reserved a block of discounted king and double-queen rooms five minutes from the ceremony meadow. Book under 'Christensen Wedding' by July 15, 2027.",
        "linkLabel": "View FAQ & Shuttle Info",
        "linkUrl": "#faq",
    },
}

FAQS: dict[str, dict[str, Any]] = {
    "weather": {
        "order": 1,
        "question": "What is the weather like in mid-September?",
        "answer": "Mid-September is peak golden-aspen season in the Rockies: sunny 65–70°F afternoons and crisp 40–45°F evenings. Bring a warm layer for sunset cocktails.",
    },
    "plus-ones": {
        "order": 2,
        "question": "Can I bring a plus-one or children?",
        "answer": "Our celebration is an intimate ~60-guest weekend. Every invited member of your household is listed by name when you enter your RSVP code.",
    },
    "altitude": {
        "order": 3,
        "question": "Any tips for the mountain elevation?",
        "answer": "Our venue sits at approximately 8,200 feet. Start hydrating the day before you travel, wear sunscreen, and pace yourself on that first mountain cocktail!",
    },
    "shuttle": {
        "order": 4,
        "question": "Is parking or shuttle transportation provided?",
        "answer": "Complimentary shuttles run between Alpine Ridge Lodge and Aspen Ridge Overlook starting at 3:15 PM on Saturday, with return loops from 9:00 PM to 10:45 PM.",
    },
}

INITIAL_SEATING: dict[str, dict[str, Any]] = {
    "table-01": {
        "tableNumber": 1,
        "tableName": "Sweetheart Table",
        "capacity": 2,
        "guests": [
            {"name": "Chase", "seatNote": "Groom"},
            {"name": "Ashley", "seatNote": "Bride"},
        ],
    },
}


def init_firestore(project_id: str, gcloud_account: str | None = None) -> firestore.Client:
    if not firebase_admin._apps:
        if gcloud_account:
            cmd = [resolve_gcloud_binary(), "auth", "print-access-token"]
            if gcloud_account != "active":
                cmd.append(f"--account={gcloud_account}")
            token = subprocess.check_output(cmd, text=True).strip()
            cred: credentials.Base = GcloudTokenCredential(token, project_id)
        else:
            cred = credentials.ApplicationDefault()
        firebase_admin.initialize_app(cred, {"projectId": project_id})
    return firestore.client()


def generate_random_code() -> str:
    prefix = secrets.choice(CODE_PREFIXES)
    suffix = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
    return f"{prefix}-{suffix}"


def seed(
    project_id: str,
    dry_run: bool = False,
    create_demo_rsvp: bool = False,
    gcloud_account: str | None = None,
) -> None:
    print(f"Seeding public wedding content (dry_run={dry_run})...")
    if dry_run:
        print(
            f"[DRY-RUN] Would write config/site, {len(EVENTS)} events, "
            f"{len(TRAVEL)} travel cards, {len(FAQS)} FAQs, and {len(INITIAL_SEATING)} table."
        )
        return

    db = init_firestore(project_id, gcloud_account=gcloud_account)
    batch = db.batch()

    batch.set(db.collection("config").document("site"), SITE_CONFIG, merge=True)

    for doc_id, payload in EVENTS.items():
        batch.set(db.collection("events").document(doc_id), payload)

    for doc_id, payload in TRAVEL.items():
        batch.set(db.collection("travel").document(doc_id), payload)

    for doc_id, payload in FAQS.items():
        batch.set(db.collection("faqs").document(doc_id), payload)

    for doc_id, payload in INITIAL_SEATING.items():
        batch.set(db.collection("seating").document(doc_id), payload, merge=True)

    batch.commit()
    print("Seeded public collections: config, events, travel, faqs, seating.")

    if create_demo_rsvp:
        code = generate_random_code()
        members = ["Demo Guest One", "Demo Guest Two"]
        db.collection("rsvps").document(code).set(
            {
                "code": code,
                "partyName": "Demo Test Household",
                "maxGuests": len(members),
                "locked": False,
                "invitedMembers": members,
                "attendingMembers": [],
                "mealChoices": {},
                "dietaryNotes": "",
                "songRequest": "",
                "email": "",
                "message": "",
                "responded": False,
                "updatedAt": firestore.SERVER_TIMESTAMP,
            }
        )
        print(f"Created random ephemeral test RSVP code (not stored in git): {code}")


def parse_args() -> argparse.Namespace:
    load_local_dotenv()
    parser = argparse.ArgumentParser(
        description="Idempotently seed public Firestore collections for chaseandashley.wedding."
    )
    parser.add_argument(
        "--project",
        default=os.getenv("GCP_PROJECT_ID"),
        help="GCP Project ID (defaults to GCP_PROJECT_ID in environment or .env).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview what would be seeded without writing to Firestore.",
    )
    parser.add_argument(
        "--create-demo-rsvp",
        action="store_true",
        help="Generate one random unguessable test RSVP household and print its code locally.",
    )
    parser.add_argument(
        "--gcloud-account",
        default=os.getenv("GCLOUD_ACCOUNT"),
        help="Optional gcloud account email (or 'active') to authenticate without modifying ADC.",
    )
    args = parser.parse_args()
    if not args.project and not args.dry_run:
        sys.exit("Error: specify --project or set GCP_PROJECT_ID in your local .env file.")
    return args


if __name__ == "__main__":
    parsed = parse_args()
    seed(
        project_id=parsed.project or "dry-run",
        dry_run=parsed.dry_run,
        create_demo_rsvp=parsed.create_demo_rsvp,
        gcloud_account=parsed.gcloud_account,
    )
