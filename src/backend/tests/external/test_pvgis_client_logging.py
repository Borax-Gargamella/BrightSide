import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from errors import ExternalServiceError
from external import pvgis_client
from external.pvgis_client import URLLIB3_LOGGERS, RedactPvcalcQuery

QUERY = "lat=40.958&lon=14.54&peakpower=1&loss=14&angle=30&aspect=0&outputformat=json"


@pytest.mark.parametrize(
    ("logger_name", "level", "message", "args"),
    [
        (
            "urllib3.connectionpool",
            logging.DEBUG,
            '%s://%s:%s "%s %s %s" %s %s',
            (
                "https",
                "re.jrc.ec.europa.eu",
                443,
                "GET",
                f"/api/v5_3/PVcalc?{QUERY}",
                "HTTP/1.1",
                200,
                5206,
            ),
        ),
        (
            "urllib3.connectionpool",
            logging.WARNING,
            "Retrying (%r) after connection broken by '%r': %s",
            ("Retry(total=2)", "ProtocolError()", f"/api/v5_3/PVcalc?{QUERY}"),
        ),
        (
            "urllib3.util.retry",
            logging.DEBUG,
            "Incremented Retry for (url='%s'): %r",
            (f"/api/v5_3/PVcalc?{QUERY}", "Retry(total=1)"),
        ),
        (
            "urllib3.poolmanager",
            logging.INFO,
            "Redirecting %s -> %s",
            (f"https://re.jrc.ec.europa.eu/api/v5_3/PVcalc?{QUERY}", "/elsewhere"),
        ),
    ],
    ids=["request-debug", "retry-warning", "retry-debug", "redirect-info"],
)
def test_urllib3_messages_about_pvcalc_are_redacted(caplog, logger_name, level, message, args):
    caplog.set_level(logging.DEBUG)

    logging.getLogger(logger_name).log(level, message, *args)

    assert len(caplog.records) == 1
    assert "PVcalc?<redacted>" in caplog.text
    assert "40.958" not in caplog.text
    assert "14.54" not in caplog.text


def test_other_urllib3_messages_are_unchanged(caplog):
    caplog.set_level(logging.DEBUG)

    logging.getLogger("urllib3.connectionpool").debug(
        "Starting new HTTPS connection (%d): %s:%s", 1, "re.jrc.ec.europa.eu", 443
    )

    assert caplog.messages == ["Starting new HTTPS connection (1): re.jrc.ec.europa.eu:443"]


def test_filter_never_drops_a_record():
    record = logging.LogRecord("urllib3", logging.DEBUG, __file__, 1, "GET /PVcalc?lat=1", (), None)

    assert RedactPvcalcQuery().filter(record) is True
    assert record.getMessage() == "GET /PVcalc?<redacted>"


def test_every_urllib3_logger_has_the_filter_once():
    names = {
        name
        for name, item in logging.Logger.manager.loggerDict.items()
        if name.split(".")[0] == "urllib3" and isinstance(item, logging.Logger)
    }

    assert "urllib3.connectionpool" in names, "urllib3 should have created its loggers"
    for name in names | set(URLLIB3_LOGGERS):
        filters = logging.getLogger(name).filters
        assert sum(isinstance(item, RedactPvcalcQuery) for item in filters) == 1, name


def test_installing_the_filter_again_adds_no_duplicate():
    pvgis_client._install_redaction()

    filters = logging.getLogger("urllib3.connectionpool").filters
    assert sum(isinstance(item, RedactPvcalcQuery) for item in filters) == 1


class FakePvcalc(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802 (name required by BaseHTTPRequestHandler)
        body = json.dumps({"outputs": {"totals": {"fixed": {"E_y": 1393.19}}}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def test_real_request_at_debug_level_logs_no_coordinates(monkeypatch, caplog):
    server = HTTPServer(("127.0.0.1", 0), FakePvcalc)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setattr(
        pvgis_client, "PVCALC_URL", f"http://127.0.0.1:{server.server_port}/api/v5_3/PVcalc"
    )
    caplog.set_level(logging.DEBUG)
    try:
        result = pvgis_client.PvgisClient().annual_yield_per_kwp(40.958, 14.540, 30.0, 0.0)
    finally:
        server.shutdown()
        server.server_close()

    assert result == 1393.19
    urllib3_records = [r for r in caplog.records if r.name.startswith("urllib3")]
    assert any("PVcalc?<redacted>" in r.getMessage() for r in urllib3_records)
    assert "40.958" not in caplog.text
    assert "14.54" not in caplog.text


class RedirectingPvcalc(BaseHTTPRequestHandler):
    requested_paths: list[str] = []

    def do_GET(self):  # noqa: N802 (name required by BaseHTTPRequestHandler)
        type(self).requested_paths.append(self.path)
        self.send_response(302)
        self.send_header("Location", f"/elsewhere{self.path[self.path.index('?') :]}")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *args):
        pass


def test_redirect_is_not_followed_and_logs_no_coordinates(monkeypatch, caplog):
    RedirectingPvcalc.requested_paths = []
    server = HTTPServer(("127.0.0.1", 0), RedirectingPvcalc)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(
        pvgis_client, "PVCALC_URL", f"http://127.0.0.1:{server.server_port}/api/v5_3/PVcalc"
    )
    caplog.set_level(logging.DEBUG)
    try:
        with pytest.raises(ExternalServiceError):
            pvgis_client.PvgisClient().annual_yield_per_kwp(40.958, 14.540, 30.0, 0.0)
    finally:
        server.shutdown()
        server.server_close()

    assert len(RedirectingPvcalc.requested_paths) == 1
    assert RedirectingPvcalc.requested_paths[0].startswith("/api/v5_3/PVcalc?")
    assert "40.958" not in caplog.text
    assert "14.54" not in caplog.text


def test_urllib3_logger_created_after_import_is_redacted_from_the_next_call(mocker, caplog):
    late = logging.getLogger("urllib3.module_imported_later")
    late.filters.clear()
    body = json.dumps({"outputs": {"totals": {"fixed": {"E_y": 1393.19}}}}).encode()
    response = mocker.Mock(status_code=200)
    response.iter_content.return_value = [body]
    mocker.patch("external.pvgis_client.requests.get", return_value=response)
    caplog.set_level(logging.DEBUG)

    pvgis_client.PvgisClient().annual_yield_per_kwp(40.958, 14.540, 30.0, 0.0)
    late.debug("GET %s", f"/api/v5_3/PVcalc?{QUERY}")

    assert "PVcalc?<redacted>" in caplog.text
    assert "40.958" not in caplog.text
