"""团队协议测试 —— ProtocolState / new_request_id / match_response。

用法:
    cd mini-cc/src
    python tests/test_team_protocol.py
"""

import os
import sys

_src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from agent_loop.core import team_protocol as proto


# ═══════════════════════════════════════════════════════════
#  new_request_id
# ═══════════════════════════════════════════════════════════

def test_new_request_id_unique():
    ids = {proto.new_request_id() for _ in range(100)}
    assert len(ids) == 100  # 没有碰撞


# ═══════════════════════════════════════════════════════════
#  match_response — shutdown
# ═══════════════════════════════════════════════════════════

def test_match_shutdown_approved():
    proto.pending_requests.clear()
    req_id = proto.new_request_id()
    proto.pending_requests[req_id] = proto.ProtocolState(
        request_id=req_id, type="shutdown", sender="lead",
        target="researcher", status="pending", payload="")
    proto.match_response("shutdown_response", req_id, True)
    assert proto.pending_requests[req_id].status == "approved"


def test_match_shutdown_rejected():
    proto.pending_requests.clear()
    req_id = proto.new_request_id()
    proto.pending_requests[req_id] = proto.ProtocolState(
        request_id=req_id, type="shutdown", sender="lead",
        target="researcher", status="pending", payload="")
    proto.match_response("shutdown_response", req_id, False)
    assert proto.pending_requests[req_id].status == "rejected"


def test_match_unknown_request_id():
    proto.match_response("shutdown_response", "nonexistent", True)
    # 不崩溃即可


def test_match_type_mismatch():
    proto.pending_requests.clear()
    req_id = proto.new_request_id()
    proto.pending_requests[req_id] = proto.ProtocolState(
        request_id=req_id, type="shutdown", sender="lead",
        target="x", status="pending", payload="")
    proto.match_response("plan_approval_response", req_id, True)
    # type 不匹配 → 状态不变
    assert proto.pending_requests[req_id].status == "pending"


def test_match_already_approved_duplicate():
    proto.pending_requests.clear()
    req_id = proto.new_request_id()
    proto.pending_requests[req_id] = proto.ProtocolState(
        request_id=req_id, type="shutdown", sender="lead",
        target="x", status="pending", payload="")
    proto.match_response("shutdown_response", req_id, True)
    proto.match_response("shutdown_response", req_id, True)  # 重复
    assert proto.pending_requests[req_id].status == "approved"


# ═══════════════════════════════════════════════════════════
#  ProtocolState
# ═══════════════════════════════════════════════════════════

def test_protocol_state_defaults():
    s = proto.ProtocolState(
        request_id="req_123", type="plan_approval",
        sender="teammate", target="lead",
        status="pending", payload="plan text")
    assert s.status == "pending"
    assert s.payload == "plan text"


# ═══════════════════════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    tests = [
        ("new_request_id unique",              test_new_request_id_unique),
        ("match shutdown approved",            test_match_shutdown_approved),
        ("match shutdown rejected",            test_match_shutdown_rejected),
        ("match unknown request_id",           test_match_unknown_request_id),
        ("match type mismatch",                test_match_type_mismatch),
        ("match duplicate",                    test_match_already_approved_duplicate),
        ("protocol state defaults",            test_protocol_state_defaults),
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
