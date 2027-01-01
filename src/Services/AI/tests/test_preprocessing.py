from services.preprocessing import scrub


def test_scrub_removes_contact_info_but_keeps_year_ranges():
    out = scrub("mail a.b@x.com call +84 912 345 678 see https://x.io/a Engineer 2012 - 2022 ok")
    assert "@" not in out and "912" not in out and "http" not in out
    assert "2012 - 2022" in out


def test_scrub_collapses_whitespace():
    assert scrub("a\n\n  b\t c") == "a b c"
