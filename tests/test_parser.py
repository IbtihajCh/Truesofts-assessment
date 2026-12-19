from statute.parser import parse_code


def test_hierarchy_is_kept():
    code = parse_code()
    assert code.jurisdiction == "Northfield"
    title = code.titles[0]
    chapter = title.chapters[0]
    assert (title.num, title.name) == ("12", "Business Licensing")
    assert (chapter.num, chapter.name) == ("1", "Food Vendors")
    assert [s.num for s in chapter.sections] == [f"12-1-10{i}" for i in range(1, 7)]
    assert code.section("12-1-104").chapter_name == "Food Vendors"


def test_text_after_a_ref_is_not_lost():
    s = parse_code().section("12-1-102")
    assert s.text == "A mobile food vendor shall obtain a license before operating. Fees are set in §12-1-104."


def test_refs_are_parsed_and_resolved():
    code = parse_code()
    assert [(r.target, r.resolved) for r in code.section("12-1-102").refs] == [("12-1-104", True)]
    assert [(r.target, r.resolved) for r in code.section("12-1-106").refs] == [("12-1-109", False)]


def test_status_defaults_to_in_force_and_is_marked_as_assumed():
    code = parse_code()
    assert code.section("12-1-105").is_repealed and code.section("12-1-105").status_given
    assert code.section("12-1-101").status == "in force"
    assert not code.section("12-1-101").status_given


def test_line_break_inside_ref_attribute_is_normalised():
    xml = """<code state="X"><title num="1" name="T"><chapter num="1" name="C">
      <section num="1-1-1" heading="H">See <ref to="1-1-
      2"/>.</section><section num="1-1-2" heading="H2">Text.</section>
    </chapter></title></code>"""
    s = parse_code(xml).section("1-1-1")
    assert s.refs[0].target == "1-1-2" and s.refs[0].resolved
    assert s.text == "See §1-1-2."
