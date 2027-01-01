# Copyright 2026 Google LLC.
# SPDX-License-Identifier: Apache-2.0

"""Offline contracts for the Scion runtime skill and mirrored resources."""

import json
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import time
import zipfile

import pytest
import yaml

_SYNC_SCRIPT_PATH = Path(__file__).resolve().parents[2] / "scripts/sync_scion_templates.py"
_SYNC_MOD = runpy.run_path(str(_SYNC_SCRIPT_PATH))

MAX_BODY_BYTES = 24_000
MAX_FILE_BYTES = 4 * 1024 * 1024


def test_max_file_bytes_constant() -> None:
  """Verifies MAX_FILE_BYTES matches the 4 MiB contract in sync_scion_templates."""
  assert _SYNC_MOD["MAX_FILE_BYTES"] == MAX_FILE_BYTES

EXPECTED_GOLDFISH_WORKERS = {
    "egm-zoom-out": "agents/zoom_out.md",
    "egm-comprehension": "agents/comprehension.md",
    "egm-design": "agents/design_critic.md",
    "egm-implementation-readiness": "agents/implementation_readiness.md",
    "egm-codebase-details": "agents/codebase_details.md",
    "egm-structural": "agents/structural.md",
    "egm-style": "agents/style.md",
    "egm-inventive-catalyst": "agents/inventive_catalyst.md",
}

EXPECTED_LEAD_TEMPLATES = ("egm-review", "egm-brainstorm", "egm-draft")
ALLOWED_LEAD_YAML_KEYS = {"schema_version", "description", "agent_instructions", "skills"}
EXPECTED_REVIEW_LEAD_SHA = _SYNC_MOD["PINNED_COMMIT_SHA"]
EXPECTED_GITHUB_REPO = _SYNC_MOD["GITHUB_REPO"]
EXPECTED_REVIEW_LEAD_SKILLS = {
    "egm-scion-runtime": "adapters/scion/skills/egm-scion-runtime",
    "egm-review": "skills/egm-review",
    "egm-review-loop": "skills/egm-review-loop",
    "egm-resolve": "skills/egm-resolve",
    "egm": "skills/egm",
    "egm-bootstrap": "skills/egm-bootstrap",
    "egm-drift-report": "skills/egm-drift-report",
    "egm-lite": "skills/egm-lite",
}
EXPECTED_BRAINSTORM_WORKERS = (
    "egm-zoom-out",
    "egm-comprehension",
    "egm-design",
    "egm-implementation-readiness",
    "egm-codebase-details",
    "egm-structural",
    "egm-inventive-catalyst",
)
EXPECTED_DRAFT_LEAD_SKILLS = {
    "egm-scion-runtime": "adapters/scion/skills/egm-scion-runtime",
    "egm-draft": "skills/egm-draft",
    "egm-review": "skills/egm-review",
    "egm-review-loop": "skills/egm-review-loop",
    "egm-resolve": "skills/egm-resolve",
}
ALLOWED_LEAD_SKILL_ENTRY_KEYS = {"uri", "optional", "as"}
PINNED_GITHUB_URI_RE = re.compile(
    rf"^https://github\.com/{re.escape(EXPECTED_GITHUB_REPO)}/tree/{re.escape(EXPECTED_REVIEW_LEAD_SHA)}/(skills/egm-brainstorm|adapters/scion/skills/egm-scion-runtime)$"
)

ALLOWED_WORKER_YAML_KEYS = {"schema_version", "description", "agent_instructions"}
FORBIDDEN_WORKER_YAML_KEYS = {"harness", "harness_config", "explicit_workspace", "config_dir"}
IGNORED_WORKER_ENV_KEYS = {"image", "resources", "volumes", "kubernetes", "hub", "telemetry"}
DISALLOWED_MODEL_PIN_KEYS = {"model", "default_harness_config"}
EXCLUDED_ORCHESTRATOR_TEMPLATES = ("egm-synthesizer", "egm-bootstrap-orchestrator")
DISALLOWED_CLI_SNIPPETS = ("scion start", "scion message", "sciontool status", "scion look", "scion delete")


def _parse_canonical_agent(path: Path) -> tuple[dict, str]:
  lines = path.read_text(encoding="utf-8").splitlines()
  assert lines and lines[0].strip() == "---", f"{path} must start with YAML frontmatter"
  end_idx = None
  for idx, line in enumerate(lines[1:], start=1):
    if line.strip() == "---":
      end_idx = idx
      break
  assert end_idx is not None, f"{path} frontmatter must be closed with ---"
  fm = yaml.safe_load("\n".join(lines[1:end_idx]))
  assert isinstance(fm, dict), f"{path} frontmatter must be a mapping"
  body = "\n".join(lines[end_idx + 1:]).strip()
  return fm, body


MIRRORED_RESOURCE_FILES = (
    "execution_instructions.md",
    "document_standards/feature-spec-standard.md",
    "document_standards/heilmeier-standard.md",
    "document_standards/implementation-readiness-standard.md",
    "document_standards/re-implementation-standard.md",
    "document_standards/zoom-out-standard.md",
    "formats/classic.md",
    "formats/openspec.md",
    "formats/resolver.md",
)


def _runtime_skill_path(repo_root: Path) -> Path:
  return repo_root / "adapters/scion/skills/egm-scion-runtime/SKILL.md"


def _parse_skill(path: Path) -> tuple[dict, str, str]:
  raw = path.read_text(encoding="utf-8")
  parts = raw.split("---", 2)
  assert len(parts) == 3, f"{path} must contain YAML frontmatter delimited by ---"
  fm = yaml.safe_load(parts[1])
  assert isinstance(fm, dict), f"{path} frontmatter must parse as a mapping"
  return fm, parts[2].strip(), raw


def _assert_tokens(text: str, tokens: tuple[str, ...], context: str) -> None:
  for token in tokens:
    assert token in text, f"Missing required {context} token: {token!r}"


def _section(text: str, start_heading: str, end_heading: str) -> str:
  start = text.index(start_heading)
  end = text.index(end_heading, start)
  return text[start:end]


def test_goldfish_worker_schemas(repo_root: Path) -> None:
  """Verifies all 8 Goldfish worker scion-agent.yaml contracts."""
  templates_root = repo_root / "adapters/scion/templates"
  for worker, canonical_rel in EXPECTED_GOLDFISH_WORKERS.items():
    worker_dir = templates_root / worker
    assert worker_dir.is_dir(), f"Missing worker template directory: {worker_dir}"
    contents = sorted(p.name for p in worker_dir.iterdir())
    assert contents == ["agents.md", "scion-agent.yaml"], f"Worker {worker} must contain exactly scion-agent.yaml and agents.md"

    yaml_path = worker_dir / "scion-agent.yaml"
    assert yaml_path.is_file() and not yaml_path.is_symlink()
    assert yaml_path.stat().st_size <= MAX_FILE_BYTES
    cfg = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    assert isinstance(cfg, dict)
    assert set(cfg.keys()) == ALLOWED_WORKER_YAML_KEYS
    assert cfg["schema_version"] == "1"
    assert cfg["agent_instructions"] == "agents.md"

    canonical_path = repo_root / canonical_rel
    canonical_fm, _ = _parse_canonical_agent(canonical_path)
    expected_desc = canonical_fm.get("description")
    assert isinstance(expected_desc, str) and expected_desc.strip()
    assert cfg["description"] == expected_desc

    assert set(cfg.keys()).isdisjoint(
        FORBIDDEN_WORKER_YAML_KEYS | IGNORED_WORKER_ENV_KEYS | DISALLOWED_MODEL_PIN_KEYS
    )


def test_goldfish_worker_verbatim_wrapping(repo_root: Path) -> None:
  """Verifies all 8 Goldfish workers agents.md wrapper and verbatim body."""
  templates_root = repo_root / "adapters/scion/templates"
  for worker, canonical_rel in EXPECTED_GOLDFISH_WORKERS.items():
    worker_dir = templates_root / worker
    agents_path = worker_dir / "agents.md"
    assert agents_path.is_file() and not agents_path.is_symlink()
    assert agents_path.stat().st_size <= MAX_FILE_BYTES
    raw = agents_path.read_text(encoding="utf-8")

    assert "/tmp" not in raw
    assert "\n---\n" in raw

    wrapper, canonical_part = raw.split("\n---\n", 1)
    assert "name:" not in wrapper
    assert "license:" not in wrapper
    for snippet in DISALLOWED_CLI_SNIPPETS:
      assert snippet not in raw, f"Disallowed CLI snippet {snippet!r} in {agents_path}"

    _assert_tokens(
        wrapper,
        (
            "read-only",
            "openspec/",
            "mutating shell",
            "<store>/<program>/briefs/<agent>.md",
            "supersede repo-relative",
            "<store>/<program>/inbox/<agent>.md",
            "@<lead>",
            "concise readiness notification",
            "missing or unreadable",
            "cannot be written",
            "halt immediately",
        ),
        f"{worker} wrapper",
    )

    _, canonical_body = _parse_canonical_agent(repo_root / canonical_rel)
    assert canonical_part.strip() == canonical_body


def test_goldfish_worker_exclusions_and_limits(repo_root: Path) -> None:
  """Verifies template folder structure, exclusions, file limits, and config bounds."""
  templates_root = repo_root / "adapters/scion/templates"
  assert templates_root.is_dir()

  for orch in EXCLUDED_ORCHESTRATOR_TEMPLATES:
    orch_path = templates_root / orch
    assert not orch_path.exists() and not orch_path.is_symlink(), (
        f"Orchestrator template must not exist yet: {orch}"
    )

  actual_template_dirs = {p.name for p in templates_root.iterdir() if p.is_dir()}
  assert actual_template_dirs == set(EXPECTED_GOLDFISH_WORKERS) | set(EXPECTED_LEAD_TEMPLATES)

  loose_files = [p for p in templates_root.iterdir() if not p.is_dir()]
  assert not loose_files, f"Found loose files directly under templates: {loose_files}"

  for p in templates_root.rglob("*"):
    assert not p.is_symlink(), f"Symlink forbidden under templates: {p}"
    if p.is_file():
      assert p.stat().st_size <= MAX_FILE_BYTES

  for skill_dir in (repo_root / "adapters/scion/skills").iterdir():
    if skill_dir.is_dir():
      assert not (skill_dir / "SKILL.md").exists() or skill_dir.name == "egm-scion-runtime"

  for worker in EXPECTED_GOLDFISH_WORKERS:
    yaml_path = templates_root / worker / "scion-agent.yaml"
    assert yaml_path.is_file(), f"Missing {yaml_path}"
    cfg = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    assert isinstance(cfg, dict), f"Expected YAML mapping in {yaml_path}"
    assert set(cfg.keys()).isdisjoint(
        DISALLOWED_MODEL_PIN_KEYS | FORBIDDEN_WORKER_YAML_KEYS | IGNORED_WORKER_ENV_KEYS
    )


def test_review_lead_schema_and_uris(repo_root: Path) -> None:
  """Verifies egm-review lead template scion-agent.yaml and skills contract."""
  review_dir = repo_root / "adapters/scion/templates/egm-review"
  assert review_dir.is_dir(), f"Missing review lead template directory: {review_dir}"
  contents = sorted(p.name for p in review_dir.iterdir())
  assert contents == ["agents.md", "scion-agent.yaml"], "egm-review must contain exactly agents.md and scion-agent.yaml"

  for p in review_dir.iterdir():
    assert p.is_file() and not p.is_symlink()
    assert p.stat().st_size <= MAX_FILE_BYTES

  yaml_path = review_dir / "scion-agent.yaml"
  cfg = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
  assert isinstance(cfg, dict)
  assert set(cfg.keys()) == ALLOWED_LEAD_YAML_KEYS
  assert cfg["schema_version"] == "1"
  assert cfg["agent_instructions"] == "agents.md"
  assert isinstance(cfg["description"], str) and cfg["description"].strip()
  assert set(cfg.keys()).isdisjoint(
      FORBIDDEN_WORKER_YAML_KEYS | IGNORED_WORKER_ENV_KEYS | DISALLOWED_MODEL_PIN_KEYS
  )

  skills = cfg.get("skills")
  assert isinstance(skills, list) and len(skills) == 8
  seen_uris = set()
  extracted_skills = {}
  sha_set = set()

  uri_pattern = re.compile(
      rf"^https://github\.com/{re.escape(EXPECTED_GITHUB_REPO)}/tree/([0-9a-f]{{40}})/(.+)$"
  )

  for entry in skills:
    assert isinstance(entry, dict) and set(entry.keys()) == {"uri"}
    uri = entry["uri"]
    assert uri not in seen_uris, f"Duplicate skill URI: {uri}"
    seen_uris.add(uri)

    m = uri_pattern.match(uri)
    assert m, f"Invalid skill URI format: {uri}"
    sha, rel = m.groups()
    sha_set.add(sha)

    skill_name = Path(rel).name
    extracted_skills[skill_name] = rel

    skill_md = repo_root / rel / "SKILL.md"
    assert skill_md.is_file(), f"Missing skill file: {skill_md}"
    fm, _, _ = _parse_skill(skill_md)
    assert fm.get("name") == skill_name

  assert len(sha_set) == 1, f"Expected all skills to share a single SHA, found: {sha_set}"
  assert sha_set.pop() == EXPECTED_REVIEW_LEAD_SHA
  assert extracted_skills == EXPECTED_REVIEW_LEAD_SKILLS

  for skill_dir in (repo_root / "adapters/scion/skills").iterdir():
    if skill_dir.is_dir() and skill_dir.name != "egm-scion-runtime":
      pytest.fail(f"Forked canonical skill found under adapters/scion/skills/: {skill_dir.name}")


def test_brainstorm_lead_schema_and_uri(repo_root: Path) -> None:
  """Verifies egm-brainstorm template layout, manifest schema, and pinned GitHub URIs."""
  brainstorm_dir = repo_root / "adapters/scion/templates/egm-brainstorm"
  assert brainstorm_dir.is_dir()

  contents = sorted(p.name for p in brainstorm_dir.iterdir())
  assert contents == ["agents.md", "scion-agent.yaml"]

  for p in brainstorm_dir.iterdir():
    assert p.is_file() and not p.is_symlink()
    assert p.stat().st_size <= MAX_FILE_BYTES

  yaml_path = brainstorm_dir / "scion-agent.yaml"
  cfg = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
  assert isinstance(cfg, dict)
  assert set(cfg.keys()) == ALLOWED_LEAD_YAML_KEYS
  assert cfg["schema_version"] == "1"
  assert isinstance(cfg["description"], str) and cfg["description"].strip()
  assert cfg["agent_instructions"] == "agents.md"
  assert set(cfg.keys()).isdisjoint(
      DISALLOWED_MODEL_PIN_KEYS | FORBIDDEN_WORKER_YAML_KEYS | IGNORED_WORKER_ENV_KEYS
  )

  skills_list = cfg["skills"]
  assert isinstance(skills_list, list) and len(skills_list) == 2
  seen_uris = set()
  for entry in skills_list:
    assert isinstance(entry, dict)
    assert set(entry.keys()).issubset(ALLOWED_LEAD_SKILL_ENTRY_KEYS)
    assert "uri" in entry
    assert entry.get("optional", False) is False
    uri = entry["uri"]
    assert PINNED_GITHUB_URI_RE.match(uri)
    seen_uris.add(uri)

  assert len(seen_uris) == 2
  assert any("skills/egm-brainstorm" in u for u in seen_uris)
  assert any("adapters/scion/skills/egm-scion-runtime" in u for u in seen_uris)

  # Check no local skills dir under adapters/scion/templates/egm-brainstorm
  assert not (brainstorm_dir / "skills").exists()
  # Check no forked skills/egm-brainstorm/SKILL.md under adapters/scion/
  assert not (repo_root / "adapters/scion/skills/egm-brainstorm").exists()


