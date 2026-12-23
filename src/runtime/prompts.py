from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from importlib.metadata import Distribution
from pathlib import Path, PurePosixPath

from pace.artifacts.workspace import current_turn, path_has_symlink_component, turn_settings, work_ref

_TOKEN = re.compile(r"\{\{([a-z][a-z0-9_]*)\}\}")
_PACKAGED_RESOURCES = Path(__file__).resolve().parents[1] / "resources"


def prompt_root(workdir: Path) -> Path:
    """Return the prompt snapshot owned by this run."""

    return Path(workdir).resolve() / work_ref(workdir, "resources") / "prompts"


def _manifest(workdir: Path, *, turn_id=None) -> dict:
    path = Path(workdir) / work_ref(workdir, "resources/manifest.json", turn_id=turn_id)
    return turn_settings(path, validate=_validate_protocol) or {}


def standard_workflow(workdir: Path, *, turn_id: str | None = None) -> bool:
    """Select the verification policy frozen by the owning turn."""
    return _manifest(workdir, turn_id=turn_id).get("resource_variant") == "standard"


def _research_manifest(workdir: Path) -> dict:
    turn = current_turn(workdir)
    policy = turn_settings(Path(workdir) / "work" / turn / "state/research_execution_policy.json")
    if policy is not None and policy["mode"] == "research":
        return _manifest(workdir, turn_id=turn)
    return {}


def standard_research(workdir: Path) -> bool:
    return _research_manifest(workdir).get("resource_variant") == "standard"


_SHARED_GUIDE = "prompts/director/shared_research.md"


def research_graph_mode(workdir: Path, *, snapshot_only=False) -> str | None:
    """The role harness is built before the execution policy is written."""
    manifest = _manifest(workdir) if snapshot_only else _research_manifest(workdir)
    mode = manifest.get("research_graph")
    if mode and not (prompt_root(workdir).parent / _SHARED_GUIDE).is_file():
        raise ValueError(f"resource snapshot is incomplete: {_SHARED_GUIDE}")
    return mode


def reporter_reads_originals(workdir: Path) -> bool:
    """Frozen v5 turns retain the delivery-only shortcut for unannotated originals."""
    return _manifest(workdir).get("research_handoff") == "decision/v6"


def rci_local_handoff_template(workdir: Path) -> str | None:
    """Earlier turns keep the RCI input and delivery contract in their snapshot."""
    ref = "rci/shared/local_handoff.md"
    return ref if standard_research(workdir) and (prompt_root(workdir) / ref).is_file() else None


def scope_aware_dispatch(workdir: Path) -> bool:
    """Use the dispatch contract installed with this research turn."""
    return standard_research(workdir) and (prompt_root(workdir) / "director/interim_assembly.md").is_file()


def scoped_finding_review(workdir: Path) -> bool:
    """Select the local review contract shipped in this research turn's snapshot."""
    return standard_research(workdir) and (prompt_root(workdir) / "finding_verifier/scoped_review.md").is_file()


def _validate_protocol(manifest: dict) -> None:
    if not isinstance(manifest, dict):
        raise ValueError("resource snapshot manifest must be a JSON object")
    variant = manifest.get("resource_variant")
    if (manifest.get("schema_version") != "resource_snapshot/v1"
            or variant not in {"standard", "weak"}
            or manifest.get("verification_policy") != ("on_demand/v1" if variant == "standard" else "detailed/v1")):
        raise ValueError("unsupported resource snapshot protocol; use this run's original PACE version")
    files = manifest.get("files", [])
    if not isinstance(files, list) or not all(isinstance(ref, str) for ref in files):
        raise ValueError("invalid resource snapshot file list")
    mode = manifest.get("research_graph")
    guide = _SHARED_GUIDE in files
    if (mode is not None and mode != ("methods" if variant == "standard" else "planner")) or guide != (mode is not None):
        raise ValueError("unsupported research graph snapshot; use this run's original PACE version")


def skill_index_ref(workdir: Path) -> str | None:
    """Locate the current turn's shared method catalog."""

    ref = work_ref(workdir, "resources/skills/README.md")
    return ref if (Path(workdir) / ref).is_file() else None


