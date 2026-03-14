"""Tests for V2 content validation gate."""

import pytest

from web_extractor.utils.content_validator import validate_content, ValidationResult


class TestErrorPageDetection:

    def test_detects_404_in_title(self):
        result = validate_content(
            content="Some navigation links and site chrome content here.",
            title="Page not found",
        )
        assert not result.passes
        assert result.failure_reason == "error_page"

    def test_detects_404_number_in_title(self):
        result = validate_content(
            content="Some content here with enough words to pass count.",
            title="404 - Page not found",
        )
        assert not result.passes
        assert result.failure_reason == "error_page"

    def test_detects_page_not_found_in_content_opening(self):
        result = validate_content(
            content="404 not found. The page you requested could not be located on this server. "
            + "Please try another URL. " * 20,
            title="Example Site",
        )
        assert not result.passes
        assert result.failure_reason == "error_page"

    def test_detects_access_denied(self):
        result = validate_content(
            content="403 forbidden. Access denied. You do not have permission to view this page.",
            title="Access Denied",
        )
        assert not result.passes
        assert result.failure_reason == "error_page"

    def test_detects_try_searching_pattern(self):
        result = validate_content(
            content="Sorry, we couldn't find that page. Try searching for it instead. "
            + "Use the search bar above. " * 10,
            title="BBC - Not Found",
        )
        assert not result.passes
        assert result.failure_reason == "error_page"

    def test_does_not_flag_article_mentioning_404(self):
        article = (
            "In web development, HTTP status codes communicate the result of a request. "
            "The 404 not found error is one of the most common codes. "
            "When a server returns a 404, it means the requested resource does not exist. "
            "This can happen for various reasons including broken links and deleted pages. "
        ) * 5
        result = validate_content(content=article, title="Understanding HTTP Status Codes")
        assert result.passes

    def test_does_not_flag_article_about_error_pages(self):
        article = (
            "Designing good error pages is an important part of user experience. "
            "A well-designed page not found screen can help users navigate back. "
            "Companies like GitHub and Airbnb have creative 404 pages. "
            "The best error pages include search functionality and navigation links. "
            "Users should never feel lost when they encounter an error. "
        ) * 4
        result = validate_content(content=article, title="How to Design Better Error Pages")
        assert result.passes


class TestWordCountValidation:

    def test_rejects_content_below_100_words(self):
        short_content = " ".join(["word"] * 50)
        result = validate_content(content=short_content)
        assert not result.passes
        assert result.failure_reason == "insufficient_content"

    def test_accepts_content_at_100_words(self):
        content = " ".join(["word"] * 100)
        result = validate_content(content=content)
        assert result.passes

    def test_accepts_content_above_100_words(self):
        content = " ".join(["word"] * 500)
        result = validate_content(content=content)
        assert result.passes

    def test_word_count_is_accurate(self):
        content = "one two three four five six seven eight nine ten"
        result = validate_content(content=content, min_word_count=5)
        assert result.word_count == 10


class TestNavigationChromeDetection:

    def test_rejects_pure_navigation_content(self):
        nav_content = "Home About Contact Us Privacy Policy Terms of Service Login Sign Up"
        result = validate_content(content=nav_content, min_word_count=5)
        assert not result.passes
        assert result.failure_reason == "navigation_chrome"

    def test_rejects_homepage_chrome(self):
        nav_content = (
            "Home About Us Contact Privacy Terms Menu Search Login Register "
            "Skip to content Skip to navigation Footer Site Map Copyright "
            "Follow us on Twitter Facebook Instagram Subscribe Newsletter"
        )
        result = validate_content(content=nav_content, min_word_count=5)
        assert not result.passes
        assert result.failure_reason == "navigation_chrome"

    def test_accepts_article_with_some_navigation(self):
        article = (
            "Home About Contact\n\n"
            "This is a substantial article about machine learning and artificial intelligence. "
            "The technology has advanced significantly in recent years, with breakthroughs in "
            "natural language processing, computer vision, and robotics. Researchers continue "
            "to push the boundaries of what is possible with deep learning architectures. "
            "The implications for society are profound, affecting healthcare, transportation, "
            "education, and many other sectors. This article examines the current state of the "
            "art and explores future directions for research and development. "
        ) * 3
        result = validate_content(content=article)
        assert result.passes


class TestCombinedValidation:

    def test_validate_returns_pass_for_good_article(self):
        article = (
            "Scientists have discovered a new species of deep-sea fish in the Mariana Trench. "
            "The species, named Pseudoliparis marianensis, was found at a depth of 8,200 meters. "
            "This makes it the deepest-living fish ever recorded. The researchers used autonomous "
            "underwater vehicles equipped with cameras and sampling equipment. The discovery "
            "challenges our understanding of the limits of vertebrate life. "
        ) * 4
        result = validate_content(content=article, title="Deep-Sea Discovery")
        assert isinstance(result, ValidationResult)
        assert result.passes
        assert result.failure_reason is None

    def test_validate_returns_fail_for_error_page(self):
        result = validate_content(
            content="This page could not be found. Please check the URL and try again. " * 5,
            title="404 - Page not found",
        )
        assert not result.passes
        assert result.failure_reason == "error_page"

    def test_validate_returns_fail_for_thin_content(self):
        result = validate_content(content="Too short to be useful.")
        assert not result.passes
        assert result.failure_reason == "insufficient_content"

    def test_validate_returns_fail_for_navigation_only(self):
        result = validate_content(
            content="Home About Contact Privacy Terms Menu Search Footer",
            min_word_count=5,
        )
        assert not result.passes
        assert result.failure_reason == "navigation_chrome"

    def test_error_page_indicators_populated(self):
        result = validate_content(
            content="Page not found. 404 error. Sorry, we couldn't find that.",
            title="Page not found",
        )
        assert len(result.error_page_indicators) > 0