def test_runtime_contract_sections(repo_root: Path) -> None:
  """Verifies SKILL.md frontmatter, size limits, §0-§5 sections, and tokens."""
  skill_path = _runtime_skill_path(repo_root)
  assert skill_path.is_file() and not skill_path.is_symlink()
  assert skill_path.stat().st_size <= MAX_FILE_BYTES

  fm, body, raw = _parse_skill(skill_path)
  assert fm.get("name") == "egm-scion-runtime"
  assert fm.get("license") == "Apache-2.0"
  assert isinstance(fm.get("description"), str) and fm["description"].strip()
  assert "disable-model-invocation" not in fm
  assert len(body.encode("utf-8")) <= MAX_BODY_BYTES
  assert "/tmp" not in raw, "SKILL.md must contain zero literal /tmp paths"

  # Precedence header and §0-§5 section headings
  _assert_tokens(
      body,
      (
          "mechanics",
          "judgment",
          "## 0.",
          "## 1.",
          "## 2.",
          "## 3.",
          "## 4.",
          "## 5.",
      ),
      "structure",
  )

  # §0 Skills and mirrored resources
  _assert_tokens(
      body,
      (
          "ls -d $HOME/.*/skills/*/",
          "disable-model-invocation",
          "../../resources/",
          "${CLAUDE_PLUGIN_ROOT}/resources/",
          "~/.gemini/config/plugins/egm/resources/",
          "<skills_root>/egm-scion-runtime/resources/",
          "../../skills/",
          "skills/<skill>/references/",
          "../../skills/egm-draft/references/design_doc.md",
          "classic.md",
          "openspec.md",
          "cwd",
          "docs/*.md",
      ),
      "§0 resource resolution",
  )
  for rel in MIRRORED_RESOURCE_FILES:
    assert rel in body, f"§0 mirrored resource table missing {rel}"

  # §1 Flat Tier-2 delegation & recovery
  for worker, agent_file in EXPECTED_GOLDFISH_WORKERS.items():
    assert worker in body, f"Missing Goldfish worker template {worker}"
    assert agent_file in body, f"Missing canonical agent mapping {agent_file}"
  _assert_tokens(
      body,
      (
          "egm-synthesizer",
          "egm-bootstrap-orchestrator",
          "<= 8",
          "<program>",
          "<lead>-<role>-<unit>",
          "<store>/<program>/briefs/<agent>.md",
          "<store>/<program>/inbox/<agent>.md",
          "REPORT",
          "<= 500",
          "sciontool status blocked",
          "scion look <agent> --full --plain",
          "scion delete <agent>",
          "-retry",
      ),
      "§1 delegation and teardown",
  )
  section_1 = _section(body, "## 1.", "## 2.")
  assert (
      section_1.index("Read `<store>/<program>/inbox/<agent>.md`")
      < section_1.index("scion look <agent> --full --plain")
      < section_1.index("scion delete <agent>")
  ), "§1 teardown order must be read inbox -> scion look --full --plain -> scion delete"

  # §2 Host primitive mapping & egm-draft Step 6.3 handoff
  _assert_tokens(
      body,
      (
          "invoke_subagent",
          "Agent",
          "spawn_agent",
          "scion start <agent> --type <egm-worker>",
          "ask_question",
          "AskUserQuestion",
          "scion schedule create",
          "scion conversation",
          "scion look",
          "egm-draft",
          "Step 6.3",
          "Drafting-Only Execution Rules",
          "egm-review",
      ),
      "§2 host primitive mapping",
  )
  assert "--template" not in raw

  # §3 Minimal egm-models.yaml hook, degraded diversity, and unconditional halt
  _assert_tokens(
      body,
      (
          "egm-models.yaml",
          "<store>/egm-models.yaml",
          "preflight",
          "listed is not runnable",
      ),
      "§3 model configuration",
  )
  section_3_norm = re.sub(r"\s+", " ", _section(body, "## 3.", "## 4."))
  _assert_tokens(
      section_3_norm,
      (
          "Degraded diversity",
          "HALT unconditionally",
          "same-context Goldfish critique",
      ),
      "§3 degraded diversity and hard halt",
  )

  # Verify SKILL.md contains no relative markdown links that could break packing
  clean_body = re.sub(r"```[\s\S]*?```", "", body)
  clean_body = re.sub(r"`[^`]*`", "", clean_body)
  for match in re.finditer(r"\[([^\]]+)\]\(([^\)]+)\)", clean_body):
    target = match.group(2).strip()
    assert target.startswith(("http://", "https://", "#")), (
        f"Unexpected relative markdown link in SKILL.md: {target!r}"
    )


def test_runtime_resources_mirror(repo_root: Path) -> None:
  """Verifies byte-for-byte parity of the 9 mirrored canonical resource files."""
  canonical_root = repo_root / "resources"
  mirrored_root = (
      repo_root / "adapters/scion/skills/egm-scion-runtime/resources"
  )
  expected_rel = {
      p.relative_to(canonical_root).as_posix()
      for p in canonical_root.rglob("*.md")
      if p.name != "README.md"
  }
  assert len(expected_rel) == 9
  assert expected_rel == set(MIRRORED_RESOURCE_FILES)

  assert mirrored_root.is_dir(), f"Missing mirrored root: {mirrored_root}"
  actual_rel = {
      p.relative_to(mirrored_root).as_posix()
      for p in mirrored_root.rglob("*")
      if p.is_file() or p.is_symlink()
  }
  assert actual_rel == expected_rel

  for rel in sorted(expected_rel):
    src = canonical_root / rel
    dst = mirrored_root / rel
    assert not dst.is_symlink(), f"Mirrored resource must not be symlink: {dst}"
    assert dst.stat().st_size <= MAX_FILE_BYTES
    assert dst.read_bytes() == src.read_bytes(), (
        f"Mirrored resource {rel} diverges from canonical resources/{rel}"
    )

  scion_root = repo_root / "adapters/scion"
  for item in scion_root.rglob("*"):
    assert not item.is_symlink(), f"Symlink forbidden under adapters/scion: {item}"
    if item.is_file():
      assert item.stat().st_size <= MAX_FILE_BYTES

  canonical_skills = {p.name for p in (repo_root / "skills").iterdir() if p.is_dir()}
  for skill_file in scion_root.rglob("SKILL.md"):
    assert skill_file.parent.name not in canonical_skills, (
        f"Canonical skill forked under adapters/scion: {skill_file}"
    )


def test_runtime_store_and_boundary_invariants(repo_root: Path) -> None:
  """Verifies shared-store resolution, workspace coverage, and human surface."""
  skill_path = _runtime_skill_path(repo_root)
  assert skill_path.is_file()
  raw = skill_path.read_text(encoding="utf-8")
  assert "/tmp" not in raw, "SKILL.md must contain zero literal /tmp paths"

  # §4 Store precedence, writability, 3 workspace modes, and boundary invariants
  _assert_tokens(
      raw,
      (
          "Shared workspace",
          "Git repo",
          "Empty per-agent",
          "$EGM_STORE",
          "test -w",
          "/scion-volumes/scratchpad/egm/",
          "ls -d /scion-volumes/*/",
          "/scion-volumes/<name>/egm/",
          "<store>/egm-models.yaml",
          "<store>/<program>/",
          "briefs",
          "inbox",
          "openspec/",
      ),
      "§4 shared store and boundaries",
  )
  section_4_norm = re.sub(r"\s+", " ", _section(raw, "## 4.", "## 5."))
  _assert_tokens(
      section_4_norm,
      (
          "Missing-store human gate",
          "HALT immediately before launching any worker container",
          "Single writer per file",
          "outside git working trees",
          "git commits",
      ),
      "§4 AC3 missing-store gate and isolation invariants",
  )
  assert (
      section_4_norm.index("$EGM_STORE")
      < section_4_norm.index("/scion-volumes/scratchpad/egm/")
      < section_4_norm.index("/scion-volumes/<name>/egm/")
      < section_4_norm.index("Missing-store human gate")
  ), "§4 store-resolution precedence must follow $EGM_STORE -> scratchpad -> single mount -> missing-store gate"

  # §5 Human surface & status signaling
  _assert_tokens(
      raw,
      (
          "sciontool status ask_user",
          "scion message",
          "<= 2000",
          "(Recommended)",
      ),
      "§5 human surface",
  )


def _load_models_schema(repo_root: Path) -> dict:
  schema_path = repo_root / "adapters/scion/egm-models.schema.json"
  assert schema_path.is_file() and not schema_path.is_symlink()
  assert schema_path.stat().st_size <= MAX_FILE_BYTES
  return json.loads(schema_path.read_text(encoding="utf-8"))


def _validate_models_config(config_data: dict, schema: dict) -> None:
  if not isinstance(config_data, dict):
    raise ValueError("Models config must be a dictionary")

  expected_version = schema["properties"]["schema_version"]["const"]
  if config_data.get("schema_version") != expected_version:
    raise ValueError(f"Invalid schema_version: {config_data.get('schema_version')} (expected {expected_version})")

  allowed_top = set(schema["properties"].keys())
  for k in config_data.keys():
    if k not in allowed_top:
      raise ValueError(f"Unknown top-level key: {k}")

  role_spec_def = schema["definitions"]["roleSpec"]
  target_spec_def = schema["definitions"]["targetSpec"]
  allowed_target_keys = set(target_spec_def["properties"].keys())
  required_role_keys = set(role_spec_def.get("required", []))
  required_target_keys = set(target_spec_def.get("required", []))

  def _validate_target_spec(spec, context_name):
    if not isinstance(spec, dict):
      raise ValueError(f"{context_name} must be a dictionary")
    for k in spec.keys():
      if k not in allowed_target_keys:
        raise ValueError(f"Unknown key {k!r} in {context_name}")
    for rk in required_target_keys:
      if rk not in spec or not spec[rk]:
        raise ValueError(f"Missing required key {rk!r} in {context_name}")
    if "harness_config" in spec and (not isinstance(spec["harness_config"], str) or not spec["harness_config"].strip()):
      raise ValueError(f"harness_config in {context_name} must be a non-empty string")
    if "model" in spec and (not isinstance(spec["model"], str) or not spec["model"].strip()):
      raise ValueError(f"model in {context_name} must be a non-empty string")

  def _validate_role_spec(spec, context_name):
    if not isinstance(spec, dict):
      raise ValueError(f"{context_name} must be a dictionary")
    allowed_role_keys = set(role_spec_def["properties"].keys())
    for k in spec.keys():
      if k not in allowed_role_keys:
        raise ValueError(f"Unknown key {k!r} in {context_name}")
    for rk in required_role_keys:
      if rk not in spec or not spec[rk]:
        raise ValueError(f"Missing required key {rk!r} in {context_name}")
    if "harness_config" in spec and (not isinstance(spec["harness_config"], str) or not spec["harness_config"].strip()):
      raise ValueError(f"harness_config in {context_name} must be a non-empty string")
    if "model" in spec and (not isinstance(spec["model"], str) or not spec["model"].strip()):
      raise ValueError(f"model in {context_name} must be a non-empty string")
    if "fallback" in spec:
      fb = spec["fallback"]
      if not isinstance(fb, list):
        raise ValueError(f"fallback in {context_name} must be a list")
      for idx, item in enumerate(fb):
        _validate_target_spec(item, f"{context_name} fallback[{idx}]")

  # Validate defaults if present
  if "defaults" in config_data:
    defaults = config_data.get("defaults")
    if defaults is not None:
      if defaults == "inherit":
        pass
      elif isinstance(defaults, dict):
        _validate_role_spec(defaults, "defaults")
      else:
        raise ValueError("defaults must be 'inherit' or a roleSpec dict")
    else:
      raise ValueError("defaults cannot be None")

  # Validate roles if present
  if "roles" in config_data:
    roles = config_data.get("roles")
    if roles is not None:
      if not isinstance(roles, dict):
        raise ValueError("roles must be a dictionary")
      for r_name, r_spec in roles.items():
        if r_spec == "inherit":
          continue
        elif isinstance(r_spec, str):
          if not r_spec.strip():
            raise ValueError(f"Role alias for {r_name} cannot be empty")
        elif isinstance(r_spec, dict):
          _validate_role_spec(r_spec, f"role {r_name!r}")
        else:
          raise ValueError(f"Invalid role spec type for {r_name!r}")
    else:
      raise ValueError("roles cannot be None")

  # Validate panels if present
  if "panels" in config_data:
    panels = config_data.get("panels")
    if panels is not None:
      if not isinstance(panels, dict):
        raise ValueError("panels must be a dictionary")
      for p_name, p_items in panels.items():
        if not isinstance(p_items, list) or len(p_items) == 0:
          raise ValueError(f"Panel {p_name!r} must be a non-empty list")
        for idx, item in enumerate(p_items):
          if isinstance(item, str):
            if not item.strip():
              raise ValueError(f"Panel {p_name!r} item[{idx}] cannot be an empty string")
          elif isinstance(item, dict):
            _validate_target_spec(item, f"panel {p_name!r} item[{idx}]")
          else:
            raise ValueError(f"Invalid panel item type in {p_name!r}")
    else:
      raise ValueError("panels cannot be None")


def _resolve_model_role(role_name: str, config_data: dict | None) -> str | dict:
  if config_data is None:
    return "inherit"
  if "roles" in config_data and config_data["roles"] is None:
    raise ValueError("roles cannot be None")
  roles = config_data.get("roles", {})
  if not isinstance(roles, dict):
    raise ValueError("roles must be a dictionary")
  if role_name not in roles:
    defaults = config_data.get("defaults")
    return defaults if defaults is not None else "inherit"
  visited: set[str] = set()
  curr = role_name
  while True:
    if curr in visited:
      raise ValueError(f"Circular role alias detected involving {curr!r}")
    visited.add(curr)
    val = roles[curr]
    if val == "inherit" or isinstance(val, dict):
      return val
    if isinstance(val, str):
      if val not in roles:
        raise ValueError(f"Dangling role alias: {curr!r} -> {val!r}")
      curr = val
      continue
    raise ValueError(f"Invalid role spec for {curr!r}")


