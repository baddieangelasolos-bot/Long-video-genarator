#!/usr/bin/env python3
"""Picks the web app deployment id to update from the text of `clasp deployments` (stdin).
DEPLOYMENT_ID in the environment wins. Otherwise the one versioned deployment (not @HEAD) is used.
Exit 0 and the id on stdout; exit 3 with a message on stderr when there is none or more than one."""
import os
import re
import sys


def pick(text: str, forced: str = "") -> str:
    forced = (forced or "").strip()
    if forced:
        return forced
    ids = re.findall(r"^\s*-\s+(\S+)\s+@(\d+)", text, flags=re.M)      # '- AKfy... @3 - Web app v3'  (HEAD is '@HEAD')
    if len(ids) == 1:
        return ids[0][0]
    if not ids:
        raise ValueError("no versioned web app deployment found: in Apps Script use Deploy > New deployment > Web app once")
    raise ValueError("several versioned deployments found (" + ", ".join(i for i, _ in ids)
                     + "): add the repository secret DEPLOYMENT_ID with the one the runner uses")


if __name__ == "__main__":
    try:
        print(pick(sys.stdin.read(), os.environ.get("DEPLOYMENT_ID", "")))
    except ValueError as e:
        print(str(e), file=sys.stderr)
        sys.exit(3)
