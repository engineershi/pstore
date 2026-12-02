# -*- coding: utf-8 -*-
"""Offline tests for the /report self-serve order intake and owner queue.

The report used to be sellable only through a prefilled mailto: no order was
stored, so a request that arrived while the owner was asleep was invisible, and
there was no way to reconcile a payment to the niche the buyer asked about.
These tests pin the replacements: every request is persisted before any email is
attempted, the owner is alerted (best-effort), and a configured checkout carries
the order id so the charge and the report can be matched.
"""
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
import unittest.mock as mock
import urllib.error
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import mailer
import paddle
import security
import server


class FakeHandler:
    """The smallest surface each handler touches, so the order paths can be
    tested without opening a socket (other report tests use the same idea)."""

    def __init__(self, body=None, accept="text/html"):
        self.headers = {"Accept": accept, "User-Agent": "test-agent"}
        self._body_parsed = body or {}
        self.sent = []
        self.empty = []

    def _body(self):
        return self._body_parsed

    def _client_ip(self):
        return "127.0.0.1"

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        self.sent.append((code, body, ctype))
        return None

    def _send_empty(self, code, location=None, extra=()):
        self.empty.append((code, location))
        return None

    def _admin_nav(self, active=None):
        return ""

    def _report_order_error(self, code, message):
        return server.Handler._report_order_error(self, code, message)


class TestCheckoutReference(unittest.TestCase):
    def test_appends_reference_and_email(self):
        url = server._report_checkout_with_order(
            "https://buy.stripe.com/abc", 7, "a@b.co")
        self.assertIn("client_reference_id=report-7", url)
        self.assertIn("prefilled_email=a%40b.co", url)
        self.assertTrue(url.startswith("https://buy.stripe.com/abc?"))

    def test_preserves_existing_query(self):
        url = server._report_checkout_with_order(
            "https://pay.example/x?promo=1", 9)
        self.assertIn("promo=1", url)
        self.assertIn("client_reference_id=report-9", url)

    def test_empty_url_stays_empty(self):
        self.assertEqual("", server._report_checkout_with_order("", 1))