def test_models_yaml_schema(repo_root: Path) -> None:
  """Verifies egm-models.schema.json, egm-models.example.yaml, and validation/resolution helpers."""
  schema = _load_models_schema(repo_root)
  assert schema["$schema"] == "http://json-schema.org/draft-07/schema#"
  assert schema["required"] == ["schema_version"]

  # Verify schema oneOf has not: const: inherit on alias branch
  roles_schema = schema["properties"]["roles"]["additionalProperties"]["oneOf"]
  alias_branch = None
  for branch in roles_schema:
    if branch.get("type") == "string" and "not" in branch:
      alias_branch = branch
      break
  assert alias_branch is not None, "Missing not: const: inherit on roles oneOf alias branch"
  assert alias_branch["not"].get("const") == "inherit"

  example_path = repo_root / "adapters/scion/egm-models.example.yaml"
  assert example_path.is_file() and not example_path.is_symlink()
  assert example_path.stat().st_size <= MAX_FILE_BYTES

  raw_example = example_path.read_text(encoding="utf-8")
  assert "/tmp" not in raw_example, "Example YAML must not contain /tmp paths"

  # Secret-hygiene checks
  secret_patterns = [
      r"sk-[a-zA-Z0-9]{20,}",
      r"AIza[0-9A-Za-z-_]{35}",
      r"ghp_[a-zA-Z0-9]{36}",
      r"ya29\.[0-9A-Za-z-_]+",
      r"BEGIN PRIVATE KEY",
  ]
  for pat in secret_patterns:
    assert not re.search(pat, raw_example), f"Secret pattern matched in example YAML: {pat}"

  forbidden_keys = {"api_key", "token", "secret", "password", "credential"}
  config = yaml.safe_load(raw_example)

  def _check_no_secrets(node):
    if isinstance(node, dict):
      for k, v in node.items():
        assert k.lower() not in forbidden_keys, f"Forbidden sensitive key found: {k}"
        _check_no_secrets(v)
    elif isinstance(node, list):
      for item in node:
        _check_no_secrets(item)

  _check_no_secrets(config)

  # Validate example against schema loader
  _validate_models_config(config, schema)

  # Verify all 8 Goldfish worker roles present in example roles
  roles = config.get("roles", {})
  for worker in EXPECTED_GOLDFISH_WORKERS.keys():
    assert worker in roles, f"Example YAML missing Goldfish worker role: {worker}"

  # Verify explicit `"inherit"` entry (`"inherit" in roles.values()`)
  assert "inherit" in roles.values(), "Example YAML roles must include an explicit 'inherit' entry"

  # Verify all 4 Scion harnesses used across roles/panels
  configured_harnesses = set()
  defaults = config.get("defaults")
  if isinstance(defaults, dict) and "harness_config" in defaults:
    configured_harnesses.add(defaults["harness_config"])
  roles = config.get("roles", {})
  for r_name, r_spec in roles.items():
    if isinstance(r_spec, dict):
      if "harness_config" in r_spec:
        configured_harnesses.add(r_spec["harness_config"])
      for fb in r_spec.get("fallback", []):
        if isinstance(fb, dict) and "harness_config" in fb:
          configured_harnesses.add(fb["harness_config"])
  panels = config.get("panels", {})
  for p_name, p_items in panels.items():
    for item in p_items:
      if isinstance(item, dict) and "harness_config" in item:
        configured_harnesses.add(item["harness_config"])
  for harness in ("claude", "gemini", "codex", "antigravity"):
    assert harness in configured_harnesses, f"Example YAML missing Scion harness: {harness}"

  # Invoke _resolve_model_role for every key in config["roles"]
  for r_name in roles.keys():
    _resolve_model_role(r_name, config)

  # Assert every custom non-standard key in config["roles"] (any key not in the standard 8 Goldfish workers + 3 leads) is referenced by at least one alias value in config["roles"]
  standard_roles = set(EXPECTED_GOLDFISH_WORKERS.keys()) | set(EXPECTED_LEAD_TEMPLATES)
  custom_roles = [k for k in roles.keys() if k not in standard_roles]
  all_alias_values = {v for v in roles.values() if isinstance(v, str)}
  for cr in custom_roles:
    assert cr in all_alias_values, f"Custom role {cr!r} is not referenced by any alias in roles"

  # Verify at least 2 distinct publishers/ Model Garden model strings
  all_text = json.dumps(config)
  publishers_matches = re.findall(r"publishers/[a-zA-Z0-9-_./@]+", all_text)
  assert len(set(publishers_matches)) >= 2, f"Expected at least 2 distinct publishers/ models, found {publishers_matches}"

  # Verify explicit inherit and role alias
  assert config.get("defaults") == "inherit"
  assert roles.get("egm-structural") == "egm-style"

  # Verify panels exist and are non-empty
  panels = config.get("panels", {})
  assert "default" in panels and len(panels["default"]) > 0
  assert "brainstorm" in panels and len(panels["brainstorm"]) > 0
  assert "review" in panels and len(panels["review"]) > 0

  # Synthetic valid/invalid test cases
  assert _resolve_model_role("egm-zoom-out", None) == "inherit"

  # Omitted role with defaults: inherit
  cfg_inherit_defaults = {"schema_version": "1", "defaults": "inherit", "roles": {}}
  _validate_models_config(cfg_inherit_defaults, schema)
  assert _resolve_model_role("egm-zoom-out", cfg_inherit_defaults) == "inherit"

  # Omitted role with explicit defaults roleSpec
  cfg_spec_defaults = {
      "schema_version": "1",
      "defaults": {"harness_config": "claude", "model": "medium"},
      "roles": {},
  }
  _validate_models_config(cfg_spec_defaults, schema)
  assert _resolve_model_role("egm-zoom-out", cfg_spec_defaults) == {
      "harness_config": "claude",
      "model": "medium",
  }

  # Transitive role alias
  cfg_transitive = {
      "schema_version": "1",
      "roles": {
          "a": "b",
          "b": {"harness_config": "claude", "model": "large"},
      },
  }
  _validate_models_config(cfg_transitive, schema)
  assert _resolve_model_role("a", cfg_transitive) == {
      "harness_config": "claude",
      "model": "large",
  }

  # Cyclic role alias raises ValueError
  cfg_cyclic = {
      "schema_version": "1",
      "roles": {
          "a": "b",
          "b": "a",
      },
  }
  with pytest.raises(ValueError, match="Circular role alias"):
    _resolve_model_role("a", cfg_cyclic)

  # Verify Dangling role alias raises ValueError
  with pytest.raises(ValueError, match="Dangling role alias"):
    _resolve_model_role("a", {"schema_version": "1", "roles": {"a": "missing-role"}})

  # Verify non-object string inside fallback raises ValueError
  cfg_bad_fallback = {
      "schema_version": "1",
      "roles": {
          "egm-zoom-out": {
              "harness_config": "claude",
              "fallback": ["claude"],
          }
      },
  }
  with pytest.raises(ValueError, match="fallback"):
    _validate_models_config(cfg_bad_fallback, schema)

  # Verify unknown key inside roleSpec raises ValueError
  cfg_unknown_rolespec = {
      "schema_version": "1",
      "roles": {
          "egm-zoom-out": {"harness_config": "claude", "extra": 1},
      },
  }
  with pytest.raises(ValueError, match="Unknown key 'extra'"):
    _validate_models_config(cfg_unknown_rolespec, schema)

  # Verify empty panels list raises ValueError
  cfg_empty_panel = {
      "schema_version": "1",
      "panels": {"default": []},
  }
  with pytest.raises(ValueError, match="must be a non-empty list"):
    _validate_models_config(cfg_empty_panel, schema)

  # Verify wrong schema_version raises ValueError
  cfg_wrong_version = {"schema_version": "2"}
  with pytest.raises(ValueError, match="Invalid schema_version"):
    _validate_models_config(cfg_wrong_version, schema)

  # Unknown top-level key raises ValueError
  cfg_unknown_key = {"schema_version": "1", "unknown_field": True}
  with pytest.raises(ValueError, match="Unknown top-level key"):
    _validate_models_config(cfg_unknown_key, schema)

  # Missing harness_config in roleSpec raises ValueError
  cfg_missing_harness = {
      "schema_version": "1",
      "roles": {
          "egm-zoom-out": {"model": "large"},
      },
  }
  with pytest.raises(ValueError, match="Missing required key 'harness_config'"):
    _validate_models_config(cfg_missing_harness, schema)

  # REV-004 negative test cases: defaults: None, roles: None, panels: None
  with pytest.raises(ValueError):
    _validate_models_config({"schema_version": "1", "defaults": None}, schema)
  with pytest.raises(ValueError):
    _validate_models_config({"schema_version": "1", "roles": None}, schema)
  with pytest.raises(ValueError):
    _validate_models_config({"schema_version": "1", "panels": None}, schema)
  with pytest.raises(ValueError):
    _resolve_model_role("egm-zoom-out", {"schema_version": "1", "roles": None})
  with pytest.raises(ValueError, match="roles must be a dictionary"):
    _resolve_model_role("egm-zoom-out", {"schema_version": "1", "roles": []})

  # REV-005 negative test cases:
  # - invalid defaults (non-"inherit" string or unknown key in defaults dict)
  with pytest.raises(ValueError):
    _validate_models_config({"schema_version": "1", "defaults": "invalid"}, schema)
  with pytest.raises(ValueError):
    _validate_models_config({"schema_version": "1", "defaults": {"harness_config": "claude", "unknown_key": 1}}, schema)

  # - invalid roles value types (e.g. integer/list value under roles)
  with pytest.raises(ValueError):
    _validate_models_config({"schema_version": "1", "roles": {"egm-zoom-out": 123}}, schema)
  with pytest.raises(ValueError):
    _validate_models_config({"schema_version": "1", "roles": {"egm-zoom-out": ["claude"]}}, schema)

  # - invalid panels item shapes (non-dict/non-str item, empty string, unknown key, missing harness_config in dict item, empty panel array)
  with pytest.raises(ValueError):
    _validate_models_config({"schema_version": "1", "panels": {"default": [123]}}, schema)
  with pytest.raises(ValueError):
    _validate_models_config({"schema_version": "1", "panels": {"default": ["   "]}}, schema)
  with pytest.raises(ValueError):
    _validate_models_config({"schema_version": "1", "panels": {"default": [{"harness_config": "claude", "bad_key": 1}]}}, schema)
  with pytest.raises(ValueError):
    _validate_models_config({"schema_version": "1", "panels": {"default": [{"model": "large"}]}}, schema)

  # - invalid fallback item constraints (unknown key, missing harness_config, non-list)
  with pytest.raises(ValueError):
    _validate_models_config({
        "schema_version": "1",
        "roles": {
            "egm-zoom-out": {
                "harness_config": "claude",
                "fallback": [{"harness_config": "claude", "unknown_key": 1}]
            }
        }
    }, schema)
  with pytest.raises(ValueError):
    _validate_models_config({
        "schema_version": "1",
        "roles": {
            "egm-zoom-out": {
                "harness_config": "claude",
                "fallback": [{"model": "large"}]
            }
        }
    }, schema)
  with pytest.raises(ValueError):
    _validate_models_config({
        "schema_version": "1",
        "roles": {
            "egm-zoom-out": {
                "harness_config": "claude",
                "fallback": "not-a-list"
            }
        }
    }, schema)


def test_models_degraded_diversity_disclosure(repo_root: Path) -> None:
  """Verifies SKILL.md §3 documents schema, preflight, crash failover, degraded diversity, and provenance disclosure."""
  skill_path = _runtime_skill_path(repo_root)
  raw = skill_path.read_text(encoding="utf-8")
  section_3 = _section(raw, "## 3.", "## 4.")
  _assert_tokens(
      section_3,
      (
          "scion start",
          "--harness-config",
          "--model",
          "listed is not runnable",
          "scion harness-config list",
          "(harness_config, model)",
          "<lead>-preflight-<target>",
          "scion schedule create",
          "scion delete <probe>",
          "<store>/<program>/inbox/<probe>.md",
          "<store>/<program>/preflight.md",
          "double-crash",
          "Degraded diversity",
          "completed (fallback)",
          "egm-review-loop",
          "Reviewer Provenance",
          "Configured Harness / LLM",
          "Actual Harness / LLM",
          "Degraded Diversity Notice",
          "<= 2000",
          "project and template defaults",
          "unreferenced",
          "schema_version",
          "additionalProperties: false",
          "panels.<lead>",
          "panels.default",
          "[a-z0-9-]",
      ),
      "§3 degraded diversity and provenance contract",
  )
  # Assert 3-tier resolution ordering via index within the 3-Tier Resolution Order subsection
  sub_3tier = section_3[section_3.index("3-Tier Resolution Order"):].splitlines()[0]
  idx_roles = sub_3tier.index("roles.<role>")
  idx_defaults = sub_3tier.index("defaults")
  idx_inherit = sub_3tier.index("inherit")
  assert idx_roles < idx_defaults < idx_inherit, "3-tier resolution ordering must be roles -> defaults -> inherit"

  # Assert fallback precedence ordering via index within the Fallback Chain subsection
  sub_fb = section_3[section_3.index("Fallback Chain"):].splitlines()[0]
  idx_fallback_list = sub_fb.index("fallback")
  idx_panels = sub_fb.index("panels")
  idx_default_fb = sub_fb.index("project/template default")
  assert idx_fallback_list < idx_panels < idx_default_fb, "Fallback precedence ordering must be fallback -> panels -> default"


def test_models_zero_harness_halt(repo_root: Path) -> None:
  """Verifies SKILL.md §3 mandates unconditional hard halt and ask_user on zero runnable harnesses."""
  skill_path = _runtime_skill_path(repo_root)
  raw = skill_path.read_text(encoding="utf-8")
  section_3 = _section(raw, "## 3.", "## 4.")
  _assert_tokens(
      section_3,
      (
          "zero configured or default",
          "HALT unconditionally",
          "NEVER run same-context Goldfish critique",
          "sciontool status ask_user",
          "scion message",
          "remediation",
          "scion harness-config list",
          "Model Garden",
          "<store>/egm-models.yaml",
          "<= 2000",
      ),
      "§3 zero harness hard halt contract",
  )


def test_review_lead_dispatch_and_handoff(repo_root: Path) -> None:
  """Verifies adapters/scion/templates/egm-review/agents.md implements core dispatch, preflights, and handoffs."""
  path = repo_root / "adapters/scion/templates/egm-review/agents.md"
  assert path.is_file(), f"{path} must exist and be a regular file"
  content = path.read_text(encoding="utf-8")
  assert not content.startswith("---"), f"{path} must not contain YAML frontmatter"
  assert len(content.encode("utf-8")) <= MAX_BODY_BYTES
  assert len(content.encode("utf-8")) <= MAX_FILE_BYTES
  assert "/tmp" not in content
  assert "--template" not in content

  # Verify section ordering matches technical_design.md §3 (1 -> 2 -> 3 -> 4 -> 5 -> 6)
  section_headings = (
      "## 1. Role & Runtime Bootstrap",
      "## 2. Task Intake & Secondary Skill Routing",
      "## 3. Mandatory Preflights & Hard Halts",
      "## 4. Preset Selection, Flat Goldfish Dispatch & Recovery",
      "## 5. In-Context Consolidation, Resolution & Provenance Disclosure",
      "## 6. OpenSpec Missing-CLI Matrix & Human Surface",
  )
  _assert_tokens(content, section_headings, "review lead section headings")
  indices = [content.index(heading) for heading in section_headings]
  assert indices == sorted(indices), (
      "egm-review/agents.md sections must follow technical_design.md ordering (1..6)"
  )

  # Verify bootstrap tokens
  _assert_tokens(
      content,
      (
          "ls -d $HOME/.*/skills/*/",
          "egm-scion-runtime",
          "disable-model-invocation",
          "<skills_root>/egm-scion-runtime/resources/",
      ),
      "review lead bootstrap tokens",
  )

  # Verify intake preflights, scoping bypass, model config halts, and shared-store precedence
  section_3 = _section(
      content,
      "## 3. Mandatory Preflights & Hard Halts",
      "## 4. Preset Selection, Flat Goldfish Dispatch & Recovery",
  )
  _assert_tokens(
      section_3,
      (
          "TargetFile",
          "GoldfishContext",
          "Attachments",
          "unreadable input",
          "bypass",
          "smoke probe",
          "egm-drift-report",
          "egm-brainstorm",
          "egm-draft",
          "egm-in-chat",
          "$EGM_STORE",
          "/scion-volumes/scratchpad/egm/",
          "/scion-volumes/<name>/egm/",
          "missing-store",
          "<store>/egm-models.yaml",
          "inherit",
          "schema_version",
          "dangling",
          "circular",
          "immediate hard halt",
          "(harness_config, model)",
          "<lead>-preflight-<target>",
          "scion schedule create",
          "<store>/<program>/preflight.md",
          "unconditional hard halt",
          "same-context Goldfish critique",
      ),
      "review lead preflight and store tokens",
  )
  assert (
      section_3.index("$EGM_STORE")
      < section_3.index("/scion-volumes/scratchpad/egm/")
      < section_3.index("/scion-volumes/<name>/egm/")
      < section_3.index("missing-store")
  ), "Shared-store resolution precedence must follow $EGM_STORE -> scratchpad -> single mount -> missing-store"

  # Verify preset selection gate
  _assert_tokens(
      content,
      (
          "Step 2",
          "preset selection gate",
      ),
      "review lead preset selection gate tokens",
  )

  # Verify worker templates and dispatch
  _assert_tokens(
      content,
      (
          "egm-zoom-out",
          "egm-comprehension",
          "egm-design",
          "egm-implementation-readiness",
          "egm-codebase-details",
          "egm-structural",
          "egm-style",
          "egm-inventive-catalyst",
          "flat direct dispatch",
          "<= 8",
          "<lead>-<role>-<unit>",
          "<store>/<program>/briefs/<agent>.md",
          "<store>/<program>/inbox/<agent>.md",
          "<= 500",
          "scion start",
          "--type",
          "REPORT",
          "read-only clause",
          "sciontool status blocked",
      ),
      "review lead worker dispatch tokens",
  )

  # Verify strict 3-step teardown ordering and crash retry
  _assert_tokens(
      content,
      (
          "3-step teardown",
          "scion look <agent> --full --plain",
          "scion delete <agent>",
          "single crash retry",
          "-retry",
          "inbox wipe",
      ),
      "review lead teardown ordering and retry tokens",
  )
  teardown_section = content[content.index("3-step teardown"):]
  assert (
      teardown_section.index("<store>/<program>/inbox/<agent>.md")
      < teardown_section.index("scion look <agent> --full --plain")
      < teardown_section.index("scion delete <agent>")
  ), "Strict 3-step teardown must follow inbox read -> scion look --full --plain -> scion delete"

  # Verify in-context loop, resolve, provenance, and degraded diversity
  _assert_tokens(
      content,
      (
          "egm-review-loop",
          "egm-resolve",
          "Reviewer Provenance",
          "Configured Harness / LLM",
          "Actual Harness / LLM",
          "Degraded Diversity Notice",
          "completed (fallback)",
      ),
      "review lead resolution and provenance tokens",
  )


