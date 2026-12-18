import socket

import pytest

import app as aarohi


def _addrinfo(ip):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443))]


def test_public_url_accepts_only_globally_routable_dns_results(monkeypatch):
    monkeypatch.setattr(aarohi.socket, "getaddrinfo", lambda *args, **kwargs: _addrinfo("93.184.216.34"))

    parsed = aarohi._validate_public_http_url("https://example.com/article")

    assert parsed.hostname == "example.com"
    assert parsed.scheme == "https"


@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.com/file",
        "https://user:pass@example.com/",
        "http://localhost/",
        "http://service.local/",
    ],
)
def test_public_url_rejects_unsupported_or_local_addresses_before_dns(monkeypatch, url):
    def unexpected_dns(*args, **kwargs):
        raise AssertionError("DNS must not be queried for an invalid/local URL")

    monkeypatch.setattr(aarohi.socket, "getaddrinfo", unexpected_dns)

    with pytest.raises(ValueError):
        aarohi._validate_public_http_url(url)


@pytest.mark.parametrize("ip", ["127.0.0.1", "10.0.0.8", "169.254.10.2", "192.168.1.4", "::1"])
def test_public_url_rejects_non_global_dns_addresses(monkeypatch, ip):
    monkeypatch.setattr(aarohi.socket, "getaddrinfo", lambda *args, **kwargs: _addrinfo(ip))

    with pytest.raises(ValueError, match="publicly reachable"):
        aarohi._validate_public_http_url("https://example.com/")


def test_public_url_rejects_mixed_public_and_private_dns_answers(monkeypatch):
    answers = _addrinfo("93.184.216.34") + _addrinfo("10.0.0.8")
    monkeypatch.setattr(aarohi.socket, "getaddrinfo", lambda *args, **kwargs: answers)

    with pytest.raises(ValueError, match="publicly reachable"):
        aarohi._validate_public_http_url("https://example.com/")


def test_public_url_reports_dns_resolution_failure(monkeypatch):
    def failed_dns(*args, **kwargs):
        raise socket.gaierror("temporary lookup failure")

    monkeypatch.setattr(aarohi.socket, "getaddrinfo", failed_dns)

    with pytest.raises(ValueError, match="could not be resolved"):
        aarohi._validate_public_http_url("https://example.com/")


def test_html_parser_prefers_article_text_and_omits_page_chrome():
    parser = aarohi._PageTextParser()
    parser.feed(
        """
        <html><head><title>Example article</title></head>
        <body>
          <nav>Navigation menu</nav>
          <main><article>
            <h1>Important article heading</h1>
            <p>This is the main article text with enough useful information for a reader.</p>
          </article></main>
          <footer>Footer links and cookie settings</footer>
          <script>trackingCode()</script>
        </body></html>
        """
    )
    parser.close()

    assert "Example article" in " ".join(parser.title)
    assert "Important article heading" in " ".join(parser.semantic_parts)
    assert "Navigation menu" not in " ".join(parser.parts)
    assert "Footer links" not in " ".join(parser.parts)
    assert "trackingCode" not in " ".join(parser.parts)


def test_html_parser_tracks_nested_semantic_sections():
    parser = aarohi._PageTextParser()
    parser.feed("<main><div><article><p>Article content</p></article></div></main><p>Outside content</p>")
    parser.close()

    assert "Article content" in " ".join(parser.semantic_parts)
    assert "Outside content" not in " ".join(parser.semantic_parts)
