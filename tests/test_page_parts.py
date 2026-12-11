"""The page is kept as small parts (static/page/) that index.html names; web.page() puts each in its place."""

from importlib import resources

from taxtrace import web


def test_each_include_line_takes_its_parts_text_in_place():
    html = "<style>\n/* include: page/a.css */\n</style><script>\n  // include: page/b.js\nrun();\n</script>"
    parts = {"page/a.css": "a { color: red; }\n", "page/b.js": "const b = '$1 \\\\n';\n"}
    assert web.assemble(html, parts.__getitem__) == (
        "<style>\na { color: red; }\n</style><script>\nconst b = '$1 \\\\n';\nrun();\n</script>")


def test_every_part_is_used_once_and_the_served_page_has_no_include_lines_left():
    static = resources.files("taxtrace").joinpath("static")
    named = web.INCLUDE.findall(static.joinpath("index.html").read_text(encoding="utf-8"))
    on_disk = sorted(f"page/{p.name}" for p in static.joinpath("page").iterdir() if p.name.endswith((".css", ".js")))
    assert sorted(named) == on_disk and len(set(named)) == len(named)
    assert "include: page/" not in web.page("t0ken").decode()
