"""Read the English PokeSHIORI published party rankings, without fetching them."""
from html.parser import HTMLParser
import re


class _PartyTable(HTMLParser):
    # Ignore layout tags and styles. Require the entire table, including its end.
    _parents = {
        "thead": ("table",), "tbody": ("table",), "tr": ("thead", "tbody"),
        "th": ("tr",), "td": ("tr",), "a": ("td",),
    }

    def __init__(self, season: int):
        super().__init__()
        self.link = re.compile(rf"/en/pokemon/([a-z0-9_]+)\?season={season}")
        self.selected = {}
        self.control = None
        self.stack = []
        self.sections = []
        self.header = None
        self.rows = []

    def handle_starttag(self, tag, attrs):
        if not self.stack:
            if tag == "select":
                self.control = dict(attrs).get("id")
            elif tag == "option" and "selected" in dict(attrs):
                if self.control in self.selected:
                    raise ValueError("ambiguous PokeSHIORI selection")
                self.selected[self.control] = dict(attrs).get("value")
            elif tag == "table":
                if self.sections:
                    raise ValueError("multiple PokeSHIORI tables")
                self.stack.append(tag)
            return
        if tag == "table":
            raise ValueError("nested PokeSHIORI table")
        if tag not in self._parents:
            return
        if self.stack[-1] not in self._parents[tag]:
            raise ValueError("unexpected PokeSHIORI table structure")
        if tag in ("thead", "tbody"):
            self.sections.append(tag)
        elif tag == "tr":
            self.cells = []
            self.team = []
        elif tag in ("th", "td"):
            if (tag == "th") != (self.stack[1] == "thead"):
                raise ValueError("unexpected PokeSHIORI cell")
            self.cells.append([])
        elif tag == "a":
            match = self.link.fullmatch(dict(attrs).get("href") or "")
            if len(self.cells) != 2 or not match:
                raise ValueError("invalid PokeSHIORI team link")
            self.team.append(match[1])
        self.stack.append(tag)

    def handle_data(self, data):
        if self.stack and self.stack[-1] in ("th", "td"):
            self.cells[-1].append(data)

    def handle_endtag(self, tag):
        if tag == "select":
            self.control = None
        if not self.stack or (tag not in self._parents and tag != "table"):
            return
        if self.stack.pop() != tag:
            raise ValueError("incomplete PokeSHIORI table")
        if tag != "tr":
            return
        cells = ["".join(parts).strip() for parts in self.cells]
        if self.stack[-1] == "thead":
            if self.header is not None:
                raise ValueError("multiple PokeSHIORI headers")
            self.header = cells
            return
        if len(cells) != 3 or cells[0] != str(len(self.rows) + 1) or cells[1]:
            raise ValueError("invalid PokeSHIORI party row")
        count = re.fullmatch(r"([1-9][0-9]*|[1-9][0-9]{0,2}(?:,[0-9]{3})+) uses", cells[2])
        if not count or len(self.team) != 3:
            raise ValueError("invalid PokeSHIORI party or usage count")
        uses = int(count[1].replace(",", ""))
        if self.rows and uses > self.rows[-1][1]:
            raise ValueError("inconsistent PokeSHIORI rankings")
        self.rows.append((self.team, uses))


def parties(html: str, *, season: int, league: str) -> list[tuple[list[str], int]]:
    """Preserve published member order without inferring a lead or Shadow status."""
    table = _PartyTable(season)
    try:
        table.feed(html)
        table.close()
    except (AssertionError, ValueError):
        raise ValueError("invalid PokeSHIORI party page") from None
    if table.selected != {"season-select": str(season), "league-select": league, "term-select": "all"}:
        raise ValueError("unexpected PokeSHIORI scope")
    if (table.stack or table.sections != ["thead", "tbody"]
            or table.header != ["Rank", "Team", "Uses"] or not table.rows):
        raise ValueError("missing or incomplete PokeSHIORI rankings")
    return table.rows
