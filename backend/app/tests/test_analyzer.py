from pathlib import Path
from app.services.analyzer import analyze_repository, get_impact

def test_demo_analysis(tmp_path):
    (tmp_path / "main.py").write_text("from service import run\ndef start():\n    run()\n")
    (tmp_path / "service.py").write_text("def run():\n    return 1\n")
    result = analyze_repository(".", tmp_path, 100, 100000)
    assert result["metrics"]["files"] == 2
    assert result["metrics"]["dependencies"] == 1
    impact = get_impact("service")
    assert "main" in impact["transitive_dependents"]
