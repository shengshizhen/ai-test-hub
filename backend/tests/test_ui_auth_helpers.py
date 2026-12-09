import base64
import sys
import types
from pathlib import Path


def test_ui_auth_helper_recognizes_captcha_from_bytes_and_base64(monkeypatch):
    from app.modules.automation.ui_automation.auth import captcha_state

    class FakeOcr:
        def classification(self, image):
            assert image == b"image-bytes"
            return " A b 1-2 "

    monkeypatch.setitem(sys.modules, "ddddocr", types.SimpleNamespace(DdddOcr=lambda show_ad=False: FakeOcr()))
    captcha_state.reset_ocr()

    assert captcha_state.recognize_captcha(b"image-bytes") == "Ab12"
    encoded = "data:image/png;base64," + base64.b64encode(b"image-bytes").decode("ascii")
    assert captcha_state.recognize_captcha(encoded) == "Ab12"


def test_ui_auth_helper_builds_project_isolated_storage_state_path(tmp_path, monkeypatch):
    from app.modules.automation.ui_automation.auth import captcha_state

    monkeypatch.setattr(captcha_state, "_ui_workspace", lambda: tmp_path)

    path = captcha_state.storage_state_path(18, account="bg.br@brgroup.com", environment="pre")

    assert path == tmp_path / "projects" / "project_18" / "auth" / "pre_bg_br_brgroup_com_storage_state.json"

    class FakeContext:
        def storage_state(self, path):
            Path(path).write_text('{"cookies":[],"origins":[]}', encoding="utf-8")

    saved = captcha_state.save_storage_state(FakeContext(), 18, account="bg.br@brgroup.com", environment="pre")
    assert saved == path
    assert captcha_state.load_storage_state(18, account="bg.br@brgroup.com", environment="pre") == str(path)
