import copy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import catalog

UTC = timezone.utc
NOW = datetime(2027, 1, 21, 12, 0, tzinfo=UTC)
# Fixed engineering fixtures; the live catalog changes independently of tests.
# Never use the current edition as the baseline for simulated future signals.
EDITION = {
    "schema": 2, "publisher": "Fixture", "published": "2026-12-18T00:00:00Z",
    "expires": "2027-03-18T00:00:00Z",
    "trends": [
        {"style": "tech-house", "bpm": 128, "swing": .28,
         "evolution": {"melody": "answering", "rhythm": "syncopated",
                       "bass": "short", "harmony": "triads", "arrangement": "balanced",
                       "phraseBars": 4, "brightness": .58,
                       "sounds": {"bass": "saw", "chords": "stab", "lead": "chop", "drums": "909", "fx": "dark"}},
         "sources": [{"name": "Fixture", "url": "https://example.com/fixture"}]},
        {"style": "minimal-deep-tech", "bpm": 129,
         "evolution": {"melody": "economical", "rhythm": "spacious",
                       "bass": "short", "harmony": "sevenths", "arrangement": "balanced",
                       "phraseBars": 8, "brightness": .37,
                       "sounds": {"bass": "sub", "chords": "glass", "lead": "pluck", "drums": "lofi", "fx": "tape"}},
         "sources": [{"name": "Fixture", "url": "https://example.com/fixture"}]},
    ],
}
AVAILABLE = set(catalog.STYLES)

def source(pub, text, n=1, ago=1):
    host = catalog.SOURCES[pub][1].split("/")[2]
    return catalog.signals(pub, f"https://{host}/article-{n}", NOW-timedelta(days=ago), "", text, AVAILABLE)

def corroborated():
    return (source("djmag", "Tech house is increasingly embracing rolling percussion and reese bass.") +
            source("mixmag", "A new wave in tech house favours rolling percussion, with reese bass at its core."))

