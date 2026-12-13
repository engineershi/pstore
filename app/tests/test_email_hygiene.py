# -*- coding: utf-8 -*-
"""Email deliverability hygiene: never attempt provably-undeliverable addresses,
and suppress the real address named in a hard-bounce (DSN) report.

Covers the three observed failure classes:
  1. reserved domains (bl1@example.com)        -> refused before the socket
  2. real server blocking (robar@pldi.net)     -> suppressed from the DSN body
  3. dead mailbox (laurenbaino3@hotmail.com)   -> suppressed from the DSN body
"""

import os
import sys
import unittest
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import mailer
import server


class TestDeliverable(unittest.TestCase):
    def test_reserved_domains_are_refused(self):
        for addr in ("bl1@example.com", "x@example.org", "a@mail.example.net",
                     "foo@bar.test", "a@thing.invalid", "root@localhost",
                     "local-only", "no-at-sign.example.com", "a@b"):
            self.assertFalse(mailer.deliverable(addr), addr)

    def test_real_addresses_are_deliverable(self):
        for addr in ("robar@pldi.net", "laurenbaino3@hotmail.com",
                     "person@gmail.com", "Jane <jane.doe@acme.io>"):
            self.assertTrue(mailer.deliverable(addr), addr)

    def test_smtp_send_refuses_reserved_without_network(self):
        # No socket is opened for a reserved address; returns False immediately.
        self.assertFalse(mailer._smtp_send("s", "b", "bl1@example.com"))


class TestBounceParsing(unittest.TestCase):
    def _msg(self, subject, text, frm="mailer-daemon@googlemail.com"):
        return {"from_addr": frm, "from_name": "Mail Delivery Subsystem",
                "subject": subject, "text": text, "html": "",
                "to_header": "psolutioncred@gmail.com", "message_id": "",
                "in_reply_to": "", "date": ""}

    def test_detects_all_three_classes(self):
        cases = [
            ("Delivery Status Notification (Failure)",
             "Your message wasn't delivered to bl1@example.com because the domain "
             "example.com couldn't be found."),
            ("Message blocked",
             "Your message to robar@pldi.net has been blocked."),
            ("Address not found",
             "Your message wasn't delivered to laurenbaino3@hotmail.com because "
             "the address couldn't be found, or is unable to receive mail."),
        ]
        for subj, text in cases:
            m = self._msg(subj, text)
            self.assertTrue(server._detect_bounce(m), subj)

    def test_extracts_failed_recipient(self):
        cases = [
            ("Delivery Status Notification (Failure)",
             "Your message wasn't delivered to bl1@example.com because ...",
             "bl1@example.com"),
            ("Message blocked",
             "Your message to robar@pldi.net has been blocked.", "robar@pldi.net"),
            ("Address not found",
             "Your message wasn't delivered to laurenbaino3@hotmail.com because ...",
             "laurenbaino3@hotmail.com"),
            ("Undelivered Mail",
             "Final-Recipient: rfc822; Someone@Example.org\r\nAction: failed",
             "someone@example.org"),
        ]
        for subj, text, want in cases:
            self.assertEqual(server._bounce_failed_recipient(self._msg(subj, text)),
                             want, subj)

    def test_normal_reply_is_not_a_bounce(self):
        m = self._msg("Re: your picks", "Thanks, I bought one!", frm="jane@acme.io")
        self.assertFalse(server._detect_bounce(m))

    def test_soft_bounce_is_delay_not_hard(self):
        m = self._msg(
            "Delivery incomplete",
            "There was a temporary problem delivering your message to "
            "bazdave@yahoo.com. Gmail will retry for 20 more hours.")
        self.assertFalse(server._detect_bounce(m))
        self.assertTrue(server._detect_soft_bounce(m))
        self.assertEqual(server._bounce_failed_recipient(m), "bazdave@yahoo.com")


class TestSuppression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = "/tmp/pstore_test_hygiene_%s.db" % uuid.uuid4().hex[:8]
        cls._saved_db = os.environ.get("PSTORE_DB")
        os.environ["PSTORE_DB"] = cls.db
        os.environ.pop("PSTORE_URL", None)
        import importlib
        importlib.reload(server)

    @classmethod
    def tearDownClass(cls):
        if cls._saved_db is None:
            os.environ.pop("PSTORE_DB", None)
        else:
            os.environ["PSTORE_DB"] = cls._saved_db
        if os.path.exists(cls.db):
            os.unlink(cls.db)

    def setUp(self):
        with server._lock:
            conn = server._db()
            conn.execute("DELETE FROM subscribers")
            conn.execute("DELETE FROM email_events")
            conn.commit()
            conn.close()

    def _sub(self, email):
        conn = server._db()
        row = conn.execute("SELECT id, unsubscribed FROM subscribers WHERE email=?",
                           (email,)).fetchone()
        conn.close()
        return row

    def test_reserved_rows_are_suppressed(self):
        conn = server._db()
        conn.execute("INSERT INTO subscribers (email, confirmed, unsubscribed) "
                     "VALUES (?,1,0)", ("bl1@example.com",))
        conn.commit()
        server._suppress_undeliverable_subscribers(conn)
        conn.commit()
        row = self._sub("bl1@example.com")
        conn.close()
        self.assertEqual(row["unsubscribed"], 1)

    def test_hard_bounce_suppresses_failed_recipient(self):
        conn = server._db()
        conn.execute("INSERT INTO subscribers (email, confirmed, unsubscribed) "
                     "VALUES (?,1,0)", ("laurenbaino3@hotmail.com",))
        conn.commit()
        conn.close()

        msg = {"from_addr": "mailer-daemon@googlemail.com",
               "from_name": "Mail Delivery Subsystem",
               "subject": "Address not found",
               "text": "Your message wasn't delivered to laurenbaino3@hotmail.com "
                       "because the address couldn't be found, or is unable to "
                       "receive mail.",
               "html": "", "to_header": "psolutioncred@gmail.com",
               "message_id": "<bounce-1@mail>", "in_reply_to": "", "date": ""}
        res = server._ingest_inbound([msg])
        self.assertEqual(res["bounces"], 1)
        self.assertEqual(self._sub("laurenbaino3@hotmail.com")["unsubscribed"], 1)

    def test_soft_bounce_delay_does_not_suppress(self):
        conn = server._db()
        conn.execute("INSERT INTO subscribers (email, confirmed, unsubscribed) "
                     "VALUES (?,1,0)", ("bazdave@yahoo.com",))
        conn.commit()
        conn.close()

        msg = {"from_addr": "mailer-daemon@googlemail.com",
               "from_name": "Mail Delivery Subsystem",
               "subject": "Delivery incomplete",
               "text": "There was a temporary problem delivering your message to "
                       "bazdave@yahoo.com. Gmail will retry for 20 more hours.",
               "html": "", "to_header": "psolutioncred@gmail.com",
               "message_id": "<delay-1@mail>", "in_reply_to": "", "date": ""}
        res = server._ingest_inbound([msg])
        self.assertEqual(res["delays"], 1)
        self.assertEqual(res["bounces"], 0)
        self.assertEqual(self._sub("bazdave@yahoo.com")["unsubscribed"], 0)


if __name__ == "__main__":
    unittest.main()
