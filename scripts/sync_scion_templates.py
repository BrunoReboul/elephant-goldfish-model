# Copyright 2026 Google LLC.
# SPDX-License-Identifier: Apache-2.0

"""Deterministic Scion template compiler, lead manifests, and mirrored resource synchronizer."""

from collections import OrderedDict
from dataclasses import dataclass
import json
from pathlib import Path
import re
import yaml

PINNED_COMMIT_SHA = "c25db1d645b2e694f74c538cb07e48141ae43e26"
GITHUB_REPO = "BrunoReboul/elephant-goldfish-model"
MAX_FILE_BYTES = 4 * 1024 * 1024

GOLDFISH_WORKERS = OrderedDict([
    ("egm-codebase-details", "agents/codebase_details.md"),
    ("egm-comprehension", "agents/comprehension.md"),
    ("egm-design", "agents/design_critic.md"),
    ("egm-implementation-readiness", "agents/implementation_readiness.md"),
    ("egm-inventive-catalyst", "agents/inventive_catalyst.md"),
    ("egm-structural", "agents/structural.md"),
    ("egm-style", "agents/style.md"),
    ("egm-zoom-out", "agents/zoom_out.md"),
])

LEAD_TEMPLATES = OrderedDict([
    (
        "egm-brainstorm",
        (
            "Interactive multi-lens ideation and brainstorming lead template dispatching seven isolated Goldfish workers across Scion harnesses.",
            ("adapters/scion/skills/egm-scion-runtime", "skills/egm-brainstorm"),
        ),
    ),
    (
        "egm-draft",
        (
            "EGM drafting lead template with iterative drafting workflow and Step 6.3 in-container egm-review auto-launch.",
            (
                "adapters/scion/skills/egm-scion-runtime",
                "skills/egm-draft",
                "skills/egm-review",
                "skills/egm-review-loop",
                "skills/egm-resolve",
            ),
        ),
    ),
    (
        "egm-review",
        (
            "Standalone EGM Goldfish review and secondary EGM operations lead template.",
            (
                "adapters/scion/skills/egm-scion-runtime",
                "skills/egm-review",
                "skills/egm-review-loop",
                "skills/egm-resolve",
                "skills/egm",
                "skills/egm-bootstrap",
                "skills/egm-drift-report",
                "skills/egm-lite",
            ),
        ),
    ),
])

WORKER_WRAPPER = """# Scion Goldfish Worker Wrapper

You are running inside an isolated Scion container as a stateless EGM Goldfish reviewer.

- **Brief input**: Read your complete review instructions and target paths from `<store>/<program>/briefs/<agent>.md` (path provided in your start task). Any standards, rubrics, or document paths supplied in your brief supersede repo-relative `resources/` paths mentioned in the canonical persona body below.
- **Read-only repository intent**: Treat the repository, workspace, git state, and `openspec/` as strictly read-only. Never edit, create, or delete repository files, never run mutating shell or git write commands (`rm`, `mv`, `cp`, `git commit`, or output redirection to repo files), and never write to ephemeral temp locations.
- **Single-writer inbox output**: Write your complete review report exclusively to `<store>/<program>/inbox/<agent>.md`. This single-writer inbox report is your only permitted file write and supersedes the canonical persona's "no tools to write files" phrasing solely for that inbox path.
- **Completion handoff**: After writing `<store>/<program>/inbox/<agent>.md`, send only a concise readiness notification (not the full report) to `@<lead>` referencing the inbox path and end your turn cleanly.
- **Failure handling**: If `<store>/<program>/briefs/<agent>.md` is missing or unreadable, or if `<store>/<program>/inbox/<agent>.md` cannot be written, halt immediately without editing any repository file, notify `@<lead>` with the exact failing path, and end your turn cleanly."""


def _validate_sha(sha: str) -> str:
  if not isinstance(sha, str) or not sha.isascii() or not bool(re.fullmatch(r"[0-9a-f]{40}", sha)):
    raise ValueError(f"Invalid commit SHA: {sha!r}")
  return sha