def test_review_lead_secondary_routing(repo_root: Path) -> None:
  """Verifies adapters/scion/templates/egm-review/agents.md routes secondary skills, enforces prohibitions, and preserves human/store boundaries."""
  path = repo_root / "adapters/scion/templates/egm-review/agents.md"
  assert path.is_file(), f"{path} must exist and be a regular file"
  content = path.read_text(encoding="utf-8")
  assert not content.startswith("---"), f"{path} must not contain YAML frontmatter"

  # Verify secondary operations and standalone skill routing via direct file reads
  _assert_tokens(
      content,
      (
          "`egm`",
          "`egm-bootstrap`",
          "`egm-drift-report`",
          "`egm-lite`",
          "`egm-resolve`",
          "`egm-review-loop`",
          "`egm-review`",
          "<skills_root>/<skill>/SKILL.md",
          "small",
          "smoke probe",
          "egm-scion-runtime",
      ),
      "review lead secondary routing and probe tokens",
  )

  # Verify contextual container/worker prohibitions
  assert re.search(
      r"(?:ban|never\s+spawn)[^\n]*`?egm-synthesizer`?[^\n]*`?egm-bootstrap-orchestrator`?",
      content,
      re.IGNORECASE,
  ), "agents.md must explicitly prohibit nested egm-synthesizer and egm-bootstrap-orchestrator containers"
  assert re.search(
      r"(?:ban|never|non-existent)[^\n]*--type goldfish-explorer",
      content,
      re.IGNORECASE,
  ), "agents.md must explicitly prohibit non-existent --type goldfish-explorer worker spawns"

  # Verify bootstrap and lite guardrails with contextual tokens
  _assert_tokens(
      content,
      (
          "BFS discovery",
          "recursive `find`",
          "ls -R",
          "> 15",
          "mktemp -d",
          "egm_lite_alternatives.md",
          "egm_lite_checklist.md",
          "[✅ LGTM]",
          "[P0]",
          "[P3]",
          "no-code-diff",
      ),
      "review lead bootstrap and lite guardrail tokens",
  )
  assert re.search(
      r"(?:no|zero|drop)\s+`?\(Recommended\)`?\s+(?:option\s+)?prefix",
      content,
      re.IGNORECASE,
  ), "agents.md must explicitly ban (Recommended) option prefixes"

  # Verify brainstorm, draft, in-chat and OpenSpec Missing-CLI Matrix
  _assert_tokens(
      content,
      (
          "egm-brainstorm",
          "egm-draft",
          "egm-in-chat",
          "openspec/changes/<slug>/",
          "npm install -g @fission-ai/openspec@^1.2.0",
          "abort",
          "DegradedSemanticOnly",
          "file-only parity/header/sibling checks",
          "CLI validation skipped",
      ),
      "review lead openspec degraded and routing guidance tokens",
  )
  assert re.search(
      r"standalone\s+`?egm-resolve`?[^\n]*halt",
      content,
      re.IGNORECASE,
  ), "agents.md must require halting on standalone egm-resolve when openspec CLI is absent"

  # Verify human surface & store isolation boundaries
  _assert_tokens(
      content,
      (
          "sciontool status ask_user",
          "scion message",
          "<= 2000",
          "single writer",
          "outside `openspec/`",
          "outside git working trees",
          "ephemeral container temp directories",
      ),
      "review lead human surface and store boundary tokens",
  )


def test_brainstorm_lead_workflow_and_handoff(repo_root: Path) -> None:
  """Verifies adapters/scion/templates/egm-brainstorm/agents.md conforms to lead workflow and handoff requirements."""
  agents_path = repo_root / "adapters/scion/templates/egm-brainstorm/agents.md"
  assert agents_path.exists(), "agents.md must exist"
  raw = agents_path.read_text(encoding="utf-8")

  # Zero /tmp strings
  assert "/tmp" not in raw, "agents.md must not contain literal /tmp"

  # Zero broken relative markdown links outside backticks
  clean_raw = re.sub(r"```[\s\S]*?```", "", raw)
  clean_raw = re.sub(r"`[^`]*`", "", clean_raw)
  for match in re.finditer(r"\[([^\]]+)\]\(([^\)]+)\)", clean_raw):
    target = match.group(2).strip()
    assert target.startswith(("http://", "https://", "#")), (
        f"Unexpected relative markdown link in agents.md: {target!r}"
    )

  assert "Critical Link & Boundary Hygiene" not in raw
  assert "test_link_integrity.py" not in raw
  assert "ZERO literal temp path strings" not in raw

  _assert_tokens(
      raw,
      (
          "ls -d $HOME/.*/skills/*/",
          "egm-scion-runtime/SKILL.md",
          "egm-brainstorm/SKILL.md",
          "disable-model-invocation",
          "../../docs/codex.md",
          "<skills_root>/egm-scion-runtime/resources/",
          "Readiness Checkpoint",
          "Review with Goldfishes",
          *EXPECTED_BRAINSTORM_WORKERS,
          "egm-style",
          "egm-synthesizer",
          "egm-bootstrap-orchestrator",
          "Mode: BRAINSTORM",
          "<store>/<program>/briefs/<agent>.md",
          "<store>/<program>/inbox/<agent>.md",
          "REPORT",
          "<= 500",
          "<= 8",
          "-r<N>",
          "sciontool status blocked",
          "<store>/<program>/concepts_brief.md",
          "openspec/",
          "Options 0 and 1 only",
          "formats/resolver.md",
          "egm-draft",
          "sciontool status ask_user",
          "scion message",
          "<= 2000",
      ),
      "egm-brainstorm agents.md contract tokens",
  )


def test_brainstorm_lead_failure_recovery(repo_root: Path) -> None:
  """Verifies adapters/scion/templates/egm-brainstorm/agents.md enforces preflight, failure recovery, provenance, and teardown ordering."""
  agents_path = repo_root / "adapters/scion/templates/egm-brainstorm/agents.md"
  assert agents_path.exists(), "agents.md must exist"
  raw = agents_path.read_text(encoding="utf-8")

  # Zero /tmp strings
  assert "/tmp" not in raw, "agents.md must not contain literal /tmp"

  # Preflight, Failure Recovery & Provenance checks
  _assert_tokens(
      raw,
      (
          "Shared Store & Missing-Store Halt",
          "HALT immediately before launching any worker container",
          "<store>/egm-models.yaml",
          "<store>/<program>/preflight.md",
          "scion schedule create",
          "delete active schedules before any halt, stand-down, or close",
          "Strict 3-Step Collection, Dropped-Message Recovery & Teardown Order",
          "scion look <agent> --full --plain",
          "scion delete <agent>",
          "Single Crash Retry & Degraded-Diversity Fallback",
          "-retry",
          "UNAVAILABLE",
          "fallback",
          "panels.brainstorm",
          "panels.default",
          "Reviewer Provenance",
          "Configured Harness / LLM",
          "Actual Harness / LLM",
          "Degraded Diversity Notice",
          "Zero-Runnable-Harness Hard Halt",
          "HALT unconditionally",
          "NEVER run same-context Goldfish critique",
          "scion harness-config list",
          "Model Garden",
      ),
      "egm-brainstorm preflight & failure recovery tokens",
  )

  # Verify strict 3-step teardown ordering: reading inbox before scion look before scion delete
  recovery_section = _section(raw, "Strict 3-Step Collection", "Single Crash Retry")
  idx_inbox = recovery_section.index("<store>/<program>/inbox/<agent>.md")
  idx_look = recovery_section.index("scion look <agent> --full --plain")
  idx_delete = recovery_section.index("scion delete <agent>")
  assert idx_inbox < idx_look < idx_delete, "Strict 3-step recovery order must be inbox read -> scion look -> scion delete"


def test_draft_lead_schema_and_uris(repo_root: Path) -> None:
  """Verifies egm-draft template layout, manifest schema, and pinned GitHub URIs."""
  draft_dir = repo_root / "adapters/scion/templates/egm-draft"
  assert draft_dir.is_dir()

  contents = sorted(p.name for p in draft_dir.iterdir())
  assert contents == ["agents.md", "scion-agent.yaml"]

  for p in draft_dir.iterdir():
    assert p.is_file() and not p.is_symlink()
    assert p.stat().st_size <= MAX_FILE_BYTES

  yaml_path = draft_dir / "scion-agent.yaml"
  cfg = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
  assert isinstance(cfg, dict)
  assert set(cfg.keys()) == ALLOWED_LEAD_YAML_KEYS
  assert cfg["schema_version"] == "1"
  assert isinstance(cfg["description"], str) and cfg["description"].strip()
  assert cfg["agent_instructions"] == "agents.md"
  assert set(cfg.keys()).isdisjoint(
      DISALLOWED_MODEL_PIN_KEYS | FORBIDDEN_WORKER_YAML_KEYS | IGNORED_WORKER_ENV_KEYS
  )

  skills_list = cfg["skills"]
  assert isinstance(skills_list, list) and len(skills_list) == 5
  seen_uris = set()
  extracted_skills = {}
  sha_set = set()

  uri_pattern = re.compile(
      rf"^https://github\.com/{re.escape(EXPECTED_GITHUB_REPO)}/tree/([0-9a-f]{{40}})/(.+)$"
  )

  for entry in skills_list:
    assert isinstance(entry, dict) and set(entry.keys()) == {"uri"}
    uri = entry["uri"]
    assert uri not in seen_uris
    seen_uris.add(uri)

    m = uri_pattern.match(uri)
    assert m, f"Invalid skill URI format: {uri}"
    sha, rel = m.groups()
    sha_set.add(sha)

    skill_name = Path(rel).name
    extracted_skills[skill_name] = rel

    skill_md = repo_root / rel / "SKILL.md"
    assert skill_md.is_file(), f"Missing skill file: {skill_md}"
    fm, _, _ = _parse_skill(skill_md)
    assert fm.get("name") == skill_name

  assert len(sha_set) == 1
  assert sha_set.pop() == EXPECTED_REVIEW_LEAD_SHA
  assert extracted_skills == EXPECTED_DRAFT_LEAD_SKILLS

  assert not (draft_dir / "skills").exists(), "egm-draft must not contain a local skills directory"

  for skill_dir in (repo_root / "adapters/scion/skills").iterdir():
    if skill_dir.is_dir() and skill_dir.name != "egm-scion-runtime":
      pytest.fail(f"Forked canonical skill found under adapters/scion/skills/: {skill_dir.name}")


def test_draft_lead_step63_handoff(repo_root: Path) -> None:
  """Verifies adapters/scion/templates/egm-draft/agents.md contains sections 1-4 and strict step 6.3 review handoff mechanics."""
  agents_path = repo_root / "adapters/scion/templates/egm-draft/agents.md"
  assert agents_path.exists(), "agents.md must exist"
  raw = agents_path.read_text(encoding="utf-8")

  assert not raw.startswith("---"), "agents.md must not contain YAML frontmatter"
  assert len(raw.encode("utf-8")) <= MAX_BODY_BYTES
  assert "/tmp" not in raw

  # Zero broken relative markdown links outside backticks
  clean_raw = re.sub(r"```[\s\S]*?```", "", raw)
  clean_raw = re.sub(r"`[^`]*`", "", clean_raw)
  for match in re.finditer(r"\[([^\]]+)\]\(([^\)]+)\)", clean_raw):
    target = match.group(2).strip()
    assert target.startswith(("http://", "https://", "#")), (
        f"Unexpected relative markdown link in agents.md: {target!r}"
    )

  # Verify sections 1-4 headings in order
  headings = [line.strip() for line in raw.splitlines() if line.startswith("## ")]
  assert headings[:4] == [
      "## 1. Role & Runtime Bootstrap",
      "## 2. Iterative Drafting Workflow (Steps 1–6.2)",
      "## 3. Step 6.3 Rule Exit & In-Container egm-review Auto-Launch",
      "## 4. Embedded Review Preflight, Flat Goldfish Dispatch & In-Context Resolution",
  ]

  _assert_tokens(
      raw,
      (
          "egm-draft",
          "ls -d $HOME/.*/skills/*/",
          "egm-scion-runtime/SKILL.md",
          "egm-draft/SKILL.md",
          "disable-model-invocation",
          "<skills_root>/egm-scion-runtime/resources/",
          "../../skills/egm-draft/references/design_doc.md",
          "$EGM_STORE",
          "/scion-volumes/scratchpad/egm/",
          "missing-store",
          "<store>/<program>/",
          "concepts_brief.md",
          "discussion_summary.md",
          "formats/resolver.md",
          "Drafting-Only Execution Rules",
          "git config user.name",
          "sciontool status ask_user",
          "scion message",
          "<= 2000",
          "Step 6.3",
          "<skills_root>/egm-review/SKILL.md",
          "GoldfishContext = []",
          "egm-review Step 2",
          "<store>/egm-models.yaml",
          "scion schedule create",
          "egm-zoom-out",
          "egm-comprehension",
          "egm-design",
          "egm-implementation-readiness",
          "egm-codebase-details",
          "egm-structural",
          "egm-style",
          "egm-inventive-catalyst",
          "stage7_structural: skip",
          "<= 8",
          "<lead>-<role>-s<stage>-r<round>",
          "<store>/<program>/briefs/<agent>.md",
          "read-only clause",
          "REPORT",
          "<= 500",
          "scion start",
          "sciontool status blocked",
          "egm-review-loop",
          "egm-resolve",
      ),
      "egm-draft agents.md contract tokens",
  )

  # Check Step 6.3 explicit exit from Drafting-Only Execution Rules strictly BEFORE egm-review SKILL.md opening
  section_3 = _section(
      raw,
      "## 3. Step 6.3 Rule Exit & In-Container egm-review Auto-Launch",
      "## 4. Embedded Review Preflight, Flat Goldfish Dispatch & In-Context Resolution",
  )
  idx_exit = section_3.index("exiting `Drafting-Only Execution Rules`")
  idx_review = section_3.index("egm-review/SKILL.md")
  assert idx_exit < idx_review, (
      "Section 3 must announce exiting Drafting-Only Execution Rules strictly before opening egm-review/SKILL.md"
  )
  assert re.search(
      r"never\s+spawn[^\n]*nested[^\n]*`?egm-review`?",
      section_3,
      re.IGNORECASE,
  ), "Section 3 must explicitly prohibit spawning nested egm-review containers"
  assert re.search(
      r"never\s+spawn[^\n]*nested[^\n]*`?egm-synthesizer`?[^\n]*`?egm-bootstrap-orchestrator`?",
      section_3,
      re.IGNORECASE,
  ), "Section 3 must explicitly prohibit nested egm-synthesizer and egm-bootstrap-orchestrator containers"
  assert re.search(
      r"(?:no|zero|drop)\s+`?\(Recommended\)`?\s+(?:option\s+)?prefix",
      section_3,
      re.IGNORECASE,
  ), "Section 3 must explicitly ban (Recommended) option prefixes"


