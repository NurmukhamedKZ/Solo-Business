from pathlib import Path

import pytest

from apps.mcp_servers.memory_markdown.server import (
    MemoryStore,
    SectionNotFoundError,
)


@pytest.fixture
def store(tmp_path: Path) -> MemoryStore:
    return MemoryStore(data_dir=tmp_path)


@pytest.fixture
def sample_md(tmp_path: Path) -> Path:
    p = tmp_path / "projects" / "kbtu" / "marketer.md"
    p.parent.mkdir(parents=True)
    p.write_text(
        "# Marketer Memory: kbtu\n"
        "\n"
        "## Brand & Voice\n"
        "- Tone: casual\n"
        "\n"
        "## Decisions Log\n"
        "- 2026-04-20 APPROVE: foo\n"
    )
    return p


def test_read_section_returns_content(store: MemoryStore, sample_md: Path):
    content = store.read_section("kbtu", "marketer", "Brand & Voice")
    assert "Tone: casual" in content


def test_read_missing_section_raises(store: MemoryStore, sample_md: Path):
    with pytest.raises(SectionNotFoundError):
        store.read_section("kbtu", "marketer", "ICP")


def test_write_section_replaces_existing(store: MemoryStore, sample_md: Path):
    store.write_section("kbtu", "marketer", "Brand & Voice", "- Tone: formal\n")
    content = store.read_section("kbtu", "marketer", "Brand & Voice")
    assert "formal" in content
    assert "casual" not in content
    # Other sections preserved
    decisions = store.read_section("kbtu", "marketer", "Decisions Log")
    assert "APPROVE: foo" in decisions


def test_append_section_adds_at_end_of_section(store: MemoryStore, sample_md: Path):
    store.append_section("kbtu", "marketer", "Decisions Log", "- 2026-04-25 REJECT: bar")
    content = store.read_section("kbtu", "marketer", "Decisions Log")
    assert "APPROVE: foo" in content
    assert "REJECT: bar" in content


def test_read_full_returns_entire_file(store: MemoryStore, sample_md: Path):
    full = store.read_full("kbtu", "marketer")
    assert full.startswith("# Marketer Memory")


def test_write_to_nonexistent_section_creates_it(store: MemoryStore, sample_md: Path):
    store.write_section("kbtu", "marketer", "ICP", "- Students 18-22\n")
    assert "Students 18-22" in store.read_section("kbtu", "marketer", "ICP")
