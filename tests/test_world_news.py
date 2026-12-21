import app as aarohi


WORLD_NEWS_QUERY = (
    "Find 10 important real-world news articles published in the last 7 days "
    "from at least 8 different countries across different continents."
)


def test_world_news_search_targets_countries_across_continents(monkeypatch):
    observed = []

    def fake_search(query, rss_edition=None):
        country = query.split(" latest news", 1)[0]
        observed.append((query, country, rss_edition))
        return [{
            "title": f"{country} reports a new public policy",
            "href": f"https://publisher.example/{country.lower().replace(' ', '-')}/story",
            "published_at": "2026-11-27T08:00:00+00:00",
            "source_provider": "test",
        }]

    monkeypatch.setattr(aarohi, "_run_web_search_single", fake_search)

    results = aarohi.run_web_search(WORLD_NEWS_QUERY)

    assert len(observed) == 12
    assert len(results) == 10
    assert len({item["country_query"] for item in results}) == 10
    assert len({item["continent_query"] for item in results}) >= 5
    assert all(edition and {"hl", "gl", "ceid"} <= edition.keys() for _, _, edition in observed)
    assert all("last 7 days" in query for query, _, _ in observed)


def test_world_news_returns_fewer_results_instead_of_repeating_countries(monkeypatch):
    available = {target[0] for target in aarohi._WORLD_NEWS_TARGETS[:7]}
    observed = []

    def fake_search(query, rss_edition=None):
        observed.append((query, rss_edition))
        if " news from " in query:
            country = query.split(" news from ", 1)[1].split(" last ", 1)[0]
        else:
            country = query.split(" latest news", 1)[0]
        if country not in available:
            return []
        return [{
            "title": f"{country} reports a new public policy",
            "href": f"https://publisher.example/{country.lower().replace(' ', '-')}/story",
            "published_at": "2026-11-27T08:00:00+00:00",
        }]

    monkeypatch.setattr(aarohi, "_run_web_search_single", fake_search)

    results = aarohi.run_web_search(WORLD_NEWS_QUERY)

    assert len(results) == 7
    assert len({item["country_query"] for item in results}) == 7
    # Five countries with no primary results receive one alternate-query retry.
    assert len(observed) == 17



def test_world_news_retries_empty_country_with_alternate_query(monkeypatch):
    target = aarohi._WORLD_NEWS_TARGETS[0]
    observed = []

    def fake_search(query, rss_edition=None):
        observed.append((query, rss_edition))
        if len(observed) == 1:
            return []
        return [{
            "title": "India announces a new public research programme",
            "href": "https://publisher.example/india/research",
            "published_at": "2026-11-27T08:00:00+00:00",
        }]

    monkeypatch.setattr(aarohi, "_WORLD_NEWS_TARGETS", (target,))
    monkeypatch.setattr(aarohi, "_run_web_search_single", fake_search)
    results = aarohi.run_web_search(WORLD_NEWS_QUERY)

    assert len(observed) == 2
    assert observed[0][1] == observed[1][1] == target[2]
    assert "India" in observed[0][0]
    assert "news from India" in observed[1][0]
    assert results[0]["country_query"] == "India"
    assert results[0]["continent_query"] == "Asia"

def test_research_api_preserves_world_news_country_labels(monkeypatch):
    from fastapi.testclient import TestClient

    monkeypatch.setenv("AAROHI_ACCESS_CODE", "test-access-code")
    monkeypatch.setattr(aarohi, "run_web_search", lambda query: [{
        "title": "Brazil announces a new climate policy",
        "href": "https://publisher.example/brazil/climate-policy",
        "body": "Published 2026-11-27",
        "published_at": "2026-11-27T08:00:00+00:00",
        "source_provider": "test",
        "country_query": "Brazil",
        "continent_query": "South America",
    }])
    client = TestClient(aarohi.app)
    response = client.post(
        "/api/research",
        headers={"X-Aarohi-Workspace-ID": "ws_0123456789abcdef0123456789abcdef"},
        json={"query": "worldwide latest news"},
    )

    assert response.status_code == 200
    item = response.json()["results"][0]
    assert item["country_query"] == "Brazil"
    assert item["continent_query"] == "South America"


def test_world_news_search_preserves_user_subject_in_each_country_query(monkeypatch):
    observed = []

    def fake_search(query, rss_edition=None):
        observed.append(query)
        return []

    monkeypatch.setattr(aarohi, "_run_web_search_single", fake_search)
    results = aarohi.run_web_search(
        "Find the latest AI developments worldwide in the last 7 days"
    )

    assert results == []
    assert len(observed) == 24
    assert all(" ai " in f" {query.lower()} " for query in observed)
    assert all("last 7 days" in query for query in observed)


def test_country_news_requires_both_country_and_requested_subject():
    off_topic = {
        "title": "India announces a new transport policy",
        "href": "https://publisher.example/india/transport-policy",
        "body": "A national infrastructure update",
    }
    on_topic = {
        "title": "India launches a new artificial intelligence research programme",
        "href": "https://publisher.example/india/ai-research",
        "body": "A new AI research initiative",
    }

    query = "India AI latest news last 7 days"
    assert not aarohi._valid_search_item(off_topic, query)
    assert aarohi._valid_search_item(on_topic, query)


