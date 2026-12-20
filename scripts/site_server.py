# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""A small file server for the built sites, for the checks and for a look at a build.

It does what the base image `static-server` does with a site that was built once: it writes the
run-time values into the files when it starts, and it serves the result. The checks use it until
the base image is published. It reads the same settings, so a check can switch to the image
without a change in the sites:

    STATIC_SERVER_DIR          the folder of the built site
    STATIC_SERVER_LISTEN_ADDR  host:port to listen on
    STATIC_SERVER_PUBLIC_URL   the public address of the site, with its path
    STATIC_SERVER_MANIFEST     the manifest of the site, for its derived values
    STATIC_SERVER_VAR_<NAME>   the value of the variable <name> of the manifest

The placeholders are the forms of the base image: `/__ss_base__`, `https://__ss_origin__.invalid`
and `https://__ss_<name>__.invalid`, also with a slash written as `\\u002F` or `\\/`. A variable
without a value is empty: an HTML element with an attribute that holds its placeholder is removed,
a line of a text file that holds it is removed, and elsewhere it becomes an empty string. An
element with `data-ss-any` stays while one of the variables it names has a value.

This is no replacement for the base image. It sets no security headers and no policy.

Usage:
    python scripts/site_server.py
"""

from __future__ import annotations

import contextlib
import mimetypes
import os
import re
import sys
from collections.abc import Mapping, Sequence
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

TEXT_SUFFIXES = (
    ".html",
    ".js",
    ".mjs",
    ".css",
    ".json",
    ".map",
    ".xml",
    ".txt",
    ".md",
    ".webmanifest",
    ".svg",
)
LINE_SUFFIXES = (".txt", ".md")
VOID_ELEMENTS = frozenset(
    ("area", "base", "br", "col", "embed", "hr", "img", "input")
    + ("link", "meta", "source", "track", "wbr")
)
SLASHES = ("/", "\\u002F", "\\/")

PLACEHOLDER = re.compile(r"https:(?:/|\\u002F|\\/){2}__ss_(\w+?)__\.invalid")
OPENING_TAG = re.compile(r"<([A-Za-z][\w-]*)((?:\s[^<>]*?)?)(/?)>")
ATTRIBUTE = re.compile(r"""([^\s=/>]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+)))?""")


def names_in(text: str) -> list[str]:
    """The variable names of the value placeholders in a text."""
    return [match.group(1) for match in PLACEHOLDER.finditer(text)]


def element_end(text: str, tag: str, start: int) -> int:
    """The index after the end tag of the element whose opening tag ends at `start`."""
    pattern = re.compile(rf"<(/?){re.escape(tag)}\b[^>]*?(/?)>", re.IGNORECASE)
    depth = 1
    for match in pattern.finditer(text, start):
        if match.group(1):
            depth -= 1
            if depth == 0:
                return match.end()
        elif not match.group(2):
            depth += 1
    raise ValueError(f"the document ends inside the element <{tag}>")


def remove_empty_elements(text: str, empty: set[str]) -> str:
    """Removes the elements that hold the placeholder of a variable without a value."""
    out: list[str] = []
    position = 0
    while True:
        found = None
        for match in OPENING_TAG.finditer(text, position):
            if should_remove(match.group(2), empty):
                found = match
                break
        if found is None:
            out.append(text[position:])
            return "".join(out)
        out.append(text[position : found.start()])
        tag = found.group(1)
        if found.group(3) or tag.lower() in VOID_ELEMENTS:
            position = found.end()
        else:
            position = element_end(text, tag, found.end())


def should_remove(attributes: str, empty: set[str]) -> bool:
    for match in ATTRIBUTE.finditer(attributes):
        name = match.group(1)
        value = match.group(2) or match.group(3) or match.group(4) or ""
        names = names_in(value)
        if not names:
            continue
        if name == "data-ss-any":
            if all(item in empty for item in names):
                return True
        elif any(item in empty for item in names):
            return True
    return False


def escape(value: str, slash: str) -> str:
    return value.replace("/", slash)


def substitute(text: str, suffix: str, origin: str, base: str, variables: Mapping[str, str]) -> str:
    """Writes the values into a file of the site."""
    while "/__ss_base__/__ss_base__" in text:
        text = text.replace("/__ss_base__/__ss_base__", "/__ss_base__")
    empty = {name for name in set(names_in(text)) - {"origin"} if not variables.get(name)}
    if empty and suffix == ".html":
        text = remove_empty_elements(text, empty)
    if empty and suffix in LINE_SUFFIXES:
        lines = text.split("\n")
        text = "\n".join(line for line in lines if not any(n in empty for n in names_in(line)))
    for slash in SLASHES:
        text = text.replace(f"https:{slash}{slash}__ss_origin__.invalid", escape(origin, slash))
        for name, value in variables.items():
            token = f"https:{slash}{slash}__ss_{name}__.invalid"
            text = text.replace(token, escape(value, slash))
        text = text.replace(f"{slash}__ss_base__", escape(base, slash))
    for name in empty:
        for slash in SLASHES:
            text = text.replace(f"https:{slash}{slash}__ss_{name}__.invalid", "")
    return text


def derived_variables(manifest: str, variables: Mapping[str, str], origin: str) -> dict[str, str]:
    """The derived variables of a manifest: `name: {of: x, as: url, suffix: s}`.

    A derived value is the value of its source plus the suffix, when the source is on the origin
    of the site. Otherwise it is empty.
    """
    result: dict[str, str] = {}
    in_block = False
    for line in manifest.splitlines():
        if re.match(r"^derived:\s*$", line):
            in_block = True
            continue
        if in_block and re.match(r"^\S", line):
            in_block = False
        match = re.match(r"^\s+(\w+):\s*\{(.*)\}\s*$", line) if in_block else None
        if not match:
            continue
        fields = dict(re.findall(r"(\w+):\s*([^,}]+)", match.group(2)))
        source = variables.get(fields.get("of", ""), "")
        same = urlsplit(source).netloc == urlsplit(origin).netloc and source != ""
        result[match.group(1)] = source + fields.get("suffix", "").strip() if same else ""
    return result


def prepare(
    directory: Path, public_url: str, variables: Mapping[str, str], manifest: str
) -> dict[str, bytes]:
    """The text files of the site with their values written in, by path below the base."""
    parts = urlsplit(public_url)
    origin = f"{parts.scheme}://{parts.netloc}"
    base = parts.path.rstrip("/")
    values = {**variables, **derived_variables(manifest, variables, origin)}
    files: dict[str, bytes] = {}
    for path in sorted(directory.rglob("*")):
        if not path.is_file() or path.suffix not in TEXT_SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8")
        if "__ss_" not in text:
            continue
        done = substitute(text, path.suffix, origin, base, values)
        if "__ss_" in done:
            raise ValueError(f"{path}: a placeholder is left after the replacement")
        files["/" + path.relative_to(directory).as_posix()] = done.encode("utf-8")
    return files


Site = dict[str, tuple[str, bytes]]


def load_site(
    directory: Path, public_url: str, variables: Mapping[str, str], manifest: str
) -> Site:
    """Every file of the site in memory, with its content type and the values written in."""
    written = prepare(directory, public_url, variables, manifest)
    site: Site = {}
    for path in sorted(directory.rglob("*")):
        if path.is_file():
            key = "/" + path.relative_to(directory).as_posix()
            site[key] = (content_type(path), written.get(key) or path.read_bytes())
    return site


def resolve(site: Site, path: str) -> str | None:
    """The key of the file that answers a path, or None. Only files of the site have a key."""
    clean = unquote(path).rstrip("/")
    for candidate in (clean, clean + "/index.html", clean + ".html"):
        if candidate in site:
            return candidate
    return None


def environment_variables(env: Mapping[str, str]) -> dict[str, str]:
    prefix = "STATIC_SERVER_VAR_"
    return {
        key[len(prefix) :].lower(): value for key, value in env.items() if key.startswith(prefix)
    }


def handler(site: Site, base: str) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def respond(self, send_body: bool) -> None:
            path = urlsplit(self.path).path
            if path == "/healthz":
                return self.send_answer(200, "text/plain", b"ok", send_body)
            if base and path != base and not path.startswith(base + "/"):
                return self.not_found(send_body)
            key = resolve(site, path[len(base) :] or "/index.html")
            if key is None:
                return self.not_found(send_body)
            kind, body = site[key]
            self.send_answer(200, kind, body, send_body)

        def not_found(self, send_body: bool) -> None:
            if "/404.html" in site:
                return self.send_answer(
                    404, "text/html; charset=utf-8", site["/404.html"][1], send_body
                )
            self.send_answer(404, "text/plain", b"not found", send_body)

        def send_answer(self, status: int, kind: str, body: bytes, send_body: bool) -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if send_body:
                self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            self.respond(True)

        def do_HEAD(self) -> None:  # noqa: N802
            self.respond(False)

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

    return Handler


def content_type(path: Path) -> str:
    kind = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    if path.suffix == ".md":
        kind = "text/markdown"
    if kind.startswith("text/") or kind in ("application/json", "application/xml"):
        kind += "; charset=utf-8"
    return kind


def main(argv: Sequence[str]) -> int:
    if len(argv) != 1:
        print("usage: site_server.py", file=sys.stderr)
        return 2
    env = os.environ
    directory = Path(env.get("STATIC_SERVER_DIR", "public")).resolve()
    listen = env.get("STATIC_SERVER_LISTEN_ADDR", "127.0.0.1:3000")
    public_url = env.get("STATIC_SERVER_PUBLIC_URL", f"http://{listen}")
    manifest_path = env.get("STATIC_SERVER_MANIFEST", "")
    manifest = Path(manifest_path).read_text(encoding="utf-8") if manifest_path else ""
    if not directory.is_dir():
        print(f"site server: {directory} is no folder", file=sys.stderr)
        return 1
    try:
        site = load_site(directory, public_url, environment_variables(env), manifest)
    except ValueError as error:
        print(f"site server: {error}", file=sys.stderr)
        return 1
    host, _, port = listen.rpartition(":")
    base = urlsplit(public_url).path.rstrip("/")
    server = ThreadingHTTPServer((host, int(port)), handler(site, base))
    with contextlib.suppress(KeyboardInterrupt):
        server.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
