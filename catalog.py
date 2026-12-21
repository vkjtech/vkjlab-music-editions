"""VKJLAB original music-edition publisher. Python standard library only."""
from __future__ import annotations

import argparse
from collections import defaultdict
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE if (HERE / "music-edition.json").exists() else HERE.parent
SOURCES = {
    "djmag": ("DJ Mag", "https://djmag.com/rss.xml", {"djmag.com", "www.djmag.com"}),
    "mixmag": ("Mixmag", "https://mixmag.net/rss.xml", {"mixmag.net", "www.mixmag.net"}),
    "musicradar": ("MusicRadar", "https://www.musicradar.com/feeds.xml", {"musicradar.com", "www.musicradar.com"}),
    "attack": ("Attack Magazine", "https://www.attackmagazine.com/feed/", {"attackmagazine.com", "www.attackmagazine.com"}),
}
STYLES = {
    "house": ("house music",),
    "tech-house": ("tech house",),
    "minimal-deep-tech": ("minimal deep tech", "minimal tech house", "deep tech"),
    "deep-house": ("deep house",),
    "soulful-house": ("soulful house",),
    "piano-house": ("piano house",),
    "jackin-house": ("jackin house", "jackin' house"),
    "afro-house": ("afro house",),
    "afro-tech": ("afro tech",),
    "organic-house": ("organic house",),
    "amapiano": ("amapiano",),
    "latin-tech": ("latin tech",),
    "melodic-house": ("melodic house",),
    "melodic-techno": ("melodic techno",),
    "progressive-house": ("progressive house",),
    "indie-dance": ("indie dance",),
    "uk-garage": ("uk garage", "ukg"),
    "speed-garage": ("speed garage",),
    "bass-house": ("bass house",),
    "dance-pop": ("dance pop",),
    "future-rave": ("future rave",),
    "nu-disco": ("nu disco",),
    "hard-groove": ("hard groove", "hardgroove"),
    "acid-house": ("acid house",),
    "trance": ("trance music",),
    "breakbeat": ("breakbeat", "breaks music"),
}
ENUMS = {
    "melody": ("economical", "ascending", "descending", "answering", "oscillating"),
    "rhythm": ("straight", "syncopated", "spacious", "rolling"),
    "bass": ("short", "sustained", "alternating"),
    "harmony": ("triads", "sevenths", "suspended", "open"),
    "arrangement": ("compact", "balanced", "extended"),
}
SOUNDS = {
    "bass": ("saw", "sub", "acid", "reese", "organ"),
    "chords": ("piano", "superpad", "stab", "pad", "organ", "rhodes", "glass"),
    "lead": ("pluck", "bigroom", "supersaw", "marimba", "flute", "chop"),
    "drums": ("909", "edm", "808", "organic", "lofi"),
    "fx": ("festival", "dark", "tape"),
}
# Original base vocabulary for the remaining Studio styles. These are not
# trend measurements, and no profile is published until corroborated evidence
# changes at least one of its production parameters.
BASE_PROFILES = {
    # BPM, swing, melody, rhythm, bass, harmony, form, phrase, brightness, local timbres
    "house": (124, .28, "answering", "syncopated", "short", "triads", "balanced", 4, .58, "organ piano pluck 909 tape"),
    "deep-house": (120, .30, "economical", "spacious", "sustained", "sevenths", "extended", 8, .36, "sub rhodes flute 808 tape"),
    "soulful-house": (122, .45, "answering", "syncopated", "alternating", "sevenths", "balanced", 8, .50, "organ rhodes flute lofi tape"),
    "piano-house": (126, .28, "answering", "straight", "short", "triads", "balanced", 4, .70, "organ piano pluck 909 tape"),
    "jackin-house": (126, .58, "oscillating", "syncopated", "short", "sevenths", "compact", 4, .60, "organ organ chop lofi tape"),
    "organic-house": (116, .20, "ascending", "spacious", "sustained", "open", "extended", 8, .42, "sub pad flute organic tape"),
    "amapiano": (112, .42, "answering", "syncopated", "alternating", "sevenths", "extended", 8, .42, "sub rhodes marimba organic tape"),
    "progressive-house": (124, .12, "ascending", "rolling", "alternating", "suspended", "extended", 8, .56, "saw pad pluck 909 dark"),
    "dance-pop": (124, .08, "answering", "straight", "short", "triads", "compact", 8, .78, "saw piano supersaw edm festival"),
    "future-rave": (130, .04, "oscillating", "straight", "alternating", "open", "compact", 4, .82, "saw superpad bigroom edm festival"),
    "nu-disco": (118, .38, "answering", "syncopated", "alternating", "sevenths", "balanced", 4, .58, "organ rhodes pluck lofi tape"),
    "hard-groove": (142, .24, "economical", "rolling", "short", "open", "balanced", 4, .68, "saw stab chop 909 dark"),
    "acid-house": (126, .18, "oscillating", "rolling", "alternating", "triads", "balanced", 4, .72, "acid stab chop 909 dark"),
    "trance": (138, .0, "ascending", "rolling", "sustained", "suspended", "extended", 8, .80, "saw superpad supersaw 909 festival"),
    "breakbeat": (132, .28, "answering", "syncopated", "short", "open", "balanced", 4, .65, "reese stab pluck 909 dark"),
}


