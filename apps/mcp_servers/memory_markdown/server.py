import re
from pathlib import Path

from fastmcp import FastMCP

from apps.shared.config import get_settings


class SectionNotFoundError(Exception):
    pass


_HEADING_RE = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)


class MemoryStore:
    """Filesystem-backed markdown memory store with H2 sections."""

    def __init__(self, data_dir: Path):
        self.data_dir = data_dir

    def _path(self, project: str, agent: str) -> Path:
        return self.data_dir / "projects" / project / f"{agent}.md"

    def _ensure_file(self, project: str, agent: str) -> Path:
        p = self._path(project, agent)
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.exists():
            p.write_text(f"# {agent.title()} Memory: {project}\n")
        return p

    def read_full(self, project: str, agent: str) -> str:
        return self._ensure_file(project, agent).read_text()

    def _split_sections(self, text: str) -> list[tuple[str | None, str]]:
        """Return list of (section_name_or_None, body_including_heading)."""
        positions = [(m.start(), m.group(1)) for m in _HEADING_RE.finditer(text)]
        if not positions:
            return [(None, text)]
        out: list[tuple[str | None, str]] = []
        if positions[0][0] > 0:
            out.append((None, text[: positions[0][0]]))
        for i, (start, name) in enumerate(positions):
            end = positions[i + 1][0] if i + 1 < len(positions) else len(text)
            out.append((name, text[start:end]))
        return out

    def read_section(self, project: str, agent: str, section: str) -> str:
        text = self.read_full(project, agent)
        for name, body in self._split_sections(text):
            if name == section:
                # Strip the heading line itself
                return body.split("\n", 1)[1] if "\n" in body else ""
        raise SectionNotFoundError(f"Section {section!r} not in {project}/{agent}.md")

    def write_section(self, project: str, agent: str, section: str, content: str) -> None:
        # NOTE: mtime-based conflict detection deferred to Plan 2 — Plan 1 uses a
        # single cron job with no concurrent writers.
        text = self.read_full(project, agent)
        sections = self._split_sections(text)
        new_block = f"## {section}\n{content if content.endswith('\n') else content + '\n'}"
        replaced = False
        rebuilt: list[str] = []
        for name, body in sections:
            if name == section:
                rebuilt.append(new_block)
                replaced = True
            else:
                rebuilt.append(body)
        if not replaced:
            rebuilt.append(new_block)
        out = "".join(rebuilt)
        if not out.endswith("\n"):
            out += "\n"
        self._path(project, agent).write_text(out)

    def append_section(self, project: str, agent: str, section: str, line: str) -> None:
        try:
            existing = self.read_section(project, agent, section)
        except SectionNotFoundError:
            existing = ""
        line_with_nl = line if line.endswith("\n") else line + "\n"
        self.write_section(project, agent, section, existing + line_with_nl)


# FastMCP exposure
mcp = FastMCP("memory-markdown")


def _store() -> MemoryStore:
    return MemoryStore(data_dir=get_settings().data_dir)


@mcp.tool
def read_section(project: str, agent: str, section: str) -> str:
    """Read content of an H2 section. Raises if missing."""
    return _store().read_section(project, agent, section)


@mcp.tool
def write_section(project: str, agent: str, section: str, content: str) -> dict:
    """Replace section content (creates section if missing)."""
    _store().write_section(project, agent, section, content)
    return {"ok": True}


@mcp.tool
def append_section(project: str, agent: str, section: str, line: str) -> dict:
    """Append a single line to a section (creates section if missing)."""
    _store().append_section(project, agent, section, line)
    return {"ok": True}


@mcp.tool
def read_full(project: str, agent: str) -> str:
    """Return the entire file contents."""
    return _store().read_full(project, agent)


if __name__ == "__main__":
    mcp.run()
