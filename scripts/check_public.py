#!/usr/bin/env python3
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT_SUFFIXES = {".md", ".py", ".sh", ".csv", ".json", ".yml", ".yaml", ".patch", ".svg"}
IP_RE = re.compile(r"(?:[0-9]{1,3}\.){3}[0-9]{1,3}")
LINK_RE = re.compile(r"!?\[[^]]*\]\(([^)]+)\)")
SECRET_PATTERNS = {
    "private key": re.compile(r"BEGIN [A-Z ]*PRIVATE KEY"),
    "GitHub token": re.compile(r"(?:gho_[A-Za-z0-9_]{10,}|github_pat_[A-Za-z0-9_]+)"),
    "Hugging Face token": re.compile(r"hf_[A-Za-z0-9]{30,}"),
    "AWS access key": re.compile(r"AKIA[0-9A-Z]{16}"),
    "password assignment": re.compile(r"(?i)(?:password|passwd)\s*[:=]\s*[^\s`]+"),
    "local user path": re.compile(r"/Users/[A-Za-z0-9._-]+"),
    "session history": re.compile(r"(?:wire\.jsonl|session_[0-9a-f-]{36})"),
}
ALLOWED_IPS = {"127.0.0.1", "0.0.0.0"}


def files():
    output = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT, text=True)
    result = [ROOT / line for line in output.splitlines() if line]
    assert result
    for path in result:
        assert ".git" not in path.parts
        assert path.stat().st_size <= 1_000_000, f"Oversized public file: {path}"
        assert path.name not in {"auth.json", "credentials.json", "id_rsa", "id_ed25519"}
        assert path.suffix not in {".gguf", ".pem", ".key", ".log", ".bin"}
    return result


def check_text(path):
    text = path.read_text(encoding="utf-8")
    if path.suffix != ".patch":
        for line_number, line in enumerate(text.splitlines(), 1):
            assert line == line.rstrip(" \t"), f"Trailing whitespace in {path.relative_to(ROOT)}:{line_number}"
    for label, pattern in SECRET_PATTERNS.items():
        match = pattern.search(text)
        assert not match, f"{label} pattern in {path.relative_to(ROOT)}"
    ips = set(IP_RE.findall(text))
    assert ips <= ALLOWED_IPS, f"Unexpected IP addresses in {path.relative_to(ROOT)}: {sorted(ips)}"
    return text


def check_markdown(path, text):
    assert text.count("```") % 2 == 0, f"Unclosed code fence: {path.relative_to(ROOT)}"
    assert not re.search(r"[А-Яа-яЁё]", text), f"Non-English prose remains in {path.relative_to(ROOT)}"
    for link in LINK_RE.findall(text):
        link = link.strip().split("#")[0]
        if not link or re.match(r"(?:https?://|mailto:)", link):
            continue
        target = (path.parent / link).resolve()
        assert target.exists(), f"Broken link in {path.relative_to(ROOT)}: {link}"
        assert ROOT in target.parents or target == ROOT, f"Link leaves repository: {link}"


def main():
    count = 0
    for path in files():
        if path.suffix in TEXT_SUFFIXES or path.name in {".gitignore", "LICENSE"}:
            text = check_text(path)
            if path.suffix == ".md":
                check_markdown(path, text)
            count += 1
    print(f"Public-content check passed: {count} text files, links, English docs, IP and secret scan")


if __name__ == "__main__":
    main()
