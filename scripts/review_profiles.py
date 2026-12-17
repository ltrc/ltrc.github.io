#!/usr/bin/env python3
"""Review completed OpnForm profile submissions on ltrc-ops."""
import argparse
import difflib
import hashlib
import subprocess
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from urllib.parse import urlsplit

import requests
import yaml

ROSTER = "https://raw.githubusercontent.com/ltrc/ltrc.github.io/main/content/people.yaml"
DATABASE = Path("/var/lib/opnform-poller/profile-reviews.db")
FIELDS = {
    "programme": "b5f51c1a-408a-4b43-80a8-036ef71880af",
    "private_email": "163d14ff-aef3-4c1a-acb5-6c40bb4f62d9",
    "action": "99c80fd0-777b-4806-bd98-374b1bc38048",
    "name": "655ef08a-85a5-42fa-b8c2-6d83ec262900",
    "type": "5e388378-d5dc-4444-b09b-ecb5e830b43f",
    "role": "490fc053-7b7e-4109-a99c-f4df5309cfff",
    "current": "a407d96e-26c1-4304-b07f-a28cdaedb2b9",
    "notes": "bc60c2a3-3ca9-48b7-86cb-004991892786",
    "graduation_year": "831b32c5-04a1-46b0-ae52-7eb951b93e83",
    "qualification": "df69fc2c-5fce-427e-bdbc-391167acc4b4",
    "area": "b68411f0-1316-46a6-b899-c07caad575ba",
    "labs": "32fd5ded-f96d-4958-9cfc-139ced83d29f",
    "page": "bd08ffc8-c224-4c5b-a518-489e989517d3",
    "email": "3ce1ecc2-3c4d-4495-b4ff-e55a9b9d9670",
}
CATEGORIES = {"PhD student": "phd", "MS student": "ms", "BTech student": "btech", "Alumni": "alumni"}
LABS = {"MT-NLP Lab", "Speech Processing Lab", "IREL", "Anusaaraka Lab"}
OPTIONAL = ("graduation_year", "qualification", "area", "labs", "page", "email")


def submissions():
    url = os.environ["OPNFORM_API_BASE"].rstrip("/") + "/open/forms/4/submissions"
    headers = {"Authorization": "Bearer " + os.environ["OPNFORM_API_TOKEN"], "Accept": "application/json"}
    page = 1
    while True:
        response = requests.get(url, headers=headers, params={"page": page}, timeout=30)
        response.raise_for_status()
        payload = response.json()
        for item in payload["data"]:
            data = item["data"]
            if data.get("status") == "completed":
                profile = {key: data.get(field) for key, field in FIELDS.items()}
                # The original free-text role also holds custom answers for Others.
                programme = profile.pop("programme")
                if programme and programme != "Others":
                    profile["role"] = programme
                yield str(item["id"]), profile
        if not payload.get("links", {}).get("next"):
            return
        page += 1


def normalize(value):
    return " ".join(value.casefold().split())


def proposed_member(members, data, target, remove):
    name = (data["name"] or "").strip()
    role = (data["role"] or "").strip()
    category = CATEGORIES.get(data["type"])
    if not name or not role or not category:
        raise ValueError("Check the name, role and category.")
    action = data["action"]
    index = None
    member = {}
    if action == "Add a profile":
        if target or remove:
            raise ValueError("A new listing cannot have a target or removals.")
    elif action in ("Update a profile", "Move my student profile to Alumni"):
        lookup = target or data.get("current") or name
        matches = [i for i, row in enumerate(members)
                   if row.get("type") in CATEGORIES.values()
                   and (normalize(row["name"]) == normalize(lookup)
                        or row.get("page") == lookup.strip())]
        if len(matches) != 1:
            raise ValueError("Need one match. Use --target with the exact listing name or webpage.")
        index = matches[0]
        member = members[index].copy()
        if action.startswith("Move") and (category != "alumni" or member["type"] == "alumni"):
            raise ValueError("A move requires a current student and Alumni as the destination.")
    else:
        raise ValueError("Unknown request type.")
    member.update(name=name, role=role, type=category)
    for key in OPTIONAL:
        value = data.get(key)
        if isinstance(value, str):
            value = value.strip()
        if key in remove:
            member.pop(key, None)
        elif value not in (None, "", []):
            if key == "graduation_year":
                if not re.fullmatch(r"[1-9][0-9]{3}", str(value)):
                    raise ValueError("Expected a four-digit graduation year.")
                value = int(value)
            elif key == "labs":
                if not isinstance(value, list) or set(value) - LABS:
                    raise ValueError("Unknown lab affiliation.")
            elif not isinstance(value, str):
                raise ValueError(f"Invalid {key}.")
            elif key == "page":
                url = urlsplit(value)
                if url.scheme not in ("https", "http") or not url.hostname:
                    raise ValueError("Expected an HTTP or HTTPS webpage.")
            elif key == "email" and not re.fullmatch(r"[^@\s]+@[^@\s]+", value):
                raise ValueError("Invalid public email.")
            member[key] = value
    for i, row in enumerate(members):
        if i == index:
            continue
        same_name = normalize(row["name"]) == normalize(name)
        if category == "alumni" and row.get("type") == "faculty" and same_name:
            continue
        if same_name or (
            member.get("email") and normalize(row.get("email", "")) == normalize(member["email"])
        ):
            raise ValueError("Another listing has this name or email. Resolve the duplicate manually.")
    return index, member


