import time
from pathlib import Path

from app.feeds import parse_feed


def test_billion_laughs_does_no_harm() -> None:
    lols = ['<!ENTITY lol0 "lol">']
    for i in range(1, 10):
        lols.append(f'<!ENTITY lol{i} "' + f"&lol{i - 1};" * 10 + '">')
    feed = (
        '<?xml version="1.0"?><!DOCTYPE rss [' + "".join(lols) + "]>"
        '<rss version="2.0"><channel><title>t</title>'
        "<item><title>x</title><description>&lol9;</description></item></channel></rss>"
    ).encode()
    start = time.monotonic()
    try:
        entries = parse_feed(feed)
    except ValueError:
        entries = []
    assert time.monotonic() - start < 2
    assert all("lollol" not in entry.content for entry in entries)


def test_external_entity_is_not_read(tmp_path: Path) -> None:
    secret = tmp_path / "secret.txt"
    secret.write_text("UNIQUE-MARKER-8f3a1c")
    feed = (
        f'<?xml version="1.0"?><!DOCTYPE rss [<!ENTITY xxe SYSTEM "file://{secret}">]>'
        '<rss version="2.0"><channel><title>&xxe;</title>'
        "<item><title>&xxe;</title><link>https://a.b/&xxe;</link><guid>&xxe;</guid>"
        "<description>&xxe;</description></item></channel></rss>"
    ).encode()
    try:
        entries = parse_feed(feed)
    except ValueError:
        entries = []
    for entry in entries:
        for value in (entry.post_id, entry.content, entry.title, entry.url, entry.media_url):
            assert "UNIQUE-MARKER-8f3a1c" not in (value or "")


def test_broken_xml_raises() -> None:
    with pytest.raises(ValueError):
        parse_feed(b"not a feed")
