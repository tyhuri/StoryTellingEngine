import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
import urllib.request


ROOT = Path(__file__).resolve().parents[1]
RUNNER_PATH = ROOT / "benchmarks" / "story_quality" / "run.py"


def load_runner(app_module):
    spec = importlib.util.spec_from_file_location("story_quality_runner_under_test", RUNNER_PATH)
    runner = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"app": app_module}):
        spec.loader.exec_module(runner)
    return runner


class StoryQualityRunnerTests(unittest.TestCase):
    def test_captures_the_canonical_writer_and_editor_assignment(self):
        app = types.ModuleType("app")
        app.GEMINI_MODEL = "gemini-3.5-flash-lite"
        app.STORY_MODEL = "local-model"
        app.STORY_PROVIDER = "gemini"
        app.StoryRequest = lambda **values: types.SimpleNamespace(**values)
        story = "A sün és a csillag\nVolt egyszer egy sün."

        def create_story(_request):
            payload = {
                "systemInstruction": {"parts": [{"text": "system prompt"}]},
                "contents": [{"role": "user", "parts": [{"text": "synthetic prompt"}]}],
            }
            request = urllib.request.Request(
                "https://generativelanguage.googleapis.com/v1beta/models/test:generateContent",
                data=json.dumps(payload).encode("utf-8"),
            )
            with urllib.request.urlopen(request) as response:
                body = json.loads(response.read().decode("utf-8"))
            return {"story": body["candidates"][0]["content"]["parts"][0]["text"]}

        app.create_story = create_story
        response = io.BytesIO(json.dumps({
            "candidates": [{"content": {"parts": [{"text": story}]}}],
        }).encode("utf-8"))
        scenario = {
            "id": "synthetic-story",
            "kind": "test",
            "theme": "A sün",
            "age": "3-5",
            "length": "short",
        }

        runner = load_runner(app)
        with patch("urllib.request.urlopen", return_value=response):
            result = runner.capture_story(scenario)

        self.assertEqual(result["configuration"]["writer_provider"], "gemini")
        self.assertEqual(result["configuration"]["writer_model"], "gemini-3.5-flash-lite")
        self.assertEqual(result["stages"]["writer"], story)
        self.assertEqual(result["stages"]["backend_final"], story)
        self.assertEqual(result["stages"]["frontend_displayed"], story)
        self.assertEqual([call["stage"] for call in result["stage_calls"]], ["writer"])
        self.assertNotIn("proofreader", result["stages"])
        self.assertNotIn("auditor", result["stages"])

        result["evaluation"] = {"deterministic": runner.evaluate(story, scenario), "llm_stages": {}}
        with tempfile.TemporaryDirectory() as temp_dir:
            report_path = Path(temp_dir) / "report.md"
            runner.report([result], report_path, "synthetic-run", "completed")
            report = report_path.read_text(encoding="utf-8")
        self.assertIn("StoryTellingEngine local writer benchmark", report)
        self.assertIn("Writer output", report)
        self.assertNotIn("Proofreader", report)
        self.assertNotIn("Auditor", report)


if __name__ == "__main__":
    unittest.main()