def base_profile(style):
    bpm, swing, melody, rhythm, bass, harmony, form, phrase, brightness, sounds = BASE_PROFILES[style]
    return {"style": style, "bpm": bpm, "swing": swing,
            "evolution": {"melody": melody, "rhythm": rhythm, "bass": bass, "harmony": harmony,
                          "arrangement": form, "phraseBars": phrase, "brightness": brightness,
                          "sounds": dict(zip(SOUNDS, sounds.split()))}, "sources": []}


# Only explicit production vocabulary; general genre popularity is never evidence.
FEATURES = {
    ("melody", "answering"): r"call and response (?:melod(?:y|ies|ic)|hooks?|motifs?)|(?:melod(?:y|ies|ic)|hooks?|motifs?) in call and response",
    ("melody", "economical"): r"(?:sparse|minimal|stripped back) melodic (?:motifs?|phrases?|hooks?)",
    ("melody", "ascending"): r"ascending melodic (?:motifs?|phrases?|hooks?)",
    ("melody", "descending"): r"descending melodic (?:motifs?|phrases?|hooks?)",
    ("rhythm", "syncopated"): r"syncopated (?:drum patterns?|rhythms?|percussive grooves?)",
    ("melody", "oscillating"): r"oscillating melodic (?:motifs?|phrases?|hooks?)",
    ("rhythm", "straight"): r"straight (?:sixteenth note|16th note) (?:rhythms?|drum patterns?)",
    ("phraseBars", 4): r"four bar (?:melodic|rhythmic) phrases?",
    ("phraseBars", 8): r"eight bar (?:melodic|rhythmic) phrases?",
    ("brightness", .72): r"bright (?:synth leads?|synth timbres?|synth tones?)",
    ("brightness", .38): r"dark (?:synth leads?|synth timbres?|synth tones?)",
    ("rhythm", "rolling"): r"rolling (?:percussion|drum grooves?|rhythms?)",
    ("rhythm", "spacious"): r"(?:sparse|spacious) (?:percussion|drum patterns?|rhythms?)",
    ("bass", "short"): r"(?:staccato basslines?|short bass notes?|short bass stabs?)",
    ("bass", "sustained"): r"(?:sustained basslines?|long bass notes?)",
    ("harmony", "sevenths"): r"(?:seventh|7th) chords?",
    ("harmony", "suspended"): r"suspended (?:chords?|harmon(?:y|ies))",
    ("arrangement", "compact"): r"(?:shorter|compact) (?:arrangements?|breakdowns?)",
    ("arrangement", "extended"): r"(?:longer|extended) (?:arrangements?|breakdowns?)",
    ("sounds.bass", "reese"): r"reese bass(?:lines?)?",
    ("sounds.bass", "sub"): r"sub bass(?:lines?)?",
    ("sounds.bass", "acid"): r"(?:303|acid) basslines?",
    ("sounds.chords", "rhodes"): r"rhodes (?:chords?|keys?)",
    ("sounds.chords", "pad"): r"(?:warm|slow attack) synth pads?",
    ("sounds.chords", "stab"): r"(?:short|percussive) synth stabs?",
    ("sounds.lead", "pluck"): r"plucked synth (?:leads?|hooks?)",
    ("sounds.lead", "supersaw"): r"supersaw (?:leads?|hooks?)",
    ("sounds.lead", "marimba"): r"marimba (?:leads?|hooks?|melod(?:y|ies))",
    ("sounds.drums", "organic"): r"organic (?:drums?|percussion)",
    ("sounds.drums", "909"): r"909 (?:drums?|percussion|drum patterns?)",
    ("sounds.drums", "lofi"): r"lo fi (?:drums?|percussion)",
}
TREND = re.compile(r"\b(?:increasingly|growing trend|new wave|resurgence|renewed interest|return(?:ing)? to|shift(?:ing)? (?:towards?|to)|becoming (?:more|a staple)|current trend|emerging trend|gaining (?:ground|traction)|is evolving towards?)\b")
CONTRAST = re.compile(r"\b(?:not|never|no longer|without|rather than|instead of|less|abandon(?:ing)?|moving away|used to|avoid(?:ing)?|formerly|unlike|compared (?:to|with))\b")
UTC = timezone.utc
DAYS = 70
MAX_BYTES = 2_000_000


