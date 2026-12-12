"""The landing page (site/index.html) says what the code says, and ships what it links."""

import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
PAGE = (SITE / "index.html").read_text(encoding="utf-8")
CLI = (ROOT / "taxtrace" / "cli.py").read_text(encoding="utf-8")


def test_page_is_self_contained():
    assert not re.search(r"<script[^>]+src=", PAGE)
    for asset in re.findall(r'(?:src|href|poster)="([\w./-]+\.(?:svg|png|jpg))"', PAGE):
        assert (SITE / asset).is_file(), asset


def test_external_links_open_in_a_new_tab():
    anchors = re.findall(r"<a\b[^>]*>", PAGE)
    external = [a for a in anchors if 'href="http' in a]
    assert external
    for a in external:
        assert 'target="_blank"' in a and 'rel="noopener"' in a, a


def test_every_in_page_link_lands_on_one_element():
    ids = re.findall(r'\sid="([^"]+)"', PAGE)
    assert len(ids) == len(set(ids)), sorted(i for i in set(ids) if ids.count(i) > 1)
    for anchor in re.findall(r'href="#([\w-]+)"', PAGE):
        assert anchor in ids, anchor


def test_private_section_names_the_cloud_exception_the_code_has():
    private = PAGE.split('<div class="private" id="private">')[1].split("</section>")[0]
    assert "Your documents never leave your computer." in private
    exception = re.search(r'<li class="except">(.*?)</li>', private, re.S).group(1)
    for fact in ("optional chat", "Claude's API", "Google's Antigravity", "masked text only",
                 "taxtrace ui --models local"):
        assert fact in exception, fact
    # the same facts, in the code
    chat = (ROOT / "taxtrace" / "chat.py").read_text(encoding="utf-8")
    assert 'BACKENDS = ("claude", "agy", "local")' in chat
    assert "Claude and agy only ever see masked text" in chat
    assert '"--models", default="claude,agy,local"' in CLI
    assert "No accounts, no usage data." in private and "Federal Reserve" in private
    assert "FRED" in (ROOT / "taxtrace" / "fx.py").read_text(encoding="utf-8")


def test_how_it_works_commands_exist():
    for command in ("import", "outline", "redact", "w2", "1099", "k1", "1098", "entry", "ui"):
        assert f'"{command}"' in CLI, command
    assert (ROOT / "taxtrace" / "mcp_server.py").is_file()
    assert "taxtrace-mcp" in (ROOT / "pyproject.toml").read_text(encoding="utf-8")


def test_the_strip_checker_computes_wcag_contrast():
    spec = importlib.util.spec_from_file_location("site_shots", ROOT / "scripts" / "site_shots.py")
    shots = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(shots)
    assert round(shots.contrast((0, 0, 0), (255, 255, 255)), 1) == 21.0
    assert shots.contrast((119, 119, 119), (119, 119, 119)) == 1.0


def test_the_page_and_its_pictures_use_only_invented_names():
    text = PAGE + (ROOT / "scripts" / "videos" / "posters.py").read_text(encoding="utf-8")
    assert not re.search(r"\b\d{3}-\d{2}-\d{4}\b", text)  # no Social Security number
    for invented in ("Initech", "Globex", "Umbrella"):
        assert invented in text