def test_draft_lead_recovery_and_churn(repo_root: Path) -> None:
  """Verifies adapters/scion/templates/egm-draft/agents.md enforces recovery, provenance, OpenSpec matrix, churn escalation, and store boundaries."""
  agents_path = repo_root / "adapters/scion/templates/egm-draft/agents.md"
  assert agents_path.is_file() and not agents_path.is_symlink(), f"{agents_path} must exist as a regular file"
  content = agents_path.read_text(encoding="utf-8")

  assert not content.startswith("---"), "agents.md must not contain YAML frontmatter"
  assert len(content.encode("utf-8")) <= MAX_BODY_BYTES
  assert len(content.encode("utf-8")) <= MAX_FILE_BYTES
  assert "/tmp" not in content
  assert "--template" not in content

  # Zero broken relative markdown links outside code blocks / backticks
  clean_content = re.sub(r"```[\s\S]*?```", "", content)
  clean_content = re.sub(r"`[^`]*`", "", clean_content)
  for match in re.finditer(r"\[([^\]]+)\]\(([^\)]+)\)", clean_content):
    target = match.group(2).strip()
    assert target.startswith(("http://", "https://", "#")), (
        f"Unexpected relative markdown link in agents.md: {target!r}"
    )

  # All 6 section headings present in order
  expected_headings = [
      "## 1. Role & Runtime Bootstrap",
      "## 2. Iterative Drafting Workflow (Steps 1–6.2)",
      "## 3. Step 6.3 Rule Exit & In-Container egm-review Auto-Launch",
      "## 4. Embedded Review Preflight, Flat Goldfish Dispatch & In-Context Resolution",
      "## 5. Worker Failure Recovery, Provenance Disclosure & Review-Loop Churn Escalation",
      "## 6. Human Surface, Store Boundaries & Turn Signaling",
  ]
  actual_headings = [line.strip() for line in content.splitlines() if line.startswith("## ")]
  assert actual_headings == expected_headings

  section_1 = _section(
      content,
      "## 1. Role & Runtime Bootstrap",
      "## 2. Iterative Drafting Workflow (Steps 1–6.2)",
  )
  assert "/scion-volumes/<name>/egm/" in section_1
  assert (
      section_1.index("$EGM_STORE")
      < section_1.index("/scion-volumes/scratchpad/egm/")
      < section_1.index("/scion-volumes/<name>/egm/")
      < section_1.index("missing-store")
  ), "Shared-store resolution precedence must follow $EGM_STORE -> scratchpad -> single mount -> missing-store"

  section_4 = _section(
      content,
      "## 4. Embedded Review Preflight, Flat Goldfish Dispatch & In-Context Resolution",
      "## 5. Worker Failure Recovery, Provenance Disclosure & Review-Loop Churn Escalation",
  )
  _assert_tokens(
      section_4,
      (
          "<store>/egm-models.yaml",
          "inherit",
          "schema_version",
          "dangling",
          "circular",
          "immediate hard halt",
          "(harness_config, model)",
          "<lead>-preflight-<target>",
          "<store>/<program>/preflight.md",
          "scion delete <probe>",
      ),
      "egm-draft Section 4 models and preflight tokens",
  )

  section_5 = _section(
      content,
      "## 5. Worker Failure Recovery, Provenance Disclosure & Review-Loop Churn Escalation",
      "## 6. Human Surface, Store Boundaries & Turn Signaling",
  )

  # Section 5 strict 3-step teardown ordering: inbox read -> scion look -> scion delete
  teardown_sub = _section(section_5, "Strict 3-Step Collection", "Single Crash Retry")
  idx_inbox = teardown_sub.index("<store>/<program>/inbox/<agent>.md")
  idx_look = teardown_sub.index("scion look <agent> --full --plain")
  idx_delete = teardown_sub.index("scion delete <agent>")
  assert idx_inbox < idx_look < idx_delete, "Section 5 teardown must be inbox read -> scion look --full --plain -> scion delete"

  # Section 5 recovery, fallback, zero-harness halt, and provenance tokens
  _assert_tokens(
      section_5,
      (
          "-retry",
          "<= 500",
          "UNAVAILABLE",
          "fallback",
          "panels.draft",
          "panels.review",
          "panels.default",
          "completed (fallback)",
          "egm-review-loop",
          "HALT unconditionally",
          "NEVER run same-context Goldfish critique",
          "scion harness-config list",
          "Model Garden",
          "<store>/egm-models.yaml",
          "Reviewer Provenance",
          "Configured Harness / LLM",
          "Actual Harness / LLM",
          "Degraded Diversity Notice",
          "<= 2000",
      ),
      "egm-draft Section 5 recovery and provenance tokens",
  )

  # OpenSpec Missing-CLI Matrix tokens
  _assert_tokens(
      section_5,
      (
          "openspec/changes/<slug>/",
          "npm install -g @fission-ai/openspec@^1.2.0",
          "DegradedSemanticOnly",
          "CLI validation skipped",
          'schema != "spec-driven"',
          "halt unconditionally",
      ),
      "egm-draft Section 5 OpenSpec Missing-CLI Matrix tokens",
  )

  # Review-loop churn & 5-round cap escalation tokens
  _assert_tokens(
      section_5,
      (
          "churn",
          "5-round",
          "not run",
          "accept",
          "continue past the cap",
          "return the document to drafting",
          "sciontool status ask_user",
          "scion message",
      ),
      "egm-draft Section 5 churn and cap escalation tokens",
  )

  # Section 6 store boundaries & turn signaling tokens
  section_6 = content[content.index("## 6. Human Surface, Store Boundaries & Turn Signaling"):]
  _assert_tokens(
      section_6,
      (
          "single writer",
          "outside",
          "openspec/",
          "scion schedule create",
          "delete active schedules",
          "sciontool status",
          "(Recommended)",
      ),
      "egm-draft Section 6 store boundaries and turn signaling tokens",
  )
  assert re.search(
      r"(?:no|zero|drop)\s+`?\(Recommended\)`?\s+(?:option\s+)?prefix",
      section_6,
      re.IGNORECASE,
  ), "Section 6 must explicitly ban (Recommended) option prefixes"


def _snapshot_tree(root: Path) -> dict[str, tuple[str, object]]:
  """Captures a recursive non-following snapshot of files, dirs, and symlinks."""
  snap: dict[str, tuple[str, object]] = {}

  def _walk(curr: Path) -> None:
    for entry in sorted(curr.iterdir(), key=lambda p: p.name):
      rel = entry.relative_to(root).as_posix()
      if entry.is_symlink():
        snap[rel] = ("symlink", str(entry.readlink()))
      elif entry.is_dir():
        snap[rel] = ("dir", None)
        _walk(entry)
      else:
        snap[rel] = ("file", entry.read_bytes())

  if root.is_dir() and not root.is_symlink():
    _walk(root)
  return snap


def _copy_sync_repo(repo_root: Path, dest: Path) -> None:
  for sub in ("agents", "resources", "skills", "adapters/scion"):
    src = repo_root / sub
    if src.exists():
      shutil.copytree(src, dest / sub)


def test_generator_idempotency(repo_root: Path, tmp_path: Path) -> None:
  """Verify template generator idempotency, CRLF normalization, updates, and preflight safety."""
  sync_templates = _SYNC_MOD["sync_templates"]
  check_sync = _SYNC_MOD["check_sync"]
  build_expected_files = _SYNC_MOD["build_expected_files"]
  max_bytes = _SYNC_MOD["MAX_FILE_BYTES"]
  assert max_bytes == MAX_FILE_BYTES

  work = tmp_path / "idem"
  _copy_sync_repo(repo_root, work)

  # Repeated runs produce identical raw bytes across all 11 templates (22 files) and 9 mirrored resources
  assert sync_templates(work) == []
  snap_1 = _snapshot_tree(work / "adapters/scion")
  expected_1 = build_expected_files(work)

  assert sync_templates(work) == []
  snap_2 = _snapshot_tree(work / "adapters/scion")
  expected_2 = build_expected_files(work)
  assert snap_1 == snap_2
  assert expected_1 == expected_2
  assert check_sync(work) == []

  template_files = [
      p for p in expected_1
      if p.startswith("adapters/scion/templates/")
  ]
  resource_files = [
      p for p in expected_1
      if p.startswith("adapters/scion/skills/egm-scion-runtime/resources/")
  ]
  assert len(template_files) == 22
  assert len(resource_files) == 9

  for path_str, data in expected_1.items():
    p = work / path_str
    assert not p.is_symlink()
    assert p.read_bytes() == data
    assert len(data) <= max_bytes
    assert b"\r" not in data

  for res_rel in MIRRORED_RESOURCE_FILES:
    canonical_norm = (
        (work / "resources" / res_rel)
        .read_bytes()
        .replace(b"\r\n", b"\n")
        .replace(b"\r", b"\n")
    )
    mirrored = (
        work / "adapters/scion/skills/egm-scion-runtime/resources" / res_rel
    ).read_bytes()
    assert mirrored == canonical_norm
    assert mirrored.endswith(b"\n") == canonical_norm.endswith(b"\n")

  # CRLF inputs in canonical agents/*.md and resources/**/*.md normalize to pure LF outputs
  crlf_agent = work / "agents/zoom_out.md"
  crlf_agent.write_bytes(crlf_agent.read_bytes().replace(b"\n", b"\r\n"))
  crlf_res = work / "resources/execution_instructions.md"
  crlf_res.write_bytes(crlf_res.read_bytes().replace(b"\n", b"\r\n"))
  sync_templates(work)
  for rel in (
      "adapters/scion/templates/egm-zoom-out/agents.md",
      "adapters/scion/templates/egm-zoom-out/scion-agent.yaml",
      "adapters/scion/skills/egm-scion-runtime/resources/execution_instructions.md",
  ):
    assert b"\r" not in (work / rel).read_bytes()
  assert check_sync(work) == []

  # CRLF in preserved lead agents.md normalizes to LF while preserving text content
  preserved_lead = work / "adapters/scion/templates/egm-review/agents.md"
  expected_lead_lf = preserved_lead.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
  preserved_lead.write_bytes(expected_lead_lf.replace(b"\n", b"\r\n"))
  sync_templates(work)
  after_lead_bytes = preserved_lead.read_bytes()
  assert b"\r" not in after_lead_bytes
  assert after_lead_bytes == expected_lead_lf
  assert check_sync(work) == []

  # CLI generate mode (without --check) runs idempotently and passes --check afterward
  script_path = repo_root / "scripts/sync_scion_templates.py"
  before_cli_gen = _snapshot_tree(work / "adapters/scion")
  gen_res = subprocess.run(
      [sys.executable, str(script_path), "--repo-root", str(work)],
      capture_output=True,
      text=True,
      timeout=10,
  )
  assert gen_res.returncode == 0
  assert _snapshot_tree(work / "adapters/scion") == before_cli_gen
  chk_res = subprocess.run(
      [sys.executable, str(script_path), "--repo-root", str(work), "--check"],
      capture_output=True,
      text=True,
      timeout=10,
  )
  assert chk_res.returncode == 0

  # Updating a canonical persona prompt, a canonical resource, or passing a new 40-char SHA regenerates cleanly
  updated_agent = work / "agents/zoom_out.md"
  updated_agent.write_text(
      "---\n"
      "name: egm-zoom-out\n"
      "description: Updated Zoom Out description for test.\n"
      "license: Apache-2.0\n"
      "---\n\n"
      "# Updated Zoom Out Persona\n\nNew guidance.\n",
      encoding="utf-8",
  )
  updated_res = work / "resources/formats/classic.md"
  updated_res.write_text("# Updated Classic Format\n", encoding="utf-8")
  new_sha = "1" * 40

  sync_templates(work, sha=new_sha)
  worker_yaml_cfg = yaml.safe_load(
      (work / "adapters/scion/templates/egm-zoom-out/scion-agent.yaml").read_text(encoding="utf-8")
  )
  assert worker_yaml_cfg["description"] == "Updated Zoom Out description for test."
  assert "# Updated Zoom Out Persona" in (work / "adapters/scion/templates/egm-zoom-out/agents.md").read_text(encoding="utf-8")
  assert (work / "adapters/scion/skills/egm-scion-runtime/resources/formats/classic.md").read_text(encoding="utf-8") == "# Updated Classic Format\n"
  for lead in EXPECTED_LEAD_TEMPLATES:
    lead_cfg = yaml.safe_load(
        (work / f"adapters/scion/templates/{lead}/scion-agent.yaml").read_text(encoding="utf-8")
    )
    assert all(new_sha in entry["uri"] for entry in lead_cfg["skills"])
  assert check_sync(work, sha=new_sha) == []
  assert any(i.rule == "sha-pin-drift" for i in check_sync(work))

  # Extra stale template dir and stale resource subdir are pruned during sync
  stale_tpl_dir = work / "adapters/scion/templates/egm-synthesizer"
  stale_tpl_dir.mkdir(parents=True)
  (stale_tpl_dir / "stale.md").write_text("stale", encoding="utf-8")
  stale_res_dir = work / "adapters/scion/skills/egm-scion-runtime/resources/stale/nested"
  stale_res_dir.mkdir(parents=True)
  (stale_res_dir / "old.md").write_text("old", encoding="utf-8")
  sync_templates(work, sha=new_sha)
  assert not stale_tpl_dir.exists()
  assert not (work / "adapters/scion/skills/egm-scion-runtime/resources/stale").exists()
  assert check_sync(work, sha=new_sha) == []

  # Missing preserved lead agents.md raises ValueError BEFORE mutating any file on disk
  preflight_work = tmp_path / "preflight_missing_lead"
  _copy_sync_repo(repo_root, preflight_work)
  sync_templates(preflight_work)
  sentinel_worker = preflight_work / "adapters/scion/templates/egm-style/agents.md"
  sentinel_worker.write_text("unsynced sentinel", encoding="utf-8")
  (preflight_work / "adapters/scion/templates/egm-review/agents.md").unlink()
  before_missing = _snapshot_tree(preflight_work / "adapters/scion")
  with pytest.raises(ValueError, match="Missing or invalid preserved lead"):
    sync_templates(preflight_work)
  assert _snapshot_tree(preflight_work / "adapters/scion") == before_missing

  # Symlinked managed root raises ValueError BEFORE mutating any file on disk
  symlink_work = tmp_path / "preflight_symlink_root"
  _copy_sync_repo(repo_root, symlink_work)
  outside_dir = tmp_path / "outside_templates"
  outside_dir.mkdir()
  shutil.rmtree(symlink_work / "adapters/scion/templates")
  try:
    (symlink_work / "adapters/scion/templates").symlink_to(outside_dir, target_is_directory=True)
  except OSError:
    pass
  else:
    before_symlink = _snapshot_tree(symlink_work / "adapters/scion")
    with pytest.raises(ValueError, match=r"Symlink|Path outside root"):
      sync_templates(symlink_work)
    assert _snapshot_tree(symlink_work / "adapters/scion") == before_symlink
    assert list(outside_dir.iterdir()) == []