def stamp(value):
    return value.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_date(value):
    if not isinstance(value, str) or not value:
        raise ValueError("Missing date")
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        dt = parsedate_to_datetime(value)
    if dt is None or dt.tzinfo is None:
        raise ValueError("Unzoned date")
    return dt.astimezone(UTC)


def https_url(value, hosts=None):
    if not isinstance(value, str) or len(value) > 2048:
        return False
    try:
        u = urlsplit(value)
        return bool(u.scheme == "https" and u.hostname and not u.username and not u.password
                    and u.port in (None, 443) and not re.match(r"^(localhost|\d|\[)|\.local(?:host)?$", u.hostname)
                    and (hosts is None or u.hostname in hosts))
    except ValueError:
        return False


def fields(obj, required, optional=()):
    return isinstance(obj, dict) and set(required) <= set(obj) <= set(required) | set(optional)


def unit(x):
    return type(x) in (int, float) and 0 <= x <= 1


def validate_edition(doc):
    """Match Studio's closed schema 2; reject code, raw notes and external samples."""
    if not fields(doc, ("schema", "publisher", "published", "expires", "trends")) or type(doc["schema"]) is not int or doc["schema"] != 2:
        raise ValueError("Unsupported catalog schema")
    if not isinstance(doc["publisher"], str) or not 1 <= len(doc["publisher"]) <= 120:
        raise ValueError("Invalid publisher")
    dates = (doc["published"], doc["expires"])
    if any(not isinstance(d, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})", d) for d in dates) or parse_date(doc["expires"]) <= parse_date(doc["published"]):
        raise ValueError("Invalid date range")
    trends = doc["trends"]
    if not isinstance(trends, list) or not 1 <= len(trends) <= len(STYLES):
        raise ValueError("Invalid profile coverage")
    seen = set()
    for t in trends:
        if not fields(t, ("style", "bpm", "evolution", "sources"), ("swing", "intensity", "density", "updated")) or t["style"] not in STYLES or t["style"] in seen:
            raise ValueError("Invalid or duplicate style")
        seen.add(t["style"])
        if "updated" in t:
            updated = t["updated"]
            if not isinstance(updated, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})", updated) or parse_date(updated) > parse_date(doc["published"]):
                raise ValueError("Invalid profile publication date")
        if type(t["bpm"]) is not int or not 40 <= t["bpm"] <= 240 or any(k in t and not unit(t[k]) for k in ("swing", "intensity", "density")):
            raise ValueError("Unsafe production parameters")
        e = t["evolution"]
        if not fields(e, (*ENUMS, "phraseBars", "brightness", "sounds")) or any(e[k] not in choices for k, choices in ENUMS.items()):
            raise ValueError("Invalid grammar")
        if type(e["phraseBars"]) is not int or e["phraseBars"] not in (4, 8) or not unit(e["brightness"]):
            raise ValueError("Invalid musical phrase")
        if not fields(e["sounds"], SOUNDS) or any(e["sounds"][k] not in choices for k, choices in SOUNDS.items()):
            raise ValueError("Invalid local synth preset")
        refs = t["sources"]
        if not isinstance(refs, list) or not 1 <= len(refs) <= 8 or any(not fields(s, ("name", "url")) or not isinstance(s["name"], str) or not 1 <= len(s["name"]) <= 120 or not https_url(s["url"]) for s in refs):
            raise ValueError("Invalid source reference")
    return doc


class Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.bits = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden += 1
        elif tag in ("p", "br", "li", "div"):
            self.bits.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.hidden = max(0, self.hidden - 1)
        elif tag in ("p", "li", "div"):
            self.bits.append(" ")

    def handle_data(self, data):
        if not self.hidden:
            self.bits.append(data)


def plain(value):
    p = Text()
    p.feed((value or "")[:16000])
    return re.sub(r"\s+", " ", " ".join(p.bits)).strip()[:2500]


def normalized(value):
    return re.sub(r"\s+", " ", re.sub(r"[-‐‑–—]", " ", value.lower())).strip()


