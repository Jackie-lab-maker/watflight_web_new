#!/usr/bin/env python3
"""Serve the Watflight website, its media, and its React route payloads."""
import argparse
import functools
import gzip
import hashlib
from html import escape
import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
from urllib.parse import parse_qs, quote, unquote, urlsplit

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"
DATA = ROOT / "data"
MIRRORED_HOSTS = (
    "res.cloudinary.com", "a-us.storyblok.com", "a.storyblok.com",
    "www.gstatic.com", "cdn-cookieyes.com", "s3-recruiting.cdn.greenhouse.io",
    "job-boards.cdn.greenhouse.io",
)
PASSIVE_HOSTS = ("www.googletagmanager.com", "log.cookieyes.com")
MIME = {
    ".avif": "image/avif", ".js": "text/javascript", ".css": "text/css",
    ".wasm": "application/wasm", ".glb": "model/gltf-binary",
    ".exr": "application/octet-stream", ".woff2": "font/woff2",
    ".webmanifest": "application/manifest+json", ".m3u8": "application/vnd.apple.mpegurl",
}
READ_ACTION = re.compile(
    rb'\(0,[\w$]+\.createServerReference\)\("[a-f\d]+",[\w$]+\.callServer,void 0,'
    rb'[\w$]+\.findSourceMapURL,"(fetchStoriesPage|fetchImpactStoriesPage)"\)'
)
BRAND_ICONS = (
    "/favicon.ico", "/favicon-16x16.png", "/favicon-32x32.png",
    "/apple-touch-icon.png", "/android-chrome-192x192.png", "/android-chrome-512x512.png",
)
PRESS_LOGOS = (
    "/images/about/press-kit/logo.jpg",
    "/f/1003963/768x560/6b42f40fcf/logo-thumbnail.png",
)


def local_urls(raw):
    # "/assets/" and "https://" are both eight bytes. React's length-prefixed
    # Flight text rows therefore retain their framing, even inside an HTML script.
    for host in MIRRORED_HOSTS + PASSIVE_HOSTS:
        encoded = host.encode()
        raw = raw.replace(b"https://" + encoded, b"/assets/" + encoded)
    return raw.replace(b"https://s3.amazonaws.com/a-us.storyblok.com/",
                       b"/assets/s3.amazonaws.com/a-us.storyblok.com/")


def page_bytes(raw, path=None):
    raw = branded_bytes(local_urls(raw))
    if path is not None and path.parent.relative_to(SITE).as_posix() in (
        "newsroom", "impact", "newsroom/stories/impact",
    ):
        catalog = read_data("articles.json", {})
        tabs = ("news", "media-coverage") if path.parent.name == "newsroom" else ("impact",)
        cards = [
            [row["href"], row["title"], row["date"]]
            for tab in tabs for row in catalog[tab][:catalog["sizes"][tab]]
        ]
        card_data = json.dumps(cards).replace("<", "\\u003c").encode()
        # Vercel rendered these short dates in UTC. Match the client's published
        # date formatter before React hydrates the server-rendered cards.
        script = b"<script>window.WatflightPreview.alignDates(" + card_data + b");document.currentScript.remove()</script>"
        raw = raw.replace(b"</main>", script + b"</main>", 1)
    return raw.replace(b"<head>", b'<head><script src="/__preview/runtime.js"></script>', 1)


def script_bytes(raw):
    raw = branded_bytes(local_urls(raw))
    raw = raw.replace(b"https://js.hsforms.net/forms/embed/v2.js", b"/__preview/forms.js")
    raw = raw.replace(b"https://boards.greenhouse.io/embed/job_app?for=flyzipline&token=", b"/__preview/role?job=")
    raw = raw.replace(b'fetch("/api/contact-us",', b'window.WatflightPreview.submitContact(')
    # The media helper also recognizes source URLs by pattern before deriving
    # poster frames and clip renditions. Keep that recognition for local paths.
    raw = raw.replace(rb"^https?:\/\/res\.cloudinary\.com\/",
                      rb"^(?:https?:\/\/|\/assets\/)res\.cloudinary\.com\/")
    return READ_ACTION.sub(lambda m: b"window.WatflightPreview." + m[1], raw)


