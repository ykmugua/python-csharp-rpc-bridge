from pathlib import Path
from runpy import run_path

fixture = run_path(str(Path(__file__).parent / "fixtures" / "business.py"))


def test_fixture_add():
    add = fixture["add"]
    assert add(2, 3) == 5
    assert add(-5, 5) == 0


def test_fixture_summarize_normal_and_empty_boundary():
    summarize = fixture["summarize"]
    assert summarize([1, 2, 3]) == [1, 2, 3]
    assert summarize([]) == []


def test_fixture_text_processor_normal_and_boundary():
    processor_type = fixture["TextProcessor"]
    processor = processor_type(lang="zh")
    assert processor.get_calls() == 0
    assert processor.normalize("  hi   there ") == "hi there"
    assert processor.get_calls() == 1
