#!/usr/bin/env python3
"""Admin & AI-Agent CLI for managing chaseandashley.wedding Firestore data.

Reads GCP_PROJECT_ID from `--project`, environment variables, or a local gitignored `.env` file.
Capabilities:
  - headcount      : Live attendance & entrée summary (human table or --json)
  - list-rsvps     : Filter households by pending / attending / declined / all
  - upsert-party   : Create or update an invited household access code
  - export-caterer : Export attending guests, meals, dietary notes & tables to CSV
  - assign-table   : Assign or move guests across reception tables
  - lock-rsvps     : Lock/unlock RSVPs or toggle seating chart visibility
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
from typing import Any

import firebase_admin
from firebase_admin import credentials, firestore
import google.oauth2.credentials

CODE_REGEX = re.compile(r"^[A-Z0-9-]{4,24}$")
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


def get_db(project_id: str, gcloud_account: str | None = None) -> firestore.Client:
    if not project_id:
        sys.exit("Error: specify --project or set GCP_PROJECT_ID in your local .env file.")
    if not firebase_admin._apps:
        account = gcloud_account or os.getenv("GCLOUD_ACCOUNT")
        if account:
            cmd = [resolve_gcloud_binary(), "auth", "print-access-token"]
            if account != "active":
                cmd.append(f"--account={account}")
            token = subprocess.check_output(cmd, text=True).strip()
            cred: credentials.Base = GcloudTokenCredential(token, project_id)
        else:
            cred = credentials.ApplicationDefault()
        firebase_admin.initialize_app(cred, {"projectId": project_id})
    return firestore.client()


def generate_invite_code(db: firestore.Client) -> str:
    # 7 prefixes * 32^6 (>7.5 billion combinations) prevents brute-force `get` lookups
    for _ in range(20):
        prefix = secrets.choice(CODE_PREFIXES)
        suffix = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
        candidate = f"{prefix}-{suffix}"
        if not db.collection("rsvps").document(candidate).get().exists:
            return candidate
    raise RuntimeError("Unable to generate a unique invite code after 20 attempts.")


def cmd_headcount(args: argparse.Namespace) -> None:
    db = get_db(args.project)
    docs = [snap.to_dict() for snap in db.collection("rsvps").stream()]

    total_parties = len(docs)
    total_invited = sum(len(d.get("invitedMembers", [])) for d in docs)
    responded_parties = sum(1 for d in docs if d.get("responded"))
    pending_parties = total_parties - responded_parties

    attending_guests = 0
    declined_guests = 0
    pending_guests = 0
    meals: Counter[str] = Counter()

    for d in docs:
        invited = d.get("invitedMembers", [])
        attending = d.get("attendingMembers", [])
        meal_map = d.get("mealChoices") or {}
        if d.get("responded"):
            attending_guests += len(attending)
            declined_guests += max(len(invited) - len(attending), 0)
            for member in attending:
                meals[meal_map.get(member, "unspecified")] += 1
        else:
            pending_guests += len(invited)

    report = {
        "households": {
            "total": total_parties,
            "responded": responded_parties,
            "pending": pending_parties,
        },
        "guests": {
            "invited": total_invited,
            "attending": attending_guests,
            "declined": declined_guests,
            "pending": pending_guests,
        },
        "meals": dict(sorted(meals.items())),
    }

    if args.json:
        print(json.dumps(report, indent=2))
        return

    print("=== Wedding Headcount ===")
    print(
        f"Households : {total_parties} total | "
        f"{responded_parties} responded | {pending_parties} pending"
    )
    print(
        f"Guests     : {total_invited} invited | "
        f"{attending_guests} attending | {declined_guests} declined | {pending_guests} pending"
    )
    print("Meals      :")
    if not meals:
        print("  (no confirmed meals yet)")
    else:
        for meal_key, count in sorted(meals.items()):
            print(f"  - {meal_key}: {count}")


def cmd_list_rsvps(args: argparse.Namespace) -> None:
    db = get_db(args.project)
    rows: list[dict[str, Any]] = []

    for snap in db.collection("rsvps").stream():
        d = snap.to_dict()
        responded = bool(d.get("responded"))
        attending = d.get("attendingMembers", [])
        if not responded:
            status = "pending"
        elif len(attending) > 0:
            status = "attending"
        else:
            status = "declined"

        if args.status != "all" and status != args.status:
            continue

        rows.append(
            {
                "code": d.get("code", snap.id),
                "partyName": d.get("partyName", ""),
                "status": status,
                "attendingCount": len(attending),
                "invitedCount": len(d.get("invitedMembers", [])),
                "attendingMembers": attending,
                "invitedMembers": d.get("invitedMembers", []),
                "dietaryNotes": d.get("dietaryNotes", ""),
                "locked": bool(d.get("locked", False)),
            }
        )

    rows.sort(key=lambda r: (r["status"], r["partyName"]))

    if args.json:
        print(json.dumps(rows, indent=2))
        return

    if not rows:
        print(f"No RSVP households matched status='{args.status}'.")
        return

    for r in rows:
        lock_flag = " [LOCKED]" if r["locked"] else ""
        print(
            f"[{r['code']}] {r['partyName']} — {r['status'].upper()} "
            f"({r['attendingCount']}/{r['invitedCount']}){lock_flag}"
        )


def cmd_upsert_party(args: argparse.Namespace) -> None:
    db = get_db(args.project)
    members = [m.strip() for m in args.members.split(",") if m.strip()]
    if not members:
        sys.exit("Error: --members must contain at least one guest name.")

    code = args.code.strip().upper() if args.code else generate_invite_code(db)
    if not CODE_REGEX.match(code):
        sys.exit(
            f"Error: code '{code}' must match ^[A-Z0-9-]{{4,24}}$ (matching firestore.rules)."
        )

    doc_ref = db.collection("rsvps").document(code)
    snap = doc_ref.get()
    existing = snap.to_dict() if snap.exists else {}

    kept_attending = [m for m in existing.get("attendingMembers", []) if m in members]
    existing_meals = existing.get("mealChoices") or {}
    kept_meals = {m: meal for m, meal in existing_meals.items() if m in kept_attending}

    payload = {
        "code": code,
        "partyName": args.party_name.strip(),
        "maxGuests": len(members),
        "locked": bool(existing.get("locked", False)),
        "invitedMembers": members,
        "attendingMembers": kept_attending,
        "mealChoices": kept_meals,
        "dietaryNotes": existing.get("dietaryNotes", ""),
        "songRequest": existing.get("songRequest", ""),
        "email": existing.get("email", ""),
        "message": existing.get("message", ""),
        "responded": bool(existing.get("responded", False)),
        "updatedAt": firestore.SERVER_TIMESTAMP,
    }
    doc_ref.set(payload)
    action = "Updated" if snap.exists else "Created"
    print(f"{action} RSVP household [{code}] '{payload['partyName']}' ({len(members)} guests).")


def cmd_export_caterer(args: argparse.Namespace) -> None:
    db = get_db(args.project)

    seat_lookup: dict[str, tuple[str, str]] = {}
    for snap in db.collection("seating").stream():
        t = snap.to_dict()
        t_num = str(t.get("tableNumber", ""))
        t_name = str(t.get("tableName", ""))
        for guest in t.get("guests", []):
            g_name = str(guest.get("name", "")).strip()
            if g_name:
                seat_lookup[g_name.lower()] = (t_num, t_name)

    export_rows: list[dict[str, str]] = []
    unassigned: list[str] = []

    for snap in db.collection("rsvps").stream():
        d = snap.to_dict()
        if not d.get("responded"):
            continue
        meals = d.get("mealChoices") or {}
        for guest_name in d.get("attendingMembers", []):
            t_num, t_name = seat_lookup.get(guest_name.strip().lower(), ("", "UNASSIGNED"))
            if not t_num:
                unassigned.append(guest_name)
            export_rows.append(
                {
                    "table_number": t_num,
                    "table_name": t_name,
                    "guest_name": guest_name,
                    "party_name": d.get("partyName", ""),
                    "code": d.get("code", snap.id),
                    "meal_choice": meals.get(guest_name, "unspecified"),
                    "dietary_notes": d.get("dietaryNotes", ""),
                    "email": d.get("email", ""),
                }
            )

    export_rows.sort(
        key=lambda r: (
            int(r["table_number"]) if r["table_number"].isdigit() else 999,
            r["guest_name"],
        )
    )

    fieldnames = [
        "table_number",
        "table_name",
        "guest_name",
        "party_name",
        "code",
        "meal_choice",
        "dietary_notes",
        "email",
    ]

    if args.output == "-":
        writer = csv.DictWriter(sys.stdout, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(export_rows)
    else:
        out_path = Path(args.output)
        with out_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(export_rows)
        print(f"Wrote {len(export_rows)} attending guests to {out_path}")
        if unassigned:
            print(
                f"Notice: {len(unassigned)} attending guest(s) have no table assignment yet: "
                f"{', '.join(unassigned)}"
            )


def cmd_assign_table(args: argparse.Namespace) -> None:
    db = get_db(args.project)
    table_num = args.table
    doc_id = f"table-{table_num:02d}"
    target_ref = db.collection("seating").document(doc_id)
    target_snap = target_ref.get()
    table_data = (
        target_snap.to_dict()
        if target_snap.exists
        else {
            "tableNumber": table_num,
            "tableName": args.name or f"Table {table_num}",
            "capacity": args.capacity or 8,
            "guests": [],
        }
    )

    if args.name:
        table_data["tableName"] = args.name
    if args.capacity:
        table_data["capacity"] = args.capacity

    to_add = [g.strip() for g in (args.add or "").split(",") if g.strip()]
    to_remove = {g.strip().lower() for g in (args.remove or "").split(",") if g.strip()}

    if to_add:
        add_lower = {g.lower() for g in to_add}
        for other_snap in db.collection("seating").stream():
            if other_snap.id == doc_id:
                continue
            other_data = other_snap.to_dict()
            filtered = [
                g
                for g in other_data.get("guests", [])
                if str(g.get("name", "")).strip().lower() not in add_lower
            ]
            if len(filtered) != len(other_data.get("guests", [])):
                other_snap.reference.update({"guests": filtered})
                print(f"Moved matching guest(s) out of {other_snap.id}.")

    current_guests: list[dict[str, Any]] = [
        g
        for g in table_data.get("guests", [])
        if str(g.get("name", "")).strip().lower() not in to_remove
    ]
    existing_names_lower = {str(g.get("name", "")).strip().lower() for g in current_guests}

    for guest_name in to_add:
        if guest_name.lower() not in existing_names_lower:
            current_guests.append({"name": guest_name})
            existing_names_lower.add(guest_name.lower())

    table_data["guests"] = current_guests
    target_ref.set(table_data)

    cap = int(table_data.get("capacity", 8))
    seated = len(current_guests)
    warning = f" (WARNING: exceeds capacity {cap}!)" if seated > cap else ""
    print(
        f"Updated {doc_id} ('{table_data['tableName']}'): "
        f"{seated}/{cap} seats filled{warning}."
    )


def cmd_lock_rsvps(args: argparse.Namespace) -> None:
    db = get_db(args.project)

    if args.seating is not None:
        published = args.seating == "show"
        db.collection("config").document("site").set(
            {"seatingPublished": published}, merge=True
        )
        print(f"Updated config/site seatingPublished={published}.")

    if args.state is None:
        return

    locked_val = args.state == "lock"
    if args.code:
        code = args.code.strip().upper()
        ref = db.collection("rsvps").document(code)
        if not ref.get().exists:
            sys.exit(f"Error: RSVP code '{code}' does not exist.")
        ref.update({"locked": locked_val})
        print(f"Set locked={locked_val} on rsvps/{code}.")
        return

    batch = db.batch()
    count = 0
    for snap in db.collection("rsvps").stream():
        batch.update(snap.reference, {"locked": locked_val})
        count += 1
        if count % 400 == 0:
            batch.commit()
            batch = db.batch()
    if count % 400 != 0:
        batch.commit()
    print(f"Set locked={locked_val} across {count} RSVP household(s).")


def build_parser() -> argparse.ArgumentParser:
    load_local_dotenv()
    parser = argparse.ArgumentParser(
        description="Admin & Agent CLI for chaseandashley.wedding Firestore operations."
    )
    parser.add_argument(
        "--project",
        default=os.getenv("GCP_PROJECT_ID"),
        help="GCP Project ID (defaults to GCP_PROJECT_ID in environment or .env).",
    )
    parser.add_argument(
        "--gcloud-account",
        default=os.getenv("GCLOUD_ACCOUNT"),
        help="Optional gcloud account email (or 'active') to authenticate without modifying ADC.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_head = sub.add_parser("headcount", help="Display guest headcount and meal breakdown.")
    p_head.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    p_head.set_defaults(func=cmd_headcount)

    p_list = sub.add_parser("list-rsvps", help="List RSVP households by status.")
    p_list.add_argument(
        "--status",
        choices=["all", "pending", "attending", "declined"],
        default="all",
    )
    p_list.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    p_list.set_defaults(func=cmd_list_rsvps)

    p_upsert = sub.add_parser("upsert-party", help="Create or update an invited household.")
    p_upsert.add_argument("--code", help="Optional invite code (auto-generated if omitted).")
    p_upsert.add_argument("--party-name", required=True, help="Display name of household.")
    p_upsert.add_argument(
        "--members",
        required=True,
        help="Comma-separated full names of invited party members.",
    )
    p_upsert.set_defaults(func=cmd_upsert_party)

    p_csv = sub.add_parser("export-caterer", help="Export attending guests & meals to CSV.")
    p_csv.add_argument(
        "--output",
        default="caterer-headcount.csv",
        help="Output CSV path, or '-' for stdout (default: caterer-headcount.csv).",
    )
    p_csv.set_defaults(func=cmd_export_caterer)

    p_table = sub.add_parser("assign-table", help="Assign or move guests at a reception table.")
    p_table.add_argument("--table", type=int, required=True, help="Table number (e.g. 2).")
    p_table.add_argument("--name", help="Optional table display name (e.g. 'Maroon Bells').")
    p_table.add_argument("--capacity", type=int, help="Table seat capacity (default: 8).")
    p_table.add_argument("--add", help="Comma-separated guest names to seat at this table.")
    p_table.add_argument("--remove", help="Comma-separated guest names to remove from table.")
    p_table.set_defaults(func=cmd_assign_table)

    p_lock = sub.add_parser(
        "lock-rsvps",
        help="Lock/unlock RSVP submissions or show/hide public seating chart.",
    )
    p_lock.add_argument("--state", choices=["lock", "unlock"], help="Lock or unlock RSVPs.")
    p_lock.add_argument("--code", help="Scope lock/unlock to a single household code.")
    p_lock.add_argument(
        "--seating",
        choices=["show", "hide"],
        help="Publish or hide the public seating chart.",
    )
    p_lock.set_defaults(func=cmd_lock_rsvps)

    return parser


if __name__ == "__main__":
    cli_parser = build_parser()
    parsed = cli_parser.parse_args()
    if parsed.gcloud_account:
        os.environ["GCLOUD_ACCOUNT"] = parsed.gcloud_account
    parsed.func(parsed)
