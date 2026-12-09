#!/usr/bin/env python3
"""Adds fork-only commits to the release created by the shared build workflow."""

import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


START = "<!-- glyphfix-fork-changes:start -->"
END = "<!-- glyphfix-fork-changes:end -->"
FULL_CHANGELOG = re.compile(r"(?im)^(?:\*\*|#{1,6}\s*)?Full Changelog\b.*$")


def command(*args):
    """Runs a command without a shell and returns its UTF-8 output."""
    return subprocess.run(args, check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


def previous_fork_tag(tag):
    """Finds the preceding reachable glyphfix tag along the fork's main history."""
    result = subprocess.run(
        ["git", "describe", "--tags", "--first-parent", "--match", "*fork-glyphfix*", "--abbrev=0", f"{tag}^"],
        capture_output=True, text=True, encoding="utf-8",
    )
    return result.stdout.strip() if result.returncode == 0 else None


def fork_commits(tag, upstream, previous):
    """Excludes official upstream ancestry, earlier releases, and merge-only entries."""
    args = ["git", "log", "--reverse", "--no-merges", "--format=%H%x09%s", tag, f"^{upstream}"]
    if previous:
        args.append(f"^{previous}")
    return [line.split("\t", 1) for line in command(*args).splitlines() if line]


def release_body(body, commits, repo, tag, previous):
    """Replaces our generated section and inserts it immediately before Full Changelog."""
    body = re.sub(re.escape(START) + r".*?" + re.escape(END) + r"\s*", "", body, flags=re.DOTALL)
    entries = []
    for sha, subject in commits:
        subject = re.sub(r"([\\`*_{}\[\]<>])", r"\\\1", subject)
        entries.append(f"- {subject} ([{sha[:7]}](https://github.com/{repo}/commit/{sha}))")
    if not entries:
        entries.append("- No fork-specific commits since the previous release.")
    section = f"{START}\n## Fork changes\n\n" + "\n".join(entries) + f"\n{END}\n\n"
    match = FULL_CHANGELOG.search(body)
    if not match:
        url = f"https://github.com/{repo}/compare/{previous}...{tag}" if previous else f"https://github.com/{repo}/commits/{tag}"
        body = body.rstrip() + f"\n\n**Full Changelog**: {url}\n"
        match = FULL_CHANGELOG.search(body)
    return body[:match.start()].rstrip() + "\n\n" + section + body[match.start():]


def main():
    """Reads the published release and updates only its body, preserving all assets."""
    repo, tag = os.environ["REPO"], os.environ["TAG"]
    match = re.fullmatch(r"(\d+\.\d+\.\d+)fork-glyphfix\d+", tag)
    if not match:
        raise ValueError(f"Unexpected glyphfix release tag: {tag}")
    command("git", "fetch", "--no-tags", "https://github.com/GTNewHorizons/Angelica.git", f"refs/tags/{match[1]}")
    upstream = command("git", "rev-parse", "FETCH_HEAD^{commit}")
    command("git", "merge-base", "--is-ancestor", upstream, tag)
    previous = previous_fork_tag(tag)
    commits = fork_commits(tag, upstream, previous)
    release = json.loads(command("gh", "release", "view", tag, "--repo", repo, "--json", "body"))
    body = release_body(release["body"] or "", commits, repo, tag, previous)
    with tempfile.TemporaryDirectory() as directory:
        notes = Path(directory) / "release-notes.md"
        notes.write_text(body, encoding="utf-8")
        command("gh", "release", "edit", tag, "--repo", repo, "--notes-file", str(notes))
    print(f"Added {len(commits)} fork commits to {tag}; previous fork tag: {previous or '(none)'}")


if __name__ == "__main__":
    main()
