"""Parse the statute XML into plain dataclasses.

Keeps the code > title > chapter > section hierarchy and every <ref> cross-reference.
Only the standard library is used.
"""
from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from pathlib import Path

DEFAULT_XML = Path(__file__).resolve().parent.parent / "data" / "northfield_code.xml"


def clean(text: str | None) -> str:
    """Collapse all whitespace (including line breaks) to single spaces."""
    return " ".join((text or "").split())


@dataclass
class Ref:
    target: str            # e.g. "12-1-104"
    resolved: bool = False  # True if the target section exists in the data


@dataclass
class Section:
    num: str
    heading: str
    status: str             # "repealed", or "in force" when the XML gives no status
    status_given: bool      # False means "in force" is our assumption
    text: str               # plain text; <ref to="X"/> is rendered inline as "§X"
    refs: list[Ref]
    title_num: str
    title_name: str
    chapter_num: str
    chapter_name: str

    @property
    def is_repealed(self) -> bool:
        return self.status.lower() == "repealed"


@dataclass
class Chapter:
    num: str
    name: str
    sections: list[Section] = field(default_factory=list)


@dataclass
class Title:
    num: str
    name: str
    chapters: list[Chapter] = field(default_factory=list)


@dataclass
class Code:
    jurisdiction: str
    titles: list[Title] = field(default_factory=list)
    root_attributes: dict[str, str] = field(default_factory=dict)

    def all_sections(self) -> list[Section]:
        """Every section in document order (duplicates kept, so they can be reported)."""
        return [s for t in self.titles for c in t.chapters for s in c.sections]

    def section(self, num: str) -> Section | None:
        return next((s for s in self.all_sections() if s.num == num), None)

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2)


def _section_text(elem: ET.Element) -> tuple[str, list[Ref]]:
    """Rebuild a section's text from mixed content.

    ElementTree puts the text before the first child in `elem.text` and the text after
    each child in `child.tail`. Reading only `elem.text` would silently drop everything
    after the first <ref>.
    """
    parts = [elem.text or ""]
    refs: list[Ref] = []
    for child in elem:
        if child.tag == "ref":
            target = clean(child.get("to")).replace(" ", "")  # "12-1- 104" -> "12-1-104"
            refs.append(Ref(target))
            parts.append(f"§{target}")
        else:  # unknown inline tag: keep its text so nothing is lost
            parts.append("".join(child.itertext()))
        parts.append(child.tail or "")
    return clean("".join(parts)), refs


def parse_code(source: str | Path = DEFAULT_XML) -> Code:
    """Parse an XML file path, or an XML string starting with '<'."""
    if isinstance(source, str) and source.lstrip().startswith("<"):
        root = ET.fromstring(source)
    else:
        root = ET.parse(source).getroot()

    code = Code(jurisdiction=clean(root.get("state")), root_attributes=dict(root.attrib))
    for t in root.findall("title"):
        title = Title(clean(t.get("num")), clean(t.get("name")))
        for c in t.findall("chapter"):
            chapter = Chapter(clean(c.get("num")), clean(c.get("name")))
            for s in c.findall("section"):
                text, refs = _section_text(s)
                status = clean(s.get("status"))
                chapter.sections.append(Section(
                    num=clean(s.get("num")),
                    heading=clean(s.get("heading")),
                    status=status or "in force",
                    status_given=bool(status),
                    text=text,
                    refs=refs,
                    title_num=title.num,
                    title_name=title.name,
                    chapter_num=chapter.num,
                    chapter_name=chapter.name,
                ))
            title.chapters.append(chapter)
        code.titles.append(title)

    known = {s.num for s in code.all_sections()}
    for s in code.all_sections():
        for ref in s.refs:
            ref.resolved = ref.target in known
    return code