class CatalogTests(unittest.TestCase):
    def test_included_catalog_and_closed_schema(self):
        catalog.validate_edition(EDITION)
        live = catalog.validate_edition(json.loads((catalog.ROOT / "music-edition.json").read_text()))
        self.assertEqual(set(catalog.BASE_PROFILES) | {t["style"] for t in live["trends"]}, set(catalog.STYLES))
        for modify in (
            lambda e: e.update({"code": "execute"}),
            lambda e: e["trends"][0]["evolution"].update({"notes": [1, 2, 3]}),
            lambda e: e["trends"][0]["evolution"]["sounds"].update({"lead": "https://example.com/song.wav"}),
            lambda e: e["trends"][0].update({"bpm": 999}),
            lambda e: e["trends"][0]["sources"][0].update({"url": "https://127.0.0.1/secret"}),
            lambda e: e["trends"].append(deepcopy(e["trends"][0])),
            lambda e: e.update({"published": "Tue, 01 Dec 2026 10:00:00 GMT"}),
        ):
            e = deepcopy(EDITION)
            modify(e)
            with self.assertRaises(ValueError):
                catalog.validate_edition(e)

    def test_releases_popularity_and_negation_are_not_musical_evidence(self):
        for text in (
            "Tech house has overtaken melodic techno in the charts.",
            "A new tech house single features rolling percussion.",
            "Tech house is increasingly moving away from rolling percussion.",
            "A new wave of tech house is contrasting with melodic techno and rolling percussion.",
            "Rolling percussion is increasingly popular.",
            "Tech house is increasingly popular at festivals.",
            "A new wave of minimal tech house features rolling percussion.",
        ):
            if "minimal tech house" in text:
                found = source("djmag", text)
                self.assertEqual({s["style"] for s in found}, {"minimal-deep-tech"})
            else:
                self.assertFalse(source("djmag", text))

    def test_one_outlet_multiple_articles_and_syndication_are_insufficient(self):
        one = source("djmag", "Tech house is increasingly embracing rolling percussion.", 1)
        one += source("djmag", "A new wave in tech house uses rolling percussion.", 2)
        self.assertEqual(catalog.update_edition(EDITION, one, NOW)[1], [])
        same = one[:1] + source("mixmag", "Tech house is increasingly embracing rolling percussion.", 5)
        self.assertEqual(catalog.update_edition(EDITION, same, NOW)[1], [])

    def test_two_independent_sources_change_actual_generator_parameters(self):
        result, changes = catalog.update_edition(EDITION, corroborated(), NOW)
        catalog.validate_edition(result)
        self.assertEqual({c["parameter"] for c in changes}, {"rhythm", "sounds.bass"})
        before = EDITION["trends"][0]
        after = result["trends"][0]
        self.assertEqual(after["evolution"]["rhythm"], "rolling")
        self.assertEqual(after["evolution"]["sounds"]["bass"], "reese")
        self.assertEqual(after["bpm"], before["bpm"])
        self.assertEqual(after["evolution"]["melody"], before["evolution"]["melody"])
        self.assertEqual(result["trends"][1:], [dict(t, updated=EDITION["published"]) for t in EDITION["trends"][1:]])
        self.assertEqual(len(result["trends"]), len(EDITION["trends"]))
        self.assertEqual(EDITION["trends"][0]["evolution"]["sounds"]["bass"], "saw")
        self.assertIn("DJ Mag", after["sources"][0]["name"])
        # The same evidence cannot age/reissue the edition on later checks.
        self.assertEqual(catalog.update_edition(result, corroborated(), NOW+timedelta(days=7)), (result, []))

    def test_new_style_from_original_base_requires_corroboration(self):
        evidence = source("djmag", "Organic house is increasingly embracing reese bass.")
        self.assertEqual(catalog.update_edition(EDITION, evidence, NOW)[1], [])
        evidence += source("mixmag", "A new wave in organic house favours reese bass.")
        updated, changes = catalog.update_edition(EDITION, evidence, NOW)
        self.assertEqual(len(updated["trends"]), len(EDITION["trends"])+1)
        self.assertEqual(updated["trends"][:-1], [dict(t, updated=EDITION["published"]) for t in EDITION["trends"]])
        self.assertEqual(updated["trends"][-1]["style"], "organic-house")
        self.assertEqual(updated["trends"][-1]["evolution"]["sounds"]["bass"], "reese")
        self.assertEqual(len(updated["trends"][-1]["sources"]), 2)
        self.assertEqual(changes[0]["parameter"], "sounds.bass")


    def test_phrase_and_timbre_signals_preserve_individual_profile_dates(self):
        evidence = source("djmag", "Tech house is increasingly using eight bar melodic phrases and dark synth leads.")
        evidence += source("mixmag", "A new wave in tech house favours eight bar melodic phrases and dark synth timbres.")
        updated, changes = catalog.update_edition(EDITION, evidence, NOW)
        self.assertEqual({c["parameter"] for c in changes}, {"phraseBars", "brightness"})
        self.assertEqual(updated["trends"][0]["updated"], catalog.stamp(NOW))
        self.assertEqual(updated["trends"][1]["updated"], EDITION["published"])
        self.assertEqual(updated["trends"][0]["evolution"]["brightness"], .38)
        self.assertEqual(updated["trends"][0]["evolution"]["phraseBars"], 8)

    def test_conflicts_and_old_signals_do_not_overwrite(self):
        conflict = corroborated() + source("musicradar", "In tech house a new wave favours sparse percussion.", 4)
        after, changes = catalog.update_edition(EDITION, conflict, NOW)
        self.assertEqual({c["parameter"] for c in changes}, {"sounds.bass"})
        self.assertEqual(after["trends"][0]["evolution"]["rhythm"], EDITION["trends"][0]["evolution"]["rhythm"])
        stale = source("djmag", "Tech house is increasingly embracing rolling percussion.", 1, ago=90)
        stale += source("mixmag", "A new wave in tech house features rolling percussion.", 2, ago=90)
        self.assertEqual(catalog.update_edition(EDITION, stale, NOW)[1], [])

    def test_rss_parser_extracts_only_bounded_signals(self):
        xml = b"""<rss version="2.0"><channel><item><title>Tech House</title>
          <description><![CDATA[<p>A new wave in tech house uses rolling percussion.</p><script>New wave in tech house uses reese bass.</script>]]></description>
          <link>https://djmag.com/article?tracking=1</link><pubDate>Wed, 20 Jan 2027 10:00:00 GMT</pubDate>
          </item><item><title>Not allowed</title><link>https://example.com/private</link>
          <pubDate>Wed, 20 Jan 2027 10:00:00 GMT</pubDate><description>Tech house is increasingly embracing rolling percussion.</description>
          </item></channel></rss>"""
        count, evidence = catalog.feed_items(xml, "djmag", NOW, AVAILABLE)
        self.assertEqual(count, 1)
        self.assertEqual(len(evidence), 1)
        self.assertEqual(evidence[0]["url"], "https://djmag.com/article")
        self.assertEqual(evidence[0]["value"], "rolling")
        self.assertNotIn("A new wave", json.dumps(evidence))
        with self.assertRaises(ValueError):
            catalog.feed_items(b"<!DOCTYPE rss [<!ENTITY x SYSTEM 'file:///etc/passwd'>]><rss/>", "djmag", NOW, AVAILABLE)

    def test_atom_and_invalid_dates(self):
        xml = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>News</title>
          <link href="https://mixmag.net/article"/><published>2027-01-20T10:00:00Z</published>
          <summary>A new wave in tech house favours rolling percussion.</summary></entry>
          <entry><title>Undated</title><link href="https://mixmag.net/article-2"/>
          <summary>A new wave in tech house favours rolling percussion.</summary></entry></feed>"""
        self.assertEqual(catalog.feed_items(xml, "mixmag", NOW, AVAILABLE)[0], 1)

    def test_outage_and_missing_signals_never_publish_false_updates(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            catalog.write_json(directory / "music-edition.json", EDITION)
            original = (directory / "music-edition.json").read_bytes()
            # Prior corroboration cannot publish if fewer than two feeds are reachable.
            catalog.write_json(directory / "monitor.json", {"evidence": corroborated()})
            with patch.object(catalog, "fetch_feed", side_effect=OSError("network unavailable")):
                self.assertEqual(catalog.run(directory, NOW), [])
            self.assertEqual((directory / "music-edition.json").read_bytes(), original)
            monitor = catalog.read_json(directory / "monitor.json")
            self.assertTrue(all(x["status"] == "unavailable" for x in monitor["sources"].values()))

    def test_successful_refresh_publishes_and_stores_only_metadata(self):
        responses = {
            "djmag": b'<rss><channel><item><link>https://djmag.com/news</link><pubDate>Wed, 20 Jan 2027 10:00:00 GMT</pubDate><description>Tech house is increasingly embracing rolling percussion.</description></item></channel></rss>',
            "mixmag": b'<rss><channel><item><link>https://mixmag.net/news</link><pubDate>Wed, 20 Jan 2027 10:00:00 GMT</pubDate><description>A new wave in tech house favours rolling percussion.</description></item></channel></rss>',
            "musicradar": b'<rss><channel/></rss>',
            "attack": b'<rss><channel/></rss>',
        }
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            catalog.write_json(directory / "music-edition.json", EDITION)
            with patch.object(catalog, "fetch_feed", side_effect=lambda publisher: responses[publisher]):
                changes = catalog.run(directory, NOW)
            self.assertEqual(len(changes), 1)
            self.assertEqual(catalog.read_json(directory / "music-edition.json")["published"], catalog.stamp(NOW))
            self.assertNotIn("embracing rolling percussion", (directory / "monitor.json").read_text())

    def test_redirect_whitelist(self):
        handler = catalog.SamePublisher({"djmag.com"})
        for value in ("http://djmag.com/rss", "https://example.com/rss", "https://127.0.0.1/rss"):
            with self.assertRaises(ValueError):
                handler.redirect_request(None, None, 301, "", {}, value)

def deepcopy(value):
    return copy.deepcopy(value)

if __name__ == "__main__":
    unittest.main()