def test_technology_is_preserved_as_a_news_subject():
    assert "technology" in aarohi._world_news_topic_terms(
        "worldwide technology news"
    )


def test_general_world_news_does_not_gain_an_unrequested_subject():
    assert aarohi._world_news_topic_terms(WORLD_NEWS_QUERY) == []


DETAILED_WORLD_NEWS_PROMPT = (
    "Find 10 important and verified world news articles published within the last 7 days. "
    "Cover different countries across Asia, Europe, Africa, North America, South America and Oceania. "
    "For every article provide the country, headline, exact publication date, publisher name, "
    "a short factual summary, and the original article URL. Do not include search-engine links, "
    "homepages, generic information pages, undated articles, or future dates. "
    "If fewer than 10 valid articles are found, show only the verified results and explain why."
)


def test_detailed_output_instructions_do_not_become_a_news_topic():
    # Regression: the word "or" was the only extracted topic from this prompt,
    # causing every country search to require an unrelated "or" match.
    assert aarohi._world_news_topic_terms(DETAILED_WORLD_NEWS_PROMPT) == []


def test_requested_ai_topic_survives_detailed_output_instructions():
    prompt = DETAILED_WORLD_NEWS_PROMPT.replace(
        "world news articles", "world news articles about AI"
    )
    assert aarohi._world_news_topic_terms(prompt) == ["ai"]


def test_world_news_targets_are_balanced_across_all_six_continents():
    by_continent = {}
    for country, continent, edition in aarohi._WORLD_NEWS_TARGETS:
        by_continent.setdefault(continent, []).append((country, edition))

    assert set(by_continent) == {
        "Asia", "Europe", "Africa", "North America", "South America", "Oceania"
    }
    assert all(len(countries) >= 2 for countries in by_continent.values())
    assert all(
        edition.get("gl") and edition.get("ceid") and edition.get("hl")
        for countries in by_continent.values()
        for _, edition in countries
    )


def test_regional_country_context_is_trusted_only_for_localized_google_news():
    assert aarohi._trust_regional_country_context(
        "news.google.com", {"hl": "en-IN", "gl": "IN", "ceid": "IN:en"}
    )
    assert not aarohi._trust_regional_country_context(
        "ddgs", {"hl": "en-IN", "gl": "IN", "ceid": "IN:en"}
    )
    assert not aarohi._trust_regional_country_context(
        "www.bing.com", {"hl": "en-IN", "gl": "IN", "ceid": "IN:en"}
    )


def test_research_api_preserves_publisher_metadata(monkeypatch):
    from fastapi.testclient import TestClient

    monkeypatch.setenv("AAROHI_ACCESS_CODE", "test-access-code")
    monkeypatch.setattr(aarohi, "run_web_search", lambda query: [{
        "title": "India announces a new science programme",
        "href": "https://publisher.example/india/science",
        "body": "A factual summary",
        "published_at": "2026-11-27T08:00:00+00:00",
        "publisher": "Example News",
        "source_provider": "news.google.com",
    }])
    client = TestClient(aarohi.app)
    response = client.post(
        "/api/research",
        headers={"X-Aarohi-Workspace-ID": "ws_0123456789abcdef0123456789abcdef"},
        json={"query": "India latest news"},
    )

    assert response.status_code == 200
    assert response.json()["results"][0]["publisher"] == "Example News"


def test_world_news_deduplicates_syndicated_article_urls(monkeypatch):
    targets = aarohi._WORLD_NEWS_TARGETS[:3]
    shared_url = "https://publisher.example/shared-story"

    def fake_search(query, rss_edition=None):
        country = query.split(" latest news", 1)[0]
        if country == targets[0][0]:
            return [
                {"title": "Shared international story", "href": shared_url,
                 "published_at": "2026-11-27T08:00:00+00:00"},
                {"title": f"{country} local story",
                 "href": f"https://publisher.example/{country.lower()}/local",
                 "published_at": "2026-11-27T07:00:00+00:00"},
            ]
        if country == targets[1][0]:
            return [
                {"title": "Shared international story", "href": shared_url,
                 "published_at": "2026-11-27T08:00:00+00:00"},
                {"title": f"{country} local story",
                 "href": f"https://publisher.example/{country.lower()}/local",
                 "published_at": "2026-11-27T07:00:00+00:00"},
            ]
        return [{"title": f"{country} local story",
                 "href": f"https://publisher.example/{country.lower()}/local",
                 "published_at": "2026-11-27T07:00:00+00:00"}]

    monkeypatch.setattr(aarohi, "_WORLD_NEWS_TARGETS", targets)
    monkeypatch.setattr(aarohi, "_run_web_search_single", fake_search)

    results = aarohi.run_web_search(WORLD_NEWS_QUERY)

    urls = [item["href"] for item in results]
    assert len(urls) == len(set(urls)) == 3
    assert results[0]["country_query"] == targets[0][0]
    assert results[1]["country_query"] == targets[1][0]
    assert results[1]["href"] != shared_url