class TestSidebarContentDetection:

    def test_flags_content_with_no_url_keyword_overlap(self):
        sidebar_content = (
            "Britney Spears announces new tour dates. "
            "Troy Deeney scores winning goal in Premier League. "
            "Dingoes spotted in suburban Melbourne neighbourhood. "
        ) * 10
        result = validate_content(
            content=sidebar_content,
            title="AI Weather Forecasting Revolution",
            url="https://www.bbc.com/future/article/20240103-the-ai-revolution-transforming-weather-forecasting",
        )
        assert not result.passes
        assert result.failure_reason == "sidebar_content"

    def test_passes_content_with_url_keyword_overlap(self):
        article_content = (
            "Artificial intelligence is transforming weather forecasting. "
            "New AI models can predict severe weather events days in advance. "
            "The revolution in weather prediction uses deep learning architectures. "
        ) * 10
        result = validate_content(
            content=article_content,
            title="AI Weather Forecasting Revolution",
            url="https://www.bbc.com/future/article/20240103-the-ai-revolution-transforming-weather-forecasting",
        )
        assert result.passes

    def test_skips_check_when_no_url_provided(self):
        content = (
            "Unrelated content about various topics and celebrity news. "
        ) * 20
        result = validate_content(
            content=content,
            title="Some Article",
        )
        assert result.passes

    def test_skips_check_when_url_has_no_meaningful_slug(self):
        content = (
            "Unrelated content about various topics and celebrity news. "
        ) * 20
        result = validate_content(
            content=content,
            title="Some Article",
            url="https://example.com/",
        )
        assert result.passes

    def test_passes_when_at_least_one_slug_keyword_appears_in_content(self):
        content = (
            "The revolution in computing continues to advance across multiple sectors. "
            "Many unrelated topics are also discussed here alongside the main story. "
        ) * 10
        result = validate_content(
            content=content,
            title="Computing Revolution",
            url="https://example.com/2024/01/revolution-in-computing",
        )
        assert result.passes

    def test_extracts_meaningful_words_from_url_slug(self):
        content = (
            "New satellite technology enables faster communication between ground stations. "
        ) * 15
        result = validate_content(
            content=content,
            title="Satellite Technology",
            url="https://example.com/news/satellite-technology-faster-communication",
        )
        assert result.passes


class TestLegalPolicyPageDetection:

    def test_flags_privacy_policy_page(self):
        privacy_content = (
            "Privacy Policy. Effective Date: January 1, 2024. "
            "This privacy policy describes how we collect, use, and share your personal data. "
            "We collect information you provide directly, such as your name and email address. "
            "We may also collect data automatically through cookies and similar technologies. "
            "Your personal information may be shared with third-party service providers. "
            "You have the right to access, correct, or delete your personal data. "
            "To opt out of data collection, please contact us at privacy@example.com. "
            "We use cookies to improve your experience on our website. "
            "By continuing to use this site, you consent to our use of cookies. "
        ) * 3
        result = validate_content(content=privacy_content, title="Privacy Policy")
        assert not result.passes
        assert result.failure_reason == "legal_policy_page"

    def test_flags_terms_of_service_page(self):
        tos_content = (
            "Terms of Service. Last updated: March 2024. "
            "By accessing or using our services, you agree to be bound by these terms. "
            "We reserve the right to modify these terms at any time. "
            "You must not use our services for any unlawful purpose. "
            "We may terminate your access if you violate these terms. "
            "All content on this site is protected by copyright law. "
            "These terms shall be governed by and construed in accordance with applicable law. "
            "Any disputes arising from these terms shall be resolved through arbitration. "
        ) * 3
        result = validate_content(content=tos_content, title="Terms of Service")
        assert not result.passes
        assert result.failure_reason == "legal_policy_page"

    def test_flags_cookie_policy_page(self):
        cookie_content = (
            "Cookie Notice. This website uses cookies. "
            "We use essential cookies to make our site work. "
            "We also use analytics cookies to understand how you use our site. "
            "You can manage your cookie preferences at any time. "
            "Third-party cookies may be set by our advertising partners. "
            "By clicking accept, you consent to our use of cookies. "
            "For more information, see our privacy policy. "
            "You have the right to withdraw your consent at any time. "
        ) * 3
        result = validate_content(content=cookie_content, title="Cookie Notice")
        assert not result.passes
        assert result.failure_reason == "legal_policy_page"

    def test_passes_article_mentioning_privacy(self):
        article = (
            "The European Union has introduced new privacy legislation that will affect "
            "how technology companies handle user data. The General Data Protection Regulation "
            "requires companies to obtain explicit consent before collecting personal information. "
            "Critics argue the law is too restrictive, while supporters say it protects consumers. "
            "Major tech companies including Google and Meta have updated their privacy policies. "
            "The regulation has been praised as a model for other jurisdictions around the world. "
        ) * 4
        result = validate_content(content=article, title="EU Privacy Law Update")
        assert result.passes

    def test_passes_article_about_data_protection(self):
        article = (
            "Researchers have developed a new approach to protecting personal data in cloud computing. "
            "The technique uses homomorphic encryption to allow computations on encrypted data. "
            "This breakthrough could transform how organizations handle sensitive information. "
            "The team published their findings in the Journal of Computer Science. "
            "Industry experts say this could revolutionize data security practices globally. "
        ) * 4
        result = validate_content(content=article, title="Data Protection Innovation")
        assert result.passes
