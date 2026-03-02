from __future__ import annotations

from src.fetcher.url_normalizer import (
    normalize_signal_url,
    strip_tracking_params,
    unwrap_amp_cache_url,
    unwrap_redirect_url,
)


class TestUnwrapAmpCacheUrl:
    def test_unwraps_ampproject_c_s_url(self) -> None:
        url = "https://amp-theguardian-com.cdn.ampproject.org/c/s/amp.theguardian.com/commentisfree/2023/mar/25/tiktok"
        assert unwrap_amp_cache_url(url) == "https://amp.theguardian.com/commentisfree/2023/mar/25/tiktok"

    def test_unwraps_ampproject_c_url_as_http(self) -> None:
        url = "https://cdn.ampproject.org/c/example.com/article"
        assert unwrap_amp_cache_url(url) == "http://example.com/article"

    def test_unwraps_ampproject_v_s_url_stripping_amp_params(self) -> None:
        url = "https://cdn.ampproject.org/v/s/www.example.com/article?amp_js_v=0.1&usqp=mq331#amp=1"
        result = unwrap_amp_cache_url(url)
        assert result == "https://www.example.com/article"

    def test_unwraps_publisher_ampproject_url(self) -> None:
        url = "https://www-example-com.cdn.ampproject.org/c/s/www.example.com/news/story"
        assert unwrap_amp_cache_url(url) == "https://www.example.com/news/story"

    def test_unwraps_google_amp_url(self) -> None:
        url = "https://www.google.com/amp/s/www.bbc.co.uk/news/article-123"
        assert unwrap_amp_cache_url(url) == "https://www.bbc.co.uk/news/article-123"

    def test_unwraps_bing_amp_url(self) -> None:
        url = "https://www.bing.com/amp/s/www.reuters.com/article/big-story"
        assert unwrap_amp_cache_url(url) == "https://www.reuters.com/article/big-story"

    def test_strips_trailing_amp_path(self) -> None:
        url = "https://www.theguardian.com/commentisfree/2023/mar/25/tiktok/amp"
        assert unwrap_amp_cache_url(url) == "https://www.theguardian.com/commentisfree/2023/mar/25/tiktok"

    def test_returns_non_amp_url_unchanged(self) -> None:
        url = "https://www.theguardian.com/commentisfree/2023/mar/25/tiktok"
        assert unwrap_amp_cache_url(url) == url


class TestUnwrapRedirectUrl:
    def test_unwraps_facebook_redirect(self) -> None:
        url = "https://l.facebook.com/l.php?u=https%3A%2F%2Fwww.example.com%2Farticle&h=abc"
        assert unwrap_redirect_url(url) == "https://www.example.com/article"

    def test_unwraps_facebook_lm_redirect(self) -> None:
        url = "https://lm.facebook.com/l.php?u=https%3A%2F%2Fwww.example.com%2Fnews&h=xyz"
        assert unwrap_redirect_url(url) == "https://www.example.com/news"

    def test_unwraps_google_redirect_q_param(self) -> None:
        url = "https://www.google.com/url?q=https%3A%2F%2Fwww.bbc.co.uk%2Fnews&sa=t"
        assert unwrap_redirect_url(url) == "https://www.bbc.co.uk/news"

    def test_unwraps_google_redirect_url_param(self) -> None:
        url = "https://www.google.com/url?url=https%3A%2F%2Fwww.reuters.com%2Fstory&sa=t"
        assert unwrap_redirect_url(url) == "https://www.reuters.com/story"

    def test_unwraps_slack_redirect(self) -> None:
        url = "https://slack-redir.net/link?url=https%3A%2F%2Fwww.techcrunch.com%2Fpost"
        assert unwrap_redirect_url(url) == "https://www.techcrunch.com/post"

    def test_unwraps_outlook_safelinks(self) -> None:
        url = "https://safelinks.protection.outlook.com/?url=https%3A%2F%2Fwww.example.com%2Fdoc&data=05"
        assert unwrap_redirect_url(url) == "https://www.example.com/doc"

    def test_unwraps_reddit_outbound(self) -> None:
        url = "https://out.reddit.com/t3_abc?url=https%3A%2F%2Fwww.example.com%2Fpost&token=xyz"
        assert unwrap_redirect_url(url) == "https://www.example.com/post"

    def test_unwraps_linkedin_redirect(self) -> None:
        url = "https://www.linkedin.com/redir/redirect?url=https%3A%2F%2Fwww.example.com%2Fjob&trk=abc"
        assert unwrap_redirect_url(url) == "https://www.example.com/job"

    def test_url_decodes_extracted_url(self) -> None:
        url = "https://l.facebook.com/l.php?u=https%3A%2F%2Fwww.example.com%2Fpath%3Fq%3Dhello%26lang%3Den"
        assert unwrap_redirect_url(url) == "https://www.example.com/path?q=hello&lang=en"

    def test_returns_non_redirect_url_unchanged(self) -> None:
        url = "https://www.example.com/article"
        assert unwrap_redirect_url(url) == url

    def test_returns_facebook_content_url_unchanged(self) -> None:
        url = "https://www.facebook.com/some-page/posts/12345"
        assert unwrap_redirect_url(url) == url


