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
    "weddingDateDisplay": "Tuesday, September 14, 2027",
    "weddingDateIso": "2027-09-14T16:00:00-06:00",
    "locationDisplay": "Estes Park, Colorado",
    "venueName": "Black Canyon Inn",
    "venueAddress": "800 MacGregor Ave, Estes Park, CO 80517",
    "venueUrl": "https://blackcanyoninn.com/",
    "rsvpDeadlineDisplay": "August 1, 2027",
    "seatingPublished": False,
}

EVENTS: dict[str, dict[str, Any]] = {
    "welcome-drinks": {
        "order": 1,
        "day": "Monday, September 13, 2027",
        "title": "Welcome Drinks in Estes Park",
        "time": "6:30 PM – 9:00 PM",
        "venue": "Estes Park, CO",
        "description": "Arriving Monday evening? Join us for casual welcome drinks and light bites as everyone settles into the mountains.",
        "attire": "Mountain Smart Casual",
    },
    "ceremony-reception": {
        "order": 2,
        "day": "Tuesday, September 14, 2027",
        "title": "Ceremony, Cocktails & Reception",
        "time": "4:00 PM – 10:00 PM",
        "venue": "Black Canyon Inn • 800 MacGregor Ave, Estes Park, CO",
        "description": "Outdoor mountain ceremony overlooking Lumpy Ridge and MacGregor Ranch, followed by sunset cocktails, dinner, and dancing on-site at Black Canyon Inn.",
        "attire": "Mountain Cocktail Attire",
    },
    "farewell-brunch": {
        "order": 3,
        "day": "Wednesday, September 15, 2027",
        "title": "Farewell Coffee & Morning Send-Off",
        "time": "9:30 AM – 11:30 AM",
        "venue": "Black Canyon Inn",
        "description": "Stop by for fresh espresso and warm pastries before exploring Rocky Mountain National Park or heading back down the canyon.",
        "attire": "Travel / Hiking Casual",
    },
}

TRAVEL: dict[str, dict[str, Any]] = {
    "onsite-stay": {
        "order": 1,
        "title": "Stay On-Site: Black Canyon Inn",
        "description": "Our ceremony and reception take place at Black Canyon Inn (800 MacGregor Ave, Estes Park, CO 80517). Guests can stay right on the property in luxury suites or 1-, 2-, and 3-bedroom condos featuring full kitchens, gas fireplaces, and private mountain-view balconies (reservations: 970-586-8113).",
        "linkLabel": "Black Canyon Inn Website & Lodging",
        "linkUrl": "https://blackcanyoninn.com/",
    },
    "directions-parking": {
        "order": 2,
        "title": "Venue Address & Driving Directions",
        "description": "Black Canyon Inn sits on a secluded granite hillside at 800 MacGregor Ave, Estes Park, CO 80517 — less than a mile north of downtown Estes Park and minutes from Rocky Mountain National Park. Complimentary on-site parking is available.",
        "linkLabel": "Open 800 MacGregor Ave in Google Maps",
        "linkUrl": "https://maps.google.com/?q=Black+Canyon+Inn,+800+MacGregor+Ave,+Estes+Park,+CO+80517",
    },
    "flights-shuttle": {
        "order": 3,
        "title": "Flying Into Denver (DEN) & Shuttles",
        "description": "Denver International Airport (DEN) is roughly 75 miles (1 hr 30 min – 1 hr 45 min) southeast of Estes Park via US-36 W through Boulder and Lyons. Rental cars are available at DEN, and Estes Park Shuttle runs daily door-to-door service straight to Black Canyon Inn.",
        "linkLabel": "Estes Park Airport Shuttle",
        "linkUrl": "https://www.estesparkshuttle.com/",
    },
    "nearby-lodging": {
        "order": 4,
        "title": "Additional Estes Park Lodging",
        "description": "Prefer a hotel or riverfront cabin in town? Downtown Estes Park is a 3-minute drive (or 15-minute walk) from Black Canyon Inn, with plenty of boutique hotels, lodges, and vacation rentals nearby.",
        "linkLabel": "Explore Estes Park Places to Stay",
        "linkUrl": "https://www.visitestespark.com/places-to-stay/",
    },
}

FAQS: dict[str, dict[str, Any]] = {
    "venue-location": {
        "order": 1,
        "question": "Where are the ceremony and reception located?",
        "answer": "Both the ceremony and reception are on-site at Black Canyon Inn, 800 MacGregor Ave, Estes Park, CO 80517 — no driving between venues required!",
    },
    "weather": {
        "order": 2,
        "question": "What is the weather like in Estes Park in mid-September?",
        "answer": "Mid-September is peak golden-aspen and elk-bugling season in Estes Park! Expect sunny 68–72°F afternoons and crisp 40–45°F mountain evenings. Bring a warm layer for sunset.",
    },
    "altitude": {
        "order": 3,
        "question": "How high is the elevation at Black Canyon Inn?",
        "answer": "Estes Park sits at 7,522 feet above sea level. Start drinking extra water the day before you travel, wear sunscreen during the day, and take it easy on your first mountain cocktail!",
    },
    "plus-ones": {
        "order": 4,
        "question": "Can I bring a plus-one or children?",
        "answer": "Because our celebration is an intimate ~60-guest gathering, every invited guest in your household appears by name when you enter your RSVP access code.",
    },
    "rmnp": {
        "order": 5,
        "question": "How close is Rocky Mountain National Park?",
        "answer": "Black Canyon Inn is under 10 minutes from both the Fall River and Beaver Meadows entrances to Rocky Mountain National Park. Note that September typically uses RMNP's Timed Entry Permit system if you plan to hike Bear Lake Road or drive Trail Ridge Road.",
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

    synced_collections = (
        ("events", EVENTS),
        ("travel", TRAVEL),
        ("faqs", FAQS),
    )
    for coll_name, desired_docs in synced_collections:
        coll_ref = db.collection(coll_name)
        for existing_snap in coll_ref.stream():
            if existing_snap.id not in desired_docs:
                batch.delete(existing_snap.reference)
        for doc_id, payload in desired_docs.items():
            batch.set(coll_ref.document(doc_id), payload)

    for doc_id, payload in INITIAL_SEATING.items():
        batch.set(db.collection("seating").document(doc_id), payload, merge=True)

    batch.commit()
    print("Seeded and reconciled public collections: config, events, travel, faqs, seating.")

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
