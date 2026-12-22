import json
import logging

from template_mcp_server.logs import JSONFormatter


def test_json_logs_keep_extra_fields() -> None:
    record = logging.makeLogRecord({"msg": "hello %s", "args": ("you",), "levelname": "INFO", "tool": "ping"})
    entry = json.loads(JSONFormatter("svc").format(record))
    assert (entry["msg"], entry["tool"], entry["service"]) == ("hello you", "ping", "svc")
    assert "args" not in entry
