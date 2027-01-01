import io

import joblib
from docx import Document
from fastapi.testclient import TestClient
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

import main

CV = ("Senior engineer. Software Engineer at Foo Jan 2012 - Mar 2016. Developer at Bar Apr 2016 - Dec 2019. "
      "Skills python sql docker api backend testing agile scrum git linux")
JD = "We are hiring a backend engineer with Python, Docker and Kubernetes. 3+ years of experience required."


def client():
    return TestClient(main.app)


def test_health_and_classify_level():
    with client() as c:
        assert c.get("/health").json()["status"] == "ok"
        r = c.post("/classify-level", json={"text": CV, "present_anchor": "cv_max_year"})
        assert r.status_code == 200
        body = r.json()
        assert body["method"] == "date_ranges" and body["level"] == "Senior"
        assert len(body["date_ranges"]) == 2 and body["years_estimate"] > 7


def test_classify_level_too_short_and_no_info():
    with client() as c:
        assert c.post("/classify-level", json={"text": "hi there"}).status_code == 422
        r = c.post("/classify-level", json={"text": "I enjoy building things with computers and learning new technologies together with my team."})
        assert r.status_code == 200 and r.json()["level"] is None and r.json()["method"] == "insufficient_information"


def test_explain_match():
    with client() as c:
        r = c.post("/explain-match", json={"cv_text": CV, "jd_text": JD}).json()
        assert r["matched_skills"] == ["docker", "python"] and r["missing_skills"] == ["kubernetes"]


def test_generate_embedding_with_fake_model(monkeypatch):
    monkeypatch.setattr(main.embedding_model, "generate_embedding", lambda text: [0.1, 0.2, 0.3])
    with client() as c:
        r = c.post("/generate-embedding", json={"text": "Python developer"}).json()
        assert r["embedding"] == [0.1, 0.2, 0.3] and r["dimension"] == 3 and r["model"]


def test_extract_text_endpoint():
    d = Document(); d.add_paragraph("Jane Doe Python developer")
    buf = io.BytesIO(); d.save(buf)
    with client() as c:
        r = c.post("/extract-text", files={"file": ("cv.docx", buf.getvalue(), "application/octet-stream")})
        assert r.status_code == 200 and "Jane Doe" in r.json()["text"]
        assert c.post("/extract-text", files={"file": ("cv.txt", b"x", "text/plain")}).status_code == 400
        assert c.post("/extract-text", files={"file": ("cv.pdf", b"", "application/pdf")}).status_code == 400


def test_api_key_required_when_configured(monkeypatch):
    monkeypatch.setenv("AI_SERVICE_API_KEY", "secret")
    from config import get_settings
    get_settings.cache_clear()
    with client() as c:
        assert c.get("/health").status_code == 200
        assert c.post("/explain-match", json={"cv_text": CV, "jd_text": JD}).status_code == 401
        assert c.post("/explain-match", json={"cv_text": CV, "jd_text": JD}, headers={"X-API-Key": "wrong"}).status_code == 401
        assert c.post("/explain-match", json={"cv_text": CV, "jd_text": JD}, headers={"X-API-Key": "secret"}).status_code == 200


def test_tfidf_fallback_is_used_when_no_dates_or_years(monkeypatch, tmp_path):
    art = tmp_path / "artifacts"; art.mkdir()
    texts = ["student learning python", "junior developer small projects", "middle developer led features",
             "senior architect led teams", "intern studying", "junior web", "middle backend", "senior principal"]
    y = [0, 1, 2, 3, 0, 1, 2, 3]
    vec = TfidfVectorizer().fit(texts); clf = LogisticRegression(max_iter=200).fit(vec.transform(texts), y)
    joblib.dump({"vectorizer": vec, "clf": clf, "levels": ["a", "b", "c", "d"]}, art / "tfidf_lr.joblib")
    monkeypatch.setenv("LEVEL_FALLBACK", "tfidf")
    from config import get_settings
    from services.fallback import get_fallback
    get_settings.cache_clear(); get_fallback.cache_clear()
    with client() as c:
        r = c.post("/classify-level", json={"text": "Passionate developer who loves clean code and learning new frameworks every single week with my team."}).json()
        assert r["method"] == "model" and r["level"] in ("Fresher/Intern", "Junior", "Middle", "Senior")
        assert abs(sum(r["probabilities"].values()) - 1) < 1e-6
        off = c.post("/classify-level", json={"text": "Passionate developer who loves clean code and learning new frameworks every single week with my team.", "use_model_fallback": False}).json()
        assert off["method"] == "insufficient_information"
