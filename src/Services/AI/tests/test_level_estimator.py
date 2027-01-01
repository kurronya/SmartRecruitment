from datetime import date

import pytest

from services.level_estimator import estimate_level, scan_date_ranges, union_years, years_mentioned, years_to_level

TODAY = date(2026, 12, 22)


def years(text, anchor="cv_max_year"):
    return union_years(scan_date_ranges(text, present_anchor=anchor, today=TODAY).kept)


@pytest.mark.parametrize("text,expected", [
    ("Software Engineer, Acme, Jan 2015 - Mar 2018. Developer, Beta, 2018 - Present. Education: 2010 - 2014 Bachelor University", 4.0),
    ("QA Engineer 03/2015 - 05/2018 at Foo", 3.25),
    ("Developer 2016-2018 and Tester 2017 - 2020", 4.0),
    ("Scrum Master at Foo 2016 - 2019. Internal tools developer 2019 - 2021", 5.0),
    ("Intern at X 2016 - 2017 then Developer at Y 2017 - 2020", 3.0),
    ("ExperienceMar 2011toCurrent Engineer Foo 11/2001to03/2011 Engineer Bar", 10.33),
    ("Developer at Y 2017 - 2020. SAP ABAP Developer internIBM Feb 2015toJul 2015", 3.0),
    ("Internal tools developer 2016 - 2019", 3.0),
])
def test_union_years_cv_max_year_mode(text, expected):
    assert years(text) == pytest.approx(expected, abs=0.05)


def test_education_only_gives_no_ranges():
    assert years("2012 - 2016 BSc Computer Science, State University") is None


def test_today_mode_counts_ongoing_job_up_to_today():
    y = years("Developer at Foo Jan 2020 - Present", anchor="today")
    assert y == pytest.approx(2026 + 11 / 12 - 2020, abs=0.01)


def test_cv_max_year_mode_gives_ongoing_job_at_least_one_year():
    assert years("Developer at Foo 2015 - Present", anchor="cv_max_year") == pytest.approx(1.0)


def test_years_mentioned():
    assert years_mentioned("I have 6+ years of experience") == 6
    assert years_mentioned("18 months of Java") == pytest.approx(1.5)
    assert years_mentioned("I am 25 years old") is None


def test_years_to_level_boundaries():
    assert [years_to_level(y) for y in (0.9, 1.0, 2.9, 3.0, 4.9, 5.0)] == [0, 1, 1, 2, 2, 3]


def test_date_ranges_take_priority_over_stated_years():
    text = ("Senior engineer with 12 years of experience. Developer at Foo 2018 - 2019. Developer at Bar 2019 - 2020. "
            "Skills python sql docker api backend testing agile scrum git linux")
    r = estimate_level(text, present_anchor="cv_max_year", today=TODAY)
    assert r.method == "date_ranges" and r.level == "Junior"
    assert any("dated history" in n for n in r.notes)


def test_stated_years_used_when_no_dates():
    r = estimate_level("Backend developer with 6 years of experience in Java and SQL, working with microservices every day.")
    assert r.method == "mentioned_years" and r.level == "Senior"


def test_fallback_model_used_only_when_nothing_else():
    class Fake:
        name = "fake"
        def predict_proba(self, text):
            return [0.1, 0.2, 0.6, 0.1]
    r = estimate_level("Recent graduate who enjoys building web applications with python and flask in a small team project.", fallback=Fake())
    assert r.method == "model" and r.level == "Middle" and r.probabilities["Middle"] == pytest.approx(0.6)


def test_no_information_and_no_fallback_returns_none():
    r = estimate_level("Passionate developer who loves clean code, open source and learning new frameworks every single week.")
    assert r.level is None and r.method == "insufficient_information"


def test_near_boundary_flag():
    r = estimate_level("Developer 2015 - 2020 Foo and Developer 2020 - 2021 Bar. " + "python " * 40, present_anchor="cv_max_year")
    assert r.years_estimate == pytest.approx(6.0, abs=0.05) and r.near_boundary is False
    r2 = estimate_level("Developer 2015 - 2019 Foo and Developer 2019 - 2020 Bar. " + "python " * 40, present_anchor="cv_max_year")
    assert r2.years_estimate == pytest.approx(5.0, abs=0.05) and r2.near_boundary is True
