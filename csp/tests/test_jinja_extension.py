from django.http import HttpResponse
from django.test.utils import override_settings

import pytest
from jinja2 import Environment, TemplateSyntaxError

from csp.constants import HEADER, NONCE, SELF
from csp.tests.utils import JINJA_ENV, ScriptExtensionTestBase, mw, rf


class TestJinjaExtension(ScriptExtensionTestBase):
    def test_script_tag_injects_nonce(self) -> None:
        tpl = """
            {% script %}
                var hello='world';
            {% endscript %}
        """

        expected = """<script nonce="{}">var hello='world';</script>"""
        self.assert_template_eq(*self.process_templates(tpl, expected))

    def test_script_with_src_ignores_body(self) -> None:
        tpl = """
            {% script src="foo" %}
                var hello='world';
            {% endscript %}
        """

        expected = """<script nonce="{}" src="foo"></script>"""

        self.assert_template_eq(*self.process_templates(tpl, expected))

    def test_script_tag_sets_attrs_correctly(self) -> None:
        tpl = """
            {% script id='jeff' defer=True %}
                var hello='world';
            {% endscript %}
            """
        expected = """
            <script nonce="{}" id="jeff" defer>
                var hello='world';
            </script>"""

        self.assert_template_eq(*self.process_templates(tpl, expected))

    def test_async_attribute_with_falsey(self) -> None:
        tpl = """
            {% script id="jeff" async=False %}
                var hello='world';
            {% endscript %}"""

        expected = '<script nonce="{}" id="jeff" async=false>var hello=\'world\';</script>'

        self.assert_template_eq(*self.process_templates(tpl, expected))

    def test_async_attribute_with_truthy(self) -> None:
        tpl = """
            {% script id="jeff" async=True %}
                var hello='world';
            {% endscript %}"""

        expected = '<script nonce="{}" id="jeff" async>var hello=\'world\';</script>'

        self.assert_template_eq(*self.process_templates(tpl, expected))

    def test_nested_script_tags_are_removed(self) -> None:
        """Let users wrap their code in script tags for the sake of their
        development environment"""
        tpl = """
            {% script type="application/javascript" id="jeff" defer=True%}
                <script type="text/javascript">
                var hello='world';
                </script>
            {% endscript %}"""

        expected = '<script nonce="{}" id="jeff" type="application/javascript" defer>var hello=\'world\';</script>'

        self.assert_template_eq(*self.process_templates(tpl, expected))

    def test_regex_captures_script_content_including_brackets(self) -> None:
        """
        Ensure that script content get captured properly.
        Especially when using angle brackets."""
        tpl = """
            {% script %}
            <script type="text/javascript">
                let capture_text = "<script></script>"
            </script>
            {% endscript %}
            """

        expected = '<script nonce="{}">let capture_text = "<script></script>"</script>'

        self.assert_template_eq(*self.process_templates(tpl, expected))


@override_settings(CONTENT_SECURITY_POLICY={"DIRECTIVES": {"style-src": [SELF, NONCE]}})
def test_style_tags_use_the_response_nonce() -> None:
    template = JINJA_ENV.from_string(
        "{% style %} body { color: black; background-color: white; } {% endstyle %}\n"
        "{% style id='print' media='print' %}nav { display: none; }{% endstyle %}"
    )
    nonces = set()
    for _ in range(2):
        request = rf.get("/")
        mw.process_request(request)
        html = template.render(request=request)
        response = mw.process_response(request, HttpResponse(html))
        nonce = str(getattr(request, "csp_nonce"))
        assert f"style-src 'self' 'nonce-{nonce}'" in response[HEADER].split("; ")
        assert html.splitlines() == [
            f'<style nonce="{nonce}">body {{ color: black; background-color: white; }}</style>',
            f'<style nonce="{nonce}" id="print" media="print">nav {{ display: none; }}</style>',
        ]
        nonces.add(nonce)
    assert len(nonces) == 2


def test_style_tag_unwraps_style_and_escapes_attributes() -> None:
    env = Environment(extensions=["csp.extensions.NoncedStyle"], autoescape=True)
    template = env.from_string(
        """{% style id='theme' title=title %}
            <style type="text/css">p { color: {{ color }}; }</style>
        {% endstyle %}"""
    )
    request = rf.get("/")
    mw.process_request(request)
    html = template.render(title='Light & "dark"', color="teal", request=request)
    nonce = str(getattr(request, "csp_nonce"))
    assert html == f'<style nonce="{nonce}" id="theme" title="Light &amp; &quot;dark&quot;">p {{ color: teal; }}</style>'


@pytest.mark.parametrize("attribute", ["src", "nonce"])
def test_style_tag_rejects_unsupported_attributes(attribute: str) -> None:
    with pytest.raises(TemplateSyntaxError):
        JINJA_ENV.from_string("{% style " + attribute + "='value' %}{% endstyle %}")