def _validate_repo(repo: str) -> str:
  if not isinstance(repo, str) or not repo.isascii() or not bool(re.fullmatch(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+", repo)):
    raise ValueError(f"Invalid repository string: {repo!r}")
  return repo


def _assert_safe_path(root: Path, path: Path) -> None:
  resolved_root = root.resolve()
  resolved_path = path.resolve()
  if not resolved_path.is_relative_to(resolved_root):
    raise ValueError(f"Path outside root: {path}")
  curr = path
  while True:
    if curr.is_symlink():
      raise ValueError(f"Symlink detected in path: {curr}")
    if curr == resolved_root or curr.parent == curr:
      break
    curr = curr.parent


def _parse_canonical_agent(path: Path) -> tuple[str, str]:
  content = path.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")
  lines = content.splitlines()
  if not lines or lines[0].strip() != "---":
    raise ValueError(f"{path} must start with YAML frontmatter")
  end_idx = None
  for idx, line in enumerate(lines[1:], start=1):
    if line.strip() == "---":
      end_idx = idx
      break
  if end_idx is None:
    raise ValueError(f"{path} frontmatter must be closed with ---")
  fm = yaml.safe_load("\n".join(lines[1:end_idx]))
  if not isinstance(fm, dict):
    raise ValueError(f"{path} frontmatter must be a mapping")
  description = fm.get("description")
  if not isinstance(description, str) or not description.strip():
    raise ValueError(f"{path} frontmatter missing non-empty description")
  body = "\n".join(lines[end_idx + 1:]).strip()
  if not body:
    raise ValueError(f"{path} has empty body")
  return description, body


def _verify_skill_targets(root: Path) -> None:
  for _, skill_uris in LEAD_TEMPLATES.values():
    for uri in skill_uris:
      skill_md = root / uri / "SKILL.md"
      _assert_safe_path(root, skill_md)
      if not skill_md.is_file() or skill_md.is_symlink():
        raise ValueError(f"Missing or invalid skill SKILL.md: {skill_md}")
      if skill_md.stat().st_size > MAX_FILE_BYTES:
        raise ValueError(f"Skill SKILL.md exceeds size limit: {skill_md}")
      content = skill_md.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")
      lines = content.splitlines()
      if not lines or lines[0].strip() != "---":
        raise ValueError(f"{skill_md} must start with YAML frontmatter")
      end_idx = None
      for idx, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
          end_idx = idx
          break
      if end_idx is None:
        raise ValueError(f"{skill_md} frontmatter must be closed with ---")
      fm = yaml.safe_load("\n".join(lines[1:end_idx]))
      if not isinstance(fm, dict):
        raise ValueError(f"{skill_md} frontmatter must be a mapping")
      name = fm.get("name")
      expected_name = Path(uri).name
      if name != expected_name:
        raise ValueError(f"Skill name mismatch in {skill_md}: expected {expected_name!r}, got {name!r}")


def _discover_canonical_resources(root: Path) -> dict[str, bytes]:
  res_dir = root / "resources"
  if not res_dir.is_dir():
    return {}
  _assert_safe_path(root, res_dir)
  results = {}
  for path in sorted(res_dir.glob("**/*.md")):
    rel = path.relative_to(res_dir)
    if rel.as_posix() == "README.md":
      continue
    _assert_safe_path(root, path)
    if path.is_symlink() or not path.is_file():
      raise ValueError(f"Invalid resource path: {path}")
    if path.stat().st_size > MAX_FILE_BYTES:
      raise ValueError(f"Resource exceeds size limit: {path}")
    data = path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    results[f"adapters/scion/skills/egm-scion-runtime/resources/{rel.as_posix()}"] = data
  return results


def _render_scion_yaml(description: str, repo: str, sha: str, skill_uris: tuple[str, ...] = ()) -> bytes:
  d_json = json.dumps(description, ensure_ascii=False)
  lines = [
    'schema_version: "1"',
    f"description: {d_json}",
    'agent_instructions: "agents.md"',
  ]
  if skill_uris:
    lines.append("skills:")
    for uri in skill_uris:
      full_uri = f"https://github.com/{repo}/tree/{sha}/{uri}"
      lines.append(f'  - uri: "{full_uri}"')
  return ("\n".join(lines) + "\n").encode("utf-8")


def _render_worker_agents_md(canonical_body: str) -> bytes:
  return (f"{WORKER_WRAPPER}\n\n---\n\n{canonical_body}\n").encode("utf-8")


def build_expected_files(root: Path, *, sha: str = PINNED_COMMIT_SHA, repo: str = GITHUB_REPO) -> dict[str, bytes]:
  _validate_sha(sha)
  _validate_repo(repo)
  expected = {}

  # 3 Lead templates
  for lead_name, (description, skill_uris) in LEAD_TEMPLATES.items():
    expected[f"adapters/scion/templates/{lead_name}/scion-agent.yaml"] = _render_scion_yaml(description, repo, sha, skill_uris)
    lead_agents_path = root / f"adapters/scion/templates/{lead_name}/agents.md"
    if lead_agents_path.is_file() and not lead_agents_path.is_symlink():
      lead_data = lead_agents_path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
      expected[f"adapters/scion/templates/{lead_name}/agents.md"] = lead_data

  # 8 Worker templates
  for worker_name, canonical_rel in GOLDFISH_WORKERS.items():
    expected[f"adapters/scion/templates/{worker_name}/scion-agent.yaml"] = _render_scion_yaml(
        f"Stateless {worker_name} Goldfish worker template.", repo, sha, ()
    )
    canonical_path = root / canonical_rel
    _assert_safe_path(root, canonical_path)
    if not canonical_path.is_file() or canonical_path.is_symlink():
      raise ValueError(f"Missing canonical agent: {canonical_path}")
    _, body = _parse_canonical_agent(canonical_path)
    expected[f"adapters/scion/templates/{worker_name}/agents.md"] = _render_worker_agents_md(body)

  # Mirrored resources
  res_files = _discover_canonical_resources(root)
  expected.update(res_files)

  # Runtime skill SKILL.md
  runtime_skill = root / "adapters/scion/skills/egm-scion-runtime/SKILL.md"
  if runtime_skill.is_file() and not runtime_skill.is_symlink():
    expected["adapters/scion/skills/egm-scion-runtime/SKILL.md"] = runtime_skill.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")

  return OrderedDict(sorted(expected.items()))


@dataclass(frozen=True)
class DriftIssue:
  path: str
  rule: str
  detail: str

  def __str__(self) -> str:
    return f"{self.path}: [{self.rule}] {self.detail}"


def check_sync(root: Path, *, sha: str = PINNED_COMMIT_SHA, repo: str = GITHUB_REPO) -> list[DriftIssue]:
  _validate_sha(sha)
  _validate_repo(repo)
  _assert_safe_path(root, root / "adapters/scion")

  issues: list[DriftIssue] = []

  scion_root = root / "adapters/scion"
  if scion_root.is_dir():
    managed_roots = [
        scion_root,
        scion_root / "templates",
        scion_root / "skills",
        scion_root / "skills/egm-scion-runtime",
        scion_root / "skills/egm-scion-runtime/resources",
    ]
    for mr in managed_roots:
      if mr.exists() and mr.is_symlink():
        rel = mr.relative_to(root).as_posix()
        issues.append(DriftIssue(rel, "symlink-forbidden", f"Managed root is a symlink: {mr}"))

    def walk_no_symlinks(dir_path: Path):
      try:
        for p in dir_path.iterdir():
          rel = p.relative_to(root).as_posix()
          if p.is_symlink():
            issues.append(DriftIssue(rel, "symlink-forbidden", f"Symlink detected: {p}"))
            continue
          if p.is_dir():
            walk_no_symlinks(p)
      except OSError:
        pass

    walk_no_symlinks(scion_root)

  skills_dir = scion_root / "skills"
  if skills_dir.is_dir() and not skills_dir.is_symlink():
    try:
      for sub in skills_dir.iterdir():
        if sub.is_dir() and not sub.is_symlink():
          skill_name = sub.name
          if skill_name != "egm-scion-runtime":
            skill_md = sub / "SKILL.md"
            canonical_skill = root / "skills" / skill_name
            if (skill_md.is_file() and not skill_md.is_symlink()) or (canonical_skill.is_dir()):
              rel = sub.relative_to(root).as_posix()
              issues.append(DriftIssue(rel, "forked-skill", f"Forked canonical skill found: {skill_name}"))
    except OSError:
      pass

  expected = build_expected_files(root, sha=sha, repo=repo)

  preserved_paths = [
      *[f"adapters/scion/templates/{lead_name}/agents.md" for lead_name in LEAD_TEMPLATES],
      "adapters/scion/skills/egm-scion-runtime/SKILL.md",
  ]

  all_checked_paths = set(expected.keys()) | set(preserved_paths)

  for rel in sorted(all_checked_paths):
    path = root / rel
    if any(i.path == rel and i.rule == "symlink-forbidden" for i in issues):
      continue

    if not path.is_file() or path.is_symlink():
      issues.append(DriftIssue(rel, "missing-file", f"File missing or not a regular file: {rel}"))
      continue

    try:
      stat_res = path.stat()
    except OSError:
      issues.append(DriftIssue(rel, "missing-file", f"Cannot stat file: {rel}"))
      continue

    if stat_res.st_size > MAX_FILE_BYTES:
      issues.append(DriftIssue(rel, "max-file-size", f"File exceeds max size {MAX_FILE_BYTES}: {rel}"))
      continue

    try:
      raw_bytes = path.read_bytes()
    except OSError:
      issues.append(DriftIssue(rel, "missing-file", f"Cannot read file: {rel}"))
      continue

    if b"\r\n" in raw_bytes or b"\r" in raw_bytes:
      issues.append(DriftIssue(rel, "lf-line-endings", f"File contains CRLF or CR line endings: {rel}"))

    expected_bytes = expected.get(rel)
    if expected_bytes is not None and raw_bytes != expected_bytes:
      if rel.endswith("/scion-agent.yaml") and rel.count("/") == 4:
        rule = "yaml-schema-drift"
        try:
          fm = yaml.safe_load(raw_bytes.decode("utf-8", errors="ignore"))
          if isinstance(fm, dict):
            skills = fm.get("skills")
            if isinstance(skills, list):
              for entry in skills:
                if isinstance(entry, dict):
                  uri = entry.get("uri", "")
                  if sha not in uri or repo not in uri:
                    rule = "sha-pin-drift"
                    break
        except yaml.YAMLError:
          rule = "yaml-schema-drift"
        issues.append(DriftIssue(rel, rule, f"Lead scion-agent.yaml drift: {rel}"))
      elif rel.endswith("/scion-agent.yaml"):
        issues.append(DriftIssue(rel, "yaml-schema-drift", f"Worker scion-agent.yaml drift: {rel}"))
      elif rel.endswith("/agents.md"):
        issues.append(DriftIssue(rel, "persona-body-drift", f"Persona body drift: {rel}"))
      else:
        issues.append(DriftIssue(rel, "resource-mirror-drift", f"Resource mirror drift: {rel}"))

  templates_dir = root / "adapters/scion/templates"
  if templates_dir.is_dir() and not templates_dir.is_symlink():
    try:
      for p in templates_dir.glob("**/*"):
        if p.is_file() and not p.is_symlink():
          rel = p.relative_to(root).as_posix()
          if rel not in expected and rel not in preserved_paths:
            issues.append(DriftIssue(rel, "extra-file", f"Unexpected extra file: {rel}"))
    except OSError:
      pass

  res_root = root / "adapters/scion/skills/egm-scion-runtime/resources"
  if res_root.is_dir() and not res_root.is_symlink():
    try:
      for p in res_root.glob("**/*"):
        if p.is_file() and not p.is_symlink():
          rel = p.relative_to(root).as_posix()
          if rel not in expected:
            issues.append(DriftIssue(rel, "extra-file", f"Unexpected extra resource file: {rel}"))
    except OSError:
      pass

  return sorted(set(issues), key=lambda i: (i.path, i.rule, i.detail))


def sync_templates(root: Path, *, check: bool = False, sha: str | None = None, repo: str | None = None) -> list:
  if sha is None:
    sha = PINNED_COMMIT_SHA
  else:
    _validate_sha(sha)

  if repo is None:
    repo = GITHUB_REPO
  else:
    _validate_repo(repo)

  _assert_safe_path(root, root / "adapters/scion")
  _assert_safe_path(root, root / "adapters/scion/templates")
  _assert_safe_path(root, root / "adapters/scion/skills")
  _assert_safe_path(root, root / "adapters/scion/skills/egm-scion-runtime")

  # Verify preserved files exist and are safe BEFORE writing anything
  for lead_name in LEAD_TEMPLATES:
    p = root / f"adapters/scion/templates/{lead_name}/agents.md"
    _assert_safe_path(root, p)
    if not p.is_file() or p.is_symlink() or p.stat().st_size > MAX_FILE_BYTES:
      raise ValueError(f"Missing or invalid preserved lead agents.md: {p}")

  runtime_skill = root / "adapters/scion/skills/egm-scion-runtime/SKILL.md"
  _assert_safe_path(root, runtime_skill)
  if not runtime_skill.is_file() or runtime_skill.is_symlink() or runtime_skill.stat().st_size > MAX_FILE_BYTES:
    raise ValueError(f"Missing or invalid runtime skill: {runtime_skill}")

  _verify_skill_targets(root)

  if check:
    issues = check_sync(root, sha=sha, repo=repo)
    if issues:
      for issue in issues:
        import sys
        print(issue, file=sys.stderr)
      return issues
    return []

  expected = build_expected_files(root, sha=sha, repo=repo)

  # Pruning unexpected extra files under adapters/scion/templates/ and adapters/scion/skills/egm-scion-runtime/resources/
  templates_dir = root / "adapters/scion/templates"
  if templates_dir.is_dir():
    for p in templates_dir.glob("**/*"):
      if p.is_file():
        rel = p.relative_to(root).as_posix()
        if rel not in expected and rel.startswith("adapters/scion/templates/"):
          p.unlink()

  res_root = root / "adapters/scion/skills/egm-scion-runtime/resources"
  if res_root.is_dir():
    for p in res_root.glob("**/*"):
      if p.is_file():
        rel = p.relative_to(root).as_posix()
        if rel not in expected and rel.startswith("adapters/scion/skills/egm-scion-runtime/resources/"):
          p.unlink()

  # Write all expected files
  for rel_path, data in expected.items():
    dest = root / rel_path
    _assert_safe_path(root, dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)

  return []


def main(argv: list[str] | None = None) -> int:
  import argparse
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--check", action="store_true")
  parser.add_argument("--sha")
  parser.add_argument("--repo")
  parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
  args = parser.parse_args(argv)

  try:
    if args.check:
      issues = check_sync(args.repo_root, sha=args.sha if args.sha is not None else PINNED_COMMIT_SHA, repo=args.repo if args.repo is not None else GITHUB_REPO)
      if issues:
        import sys
        for issue in issues:
          print(issue, file=sys.stderr)
        return 1
      print("OK: Scion templates and mirrored resources are synchronized.")
      return 0
    else:
      sync_templates(args.repo_root, check=False, sha=args.sha, repo=args.repo)
      return 0
  except (ValueError, OSError) as e:
    import sys
    print(f"Error: {e}", file=sys.stderr)
    return 1


if __name__ == "__main__":
  import sys
  sys.exit(main())