def media_type(path):
    suffix = path.suffix.lower()
    return MIME.get(suffix) or mimetypes.guess_type(str(path))[0] or "application/octet-stream"


def safe_file(url_path):
    decoded = unquote(url_path)
    if not decoded.startswith("/") or "\\" in decoded or any(ord(c) < 32 for c in decoded):
        return None
    if any(s in (".", "..") for s in decoded.split("/")):
        return None
    name = quote(decoded.lstrip("/"), safe="/~!$&()+,;=@_-.")
    file = SITE / name
    if not file.resolve().is_relative_to(SITE):
        return None
    return file


def safe_asset(url_path):
    url_path = url_path.replace("/assets/s3.amazonaws.com/a-us.storyblok.com/", "/assets/a-us.storyblok.com/", 1)
    file = safe_file(url_path)
    if file is None:
        return None
    if file.is_dir() and url_path.startswith(("/assets/a-us.storyblok.com/", "/assets/a.storyblok.com/")):
        return file / ("_source" + file.suffix)
    return file


def original_source(src):
    if src.startswith("/assets/"):
        return "https://" + src[len("/assets/"):]
    return src


def image_source(src):
    src = original_source(src)
    try:
        u = urlsplit(src)
        if (u.hostname in MIRRORED_HOSTS or (u.hostname == "s3.amazonaws.com" and u.path.startswith("/a-us.storyblok.com/"))) and u.scheme == "https":
            return safe_asset("/assets/" + u.hostname + u.path)
        if u.netloc and u.hostname not in ("www.zipline.com", "zipline.com"):
            return None
        return safe_asset(u.path) if u.path.startswith(("/images/", "/_next/static/", "/assets/")) else None
    except ValueError:
        return None


def image_key(src, width, quality):
    key = f"{original_source(src)}\n{width}\n{quality}"
    return hashlib.sha256(key.encode()).hexdigest()


