"""错误恢复 —— 三层错误处理 + 指数退避 + 自动降级。

Path 1: max_tokens (stop_reason) → 升级 8000→64000 → continuation (最多 3 次)
Path 2: prompt_too_long (API error) → reactive compact (1 次)
Path 3: 429/529 (transient) → 指数退避 + 模型降级 (10 次 / 3 次)

RecoveryState 在 agent_loop 的 while 循环中持久化，
一次升级/降级对后续所有轮生效。
"""

import random
import time


class RecoveryState:
    """跨轮错误恢复状态追踪。"""

    def __init__(self, model: str = ""):
        self.has_escalated = False          # 8000→64000 升级是否已触发
        self.recovery_count = 0             # continuation 次数 (max 3)
        self.consecutive_529 = 0            # 连续 529 计数 (满 3 切模型)
        self.has_attempted_reactive_compact = False  # prompt_too_long 只试一次
        self.current_model = model          # 当前模型 (529 降级后可切换)


def retry_delay(attempt: int, retry_after: float | None = None,
                base_delay_ms: int = 500) -> float:
    """指数退避 + jitter。

    delay = min(base × 2^attempt, 32s) + random(0, delay × 0.25)
    Retry-After 优先。

    Args:
        attempt: 第几次重试 (0-based)。
        retry_after: 服务器返回的 Retry-After 秒数。
        base_delay_ms: 基础延迟 (毫秒)。

    Returns:
        等待秒数 (float)。
    """
    if retry_after is not None:
        return float(retry_after)
    base = min(base_delay_ms * (2 ** attempt), 32000) / 1000.0
    jitter = random.uniform(0, base * 0.25)
    return base + jitter


def is_prompt_too_long_error(e: Exception) -> bool:
    """判断错误是否为 prompt/context 过长。"""
    name = type(e).__name__.lower()
    msg = str(e).lower()
    return any(kw in name + " " + msg for kw in [
        "prompt_too_long", "prompt is too long",
        "context_length_exceeded", "max_context_window",
        "too many tokens",
    ])


def with_retry(fn, state: RecoveryState, *,
               max_retries: int = 10,
               base_delay_ms: int = 500,
               max_consecutive_529: int = 3,
               fallback_model: str = ""):
    """包装 LLM 调用：transient 错误自动重试，non-transient 抛出。

    429 → 指数退避重试（最多 max_retries 次）
    529 → 指数退避重试 + 连续 max_consecutive_529 次后切 fallback_model
    其他 → 直接 raise

    Args:
        fn: 无参 callable，返回 LLM 响应。
        state: RecoveryState 实例（跨轮持久化）。
        max_retries: 最大重试次数。
        base_delay_ms: 基础延迟毫秒数。
        max_consecutive_529: 连续 529 切换阈值。
        fallback_model: 降级模型 ID（空字符串则不降级）。

    Returns:
        fn() 的返回值。

    Raises:
        RuntimeError: 超过最大重试次数。
        非 transient 错误: 直接 re-raise。
    """
    for attempt in range(max_retries):
        try:
            result = fn()
            state.consecutive_529 = 0  # 成功则重置
            return result
        except Exception as e:
            name = type(e).__name__.lower()
            msg = str(e).lower()

            # 429 Rate Limit
            if "ratelimit" in name or "429" in msg:
                delay = retry_delay(attempt, base_delay_ms=base_delay_ms)
                print(f"  \033[33m[429] retry {attempt+1}/{max_retries}, "
                      f"wait {delay:.1f}s\033[0m")
                time.sleep(delay)
                continue

            # 529 Overloaded
            if "overloaded" in name or "529" in msg or "overloaded" in msg:
                state.consecutive_529 += 1
                if state.consecutive_529 >= max_consecutive_529:
                    if fallback_model:
                        state.current_model = fallback_model
                        state.consecutive_529 = 0
                        print(f"  \033[31m[529 x{max_consecutive_529}] "
                              f"switching to {fallback_model}\033[0m")
                    else:
                        state.consecutive_529 = 0
                        print(f"  \033[31m[529 x{max_consecutive_529}] "
                              f"no fallback configured\033[0m")
                delay = retry_delay(attempt, base_delay_ms=base_delay_ms)
                print(f"  \033[33m[529] retry {attempt+1}/{max_retries}, "
                      f"wait {delay:.1f}s\033[0m")
                time.sleep(delay)
                continue

            # Non-transient → re-raise for outer handler
            raise

    raise RuntimeError(f"Max retries ({max_retries}) exceeded")