def project_skill_paths(workdir: Path) -> tuple[Path | None, list[str]]:
    """List project-owned methods without changing Codex's Skill discovery."""
    configured_root = os.environ.get("PACE_PROJECT_SKILLS_ROOT")
    if not configured_root:
        return None, []
    project = Path(configured_root)
    if not project.is_absolute():
        return None, []
    project = project.resolve()
    if not workdir.is_relative_to(project):
        return None, []

    entries = sorted(
        entry.as_posix()
        for directory in (project / ".agents/skills", project / "skills")
        if directory.is_dir() and directory.resolve() == directory
        for entry in directory.rglob("SKILL.md")
        if entry.is_file() and entry.resolve() == entry
    )
    if not entries:
        return None, []
    return project, entries


def _installed_resource_files() -> list[Path] | None:
    """Use the owning wheel's RECORD, even when a checkout is on sys.path."""
    location = _PACKAGED_RESOURCES.parent.parent
    for dist in Distribution.discover(name="pace-proof-agent", path=[str(location)]):
        if Path(str(dist.locate_file("pace/resources"))).resolve() == _PACKAGED_RESOURCES:
            files = [Path(str(dist.locate_file(item))) for item in dist.files or ()
                     if item.parts[:2] == ("pace", "resources")]
            if files:
                return files
    return None  # Source checkouts and editable installs use their resource tree.


def reasatlas_skill_dir() -> Path | None:
    """An explicit setting overrides the optional per-user installation."""
    external = os.environ.get("PACE_REASATLAS_SKILL_DIR")
    if external is not None:
        return Path(external.strip()).expanduser().resolve() if external.strip() else None
    default = Path.home() / ".config" / "pace" / "skills" / "reasatlas-query"
    return default if default.is_dir() else None


def materialize_run_resources(
    workdir: Path,
    *,
    resource_variant: str,
    destination: Path | None = None,
    include_reasatlas: bool = True,
) -> None:
    """Create one complete resource snapshot before any model call."""

    if resource_variant not in {"standard", "weak"}:
        raise ValueError(f"unknown resource variant: {resource_variant}")
    atlas = reasatlas_skill_dir() if include_reasatlas else None
    if atlas is not None:
        for relative in ("SKILL.md", "scripts/query.py"):
            if not (atlas / relative).is_file():
                raise ValueError(f"PACE_REASATLAS_SKILL_DIR is missing {relative}: {atlas}")
        if any(path.is_symlink() for path in atlas.rglob("*")):
            raise ValueError("PACE_REASATLAS_SKILL_DIR must contain regular files, not symlinks")
    destination = destination or (Path(workdir).resolve() / work_ref(workdir, "resources"))
    if destination.exists():
        raise FileExistsError(f"resource snapshot already exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=f".{destination.name}-", dir=destination.parent))
    sources = [
        (_PACKAGED_RESOURCES / "prompts", destination / "prompts"),
        (_PACKAGED_RESOURCES / "skills", destination / "skills"),
        (_PACKAGED_RESOURCES / "templates", destination / "templates"),
    ]
    if atlas is not None:
        sources.append((atlas, destination / "skills" / "reasatlas-query"))
    try:
        installed = _installed_resource_files()
        for source, target in sources:
            paths = (source.rglob("*") if installed is None or source == atlas else
                     (path for path in installed if path.is_relative_to(source)))
            for path in sorted(paths):
                if not path.is_file() or path.suffix not in {
                    ".md",
                    ".json",
                    ".py",
                    ".yaml",
                    ".sty",
                }:
                    continue
                relative = path.relative_to(source)
                if (resource_variant == "standard" and source == _PACKAGED_RESOURCES / "prompts"
                        and relative.parts[0] == "planner"):
                    continue
                if source == _PACKAGED_RESOURCES / "prompts" and path.name.endswith(
                    (".standard.md", ".weak.md")
                ):
                    if not path.name.endswith(f".{resource_variant}.md"):
                        continue
                    relative = relative.with_name(
                        path.name.removesuffix(f".{resource_variant}.md") + ".md"
                    )
                output = temporary / target.relative_to(destination) / relative
                output.parent.mkdir(parents=True, exist_ok=True)
                with output.open("xb") as stream:
                    stream.write(path.read_bytes())
        manifest = {
            "schema_version": "resource_snapshot/v1",
            "resource_variant": resource_variant,
            "verification_policy": "on_demand/v1" if resource_variant == "standard" else "detailed/v1",
            "files": sorted(
                path.relative_to(temporary).as_posix()
                for path in temporary.rglob("*")
                if path.is_file()
            ),
        }
        if resource_variant == "standard":
            manifest["research_handoff"] = "decision/v6"
        manifest["research_graph"] = "methods" if resource_variant == "standard" else "planner"
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        temporary.rename(destination)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)


