"""错误恢复测试 —— retry_delay / RecoveryState / is_prompt_too_long / with_retry。

用法:
    cd mini-cc/src
    python tests/test_recovery.py
"""

import os
import sys
from unittest.mock import MagicMock

_src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from agent_loop.core.recovery import (
    RecoveryState,
    retry_delay,
    is_prompt_too_long_error,
    with_retry,
)


# ═══════════════════════════════════════════════════════════
#  RecoveryState
# ═══════════════════════════════════════════════════════════

def test_state_defaults():
    s = RecoveryState(model="test-model")
    assert s.has_escalated is False
    assert s.recovery_count == 0
    assert s.consecutive_529 == 0
    assert s.has_attempted_reactive_compact is False
    assert s.current_model == "test-model"


# ═══════════════════════════════════════════════════════════
#  retry_delay
# ═══════════════════════════════════════════════════════════

def test_retry_delay_grows():
    d0 = retry_delay(0, base_delay_ms=500)
    d3 = retry_delay(3, base_delay_ms=500)
    assert d3 > d0  # 退避拉长


def test_retry_delay_retry_after_priority():
    d = retry_delay(0, retry_after=42.0, base_delay_ms=500)
    assert d == 42.0


def test_retry_delay_jitter_range():
    """多次调用验证 jitter 区间不出界。"""
    for _ in range(50):
        d = retry_delay(2, base_delay_ms=500)
        base = min(500 * 4, 32000) / 1000.0
        assert 0 < d < base * 1.3  # jitter 不会超过 30%


# ═══════════════════════════════════════════════════════════
#  is_prompt_too_long_error
# ═══════════════════════════════════════════════════════════

def test_is_prompt_too_long_true():
    e = Exception("prompt is too long: context length exceeded")
    assert is_prompt_too_long_error(e) is True


def test_is_prompt_too_long_false():
    e = Exception("internal server error")
    assert is_prompt_too_long_error(e) is False


# ═══════════════════════════════════════════════════════════
#  with_retry
# ═══════════════════════════════════════════════════════════

def test_with_retry_success_first_try():
    s = RecoveryState()
    calls = []
    result = with_retry(lambda: calls.append(1) or "ok", s, max_retries=3)
    assert result == "ok"
    assert calls == [1]


def test_with_retry_429_retries_then_succeeds():
    s = RecoveryState()
    counter = [0]

    def flaky():
        counter[0] += 1
        if counter[0] < 3:
            raise Exception("429 Rate Limit Exceeded")
        return "ok"

    result = with_retry(flaky, s, max_retries=5, base_delay_ms=10)
    assert result == "ok"
    assert counter[0] == 3


def test_with_retry_non_transient_raises():
    s = RecoveryState()

    def bad():
        raise ValueError("something else")

    try:
        with_retry(bad, s, max_retries=3)
        assert False, "should have raised"
    except ValueError:
        pass


def test_with_retry_resets_529_on_success():
    s = RecoveryState()
    s.consecutive_529 = 5
    with_retry(lambda: "ok", s, max_retries=3)
    assert s.consecutive_529 == 0


def test_with_retry_529_switches_model():
    s = RecoveryState()
    counter = [0]

    def always_529():
        counter[0] += 1
        raise Exception("529 Overloaded")

    try:
        with_retry(always_529, s, max_retries=6, base_delay_ms=10,
                   max_consecutive_529=3, fallback_model="cheap-model")
    except RuntimeError:
        pass
    # 连续 3 次 529 后应该切到 cheap-model
    assert s.current_model == "cheap-model"


# ═══════════════════════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    tests = [
        ("state defaults",                  test_state_defaults),
        ("retry delay grows",               test_retry_delay_grows),
        ("retry delay Retry-After priority", test_retry_delay_retry_after_priority),
        ("retry delay jitter range",        test_retry_delay_jitter_range),
        ("is prompt too long true",         test_is_prompt_too_long_true),
        ("is prompt too long false",        test_is_prompt_too_long_false),
        ("with_retry success first try",    test_with_retry_success_first_try),
        ("with_retry 429 retries",          test_with_retry_429_retries_then_succeeds),
        ("with_retry non-transient raises", test_with_retry_non_transient_raises),
        ("with_retry resets 529 count",     test_with_retry_resets_529_on_success),
        ("with_retry 529 switches model",   test_with_retry_529_switches_model),
    ]

    passed = 0
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"  PASS  {name}")
            passed += 1
        except AssertionError as e:
            print(f"  FAIL  {name}: {e}")
            failed += 1
        except Exception as e:
            print(f"  ERROR {name}: {type(e).__name__}: {e}")
            failed += 1

    print(f"\n{passed} passed, {failed} failed, {len(tests)} total")
    if failed > 0:
        sys.exit(1)