def test_generator_check_detects_drift(repo_root: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
  """Verifies sync_templates check mode, drift detection rules, and read-only safety invariants."""
  sync_templates = _SYNC_MOD["sync_templates"]
  check_sync = _SYNC_MOD["check_sync"]
  sync_main = _SYNC_MOD["main"]
  pinned_sha = _SYNC_MOD["PINNED_COMMIT_SHA"]

  base_synced = tmp_path / "_base_synced"
  _copy_sync_repo(repo_root, base_synced)
  sync_templates(base_synced)

  def setup_copy(sub_name: str) -> Path:
    copy_dir = tmp_path / sub_name
    shutil.copytree(base_synced, copy_dir)
    return copy_dir

  def assert_drift(copy_dir: Path, expected_path: str, expected_rule: str) -> None:
    before = _snapshot_tree(copy_dir)
    issues = check_sync(copy_dir)
    assert _snapshot_tree(copy_dir) == before
    assert any(i.path == expected_path and i.rule == expected_rule for i in issues), (
        f"Expected ({expected_path!r}, {expected_rule!r}) in {issues}"
    )
    capsys.readouterr()
    delegated = sync_templates(copy_dir, check=True)
    captured = capsys.readouterr()
    assert captured.err == ""
    assert delegated == issues
    assert _snapshot_tree(copy_dir) == before

  # 1. Idempotency right after sync: check_sync returns [] and is strictly read-only
  base_dir = setup_copy("base_sync")
  before_base = _snapshot_tree(base_dir)
  assert check_sync(base_dir) == []
  assert sync_templates(base_dir, check=True) == []
  assert _snapshot_tree(base_dir) == before_base

  # (a) persona-body-drift
  copy_dir = setup_copy("drift_persona")
  (copy_dir / "adapters/scion/templates/egm-comprehension/agents.md").write_text(
      "corrupted persona body", encoding="utf-8"
  )
  assert_drift(copy_dir, "adapters/scion/templates/egm-comprehension/agents.md", "persona-body-drift")

  # (b) yaml-schema-drift (worker and lead)
  copy_dir = setup_copy("drift_yaml_worker")
  (copy_dir / "adapters/scion/templates/egm-comprehension/scion-agent.yaml").write_text(
      "schema_version: '99'\n", encoding="utf-8"
  )
  assert_drift(copy_dir, "adapters/scion/templates/egm-comprehension/scion-agent.yaml", "yaml-schema-drift")

  copy_dir = setup_copy("drift_yaml_lead")
  (copy_dir / "adapters/scion/templates/egm-review/scion-agent.yaml").write_text(
      ":::invalid_yaml: [", encoding="utf-8"
  )
  assert_drift(copy_dir, "adapters/scion/templates/egm-review/scion-agent.yaml", "yaml-schema-drift")

  # (c) sha-pin-drift
  copy_dir = setup_copy("drift_sha")
  lead_yaml = copy_dir / "adapters/scion/templates/egm-review/scion-agent.yaml"
  lead_yaml.write_text(
      lead_yaml.read_text(encoding="utf-8").replace(pinned_sha, "b" * 40),
      encoding="utf-8",
  )
  assert_drift(copy_dir, "adapters/scion/templates/egm-review/scion-agent.yaml", "sha-pin-drift")

  # (d) resource-mirror-drift
  copy_dir = setup_copy("drift_res")
  (copy_dir / "adapters/scion/skills/egm-scion-runtime/resources/execution_instructions.md").write_text(
      "drifted resource", encoding="utf-8"
  )
  assert_drift(
      copy_dir,
      "adapters/scion/skills/egm-scion-runtime/resources/execution_instructions.md",
      "resource-mirror-drift",
  )

  # (e) lf-line-endings
  copy_dir = setup_copy("drift_crlf")
  crlf_file = copy_dir / "adapters/scion/templates/egm-review/scion-agent.yaml"
  crlf_file.write_bytes(crlf_file.read_bytes().replace(b"\n", b"\r\n"))
  assert_drift(copy_dir, "adapters/scion/templates/egm-review/scion-agent.yaml", "lf-line-endings")

  # (f) extra-file (file, extra template dir, extra resource dir)
  copy_dir = setup_copy("drift_extra_file")
  (copy_dir / "adapters/scion/templates/egm-review/extra.txt").write_text("extra", encoding="utf-8")
  assert_drift(copy_dir, "adapters/scion/templates/egm-review/extra.txt", "extra-file")

  copy_dir = setup_copy("drift_extra_tpl_dir")
  (copy_dir / "adapters/scion/templates/egm-synthesizer").mkdir()
  assert_drift(copy_dir, "adapters/scion/templates/egm-synthesizer", "extra-file")

  copy_dir = setup_copy("drift_extra_res_dir")
  (copy_dir / "adapters/scion/skills/egm-scion-runtime/resources/stale_dir").mkdir()
  assert_drift(copy_dir, "adapters/scion/skills/egm-scion-runtime/resources/stale_dir", "extra-file")

  # (g) missing-file
  copy_dir = setup_copy("drift_missing")
  (copy_dir / "adapters/scion/templates/egm-review/scion-agent.yaml").unlink()
  assert_drift(copy_dir, "adapters/scion/templates/egm-review/scion-agent.yaml", "missing-file")

  # (h) symlink-forbidden (file symlink and symlinked managed root including dangling)
  copy_dir = setup_copy("drift_symlink_file")
  target_file = copy_dir / "adapters/scion/templates/egm-review/scion-agent.yaml"
  target_file.unlink()
  try:
    target_file.symlink_to(copy_dir / "adapters/scion/skills/egm-scion-runtime/SKILL.md")
  except OSError:
    pass
  else:
    assert_drift(copy_dir, "adapters/scion/templates/egm-review/scion-agent.yaml", "symlink-forbidden")

  copy_dir = setup_copy("drift_symlink_root")
  shutil.rmtree(copy_dir / "adapters/scion")
  try:
    (copy_dir / "adapters/scion").symlink_to(tmp_path / "nonexistent_target", target_is_directory=True)
  except OSError:
    pass
  else:
    assert_drift(copy_dir, "adapters/scion", "symlink-forbidden")

  # (i) forked-skill
  copy_dir = setup_copy("drift_fork")
  fork_dir = copy_dir / "adapters/scion/skills/some-custom-skill"
  fork_dir.mkdir(parents=True, exist_ok=True)
  (fork_dir / "SKILL.md").write_text("---\nname: some-custom-skill\n---\nbody", encoding="utf-8")
  assert_drift(copy_dir, "adapters/scion/skills/some-custom-skill", "forked-skill")

  # Test invalid / empty sha values via Python API and CLI without mutating tree
  script_path = repo_root / "scripts/sync_scion_templates.py"
  for bad_sha in ("", "HEAD", "a" * 39, "A" * 40, "１" * 40):
    with pytest.raises(ValueError):
      check_sync(base_dir, sha=bad_sha)
    capsys.readouterr()
    rc_bad_sha = sync_main(["--repo-root", str(base_dir), "--check", "--sha", bad_sha])
    captured_bad_sha = capsys.readouterr()
    assert rc_bad_sha == 1
    assert captured_bad_sha.err
    assert _snapshot_tree(base_dir) == before_base

  # Verify CLI --check mode via subprocess reports both path and rule and stays read-only
  drifted_copy = setup_copy("cli_drift")
  (drifted_copy / "adapters/scion/templates/egm-review/scion-agent.yaml").unlink()
  before_cli_drift = _snapshot_tree(drifted_copy)
  res = subprocess.run(
      [sys.executable, str(script_path), "--repo-root", str(drifted_copy), "--check"],
      capture_output=True,
      text=True,
      timeout=10,
  )
  assert res.returncode == 1
  assert "adapters/scion/templates/egm-review/scion-agent.yaml" in res.stderr
  assert "missing-file" in res.stderr
  assert _snapshot_tree(drifted_copy) == before_cli_drift

  ok_copy = setup_copy("cli_ok")
  before_cli_ok = _snapshot_tree(ok_copy)
  res_ok = subprocess.run(
      [sys.executable, str(script_path), "--repo-root", str(ok_copy), "--check"],
      capture_output=True,
      text=True,
      timeout=10,
  )
  assert res_ok.returncode == 0
  assert _snapshot_tree(ok_copy) == before_cli_ok

  # (j) max-file-size (> 4 MiB) on preserved lead agents.md and mirrored resource
  oversize_lead = setup_copy("drift_oversize_lead")
  lead_rel = "adapters/scion/templates/egm-review/agents.md"
  (oversize_lead / lead_rel).write_bytes(b"x" * (MAX_FILE_BYTES + 1))
  before_oversize_lead = _snapshot_tree(oversize_lead)
  oversize_issues = check_sync(oversize_lead)
  assert any(i.path == lead_rel and i.rule == "max-file-size" for i in oversize_issues)
  assert not any(i.path == lead_rel and i.rule == "extra-file" for i in oversize_issues)
  capsys.readouterr()
  rc_oversize = sync_main(["--repo-root", str(oversize_lead), "--check"])
  captured_oversize = capsys.readouterr()
  assert rc_oversize == 1
  assert "max-file-size" in captured_oversize.err
  assert _snapshot_tree(oversize_lead) == before_oversize_lead

  oversize_res = setup_copy("drift_oversize_res")
  res_rel = "adapters/scion/skills/egm-scion-runtime/resources/execution_instructions.md"
  (oversize_res / res_rel).write_bytes(b"x" * (MAX_FILE_BYTES + 1))
  assert_drift(oversize_res, res_rel, "max-file-size")

  # (k) malformed canonical YAML frontmatter exits 1 cleanly without Traceback or disk mutation
  bad_agent_yaml = setup_copy("bad_agent_yaml")
  (bad_agent_yaml / "agents/zoom_out.md").write_text("---\nname: [unclosed\n---\nbody\n", encoding="utf-8")
  before_bad_agent = _snapshot_tree(bad_agent_yaml)
  cli_bad_agent = subprocess.run(
      [sys.executable, str(script_path), "--repo-root", str(bad_agent_yaml), "--check"],
      capture_output=True,
      text=True,
      timeout=10,
  )
  assert cli_bad_agent.returncode == 1
  assert "zoom_out.md" in cli_bad_agent.stderr
  assert "Traceback" not in cli_bad_agent.stderr
  assert _snapshot_tree(bad_agent_yaml) == before_bad_agent

  bad_skill_yaml = setup_copy("bad_skill_yaml")
  (bad_skill_yaml / "skills/egm-review/SKILL.md").write_text("---\nname: [unclosed\n---\nbody\n", encoding="utf-8")
  before_bad_skill = _snapshot_tree(bad_skill_yaml)
  capsys.readouterr()
  rc_bad_skill = sync_main(["--repo-root", str(bad_skill_yaml), "--check"])
  captured_bad_skill = capsys.readouterr()
  assert rc_bad_skill == 1
  assert "SKILL.md" in captured_bad_skill.err
  assert "Traceback" not in captured_bad_skill.err
  assert _snapshot_tree(bad_skill_yaml) == before_bad_skill

  # (l) preserved lead agents.md and egm-scion-runtime/SKILL.md CRLF and missing-file drift
  preserved_crlf = setup_copy("drift_preserved_crlf")
  runtime_skill_rel = "adapters/scion/skills/egm-scion-runtime/SKILL.md"
  for rel in (lead_rel, runtime_skill_rel):
    p = preserved_crlf / rel
    p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
  before_preserved_crlf = _snapshot_tree(preserved_crlf)
  crlf_issues = check_sync(preserved_crlf)
  assert _snapshot_tree(preserved_crlf) == before_preserved_crlf
  assert any(i.path == lead_rel and i.rule == "lf-line-endings" for i in crlf_issues)
  assert any(i.path == runtime_skill_rel and i.rule == "lf-line-endings" for i in crlf_issues)
  assert not any(i.rule in ("persona-body-drift", "resource-mirror-drift") for i in crlf_issues)

  preserved_missing = setup_copy("drift_preserved_missing")
  (preserved_missing / lead_rel).unlink()
  (preserved_missing / runtime_skill_rel).unlink()
  before_preserved_missing = _snapshot_tree(preserved_missing)
  missing_issues = check_sync(preserved_missing)
  assert _snapshot_tree(preserved_missing) == before_preserved_missing
  assert any(i.path == lead_rel and i.rule == "missing-file" for i in missing_issues)
  assert any(i.path == runtime_skill_rel and i.rule == "missing-file" for i in missing_issues)

  # (m) symlinked --repo-root ancestor succeeds for both check_sync and sync_templates
  symlink_ancestor_copy = setup_copy("symlink_ancestor_target")
  link_root = tmp_path / "symlink_to_work"
  try:
    link_root.symlink_to(symlink_ancestor_copy, target_is_directory=True)
  except OSError:
    pass
  else:
    assert check_sync(link_root) == []
    assert sync_templates(link_root) == []
    assert check_sync(link_root) == []

  # (n) invalid --repo rejection via Python API and CLI without mutating disk
  for bad_repo in ("", "no-slash", "a/b/c", "../evil"):
    with pytest.raises(ValueError):
      check_sync(base_dir, repo=bad_repo)
    capsys.readouterr()
    rc_bad_repo = sync_main(["--repo-root", str(base_dir), "--check", "--repo", bad_repo])
    captured_bad_repo = capsys.readouterr()
    assert rc_bad_repo == 1
    assert captured_bad_repo.err
    assert _snapshot_tree(base_dir) == before_base


def test_ci_runs_scion_check(repo_root: Path) -> None:
  """Asserts that .gitattributes and tests.yml enforce Scion template checks."""
  gitattributes = repo_root / ".gitattributes"
  assert gitattributes.is_file()
  content = gitattributes.read_text(encoding="utf-8")
  assert "adapters/scion/** text eol=lf" in content
  assert "resources/** text eol=lf" in content

  tests_yml = repo_root / ".github/workflows/tests.yml"
  assert tests_yml.is_file()
  wf = yaml.safe_load(tests_yml.read_text(encoding="utf-8"))
  os_matrix = wf["jobs"]["unit"]["strategy"]["matrix"]["os"]
  assert "ubuntu-24.04" in os_matrix
  assert "windows-2025" in os_matrix

  steps = wf["jobs"]["unit"]["steps"]
  pip_idx = None
  pytest_idx = None
  check_idx = None
  for idx, step in enumerate(steps):
    run_val = step.get("run", "")
    if "requirements/ci-test.txt" in run_val:
      pip_idx = idx
    if "pytest tests/unit" in run_val:
      pytest_idx = idx
    if "sync_scion_templates.py --check" in run_val:
      check_idx = idx
      assert step.get("shell") == "bash"

  assert pip_idx is not None
  assert pytest_idx is not None
  assert check_idx is not None
  assert pip_idx < check_idx < pytest_idx

  start = time.time()
  res = subprocess.run(
      [sys.executable, str(repo_root / "scripts/sync_scion_templates.py"), "--check"],
      cwd=repo_root,
      capture_output=True,
      text=True,
      timeout=10,
  )
  elapsed = time.time() - start
  assert res.returncode == 0
  assert elapsed < 10.0


def _check_symlink_rejection(
    case: Path, agents_path: Path, target_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  agents_path.unlink()
  try:
    agents_path.symlink_to(target_file)
  except OSError:
    agents_path.write_text("symlink fallback placeholder", encoding="utf-8")
    with monkeypatch.context() as mp:
      orig = Path.is_symlink
      mp.setattr(Path, "is_symlink", lambda self: self == agents_path or orig(self))
      with pytest.raises(ValueError, match="Symlink"):
        _validate_scion_templates_schema(case)
  else:
    with pytest.raises(ValueError, match="Symlink"):
      _validate_scion_templates_schema(case)


def _validate_scion_templates_schema(root: Path) -> None:
  """Validates scion templates, schema keys, forbidden items, and structural constraints."""
  templates_root = root / "adapters/scion/templates"
  if not templates_root.is_dir() or templates_root.is_symlink():
    raise ValueError(f"Invalid templates root: {templates_root}")
  
  # Check zero loose files directly in templates_root
  for child in templates_root.iterdir():
    if child.is_file() or child.is_symlink():
      raise ValueError(f"Loose file or symlink in templates root: {child}")

  expected_subdirs = set(EXPECTED_LEAD_TEMPLATES) | set(EXPECTED_GOLDFISH_WORKERS)
  actual_subdirs = {p.name for p in templates_root.iterdir() if p.is_dir()}
  if actual_subdirs != expected_subdirs:
    raise ValueError(f"Unexpected template directories: {actual_subdirs ^ expected_subdirs}")

  runtime_skill = root / "adapters/scion/skills/egm-scion-runtime/SKILL.md"
  if not runtime_skill.is_file() or runtime_skill.is_symlink() or runtime_skill.stat().st_size > MAX_FILE_BYTES:
    raise ValueError(f"Invalid egm-scion-runtime skill file: {runtime_skill}")

  # Recursive check under templates and skills
  for base_dir in (templates_root, root / "adapters/scion/skills"):
    if not base_dir.exists():
      continue
    for entry in base_dir.rglob("*"):
      if entry.is_symlink():
        raise ValueError(f"Symlink forbidden: {entry}")
      if entry.is_dir() and entry.name == "home":
        raise ValueError(f"Forbidden home/ directory: {entry}")
      if entry.name == "system-prompt.md":
        raise ValueError(f"Forbidden system-prompt.md file: {entry}")
      if entry.is_file() and entry.stat().st_size > MAX_FILE_BYTES:
        raise ValueError(f"File exceeds 4 MiB limit: {entry}")

  # Validate each of the 11 template directories
  for tpl_name in expected_subdirs:
    tpl_dir = templates_root / tpl_name
    yaml_path = tpl_dir / "scion-agent.yaml"
    agents_path = tpl_dir / "agents.md"

    for p in (yaml_path, agents_path):
      if not p.is_file() or p.is_symlink() or p.stat().st_size > MAX_FILE_BYTES:
        raise ValueError(f"Invalid or missing required file in {tpl_dir}: {p.name}")

    try:
      cfg = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    except Exception as e:
      raise ValueError(f"Failed to parse YAML {yaml_path}: {e}")

    if not isinstance(cfg, dict):
      raise ValueError(f"YAML config must be a dict: {yaml_path}")

    # Check forbidden/ignored/disallowed keys FIRST
    for k in FORBIDDEN_WORKER_YAML_KEYS:
      if k in cfg:
        raise ValueError(f"Forbidden YAML key {k!r} in {yaml_path}")
    for k in IGNORED_WORKER_ENV_KEYS:
      if k in cfg:
        raise ValueError(f"Ignored environment key {k!r} in {yaml_path}")
    for k in DISALLOWED_MODEL_PIN_KEYS:
      if k in cfg:
        raise ValueError(f"Disallowed model pin key {k!r} in {yaml_path}")

    if cfg.get("schema_version") != "1":
      raise ValueError(f"Invalid schema_version in {yaml_path}")
    desc = cfg.get("description")
    if not isinstance(desc, str) or not desc.strip():
      raise ValueError(f"Invalid description in {yaml_path}")
    if cfg.get("agent_instructions") != "agents.md":
      raise ValueError(f"Invalid agent_instructions in {yaml_path}")

    is_lead = tpl_name in EXPECTED_LEAD_TEMPLATES
    expected_keys = ALLOWED_LEAD_YAML_KEYS if is_lead else ALLOWED_WORKER_YAML_KEYS
    if set(cfg.keys()) != expected_keys:
      raise ValueError(f"Unexpected keys in {yaml_path}: {set(cfg.keys()) ^ expected_keys}")

    # Duplicate local-and-URI skill check BEFORE checking unexpected extra files/dirs in tpl_dir
    uri_skill_names = set()
    if is_lead:
      skills_list = cfg.get("skills")
      if not isinstance(skills_list, list) or not skills_list:
        raise ValueError(f"Lead {tpl_name} must have non-empty skills list")
      for entry in skills_list:
        if not isinstance(entry, dict) or not set(entry.keys()).issubset(ALLOWED_LEAD_SKILL_ENTRY_KEYS):
          raise ValueError(f"Invalid skill entry in {yaml_path}")
        uri = entry.get("uri")
        if not isinstance(uri, str) or not uri.strip():
          raise ValueError(f"Skill entry missing non-empty uri in {yaml_path}")
        last_seg = uri.rstrip("/").split("/")[-1]
        uri_skill_names.add(last_seg)
        if "as" in entry and isinstance(entry["as"], str):
          uri_skill_names.add(entry["as"])

    local_skills_dir = tpl_dir / "skills"
    if local_skills_dir.is_dir():
      for local_sub in local_skills_dir.iterdir():
        if local_sub.is_dir() and local_sub.name in uri_skill_names:
          raise ValueError(f"Duplicate local-and-URI skill {local_sub.name!r} in {tpl_dir}")

    # Ensure no unexpected files/subdirs exist directly inside tpl_dir
    allowed_tpl_children = {"agents.md", "scion-agent.yaml"}
    if local_skills_dir.is_dir():
      allowed_tpl_children.add("skills")
    actual_tpl_children = {p.name for p in tpl_dir.iterdir()}
    if actual_tpl_children != allowed_tpl_children:
      raise ValueError(f"Unexpected files or directories in {tpl_dir}: {actual_tpl_children ^ allowed_tpl_children}")

  # Forked canonical skill check
  canonical_skills_dir = root / "skills"
  canonical_skills = {
      p.name for p in canonical_skills_dir.iterdir()
      if p.is_dir() and (p / "SKILL.md").is_file()
  } if canonical_skills_dir.is_dir() else set()

  adapters_scion = root / "adapters/scion"
  if adapters_scion.is_dir():
    for skill_dir in (adapters_scion / "skills").iterdir() if (adapters_scion / "skills").is_dir() else []:
      if skill_dir.is_dir() and skill_dir.name != "egm-scion-runtime":
        raise ValueError(f"Forked canonical skill forbidden: {skill_dir}")
    for p in adapters_scion.rglob("SKILL.md"):
      # check if any parent folder under adapters/scion is in canonical_skills
      rel_parts = p.relative_to(adapters_scion).parts
      for part in rel_parts:
        if part in canonical_skills and part != "egm-scion-runtime":
          raise ValueError(f"Forked canonical skill forbidden: {p}")


def test_schema_and_forbidden_keys(repo_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
  """Tests positive and negative fixture suites for scion templates and schema validation."""
  # 1. Positive live-tree check
  _validate_scion_templates_schema(repo_root)

  # 2. Stage clean copy
  base_copy = tmp_path / "base"
  shutil.copytree(repo_root / "skills", base_copy / "skills")
  shutil.copytree(repo_root / "adapters/scion", base_copy / "adapters/scion")

  def make_case(name: str) -> Path:
    case_dir = tmp_path / name
    shutil.copytree(base_copy, case_dir)
    return case_dir

  # Negative fixtures
  # - FORBIDDEN_WORKER_YAML_KEYS added to worker and lead
  for forbidden_key in FORBIDDEN_WORKER_YAML_KEYS:
    for target_tpl in ("egm-zoom-out", "egm-review"):
      case = make_case(f"neg_forbidden_{target_tpl}_{forbidden_key}")
      yaml_path = case / f"adapters/scion/templates/{target_tpl}/scion-agent.yaml"
      cfg = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
      cfg[forbidden_key] = "bad-value"
      yaml_path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
      with pytest.raises(ValueError, match="Forbidden YAML key"):
        _validate_scion_templates_schema(case)

  # - IGNORED_WORKER_ENV_KEYS added to scion-agent.yaml
  for ignored_key in IGNORED_WORKER_ENV_KEYS:
    case = make_case(f"neg_ignored_{ignored_key}")
    yaml_path = case / "adapters/scion/templates/egm-zoom-out/scion-agent.yaml"
    cfg = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    cfg[ignored_key] = "bad-value"
    yaml_path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    with pytest.raises(ValueError, match="Ignored environment key"):
      _validate_scion_templates_schema(case)

  # - DISALLOWED_MODEL_PIN_KEYS added to scion-agent.yaml
  for model_key in DISALLOWED_MODEL_PIN_KEYS:
    case = make_case(f"neg_model_{model_key}")
    yaml_path = case / "adapters/scion/templates/egm-zoom-out/scion-agent.yaml"
    cfg = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    cfg[model_key] = "bad-value"
    yaml_path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    with pytest.raises(ValueError, match="Disallowed model pin key"):
      _validate_scion_templates_schema(case)

  # - home/ directory added inside templates/egm-review/home
  case = make_case("neg_home_dir")
  home_dir = case / "adapters/scion/templates/egm-review/home"
  home_dir.mkdir(parents=True, exist_ok=True)
  (home_dir / "file.txt").write_text("content", encoding="utf-8")
  with pytest.raises(ValueError, match="home/"):
    _validate_scion_templates_schema(case)

  # - system-prompt.md added inside templates/egm-zoom-out/system-prompt.md
  case = make_case("neg_system_prompt")
  sp_path = case / "adapters/scion/templates/egm-zoom-out/system-prompt.md"
  sp_path.write_text("content", encoding="utf-8")
  with pytest.raises(ValueError, match="system-prompt.md"):
    _validate_scion_templates_schema(case)

  # - Symlink inside templates/egm-style/agents.md (real symlink or OSError fallback)
  case = make_case("neg_symlink")
  agents_path = case / "adapters/scion/templates/egm-style/agents.md"
  target_file = case / "adapters/scion/templates/egm-style/scion-agent.yaml"
  _check_symlink_rejection(case, agents_path, target_file, monkeypatch)

  # - Symlink inside templates/egm-style/agents.md with forced OSError on symlink_to (Windows unprivileged fallback)
  case_oserror = make_case("neg_symlink_oserror")
  agents_path_os = case_oserror / "adapters/scion/templates/egm-style/agents.md"
  target_file_os = case_oserror / "adapters/scion/templates/egm-style/scion-agent.yaml"
  with monkeypatch.context() as mp:
    mp.setattr(Path, "symlink_to", lambda self, target: (_ for _ in ()).throw(OSError("privilege not held")))
    _check_symlink_rejection(case_oserror, agents_path_os, target_file_os, monkeypatch)

  # - Oversize file (> MAX_FILE_BYTES) at templates/egm-style/agents.md
  case = make_case("neg_oversize")
  agents_path = case / "adapters/scion/templates/egm-style/agents.md"
  agents_path.write_bytes(b"A" * (MAX_FILE_BYTES + 1))
  with pytest.raises(ValueError, match="4 MiB"):
    _validate_scion_templates_schema(case)

  # - Duplicate local-and-URI skill
  case = make_case("neg_duplicate_skill")
  dup_skills_dir = case / "adapters/scion/templates/egm-review/skills/egm-review"
  dup_skills_dir.mkdir(parents=True, exist_ok=True)
  (dup_skills_dir / "SKILL.md").write_text("skill content", encoding="utf-8")
  with pytest.raises(ValueError, match="Duplicate local-and-URI skill"):
    _validate_scion_templates_schema(case)

  # - Forked canonical skill
  case = make_case("neg_forked_skill")
  fork_dir = case / "adapters/scion/skills/egm-review"
  fork_dir.mkdir(parents=True, exist_ok=True)
  (fork_dir / "SKILL.md").write_text("forked skill", encoding="utf-8")
  with pytest.raises(ValueError, match="Forked canonical skill"):
    _validate_scion_templates_schema(case)


def _validate_scion_boundaries_and_sha_pins(
    root: Path, *, check_git_ancestry: bool = True, base_ref: str | None = None
) -> None:
  templates_root = root / "adapters/scion/templates"
  if templates_root.is_dir():
    for p in templates_root.rglob("*"):
      if p.is_file() and not p.is_symlink():
        text = p.read_text(encoding="utf-8")
        rel = p.relative_to(root).as_posix()
        if "/tmp" in text:
          raise ValueError(f"Forbidden '/tmp' in {rel}")
        if "~/" in text:
          raise ValueError(f"Forbidden '~/' in {rel}")
        if "localhost" in text.lower():
          raise ValueError(f"Forbidden 'localhost' in {rel}")

  lead_templates = ("egm-review", "egm-brainstorm", "egm-draft")
  all_templates = [p.name for p in templates_root.iterdir() if p.is_dir()]
  for lead in all_templates:
    lead_dir = templates_root / lead
    if not lead_dir.is_dir():
      continue
    agents_path = lead_dir / "agents.md"
    if agents_path.is_file():
      content = agents_path.read_text(encoding="utf-8")
      rel = agents_path.relative_to(root).as_posix()
      if lead in lead_templates:
        if "<= 500" not in content:
          raise ValueError(f"Missing <= 500 pointer cap clause in {rel}")
        if "<= 2000" not in content:
          raise ValueError(f"Missing <= 2000 human-gate cap clause in {rel}")
      if "openspec/" not in content:
        raise ValueError(f"Missing 'openspec/' isolation clause in {rel}")

  runtime_skill = root / "adapters/scion/skills/egm-scion-runtime/SKILL.md"
  if runtime_skill.is_file():
    content = runtime_skill.read_text(encoding="utf-8")
    rel = runtime_skill.relative_to(root).as_posix()
    if "<= 500" not in content:
      raise ValueError(f"Missing <= 500 pointer cap clause in {rel}")
    if "<= 2000" not in content:
      raise ValueError(f"Missing <= 2000 human-gate cap clause in {rel}")
    if "openspec/" not in content:
      raise ValueError(f"Missing 'openspec/' isolation clause in {rel}")

  canonical_skills = {
      p.name
      for p in (root / "skills").iterdir()
      if p.is_dir() and (p / "SKILL.md").is_file()
  }
  sha_uri_re = re.compile(
      r"^https://github\.com/[A-Za-z0-9._-]+/[A-Za-z0-9._-]+/tree/([0-9a-f]{40})/(.+)$"
  )

  seen_shas = set()
  covered_skills = set()

  for lead in lead_templates:
    yaml_path = templates_root / lead / "scion-agent.yaml"
    if not yaml_path.is_file():
      continue
    cfg = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    skills = cfg.get("skills", [])
    if not isinstance(skills, list) or not skills:
      raise ValueError(f"Invalid or empty skills in {lead}")
    has_runtime = False
    for entry in skills:
      if not isinstance(entry, dict) or "uri" not in entry:
        raise ValueError(f"Invalid skill entry in {lead}")
      uri = entry["uri"]
      if not isinstance(uri, str):
        raise ValueError(f"Invalid URI type in {lead}")
      m = sha_uri_re.match(uri)
      if not m:
        raise ValueError(f"Floating or malformed SHA pin URI in {lead}: {uri!r}")
      sha, rel_path = m.groups()
      seen_shas.add(sha)
      if "egm-scion-runtime" in rel_path:
        has_runtime = True
      if rel_path.startswith("skills/"):
        covered_skills.add(Path(rel_path).name)
    if not has_runtime:
      raise ValueError(f"Lead {lead} missing adapters/scion/skills/egm-scion-runtime")

  if len(seen_shas) > 1:
    raise ValueError(f"Mismatched SHAs across leads: {seen_shas}")

  missing = canonical_skills - covered_skills
  if missing:
    raise ValueError(f"Missing canonical skills across lead templates: {sorted(missing)}")

  if check_git_ancestry and (root / ".git").exists():
    git_dir_res = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--git-dir"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    if git_dir_res.returncode == 0 and seen_shas:
      pinned_sha = list(seen_shas)[0]
      target_ref = None
      if base_ref is not None:
        verify_res = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--verify", "--quiet", f"{base_ref}^{{commit}}"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if verify_res.returncode != 0:
          raise ValueError(f"Invalid base_ref {base_ref!r}")
        target_ref = base_ref
      else:
        for cand in ("origin/main", "main"):
          cand_res = subprocess.run(
              ["git", "-C", str(root), "rev-parse", "--verify", "--quiet", f"{cand}^{{commit}}"],
              capture_output=True,
              text=True,
              timeout=10,
          )
          if cand_res.returncode == 0:
            target_ref = cand
            break

      if target_ref is not None:
        shallow_res = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--is-shallow-repository"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        obj_res = subprocess.run(
            ["git", "-C", str(root), "cat-file", "-e", f"{pinned_sha}^{{commit}}"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if shallow_res.stdout.strip() != "true" or obj_res.returncode == 0:
          anc = subprocess.run(
              ["git", "-C", str(root), "merge-base", "--is-ancestor", pinned_sha, target_ref],
              capture_output=True,
              text=True,
              timeout=10,
          )
          if anc.returncode != 0:
            raise ValueError(f"Unmerged pre-merge SHA pin {pinned_sha} is not an ancestor of {target_ref}")


def test_boundaries_and_sha_pins(repo_root: Path, tmp_path: Path) -> None:
  _validate_scion_boundaries_and_sha_pins(repo_root)

  def make_case(name: str) -> Path:
    dest = tmp_path / name
    shutil.copytree(repo_root / "skills", dest / "skills")
    shutil.copytree(repo_root / "adapters/scion", dest / "adapters/scion")
    return dest

  # 1. /tmp injected into egm-zoom-out/agents.md
  case_tmp = make_case("case_tmp")
  zoom_out_agents = case_tmp / "adapters/scion/templates/egm-zoom-out/agents.md"
  zoom_out_agents.write_text(zoom_out_agents.read_text(encoding="utf-8") + "\n/tmp/foo", encoding="utf-8")
  with pytest.raises(ValueError, match=r"/tmp"):
    _validate_scion_boundaries_and_sha_pins(case_tmp, check_git_ancestry=False)

  # 2. ~/ injected into egm-review/agents.md
  case_home = make_case("case_home")
  review_agents = case_home / "adapters/scion/templates/egm-review/agents.md"
  review_agents.write_text(review_agents.read_text(encoding="utf-8") + "\n~/.foo", encoding="utf-8")
  with pytest.raises(ValueError, match=r"~/"):
    _validate_scion_boundaries_and_sha_pins(case_home, check_git_ancestry=False)

  # 3. localhost / LOCALHOST injected into egm-brainstorm/agents.md
  case_lh = make_case("case_lh")
  brain_agents = case_lh / "adapters/scion/templates/egm-brainstorm/agents.md"
  brain_agents.write_text(brain_agents.read_text(encoding="utf-8") + "\nhttp://LOCALHOST:8080", encoding="utf-8")
  with pytest.raises(ValueError, match=r"localhost"):
    _validate_scion_boundaries_and_sha_pins(case_lh, check_git_ancestry=False)

  # 4. Removing <= 500 from egm-draft/agents.md
  case_500 = make_case("case_500")
  draft_agents = case_500 / "adapters/scion/templates/egm-draft/agents.md"
  draft_text = draft_agents.read_text(encoding="utf-8").replace("<= 500", "500")
  assert "500" in draft_text and "<= 500" not in draft_text
  draft_agents.write_text(draft_text, encoding="utf-8")
  with pytest.raises(ValueError, match=r"<= 500"):
    _validate_scion_boundaries_and_sha_pins(case_500, check_git_ancestry=False)

  # 5. Removing <= 2000 from egm-review/agents.md
  case_2000 = make_case("case_2000")
  review_agents = case_2000 / "adapters/scion/templates/egm-review/agents.md"
  review_text = review_agents.read_text(encoding="utf-8").replace("<= 2000", "2000")
  assert "2000" in review_text and "<= 2000" not in review_text
  review_agents.write_text(review_text, encoding="utf-8")
  with pytest.raises(ValueError, match=r"<= 2000"):
    _validate_scion_boundaries_and_sha_pins(case_2000, check_git_ancestry=False)

  # 6. Removing openspec/ from egm-zoom-out/agents.md
  case_openspec = make_case("case_openspec")
  zoom_agents = case_openspec / "adapters/scion/templates/egm-zoom-out/agents.md"
  zoom_text = zoom_agents.read_text(encoding="utf-8").replace("openspec/", "ospec/").replace("openspec", "ospec")
  zoom_agents.write_text(zoom_text, encoding="utf-8")
  with pytest.raises(ValueError, match=r"openspec/"):
    _validate_scion_boundaries_and_sha_pins(case_openspec, check_git_ancestry=False)

  # 7. Removing one canonical skill (egm-lite) from egm-review/scion-agent.yaml
  case_skill = make_case("case_skill")
  review_yaml = case_skill / "adapters/scion/templates/egm-review/scion-agent.yaml"
  cfg = yaml.safe_load(review_yaml.read_text(encoding="utf-8"))
  cfg["skills"] = [s for s in cfg["skills"] if "egm-lite" not in s["uri"]]
  review_yaml.write_text(yaml.safe_dump(cfg), encoding="utf-8")
  with pytest.raises(ValueError, match=r"Missing canonical skills"):
    _validate_scion_boundaries_and_sha_pins(case_skill, check_git_ancestry=False)

  # 8. Floating refs and malformed SHAs
  bad_uris = [
      "https://github.com/a/b/tree/main/skills/egm-review",
      "https://github.com/a/b/tree/master/skills/egm-review",
      "https://github.com/a/b/tree/HEAD/skills/egm-review",
      "https://github.com/a/b/tree/v1.0.0/skills/egm-review",
      "https://github.com/a/b/tree/feat/unmerged/skills/egm-review",
      "https://github.com/a/b/tree/" + "a" * 39 + "/skills/egm-review",
      "https://github.com/a/b/tree/" + "A" * 40 + "/skills/egm-review",
      "https://github.com/a/b/tree/" + "g" * 40 + "/skills/egm-review",
  ]
  for idx, bad_uri in enumerate(bad_uris):
    case_uri = make_case(f"case_uri_{idx}")
    brain_yaml = case_uri / "adapters/scion/templates/egm-brainstorm/scion-agent.yaml"
    b_cfg = yaml.safe_load(brain_yaml.read_text(encoding="utf-8"))
    b_cfg["skills"][0]["uri"] = bad_uri
    brain_yaml.write_text(yaml.safe_dump(b_cfg), encoding="utf-8")
    with pytest.raises(ValueError, match=r"Floating or malformed SHA pin"):
      _validate_scion_boundaries_and_sha_pins(case_uri, check_git_ancestry=False)

  # 9. Mismatched SHAs across leads
  case_mismatch = make_case("case_mismatch")
  brain_yaml = case_mismatch / "adapters/scion/templates/egm-brainstorm/scion-agent.yaml"
  b_cfg = yaml.safe_load(brain_yaml.read_text(encoding="utf-8"))
  b_cfg["skills"][0]["uri"] = b_cfg["skills"][0]["uri"].replace(
      EXPECTED_REVIEW_LEAD_SHA, "b" * 40
  )
  brain_yaml.write_text(yaml.safe_dump(b_cfg), encoding="utf-8")
  with pytest.raises(ValueError, match=r"Mismatched SHAs|Floating or malformed"):
    _validate_scion_boundaries_and_sha_pins(case_mismatch, check_git_ancestry=False)

  # 10. Hermetic local git init git_ancestry
  git_repo = make_case("git_ancestry")
  subprocess.run(["git", "-C", str(git_repo), "init", "-b", "main"], capture_output=True, check=True, timeout=10)
  subprocess.run(["git", "-C", str(git_repo), "config", "user.name", "Test"], capture_output=True, check=True, timeout=10)
  subprocess.run(["git", "-C", str(git_repo), "config", "user.email", "test@example.com"], capture_output=True, check=True, timeout=10)
  subprocess.run(["git", "-C", str(git_repo), "add", "."], capture_output=True, check=True, timeout=10)
  subprocess.run(
      ["git", "-C", str(git_repo), "-c", "commit.gpgsign=false", "commit", "-m", "initial"],
      capture_output=True,
      check=True,
      timeout=10,
  )
  main_res = subprocess.run(
      ["git", "-C", str(git_repo), "rev-parse", "HEAD"],
      capture_output=True,
      text=True,
      check=True,
      timeout=10,
  )
  main_sha = main_res.stdout.strip()

  # Update all 3 lead scion-agent.yaml URIs to pin main_sha
  for lead in ("egm-review", "egm-brainstorm", "egm-draft"):
    ypath = git_repo / f"adapters/scion/templates/{lead}/scion-agent.yaml"
    if not ypath.is_file():
      continue
    cfg = yaml.safe_load(ypath.read_text(encoding="utf-8"))
    for entry in cfg.get("skills", []):
      entry["uri"] = re.sub(r"tree/[0-9a-f]{40}/", f"tree/{main_sha}/", entry["uri"])
    ypath.write_text(yaml.safe_dump(cfg), encoding="utf-8")

  # Passes with base_ref="main"
  _validate_scion_boundaries_and_sha_pins(git_repo, check_git_ancestry=True, base_ref="main")

  # Create branch feat/unmerged, add commit
  subprocess.run(["git", "-C", str(git_repo), "checkout", "-b", "feat/unmerged"], capture_output=True, check=True, timeout=10)
  (git_repo / "dummy.txt").write_text("dummy", encoding="utf-8")
  subprocess.run(["git", "-C", str(git_repo), "add", "dummy.txt"], capture_output=True, check=True, timeout=10)
  subprocess.run(
      ["git", "-C", str(git_repo), "-c", "commit.gpgsign=false", "commit", "-m", "unmerged commit"],
      capture_output=True,
      check=True,
      timeout=10,
  )
  unmerged_res = subprocess.run(
      ["git", "-C", str(git_repo), "rev-parse", "HEAD"],
      capture_output=True,
      text=True,
      check=True,
      timeout=10,
  )
  unmerged_sha = unmerged_res.stdout.strip()

  # Update leads to pin unmerged_sha while on feat/unmerged
  for lead in ("egm-review", "egm-brainstorm", "egm-draft"):
    ypath = git_repo / f"adapters/scion/templates/{lead}/scion-agent.yaml"
    if not ypath.is_file():
      continue
    cfg = yaml.safe_load(ypath.read_text(encoding="utf-8"))
    for entry in cfg.get("skills", []):
      entry["uri"] = re.sub(r"tree/[0-9a-f]{40}/", f"tree/{unmerged_sha}/", entry["uri"])
    ypath.write_text(yaml.safe_dump(cfg), encoding="utf-8")

  # Assert ValueError caught for unmerged commit against base_ref="main"
  with pytest.raises(ValueError, match="Unmerged pre-merge SHA pin"):
    _validate_scion_boundaries_and_sha_pins(git_repo, check_git_ancestry=True, base_ref="main")


def _stage_pack_source(repo_root: Path, dest: Path) -> Path:
  """Stages only the explicit bundle inputs required by scripts/pack_plugin.py."""
  dest.mkdir(parents=True, exist_ok=True)
  for filename in ("plugin.json", "LICENSE", "README.md"):
    shutil.copyfile(repo_root / filename, dest / filename)
  for dirname in (
      "skills",
      "openai",
      "agents",
      "resources",
      "docs",
      "assets",
      ".claude-plugin",
      ".codex-plugin",
  ):
    shutil.copytree(repo_root / dirname, dest / dirname)
  return dest


def test_packaging_non_regression(repo_root: Path, tmp_path: Path) -> None:
  """Verifies pack_plugin.py excludes adapters/scion and offline checks stay fast."""
  pack_build = runpy.run_path(str(repo_root / "scripts/pack_plugin.py"))["build"]

  staged = _stage_pack_source(repo_root, tmp_path / "pack_source")
  assert not (staged / "adapters/scion").exists()

  without_zips: dict[str, bytes] = {}
  without_folders: dict[str, dict[str, bytes]] = {}
  for target in ("claude", "openai"):
    folder, archive = pack_build(staged, target, tmp_path / "without")
    without_zips[target] = archive.read_bytes()
    without_folders[target] = {
        p.relative_to(folder).as_posix(): p.read_bytes()
        for p in sorted(folder.rglob("*"))
        if p.is_file()
    }

  shutil.copytree(repo_root / "adapters/scion", staged / "adapters/scion")
  (staged / "adapters/scion/sentinel.txt").write_text("must not ship\n", encoding="utf-8")

  for target in ("claude", "openai"):
    with_folder, with_zip = pack_build(staged, target, tmp_path / "with")
    assert with_zip.read_bytes() == without_zips[target]
    with_files = {
        p.relative_to(with_folder).as_posix(): p.read_bytes()
        for p in sorted(with_folder.rglob("*"))
        if p.is_file()
    }
    assert with_files == without_folders[target]
    with zipfile.ZipFile(with_zip) as bundle:
      assert bundle.testzip() is None
      entries = bundle.namelist()
    assert not any(
        entry.startswith("adapters/") or "adapters/scion" in entry
        for entry in entries
    )
    assert not any(
        key.startswith("adapters/") or "adapters/scion" in key
        for key in with_files
    )

  t0 = time.monotonic()
  res = subprocess.run(
      [sys.executable, str(repo_root / "scripts/sync_scion_templates.py"), "--check"],
      cwd=repo_root,
      capture_output=True,
      text=True,
      timeout=10,
  )
  assert res.returncode == 0
  _validate_scion_templates_schema(repo_root)
  _validate_scion_boundaries_and_sha_pins(repo_root)
  assert time.monotonic() - t0 <= 10.0


def test_scion_doc_completeness(repo_root: Path) -> None:
  """Verifies docs/scion.md exists, meets size/format bounds, and covers all required Scion invariants."""
  doc_path = repo_root / "docs/scion.md"
  assert doc_path.is_file()
  assert not doc_path.is_symlink()
  raw_bytes = doc_path.read_bytes()
  assert len(raw_bytes) <= MAX_FILE_BYTES
  assert b"\r" not in raw_bytes
  text = doc_path.read_text(encoding="utf-8")
  assert "/tmp" not in text
  for secret_pat in [
      r"sk-[a-zA-Z0-9]{20,}",
      r"AIza[0-9A-Za-z-_]{35}",
      r"ghp_[a-zA-Z0-9]{36}",
      r"ya29\.[0-9A-Za-z-_]+",
      r"BEGIN PRIVATE KEY",
  ]:
    assert not re.search(secret_pat, text)

  # Check key topic coverages
  for token in [
      "Phase 1 Experimental",
      "Phase 2 Supported",
      "egm-brainstorm",
      "egm-draft",
      "egm-review",
      "egm-codebase-details",
      "egm-comprehension",
      "egm-design",
      "egm-implementation-readiness",
      "egm-inventive-catalyst",
      "egm-structural",
      "egm-style",
      "egm-zoom-out",
      "scion templates import-url",
      "Load Templates",
      "scion templates sync",
      "scion start --upload-template",
      "scion templates list",
      "scion templates show",
      "Shared workspace",
      "Git repo",
      "Empty per-agent",
      "/scion-volumes/scratchpad/egm/",
      "EGM_STORE",
      "briefs/",
      "inbox/",
      "openspec/",
      "egm-models.yaml",
      "publishers/",
      "Roles-Not-Models",
      "--harness-config",
      "--model",
      "preflight",
      "Reviewer Provenance",
      "Degraded Diversity",
      "Step 6.3",
      "Drafting-Only Execution Rules",
      "egm-bootstrap",
      "egm-drift-report",
      "egm-lite",
      "egm-resolve",
      "egm-review-loop",
      "vX.Y.Z",
      "scripts/sync_scion_templates.py --check",
      "PINNED_COMMIT_SHA",
      "GITHUB_REPO",
      "fallback",
      "Zero-Runnable-Harness",
      "same-context Goldfish critique",
      ".scion/templates/",
      "Backup",
      "Rollback",
      "Rung 1",
      "Rung 2",
      "Rung 3",
      "Rung 4",
  ]:
    assert token in text, f"Missing required token in docs/scion.md: {token}"


def test_harnesses_doc_scion_entry(repo_root: Path) -> None:
  """Verifies docs/harnesses.md Scion entries, status, and pack-safe links."""
  doc_path = repo_root / "docs/harnesses.md"
  assert doc_path.is_file()
  assert not doc_path.is_symlink()
  raw_bytes = doc_path.read_bytes()
  assert len(raw_bytes) <= MAX_FILE_BYTES
  assert b"\r" not in raw_bytes
  text = doc_path.read_text(encoding="utf-8")

  scion_url = "https://github.com/google/elephant-goldfish-model/blob/main/docs/scion.md"
  assert scion_url in text
  for bad_rel in ("](scion.md", "](./scion.md", "](docs/scion.md", "](../docs/scion.md"):
    assert bad_rel not in text, f"Forbidden relative link to scion.md: {bad_rel}"

  def _section(heading: str) -> str:
    marker = f"\n## {heading}\n"
    assert marker in text, f"Missing section: ## {heading}"
    return text.split(marker, 1)[1].split("\n## ", 1)[0]

  install_sec = _section("Install")
  assert "| Scion |" in install_sec
  assert "scion templates import-url" in install_sec
  assert "Load Templates" in install_sec
  assert scion_url in install_sec

  manifests_sec = _section("Manifests")
  assert "| Scion |" in manifests_sec
  assert "adapters/scion/templates/*/scion-agent.yaml" in manifests_sec
  assert "egm-scion-runtime" in manifests_sec
  assert "adapters/scion/templates/egm-" in manifests_sec

  delegation_sec = _section("Delegation")
  assert "| Scion |" in delegation_sec
  assert "scion start" in delegation_sec
  assert "11 role templates" in delegation_sec
  assert "egm-synthesizer" in delegation_sec
  assert "egm-bootstrap-orchestrator" in delegation_sec

  artifact_sec = _section("Artifact Directory")
  assert "Scion" in artifact_sec
  assert "/scion-volumes/scratchpad/egm/" in artifact_sec
  assert "$EGM_STORE" in artifact_sec
  assert "openspec/" in artifact_sec

  support_sec = _section("Support Status & Contributing Other Harnesses")
  assert "**Scion**" in support_sec
  assert "Phase 1 Experimental" in support_sec
  assert "egm-brainstorm" in support_sec
  assert "egm-draft" in support_sec
  assert "egm-review" in support_sec
  assert "two harnesses" in support_sec
  assert "scion templates sync" in support_sec
  assert "project scope" in support_sec or "project-scope" in support_sec
  assert scion_url in support_sec
  assert "https://github.com/google/elephant-goldfish-model/blob/main/TESTING.md#harness-test-record" in support_sec


def test_testing_md_scion_record(repo_root: Path) -> None:
  """Verifies TESTING.md Scion verification playbook and harness test record."""
  testing_path = repo_root / "TESTING.md"
  assert testing_path.is_file()
  assert not testing_path.is_symlink()
  raw_bytes = testing_path.read_bytes()
  assert len(raw_bytes) <= MAX_FILE_BYTES
  assert b"\r" not in raw_bytes
  text = testing_path.read_text(encoding="utf-8")

  def _section(heading: str) -> str:
    marker = f"\n## {heading}\n"
    assert marker in text, f"Missing section: ## {heading}"
    return text.split(marker, 1)[1].split("\n## ", 1)[0]

  scion_adapter_sec = _section("Scion Adapter Verification")
  assert "python3 scripts/sync_scion_templates.py --check" in scion_adapter_sec
  assert "pytest tests/unit/test_scion.py" in scion_adapter_sec
  assert "Rung 1: Provision Smoke" in scion_adapter_sec or "Provision Smoke" in scion_adapter_sec
  assert "Rung 2: Harness Preflight" in scion_adapter_sec or "Harness Preflight" in scion_adapter_sec
  assert "Rung 3" in scion_adapter_sec and "egm-brainstorm" in scion_adapter_sec and "egm-draft" in scion_adapter_sec and "egm-review" in scion_adapter_sec
  assert "Rung 4" in scion_adapter_sec or "Dogfood" in scion_adapter_sec
  assert "[Scion guide](docs/scion.md)" in scion_adapter_sec

  # Locate Harness Test Record table and find Scion row
  harness_record_sec = _section("Harness Test Record")
  lines = harness_record_sec.splitlines()
  scion_row = None
  for line in lines:
    if line.startswith("| Scion |"):
      scion_row = line
      break
  assert scion_row is not None, "Missing Scion row in TESTING.md ## Harness Test Record table"

  # Split pipe-delimited cells (ignoring leading/trailing empty cells from outer pipes)
  cells = [c.strip() for c in scion_row.split("|")[1:-1]]
  assert len(cells) == 10, f"Expected exactly 10 columns in Scion harness test record row, got {len(cells)}: {cells}"

  # Columns: Harness | Version | Date | Install | Brainstorm | Draft | Review | Parent-turn isolation | Instruction-file exclusion | Notes
  assert cells[0] == "Scion"
  assert "Phase 1 Experimental" in cells[1]
  assert len(cells[2]) > 0  # Date is non-empty
  assert cells[3] == "Not run"
  assert cells[4] == "Not run"
  assert cells[5] == "Not run"
  assert cells[6] == "Not run"
  assert cells[7] == "Not tested"
  assert cells[8] == "Not tested"
  assert "scripts/sync_scion_templates.py --check" in cells[9]
  assert "pytest tests/unit/test_scion.py" in cells[9]
  assert "[Scion guide](docs/scion.md)" in cells[9]
