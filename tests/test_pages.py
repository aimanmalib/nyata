"""Home page parts: example listings, manual form from config, share pages."""

from fastapi.testclient import TestClient

from nyata import config, pages
from nyata.app import app
from nyata.inputs import catalogue


def test_examples_are_recreated_listings_named_in_config():
    ids = config.site()["examples"]["ids"]
    shown = pages.examples()
    assert [e["id"] for e in shown] == ids
    page = TestClient(app).get("/?lang=en").text
    for ex in shown:
        assert f'id="sheet-{ex["id"]}"' in page
    assert page.count('class="sheet-label"') == len(ids)
    assert config.messages("en")["home"]["recreated"] in page


def test_each_example_shows_its_listing_picture_and_the_file_is_served():
    """The home page carries real media: one recreated listing card per example.

    The cards come from `bench/render_cards.py --examples`.
    """
    client = TestClient(app)
    page = client.get("/?lang=ms").text
    shown = pages.examples()
    assert all(ex["image"] for ex in shown)
    assert page.count('class="sheet-img"') == len(shown)
    assert config.messages("ms")["home"]["listing_image_alt"] in page
    for ex in shown:
        res = client.get(f"/static/{ex['image']}")
        assert res.status_code == 200
        assert res.content[:8] == b"\x89PNG\r\n\x1a\n"


def test_example_claims_run_through_the_api():
    client = TestClient(app)
    for ex in pages.examples():
        import json

        r = client.post("/api/check/kit", json=json.loads(ex["claims_json"]))
        assert r.status_code == 200, r.text
        assert r.json()["findings"]


def test_manual_form_lists_every_field_with_a_label_in_each_locale():
    client = TestClient(app)
    for code in config.site()["locales"]:
        page = client.get(f"/?lang={code}").text
        t = config.messages(code)
        for comp, fields in catalogue().items():
            for name, spec in fields.items():
                assert f'name="{comp}.{name}"' in page
                assert t["field"][comp][name] in page
                for opt in spec.get("options", []):
                    assert opt in t["option"]


def test_text_field_options_are_words_the_rules_read():
    cat = catalogue()
    reads = {
        ("battery", "chemistry"): set(config.load("chemistry")["aliases"].values()),
        ("inverter", "connection"): set(config.load("connections")["aliases"].values()),
        ("usage", "load"): set(config.load("loads")["loads"]),
    }
    for (comp, field), words in reads.items():
        assert set(cat[comp][field]["options"]) <= words
    for comp, fields in cat.items():
        for name, spec in fields.items():
            if spec["kind"] == "text":
                assert spec.get("options"), f"{comp}.{name}"


def test_marked_escapes_listing_text_and_marks_quotes():
    out = str(pages.marked("<b>300W</b> panel 300W", ["300W", "missing"]))
    assert "<b>" not in out
    assert out.count("<mark>300W</mark>") == 2


def test_share_page_found_and_missing():
    client = TestClient(app)
    link = client.post(
        "/api/share", json={"panel": {"pmax_w": 300, "length_mm": 1000, "width_mm": 500}}
    ).json()
    r = client.get(link["path"] + "?lang=ms")
    assert r.status_code == 200
    assert config.messages("ms")["share"]["privacy"] in r.text
    assert f'data-share-id="{link["id"]}"' in r.text
    missing = client.get("/s/doesnotexist")
    assert missing.status_code == 404
    assert config.messages("en")["home"]["shared_missing"] in missing.text


def test_client_strings_cannot_close_the_script_tag():
    assert "</" not in pages.client_strings({k: {"x": "</script>"} for k in pages.CLIENT_KEYS})


def test_share_preview_tags_point_at_an_absolute_image_that_exists():
    site = config.site()
    page = TestClient(app).get("/?lang=en").text
    image = site["public_url"] + site["og_image"]["path"]
    assert f'property="og:image" content="{image}"' in page
    assert 'name="twitter:card" content="summary_large_image"' in page
    assert 'property="og:title"' in page
    r = TestClient(app).get(site["og_image"]["path"])
    assert r.status_code == 200 and len(r.content) <= 300_000


def test_page_shows_words_not_python_reprs():
    client = TestClient(app)
    for lang in config.site()["locales"]:
        html = client.get(f"/?lang={lang}").text
        assert "built-in method" not in html
        assert " object at 0x" not in html
        msgs = config.messages(lang)
        assert msgs["home"]["clear_all"] in html
        assert msgs["share"]["copy_link"] in html


def test_sections_under_the_tool_show_agent_setup_links_and_measured_figures():
    site, client = config.site(), TestClient(app)
    mcp_url = site["public_url"] + config.load("mcp")["path"]
    measured = config.load("measured")
    for lang in site["locales"]:
        html = client.get(f"/?lang={lang}").text
        more = config.messages(lang)["more"]
        for key in ("how_heading", "measured_heading", "agents_heading", "limits_heading"):
            assert more[key] in html, key
        assert f"claude mcp add --transport http {site['agents']['mcp_name']} {mcp_url}</code>" in html
        assert site["public_url"] + site["agents"]["curl_path"] in html
        for key in ("github", "video", "test_results"):
            assert f'href="{site["links"][key]}"' in html, key
        assert f'href="{site["deck"]["route"]}"' in html
        assert f"<dt>{measured['seeded_caught']}/{measured['seeded_planted']}</dt>" in html
        assert f"<dt>USD {measured['read_usd_mean']}</dt>" in html
        for row in measured["agent"].values():
            assert f"<td>{row['without_tools']['flagged']}/{row['without_tools']['n']}</td>" in html
        assert html.count('class="btn btn-line copy"') == 2


def test_measured_section_is_left_out_when_bench_has_not_written_it(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    assert pages.lower_sections()["measured"] is None
