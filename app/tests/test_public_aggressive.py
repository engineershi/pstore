# -*- coding: utf-8 -*-
import json
import os
import shutil
import sys
import unittest
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import amazon
import editorial
import seo
import server


class _Handler(BaseHTTPRequestHandler):
    handler = None
    received = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        body = self._read()
        self._write(body)

    def do_POST(self):
        body = self._read()
        self._write(body)

    def _read(self):
        self.received.append(self.path)
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n)
        self._req = self.path
        self._body = raw
        return raw

    def _write(self, payload):
        if isinstance(payload, (dict, list)):
            payload = json.dumps(payload).encode("utf-8")
        if self.headers.get("Authorization") == "Bearer natetok":
            # native gateway stub hit
            self.send_response(201)
        else:
            self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload if isinstance(payload, bytes) else str(payload).encode())


class TestTopics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = "/tmp/pstore_topic_%s.db" % uuid.uuid4().hex[:8]
        shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 "..", "pstore.db"), cls.db)
        os.environ["PSTORE_DB"] = cls.db
        import importlib
        importlib.reload(server)
        with server._lock:
            c = server._db()
            c.execute("DELETE FROM niches")
            c.execute("DELETE FROM topics")
            c.execute("INSERT INTO niches (keyword, market, products) VALUES (?,?,?)",
                      ("keto snacks", "com",
                       json.dumps([{"asin": "B0KETO", "title": "Keto Bar",
                                    "reviews": 50, "stars": 4.5,
                                    "price": 9.99, "currency": "USD",
                                    "url": "https://www.amazon.com/dp/B0KETO"}])))
            c.commit()
            c.close()

    def test_generate_topics_from_autosuggest(self):
        orig = amazon.autosuggest
        amazon.autosuggest = lambda kw, limit=12: [
            "keto snack bars", "keto snacks for weight loss", "keto chips", "a"]
        try:
            created = server.Handler._generate_topics(
                server.Handler.__new__(server.Handler), "keto-snacks", 5)
        finally:
            amazon.autosuggest = orig
        slugs = [c["slug"] for c in created]
        self.assertEqual(len(slugs), 3)  # 'a' is too short, filtered
        self.assertIn("keto-snack-bars", slugs)
        self.assertIn("keto-snacks-for-weight-loss", slugs)

    def test_topic_page_renders_and_is_indexable(self):
        # ensure at least one topic exists
        orig = amazon.autosuggest
        amazon.autosuggest = lambda kw, limit=12: ["keto snack bars", "b", "c", "d"]
        try:
            server.Handler._generate_topics(server.Handler.__new__(server.Handler), "keto-snacks", 2)
        finally:
            amazon.autosuggest = orig
        topics = server.Handler._topics_for(server.Handler.__new__(server.Handler), "keto-snacks")
        self.assertTrue(topics, "expected a generated topic")
        t = topics[0]
        niche = {"products": [{"asin": "B0KETO", "title": "Keto Bar", "reviews": 50,
                               "stars": 4.5, "price": 9.99,
                               "url": "https://www.amazon.com/dp/B0KETO"}]}
        html = seo.render_topic(t["term"], "keto snacks", niche, "keto-snacks").decode("utf-8")
        # unique H1 intent + no noindex + schema + corpus
        self.assertIn("Best %s" % t["term"], html)
        self.assertNotIn('name="robots" content="noindex', html)
        self.assertIn("application/ld+json", html)
        self.assertIn("ItemList", html)
        # canonical points at the nested URL so it's a distinct page
        self.assertIn("/n/keto-snacks/%s" % t["slug"], html)

    def test_public_niche_detail_withholds_scraped_ratings(self):
        h = server.Handler.__new__(server.Handler)
        h._topics_for = lambda slug: []
        base = {"asin": "B0K", "title": "Keto Bar", "price": 9.99,
                "stars": 4.5, "reviews": 50, "currency": "USD",
                "url": "https://www.amazon.com/dp/B0K"}
        scraped = {"keyword": "keto snacks", "products": [dict(base)]}
        out = server.Handler._niche_public(h, scraped, "keto-snacks")
        self.assertIsNone(out["products"][0]["stars"])
        self.assertIsNone(out["products"][0]["reviews"])

        licensed = {"keyword": "keto snacks",
                    "products": [dict(base, source="paapi")]}
        out = server.Handler._niche_public(h, licensed, "keto-snacks")
        self.assertEqual(out["products"][0]["stars"], 4.5)
        self.assertEqual(out["products"][0]["reviews"], 50)

    def test_item_list_jsonld_ranks_products(self):
        il = editorial.item_list_jsonld(
            [{"title": "A", "url": "https://a"}, {"title": "B", "url": "https://b"}],
            "keto snacks")
        self.assertEqual(il["@type"], "ItemList")
        pos = [e["position"] for e in il["itemListElement"]]
        self.assertEqual(pos, [1, 2])

    def test_sticky_cta_and_urgency_present(self):
        niche = {"products": [{"asin": "B0KETO", "title": "Keto Bar", "reviews": 50,
                               "stars": 4.5, "price": 9.99,
                               "url": "https://www.amazon.com/dp/B0KETO"}]}
        html = seo.render_niche("keto snacks", niche).decode("utf-8")
        self.assertIn("sticky-cta", html)
        self.assertIn('data-ev="sticky"', html)
        self.assertIn("prices pulled live", html.lower())

    def _sitemap_text(self):
        return server.Handler._sitemap(
            server.Handler.__new__(server.Handler)).decode("utf-8")

    def test_sitemap_excludes_relabelled_topic(self):
        """A nested /n/<parent>/<term> served by render_topic re-renders the
        PARENT's product list under the child's H1 -- all 27 children of
        /n/best-lawn-mower shipped the parent's identical 8 lawn-mower ASINs on
        2026-10-03, at 89.6% body-text similarity and self-canonical. Those
        pages render noindex and canonicalise to the parent (see
        server._thin_topic_paths), so listing them would contradict the page
        handed to the crawler."""
        sitemap = self._sitemap_text()
        topics = server.Handler._topics_for(
            server.Handler.__new__(server.Handler), "keto-snacks")
        thin = server._thin_topic_paths()
        for t in topics:
            path = "/n/keto-snacks/%s" % t["slug"]
            if path in thin:
                self.assertNotIn(path, sitemap)
            else:
                self.assertIn(path, sitemap)

    def test_sitemap_keeps_price_band_topic(self):
        """price-band and vs head-to-head pages DO earn their URL: one filters
        the parent's picks by price, the other pins two named ASINs. The thin
        gate must not swallow them."""
        server._THIN_TOPIC_SET_CACHE.update({"val": {"/n/keto-snacks/x"}, "at": 9e9})
        server._THIN_TOPIC_CACHE.update({"value": False, "at": 9e9})
        try:
            with server._lock:
                c = server._db()
                c.execute("INSERT OR IGNORE INTO topics "
                          "(parent_slug, term, slug) VALUES (?,?,?)",
                          ("keto-snacks", "keto snacks under $25", "under-25"))
                c.commit(); c.close()
            self.assertIn("/n/keto-snacks/under-25", self._sitemap_text())
            self.assertNotIn("/n/keto-snacks/x", self._sitemap_text())
        finally:
            server._THIN_TOPIC_SET_CACHE.update({"val": None, "at": 0.0})
            server._THIN_TOPIC_CACHE.update({"value": None, "at": 0.0})

    def test_opportunities_expose_longtail_tree(self):
        # prove a click so the winner appears
        with server._lock:
            c = server._db()
            c.execute("INSERT INTO clicks (slug, asin) VALUES ('keto-snacks', 'B0KETO')")
            c.commit(); c.close()
        orig = amazon.autosuggest
        saved_ttl = amazon.CACHE_TTL
        amazon.autosuggest = lambda kw, limit=12: ["keto snack bars", "b"]
        # The payload short-circuits to an empty "warming" response when the
        # render cache is on; force the blocking compute path this test asserts.
        amazon.CACHE_TTL = 0
        try:
            payload = server.Handler._opportunities_data(server.Handler.__new__(server.Handler))
        finally:
            amazon.autosuggest = orig
            amazon.CACHE_TTL = saved_ttl
        winner = next((w for w in payload["winners"]
                       if w["slug"] == "keto-snacks"), None)
        self.assertIsNotNone(winner)
        self.assertIn("topic_count", winner)
        self.assertIn("topic_urls", winner)
        topics = server.Handler._topics_for(server.Handler.__new__(server.Handler), "keto-snacks")
        if topics:
            self.assertGreaterEqual(winner["topic_count"], 1)

    def test_render_cache_is_hard_capped(self):
        # cache stays hard-bounded even when every entry is unexpired, so a
        # growing /n/ tree can't leak memory over time
        orig = dict(server._render_cache)
        server._render_cache.clear()
        try:
            ttl = 300.0
            for i in range(430):
                server._render_cache_put(("t", i), "<html>%d</html>" % i, ttl)
            self.assertLessEqual(len(server._render_cache), 400)
            self.assertIn(("t", 429), server._render_cache)
        finally:
            server._render_cache.clear()
            server._render_cache.update(orig)


if __name__ == "__main__":
    import unittest
    unittest.main()