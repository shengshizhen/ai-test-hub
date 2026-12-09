"""api_key 掩码单元测试（Task 3.2：resolve_key 已移除，仅留 mask_key）。"""
from app.services.secrets import mask_key


class TestMaskKey:
    def test_masks_long_key_keeps_last4(self):
        assert mask_key("sk-abcdef123456") == "*" * 11 + "3456"

    def test_masks_short_key(self):
        # 短 key 仍只露末 4 位
        assert mask_key("abcdef") == "**cdef"

    def test_empty_key_returns_all_masked(self):
        assert mask_key("") == "****"

    def test_key_with_exactly_4_chars(self):
        assert mask_key("1234") == "1234"