def validate_resource_snapshot(destination: Path, *, resource_variant: str) -> None:
    """A new initialization reuses only a complete, explicitly committed snapshot."""
    manifest = json.loads((destination / "manifest.json").read_text(encoding="utf-8"))
    required = {
        "prompts/orientation/extraction.md",
        "prompts/orientation/assessment.md",
        "prompts/director/role.md",
        "prompts/kernel/role.md",
        "prompts/kernel/receipt_correction.md",
        "prompts/kernel/publication.md",
        "templates/neurips2026/neurips_2026.sty",
        "skills/direct-proving-and-gap-closure/SKILL.md",
    }
    _validate_protocol(manifest)
    standard = manifest["resource_variant"] == "standard"
    if manifest.get("research_handoff") not in ({"decision/v5", "decision/v6"} if standard else {None}):
        raise ValueError("unsupported resource snapshot protocol; use this run's original PACE version")
    files = manifest.get("files", [])
    if "research_graph" in manifest:
        required.update({"prompts/reporter/decision_role.md", "prompts/reporter/decision_task.md",
                         "prompts/reporter/decision_correction.md"})
    if standard and _SHARED_GUIDE in files:
        required.update({"prompts/director/catalog.md", "prompts/director/dispatch.md"})
        if "prompts/director/calling/planner.md" in files:
            raise ValueError("conflicting Director protocols in resource snapshot")
    else:
        required.add("prompts/director/calling/planner.md")
        if standard:
            required.add("prompts/planner/relations.md")
    if standard:
        required.update({
            "prompts/director/candidate_scope.md", "prompts/auditor/research.md",
            "prompts/kernel/research.md",
            "prompts/prover/task.md", "prompts/reporter/decision_role.md",
        })
    required.update(
        {
            "skills/README.md",
            "skills/rci-investigation/SKILL.md",
            "skills/rci-investigation/references/rci_search_core.md",
        }
    )
    if (
        manifest.get("resource_variant") != resource_variant
        or not required.issubset(files)
    ):
        raise ValueError("resource snapshot manifest differs from the saved policy")
    for ref in files:
        path = Path(ref)
        if (
            path.is_absolute()
            or ".." in path.parts
            or path_has_symlink_component(destination, destination / path)
            or not (destination / path).is_file()
        ):
            raise ValueError(f"resource snapshot is incomplete: {ref}")


def load_prompt_template(name: str, *, workdir: Path, resource_root: Path | None = None) -> str:
    """Load one Markdown template from the committed run snapshot."""

    path = PurePosixPath(str(name or ""))
    if not path.parts or path.is_absolute() or ".." in path.parts:
        raise ValueError("prompt template name must be a relative resource path")
    resource = (resource_root or prompt_root(workdir)).joinpath(*path.parts)
    if not resource.is_file():
        raise FileNotFoundError(f"prompt template is missing: {path.as_posix()}")
    return resource.read_text(encoding="utf-8")


def render_prompt_template(
    name: str, *, workdir: Path, resource_root: Path | None = None, **values: object
) -> str:
    """Render explicit ``{{token}}`` placeholders without format semantics."""

    template = load_prompt_template(name, workdir=workdir, resource_root=resource_root)
    required = set(_TOKEN.findall(template))
    missing = sorted(required - set(values))
    extra = sorted(set(values) - required)
    if missing or extra:
        raise ValueError(
            f"prompt template bindings differ for {name}: "
            f"missing={missing}, extra={extra}"
        )
    return _TOKEN.sub(lambda match: str(values[match.group(1)]), template)


def is_prompt_resource(path: Path, *, workdir: Path) -> bool:
    """Include writing-task resource snapshots as well as the turn snapshot."""
    root = Path(workdir).resolve()
    path = path.resolve()
    if not path.is_relative_to(root):
        return False
    parts = path.relative_to(root).parts
    return any(
        parts[index : index + 2] == ("resources", "prompts")
        for index in range(len(parts) - 1)
    )
