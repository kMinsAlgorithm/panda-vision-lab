"""Map failures to user-safe messages without returning provider output."""
AUTH_ERROR = "Claude CLI 설치와 ANTHROPIC_API_KEY를 확인하세요. / Check Claude Code and ANTHROPIC_API_KEY."
RATE_ERROR = ("Claude 사용 한도에 도달했습니다. 잠시 뒤 다시 시도하거나 Codex를 선택하세요."
              " / Claude limit reached. Retry later or choose Codex.")
CONNECT_ERROR = ("Claude 서비스에 연결하지 못했습니다. 네트워크와 서비스 상태를 확인하세요."
                 " / Claude connection failed. Check the network and service.")
LIMIT_ERROR = "Claude 실행 한도에 도달했습니다. / Claude turn or budget limit reached."
DENIED_ERROR = "Claude 도구 사용 권한이 거부됐습니다. / Claude tool permission denied."
GENERIC_ERROR = "Claude가 요청을 처리하지 못했습니다. / Claude could not complete the request."


def result_error(msg, assistant_error=""):
    """The result subtype can be 'success' even when is_error is true."""
    subtype = msg.get("subtype")
    failed = msg.get("is_error") or subtype not in (None, "success")
    if not failed:
        return DENIED_ERROR if msg.get("permission_denials") else None
    # Match known categories in memory. Provider strings may include user text or identifiers.
    details = " ".join(str(x) for x in (assistant_error, subtype, msg.get("result"),
                       msg.get("errors"), msg.get("error"))).lower()
    if any(x in details for x in ("authentication_failed","authentication_error","401",
           "oauth","login expired","not logged in","please run /login","invalid api key")):
        return AUTH_ERROR
    if any(x in details for x in ("rate_limit","rate limit","usage limit","429","hit your limit",
                                   "quota","billing_error","credit balance")):
        return RATE_ERROR
    if subtype in ("error_max_turns","error_max_budget_usd"):
        return LIMIT_ERROR
    if any(x in details for x in ("overloaded","connection","unreachable","network","timeout","503","529")):
        return CONNECT_ERROR
    if msg.get("permission_denials") or "permission_error" in details:
        return DENIED_ERROR
    return GENERIC_ERROR
