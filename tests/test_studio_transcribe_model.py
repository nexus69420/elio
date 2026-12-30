"""Which speech model listens: the quick one for English, the better one for everything else when it is here."""
import pytest

from orchestrator.studio import transcribe as T


class Heard:
    def __init__(self, name, language):
        self.name, self.language = name, language

    def detect_language(self, audio, vad_filter=False):
        return self.language, 0.9, []


@pytest.mark.parametrize("spoken,asked,on_disk,setting,expected", [
    ("en", "", True, "auto", ("small", "en")), ("hi", "", True, "auto", ("medium", "hi")),
    ("hi", "", False, "auto", ("small", "hi")), ("hi", "en", True, "auto", ("small", "en")),
    ("hi", "", True, "tiny", ("tiny", ""))])
def test_model_follows_the_language(monkeypatch, spoken, asked, on_disk, setting, expected):
    monkeypatch.setattr(T, "_model", lambda name: Heard(name, spoken))
    monkeypatch.setattr(T, "_on_disk", lambda name: on_disk)
    monkeypatch.setattr(T.config.settings, "studio_whisper_model", setting)
    model, language = T._pick_model(object(), asked)
    assert (model.name, language) == expected