def genres(sentence):
    candidates = []
    for style, aliases in STYLES.items():
        for alias in aliases:
            for m in re.finditer(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", sentence):
                candidates.append((m.start(), m.end(), style))
    # Resolve overlaps by longest alias, never a generic genre hidden in another.
    accepted = []
    for s, e, style in sorted(candidates, key=lambda x: (x[2] == "house", -(x[1]-x[0]), x[0])):
        if not any(s < end and start < e for start, end, _ in accepted):
            accepted.append((s, e, style))
    return {style for _, _, style in accepted}


def signals(publisher, url, published, title, summary, available):
    evidence = []
    # Title/summary remain only in memory. Do not fetch full articles or previews.
    for raw in re.split(r"(?<=[.!?;])\s+", plain(title) + ". " + plain(summary)):
        sentence = normalized(raw)
        related = genres(sentence)
        if len(related) != 1 or not TREND.search(sentence) or CONTRAST.search(sentence):
            continue
        style = next(iter(related))
        if style not in available:
            continue
        for (field, value), pattern in FEATURES.items():
            if re.search(r"(?<!\w)(?:" + pattern + r")(?!\w)", sentence):
                evidence.append({"publisher": publisher, "url": url, "published": stamp(published),
                                 "style": style, "field": field, "value": value,
                                 "fingerprint": hashlib.sha256(sentence.encode("utf-8")).hexdigest()})
    return evidence


def local_name(tag):
    return tag.rsplit("}", 1)[-1]


def first(element, names):
    return next((child for child in element if local_name(child.tag) in names), None)


def content(element, names):
    child = first(element, names)
    return "".join(child.itertext()) if child is not None else ""


def feed_items(data, publisher, now, available):
    if len(data) > MAX_BYTES or re.search(br"<!\s*(?:DOCTYPE|ENTITY)", data, re.I):
        raise ValueError("Unsafe feed")
    root = ET.fromstring(data)
    if local_name(root.tag) not in ("rss", "feed", "RDF"):
        raise ValueError("Expected RSS or Atom")
    found = []
    valid = 0
    for item in root.iter():
        if local_name(item.tag) not in ("item", "entry"):
            continue
        try:
            link = first(item, ("link",))
            url = ((link.text or "").strip() or link.attrib.get("href", "")) if link is not None else ""
            dt = parse_date(content(item, ("pubDate", "published", "date")))
            if not https_url(url, SOURCES[publisher][2]) or not now-timedelta(days=DAYS) <= dt <= now:
                continue
            parsed = urlsplit(url)
            url = urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))
            valid += 1
            found.extend(signals(publisher, url, dt, content(item, ("title",)), content(item, ("description", "summary")), available))
        except (ValueError, TypeError, OverflowError):
            continue
    return valid, found


class SamePublisher(HTTPRedirectHandler):
    def __init__(self, hosts):
        self.hosts = hosts

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not https_url(newurl, self.hosts):
            raise ValueError("External redirect refused")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_feed(publisher):
    _, url, hosts = SOURCES[publisher]
    request = Request(url, headers={"User-Agent": "VKJLAB-Music-Editions/1.0 (public RSS reader; noncommercial music metadata)",
                                    "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml"})
    with build_opener(SamePublisher(hosts)).open(request, timeout=15) as response:
        if not https_url(response.geturl(), hosts):
            raise ValueError("Unexpected feed address")
        data = response.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("Feed too large")
        return data


def evidence_key(s):
    return (s["publisher"], s["url"], s["style"], s["field"], s["value"])


def retained(records, now, available):
    unique = {}
    for s in records:
        try:
            if not fields(s, ("publisher", "url", "published", "style", "field", "value", "fingerprint")) or s["publisher"] not in SOURCES:
                continue
            if not isinstance(s["fingerprint"], str) or not re.fullmatch(r"[a-f0-9]{64}", s["fingerprint"]):
                continue
            if (s["field"], s["value"]) not in FEATURES or s["style"] not in available or not https_url(s["url"], SOURCES[s["publisher"]][2]):
                continue
            if len(s["url"]) > 512 or not now-timedelta(days=DAYS) <= parse_date(s["published"]) <= now:
                continue
            unique[evidence_key(s)] = s
        except (ValueError, TypeError, KeyError, OverflowError):
            continue
    return sorted(unique.values(), key=lambda s: (s["published"], *evidence_key(s)))[-200:]


def value_at(grammar, field):
    parent, dot, child = field.partition(".")
    return grammar[parent][child] if dot else grammar[parent]


def set_value(grammar, field, value):
    parent, dot, child = field.partition(".")
    if dot:
        grammar[parent][child] = value
    else:
        grammar[parent] = value