def image_mime(head, fallback):
    if head.startswith(b"RIFF") and head[8:12] == b"WEBP":
        return "image/webp"
    if head[4:8] == b"ftyp" and head[8:12] in (b"avif", b"avis"):
        return "image/avif"
    if head.startswith(b"\xff\xd8"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG"):
        return "image/png"
    return fallback


@functools.lru_cache(maxsize=6)
def read_json(file, modified):
    return json.loads(file.read_text())


def read_data(name, default):
    file = DATA / name
    return read_json(file, file.stat().st_mtime_ns) if file.is_file() else default


@functools.lru_cache(maxsize=1)
def brand_replacements():
    paths = read_data("branding-paths.json", {})
    labels = {
        "Zipline — Home": "Watflight — Home",
        "Zipline Home": "Watflight Home",
        "https://www.zipline.com/og-default-v2.jpg": "/og-default-v2.jpg",
        '<link rel="icon" href="/site.webmanifest"': '<link rel="manifest" href="/site.webmanifest"',
        '"rel":"icon","href":"/site.webmanifest"': '"rel":"manifest","href":"/site.webmanifest"',
        r'\"rel\":\"icon\",\"href\":\"/site.webmanifest\"':
            r'\"rel\":\"manifest\",\"href\":\"/site.webmanifest\"',
    }
    icons = {url: url + "?brand=watflight" for url in BRAND_ICONS}
    return [(old.encode(), new.encode()) for old, new in {**paths, **labels, **icons}.items()]


def branded_bytes(raw):
    # The snapshots and their hydration bundles share this SVG path data.
    # Keep the original groups so navigation can still animate them independently.
    for old, new in brand_replacements():
        raw = raw.replace(old, new)
    return raw


@functools.lru_cache(maxsize=128)
def text_file(path, modified):
    raw = path.read_bytes()
    if path.suffix == ".html":
        return page_bytes(raw, path)
    if path.suffix == ".js":
        if path.name == "2i2l-exe3lb1x.js":
            raw = raw.replace(b"={droneJourneyScenes:[", b"=window.WatflightMotion??{droneJourneyScenes:[", 1)
        return script_bytes(raw)
    return local_urls(raw)


def byte_range(header, size):
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", header.strip())
    if not match or not (match[1] or match[2]) or size == 0:
        raise ValueError
    if not match[1]:
        count = int(match[2])
        if count <= 0:
            raise ValueError
        return max(size - count, 0), size - 1
    start = int(match[1])
    end = min(int(match[2]), size - 1) if match[2] else size - 1
    if start > end:
        raise ValueError
    return start, end


class Archive(BaseHTTPRequestHandler):
    server_version = "WatflightPreview"
    protocol_version = "HTTP/1.1"

    def handle(self):
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, fmt, *args):
        if len(args) >= 2 and str(args[1]).startswith(("4", "5")):
            super().log_message(fmt, *args)

    def reply(self, status, content=b"", kind="text/plain; charset=utf-8", headers=None):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(content)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD" and content:
            self.wfile.write(content)

    def send_file(self, path, kind=None):
        kind = kind or media_type(path)
        if path.suffix in (".html", ".js", ".css", ".json", ".webmanifest", ".svg"):
            body = text_file(path, path.stat().st_mtime_ns)
            headers = {"Cache-Control": "no-cache"}
            if path.suffix == ".html":
                headers["X-Robots-Tag"] = "noindex, nofollow"
                headers["Referrer-Policy"] = "no-referrer"
            return self.reply(200, body, kind, headers)
        size = path.stat().st_size
        start, end = 0, size - 1
        partial = self.headers.get("Range")
        if partial:
            try:
                start, end = byte_range(partial, size)
            except ValueError:
                return self.reply(416, headers={"Content-Range": f"bytes */{size}"})
        with path.open("rb") as source:
            if kind.startswith("image/") or path.suffix == ".img":
                kind = image_mime(source.read(16), kind)
            self.send_response(206 if partial else 200)
            self.send_header("Content-Type", kind)
            self.send_header("Accept-Ranges", "bytes")
            if kind.startswith("video/"):
                self.send_header("Vary", "User-Agent")
            self.send_header("Content-Length", str(end - start + 1))
            self.send_header("Cache-Control", "public, max-age=3600")
            if partial:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            if self.command == "HEAD":
                return
            source.seek(start)
            remaining = end - start + 1
            while remaining:
                block = source.read(min(256 * 1024, remaining))
                if not block:
                    break
                self.wfile.write(block)
                remaining -= len(block)

    def optimized_image(self, params):
        source = params.get("url", [""])[0]
        width, quality = params.get("w", [""])[0], params.get("q", ["75"])[0]
        if source.partition("?")[0].endswith(PRESS_LOGOS):
            replacement = image_source(source)
            if replacement and replacement.is_file():
                return self.send_file(replacement)
        key = image_key(source, width, quality)
        cached = DATA / "images" / (key + ".img")
        if cached.is_file():
            return self.send_file(cached, "image/jpeg")
        path = image_source(source)
        if path and path.is_file():
            return self.send_file(path)
        return self.reply(404, b"Image unavailable in this snapshot.")

    def route_data(self, route):
        table = read_data("flight.json", {})
        segments = table.get("routes", {}).get(route, {})
        name = self.headers.get("Next-Router-Segment-Prefetch")
        if not name:
            name = "meta" if "metadata-only" in self.headers.get("Next-Router-State-Tree", "") else "full"
        record = segments.get(name) or table.get("layouts", {}).get(name) or segments.get("full")
        if not record:
            return False
        body = gzip.decompress((DATA / "flight" / (record["id"] + ".gz")).read_bytes())
        headers = {k: v for k, v in record.items() if k.startswith("x-nextjs-")}
        headers["Vary"] = "RSC, Next-Router-Prefetch, Next-Router-Segment-Prefetch, Next-Router-State-Tree"
        self.reply(200, branded_bytes(local_urls(body)), "text/x-component", headers)
        return True

    def handle_get(self):
        url = urlsplit(self.path)
        path = url.path
        if not path.startswith(("/_", "/assets/", "/images/")):
            redirect = read_data("redirects.json", {}).get(path.rstrip("/") or "/")
            if redirect:
                status, destination = redirect
                if url.query and "?" not in destination:
                    destination += "?" + url.query
                return self.reply(status, headers={"Location": destination})
        if path == "/__preview/runtime.js":
            motion = (ROOT / "motion" / "home-flight.json").read_bytes()
            runtime = (ROOT / "runtime.js").read_bytes()
            return self.reply(200, b"window.WatflightMotion=" + motion + b";" + runtime, "text/javascript")
        if path.startswith("/assets/cdn-cookieyes.com/client_data/") and path.endswith("/script.js"):
            return self.send_file(SITE / "__preview" / "preferences.js")
        if path == "/__preview/role":
            job_id = parse_qs(url.query).get("job", [""])[0]
            job = read_data("roles.json", {}).get(job_id)
            if not job:
                return self.reply(404, b"Role unavailable.")
            title, location, description, application = job
            template = (DATA / "role-template.html").read_text()
            body = (template.replace("{{TITLE}}", escape(title)).replace("{{LOCATION}}", escape(location))
                    .replace("{{APPLY}}", escape(application, quote=True)).replace("{{DESCRIPTION}}", description))
            return self.reply(200, local_urls(body.encode()), "text/html; charset=utf-8")
        if path == "/__preview/articles.json":
            body = json.dumps(read_data("articles.json", {}), ensure_ascii=False).encode()
            return self.reply(200, local_urls(body), "application/json")
        if path == "/_next/image":
            return self.optimized_image(parse_qs(url.query))
        if path.startswith(tuple("/assets/" + h + "/" for h in PASSIVE_HOSTS)):
            return self.reply(200, b"", "text/javascript" if path.endswith(".js") else "text/plain")
        if self.headers.get("RSC") == "1" and self.route_data(path.rstrip("/") or "/"):
            return
        file = safe_asset(path)
        if not file:
            return self.reply(400)
        if file.is_dir():
            file = file / "index.html"
        if file.is_file():
            if path.startswith("/assets/res.cloudinary.com/") and path.endswith(".mp4") and "Chrome/" in self.headers.get("User-Agent", ""):
                media_path = unquote(path.removeprefix("/assets/res.cloudinary.com/"))
                key = hashlib.sha256(media_path.encode()).hexdigest()[:22]
                variant = DATA / "video" / (key + ".webm")
                if variant.is_file():
                    return self.send_file(variant, "video/webm")
            kind = media_type(Path(path.split("/m/", 1)[0])) if "/m/" in path else None
            return self.send_file(file, kind)
        if (DATA / "404.html").is_file() and "text/html" in self.headers.get("Accept", ""):
            return self.reply(404, page_bytes((DATA / "404.html").read_bytes()), "text/html")
        self.reply(404, b"Resource unavailable in this snapshot.")

    def do_GET(self):
        try:
            self.handle_get()
        except (BrokenPipeError, ConnectionResetError):
            pass

    do_HEAD = do_GET

    def do_POST(self):
        # This local frontend has no access to the external submission services.
        # Close this connection so unread request bytes cannot become another request.
        self.close_connection = True
        if self.path.startswith("/assets/log.cookieyes.com/"):
            return self.reply(204)
        self.reply(405, b'{"error":"Complete this submission on the linked form."}', "application/json",
                   {"Allow": "GET, HEAD", "Connection": "close"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=4173)
    parser.add_argument("--open", action="store_true", help="Open the preview in the default browser")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Archive) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Watflight preview at {url}", flush=True)
        if args.open:
            import webbrowser
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
