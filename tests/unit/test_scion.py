# Copyright 2026 Google LLC.
# SPDX-License-Identifier: Apache-2.0

"""Offline contracts for the Scion runtime skill and mirrored resources."""

from pathlib import Path
import re

import yaml

MAX_BODY_BYTES = 24_000
MAX_FILE_BYTES = 4 * 1024 * 1024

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

ALLOWED_WORKER_YAML_KEYS = {"schema_version", "description", "agent_instructions"}
FORBIDDEN_WORKER_YAML_KEYS = {"harness", "harness_config", "explicit_workspace", "config_dir"}
IGNORED_WORKER_ENV_KEYS = {"image", "resources", "volumes", "kubernetes", "hub", "telemetry"}
DISALLOWED_MODEL_PIN_KEYS = {"model", "default_harness_config"}
EXCLUDED_ORCHESTRATOR_TEMPLATES = ("egm-synthesizer", "egm-bootstrap-orchestrator")
DISALLOWED_CLI_SNIPPETS = ("scion start", "scion message", "sciontool status", "scion look", "scion delete")
SLICE_GOLDFISH_WORKERS = {
    "egm-zoom-out": "agents/zoom_out.md",
    "egm-comprehension": "agents/comprehension.md",
    "egm-design": "agents/design_critic.md",
    "egm-implementation-readiness": "agents/implementation_readiness.md",
    "egm-codebase-details": "agents/codebase_details.md",
    "egm-structural": "agents/structural.md",
}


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
  """Verifies egm-zoom-out and egm-comprehension worker scion-agent.yaml contracts."""
  templates_root = repo_root / "adapters/scion/templates"
  for worker, canonical_rel in SLICE_GOLDFISH_WORKERS.items():
    worker_dir = templates_root / worker
    assert worker_dir.is_dir(), f"Missing worker template directory: {worker_dir}"
    contents = sorted([p.name for p in worker_dir.iterdir() if p.is_file() or p.is_dir()])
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
  """Verifies egm-zoom-out and egm-comprehension agents.md wrapper and verbatim body."""
  templates_root = repo_root / "adapters/scion/templates"
  for worker, canonical_rel in SLICE_GOLDFISH_WORKERS.items():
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
    assert not (templates_root / orch).exists(), f"Orchestrator template must not exist yet: {orch}"

  for item in templates_root.iterdir():
    if item.is_dir():
      assert item.name in SLICE_GOLDFISH_WORKERS, f"Unexpected template directory: {item.name}"

  for worker in SLICE_GOLDFISH_WORKERS:
    worker_dir = templates_root / worker
    for p in worker_dir.rglob("*"):
      assert not p.is_symlink(), f"Symlink forbidden under template: {p}"
      if p.is_file():
        assert p.stat().st_size <= MAX_FILE_BYTES

  for skill_dir in (repo_root / "adapters/scion/skills").iterdir():
    if skill_dir.is_dir():
      assert not (skill_dir / "SKILL.md").exists() or skill_dir.name == "egm-scion-runtime"

  for worker in SLICE_GOLDFISH_WORKERS:
    yaml_path = templates_root / worker / "scion-agent.yaml"
    if yaml_path.is_file():
      cfg = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
      if isinstance(cfg, dict):
        assert set(cfg.keys()).isdisjoint(
            DISALLOWED_MODEL_PIN_KEYS | FORBIDDEN_WORKER_YAML_KEYS | IGNORED_WORKER_ENV_KEYS
        )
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
