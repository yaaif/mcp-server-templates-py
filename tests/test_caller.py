from template_mcp_server.caller import Caller


def test_authorization_is_not_kept_and_tokens_are_not_printed() -> None:
    caller = Caller.from_headers(
        {
            "authorization": "Bearer inbound",
            "x-upstream-authorization": "bearer user-jwt",
            "x-yaaif-platform-key": "ymp-key",
            "x-user-id": " u1 ",
        },
        default_tenant_id="fallback",
    )
    assert (caller.tenant_id, caller.user_id) == ("fallback", "u1")
    assert (caller.user_token, caller.platform_key) == ("user-jwt", "ymp-key")
    assert "inbound" not in str(vars(caller))
    assert "user-jwt" not in repr(caller) and "ymp-key" not in repr(caller)