class TestReportOrderIntake(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = os.path.join(tempfile.mkdtemp(prefix="pstore-report-"),
                              "orders.db")
        shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 "..", "pstore.db"), cls.db)
        cls._prev_db = server.DB
        cls._prev_ready = server._db_schema_ready
        server.DB = cls.db
        server._db_schema_ready = False
        for key in ("PSTORE_REPORT_CHECKOUT", "PSTORE_REPORT_PRICE",
                    "PSTORE_REPORT_ALERT"):
            os.environ.pop(key, None)
        # Build the schema on the copy before any test touches the table.
        conn = server._db()
        conn.close()

    @classmethod
    def tearDownClass(cls):
        server.DB = cls._prev_db
        server._db_schema_ready = cls._prev_ready
        try:
            os.remove(cls.db)
        except OSError:
            pass

    def setUp(self):
        security.SUBSCRIBE_LIMITER.clear(
            "report-order|" + security.client_key({}, "127.0.0.1"))
        conn = self._conn()
        conn.execute("DELETE FROM report_orders")
        conn.execute("DELETE FROM settings WHERE key IN "
                     "('report_checkout_url','report_price','report_alert_email')")
        conn.commit()
        conn.close()
        self.leads = []
        self._lead_patch = mock.patch.object(
            server, "_notify_report_lead",
            lambda order, checkout="": self.leads.append((order, checkout)))
        self._lead_patch.start()

    def tearDown(self):
        self._lead_patch.stop()

    def _conn(self):
        conn = sqlite3.connect(self.db)
        conn.row_factory = sqlite3.Row
        return conn

    def _orders(self):
        conn = self._conn()
        rows = [dict(r) for r in conn.execute(
            "SELECT * FROM report_orders ORDER BY id")]
        conn.close()
        return rows

    def _subs(self, email):
        conn = self._conn()
        rows = [dict(r) for r in conn.execute(
            "SELECT * FROM subscribers WHERE email=?", (email,))]
        conn.close()
        return rows

    def test_valid_order_is_stored_and_confirmed(self):
        h = FakeHandler({"email": "Buyer@Example.com", "niche": " gold  jewelry ",
                         "decision": "Start a new site", "notes": "no traffic"})
        with mock.patch.object(server, "_report_settings",
                               return_value={"price": "$49", "checkout_url": ""}):
            server.Handler._report_order(h)
        code, body, ctype = h.sent[-1]
        self.assertEqual(200, code)
        self.assertIn("text/html", ctype)
        self.assertIn("Request received", body.decode("utf-8"))
        rows = self._orders()
        self.assertEqual(1, len(rows))
        self.assertEqual("buyer@example.com", rows[0]["email"])
        self.assertEqual("gold jewelry", rows[0]["niche"])
        self.assertEqual("new", rows[0]["status"])
        self.assertEqual("$49", rows[0]["price"])
        self.assertEqual("test-agent", rows[0]["user_agent"])
        self.assertEqual(1, len(self.leads))
        self.assertEqual(rows[0]["id"], self.leads[0][0]["id"])
        self.assertEqual("", self.leads[0][1])

    def test_order_also_enters_the_nurture_list(self):
        h = FakeHandler({"email": "a@b.co", "niche": "gold jewelry"})
        with mock.patch.object(server, "_report_settings",
                               return_value={"price": "$49", "checkout_url": ""}):
            server.Handler._report_order(h)
        subs = self._subs("a@b.co")
        self.assertEqual(1, len(subs))
        self.assertEqual("report-order", subs[0]["source"])
        self.assertEqual(1, subs[0]["confirmed"])
        conn = self._conn()
        n = conn.execute("SELECT COUNT(*) FROM sub_interests WHERE subscriber_id=?",
                         (subs[0]["id"],)).fetchone()[0]
        conn.close()
        self.assertEqual(1, n)

    def test_ref_is_attributed_on_order_and_subscriber(self):
        h = FakeHandler({"email": "a@b.co", "niche": "gold jewelry",
                         "ref": "psolution", "utm_source": "psolution"})
        with mock.patch.object(server, "_report_settings",
                               return_value={"price": "$49", "checkout_url": ""}):
            server.Handler._report_order(h)
        rows = self._orders()
        self.assertEqual("report-order:psolution", rows[0]["source"])
        subs = self._subs("a@b.co")
        self.assertEqual("psolution", subs[0]["utm_source"])
        self.assertEqual("psolution", subs[0]["utm_content"])

    def test_report_page_renders_ref_as_hidden_field(self):
        h = FakeHandler({})
        h.path = "/report?ref=psolution"
        with mock.patch.object(server, "_report_settings",
                               return_value={"price": "$49", "checkout_url": ""}):
            server.Handler._report_page_html(h)
        code, html, ctype = h.sent[-1]
        self.assertEqual(200, code)
        if isinstance(html, bytes):
            html = html.decode("utf-8")
        self.assertIn('name="ref" value="psolution"', html)

    def test_repeat_buyer_reuses_one_subscriber_row(self):
        with mock.patch.object(server, "_report_settings",
                               return_value={"price": "$49", "checkout_url": ""}):
            server.Handler._report_order(
                FakeHandler({"email": "a@b.co", "niche": "gold jewelry"}))
            server.Handler._report_order(
                FakeHandler({"email": "a@b.co", "niche": "kitchen knives"}))
        self.assertEqual(2, len(self._orders()))
        self.assertEqual(1, len(self._subs("a@b.co")))

    def test_configured_checkout_redirects_with_order_reference(self):
        h = FakeHandler({"email": "a@b.co", "niche": "gold jewelry"})
        with mock.patch.object(
                server, "_report_settings",
                return_value={"price": "$49",
                              "checkout_url": "https://buy.stripe.com/abc"}):
            server.Handler._report_order(h)
        self.assertEqual(1, len(h.empty))
        code, location = h.empty[0]
        self.assertEqual(303, code)
        self.assertIn("client_reference_id=report-", location)
        self.assertIn("prefilled_email=a%40b.co", location)
        self.assertEqual(1, self.leads[0][0]["id"])
        self.assertIn("client_reference_id=report-", self.leads[0][1])

    def test_json_client_gets_json_not_a_page(self):
        h = FakeHandler({"email": "a@b.co", "niche": "gold jewelry"}, accept="*/*")
        with mock.patch.object(server, "_report_settings",
                               return_value={"price": "$49", "checkout_url": ""}):
            server.Handler._report_order(h)
        code, payload, ctype = h.sent[-1]
        self.assertEqual(200, code)
        self.assertIn("application/json", ctype)
        self.assertTrue(payload["ok"])
        self.assertGreater(payload["id"], 0)

    def test_bad_email_is_rejected_without_storing(self):
        h = FakeHandler({"email": "not-an-email", "niche": "gold jewelry"})
        with mock.patch.object(server, "_report_settings",
                               return_value={"price": "$49", "checkout_url": ""}):
            server.Handler._report_order(h)
        self.assertEqual(200, h.sent[-1][0])
        self.assertEqual(0, len(self._orders()))
        self.assertEqual([], self.leads)

    def test_missing_niche_is_rejected_without_storing(self):
        h = FakeHandler({"email": "a@b.co", "niche": "   "})
        with mock.patch.object(server, "_report_settings",
                               return_value={"price": "$49", "checkout_url": ""}):
            server.Handler._report_order(h)
        self.assertEqual(0, len(self._orders()))

    def test_rate_limited_after_the_budget(self):
        with mock.patch.object(server, "_report_settings",
                               return_value={"price": "$49", "checkout_url": ""}):
            codes = []
            for _ in range(8):
                h = FakeHandler({"email": "a@b.co", "niche": "gold jewelry"})
                server.Handler._report_order(h)
                codes.append(h.sent[-1][0])
        self.assertIn(429, codes)
        self.assertEqual(6, len(self._orders()))

    def test_report_paths_are_owned_by_marketing(self):
        self.assertEqual("marketing", server.Handler._function_for_path("/admin/reports"))
        self.assertEqual("marketing", server.Handler._function_for_path("/api/reports"))

    def test_paddle_configured_redirects_to_hosted_checkout(self):
        h = FakeHandler({"email": "a@b.co", "niche": "gold jewelry"})
        with mock.patch.object(server, "_report_settings",
                               return_value={"price": "$49", "checkout_url": ""}), \
             mock.patch.object(server.paddle, "configured", return_value=True), \
             mock.patch.object(server.paddle, "create_checkout",
                               return_value=("https://pay.paddle.io/checkout/x",
                                             {"status": "draft"})) as cc:
            server.Handler._report_order(h)
        self.assertEqual(1, len(h.empty))
        code, location = h.empty[0]
        self.assertEqual(303, code)
        self.assertIn("pay.paddle.io/checkout/x", location)
        cc.assert_called_once()
        self.assertEqual(self.leads[0][0]["id"],
                         cc.call_args[0][0]["id"])
        self.assertIn("pay.paddle.io", self.leads[0][1])

    def test_paddle_refusal_falls_back_to_email_order(self):
        h = FakeHandler({"email": "a@b.co", "niche": "gold jewelry"})
        with mock.patch.object(server, "_report_settings",
                               return_value={"price": "$49", "checkout_url": ""}), \
             mock.patch.object(server.paddle, "configured", return_value=True), \
             mock.patch.object(
                 server.paddle, "create_checkout",
                 return_value=(None, {
                     "error": "transaction_checkout_not_enabled"})):
            server.Handler._report_order(h)
        code, body, ctype = h.sent[-1]
        self.assertEqual(200, code)
        self.assertIn("Request received", body.decode("utf-8"))
        self.assertEqual(1, len(self._orders()))
        self.assertEqual("", self.leads[0][1])


class TestReportsApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = os.path.join(tempfile.mkdtemp(prefix="pstore-report-api-"),
                              "orders.db")
        shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 "..", "pstore.db"), cls.db)
        cls._prev_db = server.DB
        cls._prev_ready = server._db_schema_ready
        server.DB = cls.db
        server._db_schema_ready = False
        conn = sqlite3.connect(cls.db)
        conn.execute("CREATE TABLE IF NOT EXISTS report_orders ("
                     "id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT, niche TEXT, "
                     "decision TEXT, notes TEXT, price TEXT, status TEXT DEFAULT 'new', "
                     "source TEXT, ip TEXT, user_agent TEXT, "
                     "created_at TEXT DEFAULT (datetime('now')), "
                     "updated_at TEXT DEFAULT (datetime('now')))")
        conn.execute("INSERT INTO report_orders (email, niche) VALUES ('a@b.co','gold')")
        conn.commit()
        conn.close()

    def setUp(self):
        conn = sqlite3.connect(self.db)
        conn.execute("UPDATE report_orders SET status='new' WHERE id=1")
        conn.commit()
        conn.close()

    @classmethod
    def tearDownClass(cls):
        server.DB = cls._prev_db
        server._db_schema_ready = cls._prev_ready
        try:
            os.remove(cls.db)
        except OSError:
            pass

    def _status(self, oid):
        conn = sqlite3.connect(self.db)
        row = conn.execute("SELECT status FROM report_orders WHERE id=?",
                           (oid,)).fetchone()
        conn.close()
        return row[0]

    def test_status_update(self):
        h = FakeHandler({"id": "1", "status": "paid"}, accept="*/*")
        server.Handler._reports_api(h)
        self.assertEqual(200, h.sent[-1][0])
        self.assertTrue(h.sent[-1][1]["ok"])
        self.assertEqual("paid", self._status(1))

    def test_html_form_redirects_back_to_queue(self):
        h = FakeHandler({"id": "1", "status": "delivered"})
        server.Handler._reports_api(h)
        self.assertEqual([(303, "/admin/reports")], h.empty)

    def test_unknown_status_is_rejected(self):
        h = FakeHandler({"id": "1", "status": "banana"}, accept="*/*")
        server.Handler._reports_api(h)
        self.assertEqual(400, h.sent[-1][0])
        self.assertEqual("new", self._status(1))

    def test_unknown_order_is_404(self):
        h = FakeHandler({"id": "999", "status": "paid"}, accept="*/*")
        server.Handler._reports_api(h)
        self.assertEqual(404, h.sent[-1][0])

    def test_admin_queue_lists_the_order(self):
        h = FakeHandler()
        server.Handler._admin_reports(h, {})
        code, body, ctype = h.sent[-1]
        self.assertEqual(200, code)
        self.assertIn("text/html", ctype)
        if isinstance(body, bytes):
            body = body.decode("utf-8")
        self.assertIn("a@b.co", body)
        self.assertIn("gold", body)


