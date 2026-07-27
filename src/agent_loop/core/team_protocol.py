"""团队协议 —— 结构化请求-响应 + 状态追踪。

ProtocolState 追踪每个跨 Agent 请求的生命周期:
  request_shutdown → shutdown_request → shutdown_response → approved/rejected
  submit_plan → plan_approval_request → review_plan → plan_approval_response

match_response() 在收到响应时校验 type 匹配 + 防重复 + 更新状态。
"""

import random
import time
from dataclasses import dataclass, field


@dataclass
class ProtocolState:
    request_id: str       # "req_001234"
    type: str             # "shutdown" | "plan_approval"
    sender: str           # 发起方 agent name
    target: str           # 接收方 agent name
    status: str           # pending | approved | rejected
    payload: str          # plan 文本 / shutdown 原因
    created_at: float = field(default_factory=time.time)


pending_requests: dict[str, ProtocolState] = {}


def new_request_id() -> str:
    return f"req_{random.randint(0, 999999):06d}"


def match_response(response_type: str, request_id: str, approve: bool) -> None:
    """校验响应类型并更新请求状态。

    Args:
        response_type: 响应消息的 type 字段。
        request_id: 对应的请求 ID。
        approve: True=approve, False=reject。
    """
    state = pending_requests.get(request_id)
    if not state:
        print(f"  \033[31m[protocol] unknown request_id: {request_id}\033[0m")
        return
    # type 校验
    expected = {"shutdown": "shutdown_response", "plan_approval": "plan_approval_response"}
    if expected.get(state.type) != response_type:
        print(f"  \033[31m[protocol] type mismatch: expected {expected.get(state.type)}, "
              f"got {response_type}\033[0m")
        return
    if state.status != "pending":
        print(f"  \033[33m[protocol] {request_id} already {state.status}, "
              f"ignoring duplicate\033[0m")
        return
    state.status = "approved" if approve else "rejected"
    color = "32" if approve else "31"
    print(f"  \033[{color}m[protocol] {state.type} {'[done]' if approve else '[rejected]'} "
          f"({request_id})\033[0m")
