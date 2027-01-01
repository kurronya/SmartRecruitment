from services.skills import explain_match, extract_skills


def test_extract_skills_handles_special_names():
    s = extract_skills("Senior C# and .NET Core developer, ASP.NET, SQL Server, Docker, CI/CD, REST APIs")
    assert {"c#", ".net", "sql server", "docker", "ci/cd", "rest api"} <= s
    assert "java" not in extract_skills("JavaScript only")


def test_explain_match():
    cv = "Python, Django, Docker, 4 years of experience in backend."
    jd = "We need Python, Kubernetes and Docker. 3+ years of experience."
    e = explain_match(cv, jd)
    assert e["matched_skills"] == ["docker", "python"]
    assert e["missing_skills"] == ["kubernetes"]
    assert "django" in e["extra_skills"]
    assert e["skill_coverage"] == 2 / 3
    assert e["cv_years_stated"] == 4 and e["jd_years_required"] == 3
