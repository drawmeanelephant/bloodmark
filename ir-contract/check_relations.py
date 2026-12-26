"""Cross-record checks on structurally validated Blood Mark artifacts."""
from check_semantics import SemanticError

TARGET = {
    "links": "page", "recipe_ref": "page", "uses_asset": "asset_file",
    "includes": "include_file", "cites": "reference_source",
}


def node_key(node):
    return node["kind"], node["id"]


def span_key(span):
    if span["start"] > span["end"]:
        raise SemanticError("reversed dependency span")
    return span["path"], span["start"], span["end"]


def validate_graph(graph, registry):
    # Unicode scalar order equals unsigned UTF-8 order for valid strings.
    keys = [node_key(node) for node in graph["nodes"]]
    nodes = set(keys)
    if keys != sorted(nodes):
        raise SemanticError("graph nodes must be unique and sorted")
    sources = [source["id"] for source in registry["sources"]]
    if sources != [name for kind, name in keys if kind == "reference_source"]:
        raise SemanticError("source registry differs from graph or is out of order")

    previous = None
    includes = set()
    required = set()
    files = set()
    for edge in graph["edges"]:
        owner, target = node_key(edge["from"]), node_key(edge["to"])
        relation = edge["relation"]
        if owner not in nodes or target not in nodes:
            raise SemanticError("missing graph endpoint")
        if owner[0] not in ("page", "include_file") or TARGET[relation] != target[0]:
            raise SemanticError("invalid relation endpoints")
        at = span_key(edge["at"])
        chain = tuple(map(span_key, edge["include_chain"]))
        key = owner, relation, target, at, chain
        if previous is not None and key < previous:
            raise SemanticError("unsorted graph edges")
        previous = key
        if owner[0] == "include_file":
            if at[0] != owner[1] or not chain:
                raise SemanticError("invalid fragment owner or missing chain")
            required.add((chain, owner))
        elif chain:
            raise SemanticError("page-owned edge has an include chain")
        if relation == "includes":
            if len(chain) >= 32 or target[1] in [s[0] for s in (*chain, at)]:
                raise SemanticError("include cycle or excessive depth")
            includes.add((chain + (at,), target))
        if target[0] in ("asset_file", "include_file"):
            files.add(target)
    if required - includes:
        raise SemanticError("include chain does not match an include edge")
    if files != {key for key in nodes if key[0] in ("asset_file", "include_file")}:
        raise SemanticError("unreferenced file node")


def validate_endnotes(body):
    counts = []

    def visit(value):
        if isinstance(value, list):
            for child in value:
                visit(child)
        elif isinstance(value, dict):
            if value.get("kind") == "endnote_ref":
                n = value["number"]
                if n == len(counts) + 1:
                    counts.append(0)
                if not 1 <= n <= len(counts):
                    raise SemanticError("endnote first-reference order")
                counts[n - 1] += 1
                if counts[n - 1] != value["occurrence"]:
                    raise SemanticError("invalid endnote occurrence")
            # Table headers precede rows regardless of JSON object key order.
            for field in ("blocks", "items", "children", "header", "rows"):
                if field in value:
                    visit(value[field])

    visit(body["blocks"])
    notes = body["endnotes"]
    if len(counts) != len(notes):
        raise SemanticError("endnote stream length mismatch")
    identities = set()
    for number, note in enumerate(notes, 1):
        if note["number"] != number or note["occurrences"] != counts[number - 1]:
            raise SemanticError("endnote number or count mismatch")
        identity = note["kind"], note["id"]
        if identity in identities:
            raise SemanticError("duplicate endnote identity")
        identities.add(identity)
