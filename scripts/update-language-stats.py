#!/usr/bin/env python3
"""Aggregate GitHub language byte counts across all owned repositories."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

OWNER = "muhindovicent"
README = "README.md"
START = "<!-- LANGUAGE-MATRIX:START -->"
END = "<!-- LANGUAGE-MATRIX:END -->"
TOKEN = os.environ.get("GH_STATS_TOKEN")
if not TOKEN:
    raise SystemExit("Missing GH_STATS_TOKEN. Add a fine-grained PAT with Metadata: read access to all owned repositories.")

HEADERS = {
    "Accept": "application/vnd.github+json",
    "Authorization": f"Bearer {TOKEN}",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "muhindovicent-language-matrix",
}

def get_json(url):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)

# type=owner includes repositories owned by the account; visibility=all includes private repos.
repositories = []
page = 1
while True:
    url = f"https://api.github.com/users/{OWNER}/repos?type=owner&visibility=all&per_page=100&page={page}"
    batch = get_json(url)
    if not batch:
        break
    repositories.extend(batch)
    if len(batch) < 100:
        break
    page += 1

totals = {}
successful = []
failed = []
for repo in repositories:
    full_name = repo["full_name"]
    try:
        language_bytes = get_json(f"https://api.github.com/repos/{full_name}/languages")
        for language, count in language_bytes.items():
            totals[language] = totals.get(language, 0) + int(count)
        successful.append(full_name)
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError) as error:
        failed.append((full_name, str(error)))

if not successful:
    raise SystemExit("No repository language data was collected; refusing to publish an empty matrix.")
if failed:
    details = "\n".join(f"- {name}: {error}" for name, error in failed)
    raise SystemExit("Some repositories could not be analyzed; refusing to publish incomplete percentages:\n" + details)

total_bytes = sum(totals.values())
if total_bytes <= 0:
    raise SystemExit("GitHub returned no language bytes across the owned repositories.")

icons = {
    "JavaScript": "js", "TypeScript": "ts", "Python": "py", "Java": "java",
    "HTML": "html", "CSS": "css", "PHP": "php", "Ruby": "ruby",
    "Go": "go", "Rust": "rust", "C": "c", "C++": "cpp", "C#": "cs",
    "Swift": "swift", "Kotlin": "kotlin", "Dart": "dart", "R": "r",
    "Shell": "bash", "Dockerfile": "docker", "SQL": "postgres", "PLpgSQL": "postgres", "Vue": "vue", "Svelte": "svelte",
}
rows = [
    "| Language | Share of code | Distribution |",
    "|:--|--:|:--|",
]
for language, count in sorted(totals.items(), key=lambda item: item[1], reverse=True):
    percentage = count / total_bytes * 100
    icon = icons.get(language)
    label = f'<img src="https://skillicons.dev/icons?i={icon}&theme=dark" width="20" height="20" alt="" /> ' if icon else ""
    bars = "█" * max(1, round(percentage / 5))
    rows.append(f"| {label}{language} | **{percentage:.2f}%** | <code>{bars}</code> |")

matrix = "\n".join([
    f"> Calculated from **{len(successful)} owned repositories** (public and private, including forks), using GitHub's language byte counts. Updated automatically.",
    "",
    *rows,
    "",
    f"<sub>Total analyzed code: {total_bytes:,} bytes. This measures repository code volume, not personal proficiency. Forks are included and can materially influence the distribution.</sub>",
])
with open(README, "r", encoding="utf-8") as file:
    content = file.read()
if START not in content or END not in content:
    raise SystemExit("Language matrix markers are missing from README.md; no file was changed.")
before, remainder = content.split(START, 1)
_, after = remainder.split(END, 1)
updated = before + START + "\n" + matrix + "\n" + END + after
with open(README, "w", encoding="utf-8") as file:
    file.write(updated)
print(f"Updated language matrix from {len(successful)} repositories.")
