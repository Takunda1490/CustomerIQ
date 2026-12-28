import asyncio
import json
import unittest

from app.main import app, lifespan


async def call_asgi(
    method: str, path: str, payload: dict | None = None
) -> tuple[int, dict]:
    return await _call_asgi(method, path, payload)


async def _call_asgi(
    method: str, path: str, payload: dict | None = None
) -> tuple[int, dict, dict]:
    raw_body = json.dumps(payload).encode("utf-8") if payload is not None else b""
    headers = [(b"content-type", b"application/json")] if payload is not None else []
    path_only, _, qs = path.partition("?")

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method.upper(),
        "scheme": "http",
        "path": path_only,
        "raw_path": path_only.encode("utf-8"),
        "query_string": qs.encode("utf-8"),
        "headers": headers,
        "client": ("127.0.0.1", 50000),
        "server": ("127.0.0.1", 8000),
    }

    sent_body = False
    status_code = 500
    resp_headers: dict[str, str] = {}
    chunks: list[bytes] = []

    async def receive():
        nonlocal sent_body
        if not sent_body:
            sent_body = True
            return {"type": "http.request", "body": raw_body, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        nonlocal status_code
        if message["type"] == "http.response.start":
            status_code = message["status"]
            resp_headers.update(
                {k.decode().lower(): v.decode() for k, v in message.get("headers", [])}
            )
        elif message["type"] == "http.response.body":
            chunks.append(message.get("body", b""))

    await app(scope, receive, send)
    data = json.loads(b"".join(chunks).decode("utf-8"))
    return status_code, data, resp_headers


async def _call_asgi_raw(
    method: str, path: str
) -> tuple[int, dict, bytes]:
    path_only, _, qs = path.partition("?")

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method.upper(),
        "scheme": "http",
        "path": path_only,
        "raw_path": path_only.encode("utf-8"),
        "query_string": qs.encode("utf-8"),
        "headers": [],
        "client": ("127.0.0.1", 50000),
        "server": ("127.0.0.1", 8000),
    }

    status_code = 500
    resp_headers: dict[str, str] = {}
    chunks: list[bytes] = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        nonlocal status_code
        if message["type"] == "http.response.start":
            status_code = message["status"]
            resp_headers.update(
                {k.decode().lower(): v.decode() for k, v in message.get("headers", [])}
            )
        elif message["type"] == "http.response.body":
            chunks.append(message.get("body", b""))

    await app(scope, receive, send)
    return status_code, resp_headers, b"".join(chunks)


class TestCustomerIQApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.loop = asyncio.new_event_loop()
        cls.lifespan_cm = lifespan(app)
        cls.loop.run_until_complete(cls.lifespan_cm.__aenter__())

    @classmethod
    def tearDownClass(cls):
        cls.loop.run_until_complete(cls.lifespan_cm.__aexit__(None, None, None))
        cls.loop.close()

    def request(self, method: str, path: str, payload: dict | None = None):
        status, data, _ = self.loop.run_until_complete(call_asgi(method, path, payload))
        return status, data

    def request_with_headers(self, method: str, path: str):
        return self.loop.run_until_complete(call_asgi(method, path))

    def request_raw(self, method: str, path: str):
        return self.loop.run_until_complete(_call_asgi_raw(method, path))

    def test_static_js_mime_type(self):
        # Regression: some environments have a polluted mimetypes DB that omits
        # ".js", causing Starlette StaticFiles to serve modules as text/plain and
        # browsers to reject them. This must always be a JavaScript MIME type.
        status, headers, body = self.request_raw("GET", "/js/analyst.js")
        self.assertEqual(status, 200)
        self.assertTrue(body.startswith(b"import ") or b"api" in body)
        self.assertEqual(
            headers.get("content-type", "").split(";")[0], "text/javascript"
        )

    def test_static_css_mime_type(self):
        status, headers, _body = self.request_raw("GET", "/css/styles.css")
        self.assertEqual(status, 200)
        self.assertEqual(
            headers.get("content-type", "").split(";")[0], "text/css"
        )

    def test_health(self):
        status, data = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["customers_loaded"], 1500)

    def test_customers_list_and_detail(self):
        status, data = self.request("GET", "/api/customers?page=1&page_size=5")
        self.assertEqual(status, 200)
        self.assertEqual(data["total"], 1500)
        self.assertEqual(len(data["items"]), 5)

        cust_id = data["items"][0]["customer_id"]
        status_d, detail = self.request("GET", f"/api/customers/{cust_id}")
        self.assertEqual(status_d, 200)
        self.assertEqual(detail["customer_id"], cust_id)
        self.assertEqual(len(detail["top_reasons"]), 5)

        status_404, _ = self.request("GET", "/api/customers/DOES_NOT_EXIST")
        self.assertEqual(status_404, 404)

    def test_churn_and_value_endpoints(self):
        status, summary = self.request("GET", "/api/churn/summary")
        self.assertEqual(status, 200)
        self.assertEqual(summary["total_customers"], 1500)
        self.assertEqual(len(summary["risk_band_breakdown"]), 3)

        status_sc, scores = self.request("GET", "/api/churn/scores?top_k=10")
        self.assertEqual(status_sc, 200)
        self.assertEqual(len(scores["items"]), 10)

        status_v, segments = self.request("GET", "/api/value/segments")
        self.assertEqual(status_v, 200)
        self.assertEqual(len(segments["segments"]), 4)

    def test_nba_insights_and_roi(self):
        status_nba, nba = self.request("GET", "/api/nba/recommendations?top_n=10")
        self.assertEqual(status_nba, 200)
        self.assertEqual(len(nba["items"]), 10)

        status_ins, ins = self.request("GET", "/api/insights")
        self.assertEqual(status_ins, 200)
        self.assertGreaterEqual(len(ins["insights"]), 3)

        status_roi, roi = self.request(
            "POST",
            "/api/roi/simulate",
            {
                "risk_band": "High",
                "value_tier": "All",
                "top_n": 100,
                "assumed_retention_lift": 0.15,
                "cost_per_customer": 25.0,
            },
        )
        self.assertEqual(status_roi, 200)
        self.assertEqual(roi["targeted_customers"], 100)
        self.assertGreater(roi["total_estimated_impact"], 0)


if __name__ == "__main__":
    unittest.main()
