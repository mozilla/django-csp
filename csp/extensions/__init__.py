from __future__ import annotations

import re
from collections.abc import Collection
from typing import TYPE_CHECKING, Any, Callable

from django.utils.html import escape

from jinja2 import nodes
from jinja2.ext import Extension

from csp.utils import SCRIPT_ATTRS, build_script_tag

if TYPE_CHECKING:
    from jinja2.parser import Parser
    from jinja2.runtime import Context


class _NoncedTag(Extension):
    attrs: Collection[str]

    def parse(self, parser: Parser) -> nodes.Node:
        token = next(parser.stream)
        kwargs = [nodes.Keyword("ctx", nodes.ContextReference())]
        while parser.stream.current.value in self.attrs:
            attr_name = next(parser.stream).value
            parser.stream.expect("assign")
            kwargs.append(nodes.Keyword(attr_name, parser.parse_expression()))

        body = parser.parse_statements((f"name:end{token.value}",), drop_needle=True)
        render = self.call_method(f"_render_{token.value}", kwargs=kwargs)
        return nodes.CallBlock(render, [], [], body).set_lineno(token.lineno)


class NoncedScript(_NoncedTag):
    tags = {"script"}
    attrs = SCRIPT_ATTRS

    def _render_script(self, caller: Callable[[], str], **kwargs: Any) -> str:
        ctx = kwargs.pop("ctx")
        request = ctx.get("request")
        kwargs["nonce"] = str(request.csp_nonce)
        kwargs["content"] = caller().strip()

        return build_script_tag(**kwargs)


class NoncedStyle(_NoncedTag):
    tags = {"style"}
    attrs = {"id", "media", "title", "type"}

    def _render_style(self, caller: Callable[[], str], ctx: Context, **kwargs: Any) -> str:
        nonce = str(ctx["request"].csp_nonce)
        attrs = "".join(f' {name}="{escape(value)}"' for name, value in kwargs.items() if value)
        content = caller().strip()
        # Allow a single wrapper for syntax highlighting, just like the script block.
        wrapper = re.fullmatch(r"<style(?:\s[^>]*)?>(.*)</style>", content, re.DOTALL)
        if wrapper:
            content = wrapper.group(1).strip()
        return f'<style nonce="{nonce}"{attrs}>{content}</style>'
