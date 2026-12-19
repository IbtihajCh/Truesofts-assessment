from statute.parser import parse_code
from statute.validate import find_problems


def checks(code):
    return [(p.check, p.message) for p in find_problems(code)]


def test_finds_the_problems_in_the_real_data():
    found = checks(parse_code())
    names = [c for c, _ in found]
    assert any(c == "dangling_ref" and "12-1-109" in m for c, m in found)
    assert any(c == "repealed_with_text" and "12-1-105" in m for c, m in found)
    assert any(c == "numbering_gap" and "12-1-107" in m and "12-1-108" in m for c, m in found)
    assert "implicit_status" in names and "no_dates" in names
    assert "duplicate_number" not in names and "number_mismatch" not in names


def test_finds_duplicates_mismatches_and_empty_sections():
    xml = """<code state="X"><title num="1" name="T"><chapter num="1" name="C">
      <section num="1-1-1" heading="A">Text.</section>
      <section num="1-1-1" heading="B">Text.</section>
      <section num="2-9-3" heading="C"></section>
    </chapter></title></code>"""
    names = [c for c, _ in checks(parse_code(xml))]
    assert {"duplicate_number", "number_mismatch", "empty_section"} <= set(names)
