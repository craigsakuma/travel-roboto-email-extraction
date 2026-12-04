"""Spec drift checks (harness H10). Run: uv run pytest tests/harness/test_spec_index.py -q

The scope overview lists every other spec in its spec index. Each spec numbers its
decisions with its own prefix, as `### X12.` headings. These tests catch the mechanical
drift: a spec missing from the index, an ID defined twice, and a citation to an ID that
no spec defines. Whether two specs agree in substance is checked in review (open-pr).
"""

import re
from pathlib import Path

ROOT = Path(__file__).parents[2]
OVERVIEW = "2026-12-03-email-extraction-design.md"
HEADING = re.compile(r"^### ([A-Z]+)(\d+)\.", re.M)  # a decision, like `### D3.`


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def make_docs(tmp_path: Path, index_rows: list[str], specs: dict[str, str]) -> Path:
    """A minimal docs/superpowers folder: an overview defining D1 and D2, plus specs."""
    rows = "\n".join(f"| 2 | EXT-7 | `{name}` |" for name in index_rows)
    overview = (
        "# Overview\n\n### D1. First\n\n### D2. Second\n\n"
        f"## Spec index\n\n| Phase | Epic | Spec |\n|---|---|---|\n{rows}\n"
    )
    write(tmp_path / "specs" / OVERVIEW, overview)
    for name, text in specs.items():
        write(tmp_path / "specs" / name, text)
    return tmp_path


def index_names(overview: str) -> list[str] | None:
    """The spec file names in backticks under `## Spec index`, or None if it's missing."""
    match = re.search(r"^## Spec index\n(.*?)(?=^## |\Z)", overview, re.M | re.S)
    return re.findall(r"`([^`]+\.md)`", match.group(1)) if match else None


def find_drift(docs: Path) -> list[str]:
    """Every drift problem under a docs/superpowers-shaped folder; empty means none."""
    specs = sorted((docs / "specs").glob("*.md"))
    problems = []

    for folder in (docs / "specs", docs / "plans"):  # flat, so no file escapes the checks
        for path in sorted(folder.rglob("*.md")):
            if path.parent != folder:
                problems.append(f"{path.relative_to(docs)}: move it up; {folder.name}/ is flat")

    listed = index_names((docs / "specs" / OVERVIEW).read_text())
    if listed is None:
        problems.append(f"{OVERVIEW}: no '## Spec index' section")
    else:
        on_disk = {path.name for path in specs} - {OVERVIEW}
        for name in sorted(on_disk - set(listed)):
            problems.append(f"{name}: not listed in the spec index")
        for name in sorted(set(listed) - on_disk):
            problems.append(f"spec index names {name}, which doesn't exist")

    defined: dict[str, str] = {}  # decision ID -> file that defines it
    owner: dict[str, str] = {}  # prefix -> first file that uses it
    for path in specs:
        for prefix, number in HEADING.findall(path.read_text()):
            decision = prefix + number
            if decision in defined:
                first = defined[decision]
                problems.append(f"{decision} is defined in both {first} and {path.name}")
            defined.setdefault(decision, path.name)
            if owner.setdefault(prefix, path.name) != path.name:
                problem = f"prefix {prefix} is used by both {owner[prefix]} and {path.name}"
                if problem not in problems:
                    problems.append(problem)

    if owner:
        prefixes = "|".join(sorted(owner, key=len, reverse=True))
        citation = re.compile(rf"\b(?:{prefixes})\d+\b")
        for path in specs + sorted((docs / "plans").glob("*.md")):
            cited = set(citation.findall(path.read_text()))
            problems += [
                f"{path.relative_to(docs)}: cites {decision}, which no spec defines"
                for decision in sorted(cited - set(defined))
            ]
    return problems


def test_repo_docs_have_no_drift():
    assert find_drift(ROOT / "docs" / "superpowers") == []


def test_clean_minimal_docs(tmp_path):
    docs = make_docs(tmp_path, ["core.md"], {"core.md": "### C1. Fields\n\nPer D1 and C1.\n"})
    assert find_drift(docs) == []


def test_unlisted_spec(tmp_path):
    docs = make_docs(tmp_path, [], {"core.md": "### C1. Fields\n"})
    problems = find_drift(docs)
    assert len(problems) == 1
    assert "core.md" in problems[0]


def test_index_names_missing_file(tmp_path):
    docs = make_docs(tmp_path, ["gone.md"], {})
    problems = find_drift(docs)
    assert len(problems) == 1
    assert "gone.md" in problems[0]


def test_duplicate_id(tmp_path):
    specs = {"a.md": "### C1. One\n", "b.md": "### C1. Other\n"}
    problems = find_drift(make_docs(tmp_path, ["a.md", "b.md"], specs))
    assert any("C1" in problem for problem in problems)


def test_prefix_in_two_specs(tmp_path):
    specs = {"a.md": "### C1. One\n", "b.md": "### C2. Two\n"}
    problems = find_drift(make_docs(tmp_path, ["a.md", "b.md"], specs))
    assert len(problems) == 1
    assert "prefix C" in problems[0]


def test_dangling_reference_in_spec(tmp_path):
    docs = make_docs(tmp_path, ["core.md"], {"core.md": "Per D12, the coordinator decides.\n"})
    problems = find_drift(docs)
    assert len(problems) == 1
    assert "core.md" in problems[0] and "D12" in problems[0]


def test_dangling_reference_in_plan(tmp_path):
    docs = make_docs(tmp_path, ["core.md"], {"core.md": "### C1. Fields\n"})
    write(docs / "plans" / "plan.md", "Build the schemas per C7.\n")
    problems = find_drift(docs)
    assert len(problems) == 1
    assert "plan.md" in problems[0] and "C7" in problems[0]


def test_file_in_subfolder(tmp_path):
    docs = make_docs(tmp_path, [], {})
    write(docs / "specs" / "phase2" / "core.md", "### C1. Fields\n")
    write(docs / "plans" / "old" / "plan.md", "Per D1.\n")
    problems = find_drift(docs)
    assert len(problems) == 2
    assert any("phase2/core.md" in problem for problem in problems)
    assert any("old/plan.md" in problem for problem in problems)


def test_look_alikes_are_not_flagged(tmp_path):
    text = "### C1. Fields\n\nSee EXT-4, prompt v1, the year 2026, and cell A1.\n"
    assert find_drift(make_docs(tmp_path, ["core.md"], {"core.md": text})) == []


def test_missing_index_section(tmp_path):
    write(tmp_path / "specs" / OVERVIEW, "# Overview\n\n### D1. First\n")
    problems = find_drift(tmp_path)
    assert len(problems) == 1
    assert "Spec index" in problems[0]