class TestStripTrackingParams:
    def test_strips_utm_params(self) -> None:
        url = "https://www.example.com/article?utm_source=twitter&utm_medium=social&utm_campaign=q1"
        assert strip_tracking_params(url) == "https://www.example.com/article"

    def test_strips_click_id_params(self) -> None:
        url = "https://www.example.com/article?fbclid=abc123&gclid=xyz789"
        assert strip_tracking_params(url) == "https://www.example.com/article"

    def test_strips_mixed_tracking_params(self) -> None:
        url = "https://www.example.com/article?utm_source=fb&msclkid=abc&_ga=1.2.3"
        assert strip_tracking_params(url) == "https://www.example.com/article"

    def test_preserves_non_tracking_params(self) -> None:
        url = "https://www.example.com/search?q=hello&page=2&utm_source=google"
        assert strip_tracking_params(url) == "https://www.example.com/search?q=hello&page=2"

    def test_strips_trailing_question_mark_when_all_params_removed(self) -> None:
        url = "https://www.example.com/article?utm_source=twitter"
        result = strip_tracking_params(url)
        assert result == "https://www.example.com/article"
        assert not result.endswith("?")

    def test_preserves_url_without_params(self) -> None:
        url = "https://www.example.com/article"
        assert strip_tracking_params(url) == url

    def test_preserves_fragment(self) -> None:
        url = "https://www.example.com/article?utm_source=twitter#section-1"
        assert strip_tracking_params(url) == "https://www.example.com/article#section-1"


class TestNormalizeSignalUrl:
    def test_composes_redirect_then_amp_then_tracking(self) -> None:
        url = (
            "https://l.facebook.com/l.php"
            "?u=https%3A%2F%2Famp-theguardian-com.cdn.ampproject.org"
            "%2Fc%2Fs%2Famp.theguardian.com%2Fcommentisfree%2F2023%2Fmar%2F25%2Ftiktok"
            "%3Futm_source%3Dfacebook"
            "&h=abc"
        )
        expected = "https://amp.theguardian.com/commentisfree/2023/mar/25/tiktok"
        assert normalize_signal_url(url) == expected

    def test_strips_trailing_slash(self) -> None:
        url = "https://www.example.com/article/"
        assert normalize_signal_url(url) == "https://www.example.com/article"

    def test_preserves_root_slash(self) -> None:
        url = "https://www.example.com/"
        assert normalize_signal_url(url) == "https://www.example.com/"

    def test_returns_clean_url_unchanged(self) -> None:
        url = "https://www.example.com/article"
        assert normalize_signal_url(url) == url

    def test_normalizes_amp_url_with_tracking(self) -> None:
        url = "https://www.google.com/amp/s/www.bbc.co.uk/news/article-123?utm_source=google"
        assert normalize_signal_url(url) == "https://www.bbc.co.uk/news/article-123"