class TestNotifyLead(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self._patch = mock.patch.object(
            mailer, "send",
            lambda subject, body, to, **kw: self.sent.append(
                (subject, body, to, kw)) or True)
        self._alert = mock.patch.object(server, "_report_alert_email",
                                        lambda: "alerts@example.com")
        self._patch.start()
        self._alert.start()

    def tearDown(self):
        self._patch.stop()
        self._alert.stop()

    def _order(self, **kw):
        order = {"id": 3, "email": "buyer@example.com", "niche": "gold jewelry",
                 "decision": "Start a new site", "notes": "no traffic",
                 "price": "$49", "status": "new"}
        order.update(kw)
        return order

    def test_owner_is_alerted_and_can_reply_to_buyer(self):
        server._notify_report_lead(self._order(), "")
        self.assertEqual(2, len(self.sent))
        subject, body, to, kw = self.sent[0]
        self.assertEqual("alerts@example.com", to)
        self.assertIn("gold jewelry", subject)
        self.assertIn("buyer@example.com", body)
        self.assertIn("NOT CONFIGURED", body)
        self.assertEqual("buyer@example.com", kw.get("reply_to"))
        self.assertEqual("buyer@example.com", self.sent[1][2])

    def test_buyer_ack_carries_the_checkout_link(self):
        server._notify_report_lead(self._order(), "https://buy.stripe.com/abc")
        buyer = self.sent[1]
        self.assertIn("https://buy.stripe.com/abc", buyer[1])
        self.assertIn("#3", buyer[1])

    def test_interest_form_alerts_owner_only(self):
        server._notify_report_interest("warm@example.com", "gold jewelry")
        self.assertEqual(1, len(self.sent))
        subject, body, to, kw = self.sent[0]
        self.assertEqual("alerts@example.com", to)
        self.assertIn("warm@example.com", body)
        self.assertEqual("warm@example.com", kw.get("reply_to"))


class TestPaddleClient(unittest.TestCase):
    def setUp(self):
        self._env = mock.patch.dict(os.environ, {
            "PADDLE_API_KEY": "pdl_test_x",
            "PADDLE_PRICE_ID": "pri_test_1",
            "PADDLE_ENV": "live",
        }, clear=False)
        self._env.start()

    def tearDown(self):
        self._env.stop()

    def test_unconfigured_without_keys(self):
        with mock.patch.dict(os.environ, {"PADDLE_API_KEY": ""}, clear=False):
            self.assertFalse(paddle.configured())
            url, info = paddle.create_checkout({"id": 1})
        self.assertIsNone(url)
        self.assertEqual("not_configured", info["error"])

    def test_creates_transaction_and_returns_checkout_url(self):
        seen = {}

        class Resp:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return json.dumps({"data": {
                    "id": "txn_1", "status": "ready",
                    "checkout": {"url": "https://pay.example/x"}}}).encode()

        def fake_urlopen(req, timeout=None):
            seen["url"] = req.full_url
            seen["body"] = json.loads(req.data.decode())
            seen["auth"] = req.get_header("Authorization")
            return Resp()

        with mock.patch.object(paddle.urllib.request, "urlopen", fake_urlopen):
            url, info = paddle.create_checkout(
                {"id": 7, "source": "report-order:x", "niche": "gold"})
        self.assertEqual("https://pay.example/x", url)
        self.assertEqual("txn_1", info["transaction_id"])
        self.assertEqual(paddle.LIVE_API + "/transactions", seen["url"])
        self.assertEqual("Bearer pdl_test_x", seen["auth"])
        self.assertEqual("pri_test_1", seen["body"]["items"][0]["price_id"])
        self.assertEqual("7", seen["body"]["custom_data"]["order_id"])

    def test_checkout_disabled_is_graceful(self):
        import io
        err = urllib.error.HTTPError(
            paddle.LIVE_API, 400, "Bad Request", {},
            io.BytesIO(json.dumps({"error": {
                "code": "transaction_checkout_not_enabled"}}).encode()))
        with mock.patch.object(paddle.urllib.request, "urlopen",
                               side_effect=err):
            url, info = paddle.create_checkout({"id": 7})
        self.assertIsNone(url)
        self.assertEqual("transaction_checkout_not_enabled", info["error"])


if __name__ == "__main__":
    unittest.main()
