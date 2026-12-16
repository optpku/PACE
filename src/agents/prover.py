"""Prover role: fixed instructions, current task assembly and execution."""

from __future__ import annotations

from typing import Any

from pace.runtime.prompts import render_prompt_template, scoped_finding_review, standard_research


def compose_dependency_task(**kwargs: Any) -> tuple[str, str]:
    from pace.artifacts.results import write_dependency_manifest

    lean = standard_research(kwargs["workdir"])
    ref, entries = write_dependency_manifest(**kwargs, pin_versions=lean)
    if entries and scoped_finding_review(kwargs["workdir"]):
        return ref, (
            f"The Host's versioned dependency index is `{ref}`. An application entry covers only "
            "the named obligation or its commissioned use, with the recorded premises and limits. Use the original and the checked scope, "
            "cite the relevant section, and prove any new connection."
        )
    if lean:
        return ref, (f"Selected checked dependencies and their versioned receipts: `{ref}`."
                     if entries else "No checked finding dependency was selected.")
    rows = [
        f"| {row['finding_id']} | `{row['source_ref']}` lines 1–{row['source_lines'][1]} | `{row['verification_ref']}` |"
        for row in entries
    ]
    if not rows:
        rows = ["| None | No checked finding dependency is available. | — |"]
    return ref, render_prompt_template(
        "prover/dependencies.md",
        workdir=kwargs["workdir"],
        table="\n".join(rows),
        manifest_ref=ref,
    )
