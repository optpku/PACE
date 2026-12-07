"""Small, explicit coercions used at JSON artifact boundaries.

A caller must choose whether scalar values are accepted and whether strings
are trimmed or deduplicated; those differences are part of persisted behavior.
"""

from __future__ import annotations

import json
import re
from string import hexdigits
from typing import Any


# TeX control words whose initial letter is also a JSON escape. Match the
# whole word so an ordinary \n followed by prose is still a newline.
_TEX_ESCAPE_WORDS = frozenset("""
bar baselineskip begin beta bf bibitem bibliography big bigcap bigcup
bigg biggl biggm biggr bigl bigm bigoplus bigotimes bigr bigsqcup
biguplus bigvee bigwedge binom boldsymbol boxed breve
fbox flat forall frac framebox
nabla natural neg neq ne newcommand newenvironment newtheorem ni nmid
noindent nonumber not notin notag nparallel nsubseteq nsupseteq nu
raggedleft raggedright raisebox rangle rbrace rbrack rceil reflabel
ref relax renewcommand require rf rfloor rho right rightarrow rightarrowtail
rightharpoondown rightharpoonup rightleftharpoons ring rlap rm roman
root rule
tag tan tanh tau tbinom text textbf textcolor textit textnormal textrm
textsc textsf textsl textstyle texttt textup tfrac therefore theta
thickapprox thinspace tilde times tiny to top triangle triangleleft
triangleright twoheadrightarrow
underbrace underleftarrow underline underrightarrow underset
unlhd unrhd uparrow updownarrow uplus upsilon url usepackage
""".split())
_CONTROL_WORD = re.compile(r"[A-Za-z]+")


def unwrap_json_response(text: str) -> str:
    """Remove one complete JSON fence from provider output."""
    text = text.strip()
    fenced = re.fullmatch(
        r"```(?:json)?\s*\n(.*)\n```", text, re.DOTALL | re.IGNORECASE
    )
    return fenced.group(1).strip() if fenced else text


def load_model_json(text: str) -> tuple[Any, tuple[int, ...]]:
    r"""Decode model JSON without silently turning TeX commands into controls.

    A bare control word that is also a known TeX command (such as \nabla) is
    ambiguous in JSON; models must use an explicit Unicode escape for a
    control character followed by that exact suffix. Already escaped slashes
    and well-formed Unicode escapes pass through unchanged.
    """
    output, positions = [], []
    in_string, index = False, 0
    while index < len(text):
        char = text[index]
        if char == '"':
            in_string = not in_string
        if in_string and char == "\\" and index + 1 < len(text):
            following = text[index + 1]
            if following == "u":
                digits = text[index + 2:index + 6]
                if len(digits) == 4 and all(digit in hexdigits for digit in digits):
                    output.append(text[index:index + 6])
                    index += 6
                    continue
            word = _CONTROL_WORD.match(text, index + 1) if following in "bfnrtu" else None
            if (word and word[0] in _TEX_ESCAPE_WORDS) or following not in '"\\/bfnrtu':
                output.append("\\")
                positions.append(index)
            # Consume the escaped character as part of the token. In
            # particular, an escaped quote must not toggle string state.
            output.append(text[index:index + 2])
            index += 2
            continue
        output.append(char)
        index += 1
    try:
        return json.loads("".join(output) if positions else text), tuple(positions)
    except json.JSONDecodeError:
        if not positions:
            raise
        # Preserve the location and type of syntax errors in the original.
        json.loads(text)
        raise


def decode_structured_fields(value: Any, schema: dict) -> tuple[Any, list[str]]:
    """Decode JSON text only where the contract explicitly expects an array or object."""
    from pace.runtime.schema import validate_json_instance

    changes = []

    def visit(node, contract, pointer):
        expected = contract.get('type')
        if isinstance(node, str) and expected in {'array', 'object'}:
            try:
                decoded = json.loads(node)
            except ValueError:
                return node
            if validate_json_instance(decoded, contract):
                return node
            node = decoded
            changes.append(pointer or '/')
        if isinstance(node, dict):
            properties = contract.get('properties', {})
            return {key: visit(child, properties[key], pointer + '/' + key)
                    if key in properties else child for key, child in node.items()}
        if isinstance(node, list) and isinstance(contract.get('items'), dict):
            return [visit(child, contract['items'], pointer + f'/{index}') for index, child in enumerate(node)]
        return node

    return visit(value, schema, ''), changes


def as_dict(value: Any) -> dict[str, Any]:
    """Return an existing JSON object, or an empty object for every other type."""

    return value if isinstance(value, dict) else {}


def dict_rows(value: Any) -> list[dict[str, Any]]:
    """Keep object rows from a JSON array; reject scalar objects."""

    return [
        row
        for row in (value if isinstance(value, list) else [])
        if isinstance(row, dict)
    ]


def one_or_many_dict_rows(value: Any) -> list[dict[str, Any]]:
    """Keep object rows while accepting one scalar object as a one-row list."""

    if value is None:
        return []
    return [
        row
        for row in (value if isinstance(value, list) else [value])
        if isinstance(row, dict)
    ]