def update_edition(edition, evidence, now):
    validate_edition(edition)
    old_date = parse_date(edition["published"])
    if parse_date(stamp(now)) <= old_date:
        raise ValueError("Publication clock must advance")
    profile_dates = {p["style"]: parse_date(p.get("updated", edition["published"])) for p in edition["trends"]}
    fresh = [s for s in retained(evidence, now, set(STYLES))
             if parse_date(s["published"]) > profile_dates.get(s["style"], old_date)]
    grouped = defaultdict(lambda: defaultdict(list))
    for s in fresh:
        grouped[s["style"], s["field"]][s["value"]].append(s)
    updated = deepcopy(edition)
    changes = []
    existing = {p["style"] for p in updated["trends"]}
    candidates = updated["trends"][:] + [base_profile(style) for style in sorted(BASE_PROFILES)
                                         if style not in existing and any(s == style for s, _ in grouped)]
    for profile in candidates:
        refs = []
        decisions = 0
        for (style, field), options in sorted(grouped.items()):
            if style != profile["style"] or len(options) != 1 or decisions >= 3:
                continue  # Any conflicting contemporary evidence is not a decision.
            value, matches = next(iter(options.items()))
            pair = next(((a, b) for a in matches for b in matches
                         if a["publisher"] != b["publisher"] and a["url"] != b["url"]
                         and a["fingerprint"] != b["fingerprint"]), None)
            if pair is None:
                continue
            old = value_at(profile["evolution"], field)
            if old == value:
                continue
            set_value(profile["evolution"], field, value)
            decisions += 1
            changes.append({"style": style, "parameter": field, "before": old, "after": value})
            # Retain two distinct corroborating references for every change.
            for item in sorted(pair, key=lambda s: s["publisher"]):
                refs.append({"name": SOURCES[item["publisher"]][0] + " · segnale editoriale " + item["published"][:10], "url": item["url"]})
        if refs:
            profile["updated"] = stamp(now)
            unique = {}
            for ref in [*refs, *profile["sources"]]:
                unique.setdefault(ref["url"], ref)
            profile["sources"] = list(unique.values())[:8]
            if profile["style"] not in existing:
                updated["trends"].append(profile)
    if not changes:
        return edition, []
    # Preserve the individual profile's age when another genre is revised.
    for profile in updated["trends"]:
        profile.setdefault("updated", edition["published"])
    updated["publisher"] = "VKJLAB · Edizione " + now.strftime("%Y-%m-%d")
    updated["published"] = stamp(now)
    updated["expires"] = stamp(now + timedelta(days=90))
    validate_edition(updated)
    return updated, changes


def read_json(path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def write_json(path, value):
    data = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if len(data.encode("utf-8")) > 256000:
        raise ValueError("Catalog/monitor exceeds size bound")
    temporary = path.with_suffix(".tmp")
    temporary.write_text(data, encoding="utf-8")
    temporary.replace(path)


def run(directory, now):
    edition_path = directory / "music-edition.json"
    monitor_path = directory / "monitor.json"
    edition = validate_edition(read_json(edition_path))
    available = set(STYLES)
    previous = read_json(monitor_path, {}) or {}
    evidence = retained(previous.get("evidence", []), now, available)
    status = {}
    for publisher in SOURCES:
        try:
            count, found = feed_items(fetch_feed(publisher), publisher, now, available)
            evidence.extend(found)
            status[publisher] = {"status": "ok", "recentItems": count, "signals": len(found)}
        except Exception as error:
            status[publisher] = {"status": "unavailable", "reason": type(error).__name__}
    evidence = retained(evidence, now, available)
    # No edition change while fewer than two independent feeds can be read now.
    if sum(s["status"] == "ok" for s in status.values()) >= 2:
        next_edition, changes = update_edition(edition, evidence, now)
    else:
        next_edition, changes = edition, []
    if changes:
        write_json(edition_path, next_edition)
    # Only compact operational facts and source references; no article text.
    write_json(monitor_path, {"checked": stamp(now), "sources": status, "edition": next_edition["published"],
                              "changes": changes, "evidence": evidence})
    print(json.dumps({"checked": stamp(now), "sources": status, "changes": changes}, ensure_ascii=False))
    return changes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate", action="store_true", help="Validate the bundled JSON without network")
    parser.add_argument("--directory", type=Path, default=ROOT, help="Directory holding the edition and monitor")
    args = parser.parse_args()
    if args.validate:
        validate_edition(read_json(args.directory / "music-edition.json"))
        print("VKJLAB schema 2: valid")
    else:
        run(args.directory, datetime.now(UTC))