def make_patch(source, data, target=None, remove=()):
    document = yaml.safe_load(source)
    members = document["members"]
    index, member = proposed_member(members, data, target, remove)
    lines = source.splitlines(keepends=True)
    root = yaml.compose(source)
    nodes = next(value.value for key, value in root.value if key.value == "members")
    if index is None:
        last = max(i for i, row in enumerate(members) if row.get("type") == member["type"])
        start = end = nodes[last].value[-1][1].end_mark.line + 1
        members.insert(last + 1, member)
    else:
        if member == members[index]:
            raise ValueError("The listing already matches the requested details.")
        start = nodes[index].start_mark.line
        end = nodes[index].value[-1][1].end_mark.line + 1
        members[index] = member
    replacement = []
    for key, value in member.items():
        prefix = "  - " if not replacement else "    "
        replacement.append(f"{prefix}{key}: {json.dumps(value, ensure_ascii=False)}\n")
    if start == end:
        replacement.insert(0, "\n")
    lines[start:end] = replacement
    if yaml.safe_load("".join(lines)) != document:
        raise ValueError("Unexpected YAML layout. Review this request manually.")
    return "".join(difflib.unified_diff(source.splitlines(True), lines,
                   "a/content/people.yaml", "b/content/people.yaml"))


def publish(db, number, patch, base):
    request = json.dumps({"id": number, "patch": patch, "base": base})
    result = subprocess.run([
        "ssh", "-T", "-i", "/etc/ltrc-profiles/publisher",
        "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes",
        "-o", "UserKnownHostsFile=/etc/ltrc-profiles/known_hosts",
        "-o", "StrictHostKeyChecking=yes", "-o", "ConnectTimeout=15",
        "dan@ltrc.iiit.ac.in",
    ], input=request, text=True)
    if result.returncode == 42:
        with db:
            db.execute("DELETE FROM decisions WHERE id=? AND status='approved' AND patch=?",
                       (number, patch))
        raise ValueError("Approval expired because the roster changed. Run show again.")
    if result.returncode:
        raise ValueError(f"Publication incomplete. Retry with sudo ltrc-profiles retry {number}")
    with db:
        db.execute("UPDATE decisions SET status='published' WHERE id=? AND status='approved' AND patch=?",
                   (number, patch))
    print(f"Published request {number}.")


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("list")
    for action in ("show", "approve", "reject", "export", "retry"):
        command = commands.add_parser(action)
        command.add_argument("id", type=str)
        if action in ("show", "approve"):
            command.add_argument("--target")
            command.add_argument("--remove", choices=OPTIONAL, action="append", default=[])
    args = parser.parse_args()
    os.umask(0o077)
    db = sqlite3.connect(DATABASE)
    db.execute("""CREATE TABLE IF NOT EXISTS decisions (
        id TEXT PRIMARY KEY, status TEXT, reviewer TEXT, reviewed_at TEXT DEFAULT CURRENT_TIMESTAMP,
        patch TEXT)""")
    if "base" not in {row[1] for row in db.execute("PRAGMA table_info(decisions)")}:
        db.execute("ALTER TABLE decisions ADD COLUMN base TEXT")
    if args.action == "list":
        for number, data in submissions():
            decision = db.execute("SELECT status FROM decisions WHERE id=?", (number,)).fetchone()
            status = decision[0] if decision else "pending"
            print(number, status, repr(data["action"]), repr(data["name"]))
        return
    row = db.execute("SELECT status, patch, base FROM decisions WHERE id=?", (args.id,)).fetchone()
    if args.action == "retry":
        if not row or row[0] != "approved" or not row[2]:
            raise ValueError("No incomplete publication for this request.")
        publish(db, args.id, row[1], row[2])
        return
    if args.action == "export":
        if not row or row[0] not in ("approved", "published"):
            raise ValueError("Only approved requests can be exported.")
        sys.stdout.write(row[1])
        return
    if row:
        raise ValueError(f"Already {row[0]}.")
    data = next((item for number, item in submissions() if number == args.id), None)
    if not data:
        raise ValueError("Completed submission not found.")
    private_email = data.pop("private_email", None)
    if args.action == "show":
        print(f"Private follow-up email: {private_email!r}" if private_email else "Private follow-up email: missing")
    for key, value in data.items():
        if value:
            print(f"{key}: {value!r}")
    base = None
    patch = None
    status = "rejected"
    if args.action != "reject":
        response = requests.get(ROSTER, timeout=20)
        response.raise_for_status()
        base = hashlib.sha256(response.content).hexdigest()
        patch = make_patch(response.content.decode(), data, args.target, args.remove)
        print(patch)
        if args.action == "show":
            return
        status = "approved"
    if input(f"Type {args.action} {args.id} to confirm: ") != f"{args.action} {args.id}":
        raise ValueError("Cancelled.")
    with db:
        db.execute("INSERT INTO decisions(id,status,reviewer,patch,base) VALUES (?,?,?,?,?)",
                   (args.id, status, os.environ.get("SUDO_USER", "root"), patch, base))
    print(f"Request {args.id} {status}.", flush=True)
    if status == "approved":
        publish(db, args.id, patch, base)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, requests.RequestException, sqlite3.Error, yaml.YAMLError) as error:
        sys.exit(str(error))
