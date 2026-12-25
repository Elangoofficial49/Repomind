import ast

from app.ingest import read_file

MAX_CHARS = 3000      # oru chunk-oda max size
WINDOW_LINES = 60     # fallback: max 60 lines
OVERLAP_LINES = 10    # adutha chunk-oda 10 lines overlap

FUNC_TYPES = (ast.FunctionDef, ast.AsyncFunctionDef)
DEF_TYPES = FUNC_TYPES + (ast.ClassDef,)


def make_chunk(file_path, language, kind, name, start_line, end_line, code):
    return {
        "file": file_path,
        "language": language,
        "kind": kind,            # function / class / module / lines
        "name": name,
        "start_line": start_line,
        "end_line": end_line,
        "code": code,
    }


def line_chunks(file_path, language, text):
    """Fallback: line windows, aana MAX_CHARS-ku mela pogaadhu."""
    lines = text.splitlines()
    chunks = []
    i = 0
    while i < len(lines):
        j, size = i, 0
        while (j < len(lines) and j - i < WINDOW_LINES
               and size + len(lines[j]) + 1 <= MAX_CHARS):
            size += len(lines[j]) + 1
            j += 1

        if j == i:  # oru line thaane MAX_CHARS-ku mela
            line = lines[i]
            for k in range(0, len(line), MAX_CHARS):
                chunks.append(make_chunk(
                    file_path, language, "lines",
                    f"line {i + 1} (part {k // MAX_CHARS + 1})",
                    i + 1, i + 1, line[k:k + MAX_CHARS],
                ))
            i += 1
            continue

        code = "\n".join(lines[i:j])
        if code.strip():
            chunks.append(make_chunk(
                file_path, language, "lines", f"lines {i + 1}-{j}", i + 1, j, code,
            ))
        if j >= len(lines):
            break
        i = max(j - OVERLAP_LINES, i + 1)
    return chunks


def node_range(node):
    """Decorator line-um serthu start line kandupidikkum."""
    decorators = getattr(node, "decorator_list", [])
    start = min([d.lineno for d in decorators] + [node.lineno])
    return start, node.end_lineno


def definition_chunks(file_path, node, lines, prefix=""):
    name = prefix + node.name
    kind = "class" if isinstance(node, ast.ClassDef) else "function"
    start, end = node_range(node)
    code = "\n".join(lines[start - 1:end])

    if len(code) <= MAX_CHARS:
        return [make_chunk(file_path, "python", kind, name, start, end, code)]

    # periya class: ovvoru method-um thani chunk
    if kind == "class":
        result = []
        for child in node.body:
            if isinstance(child, FUNC_TYPES):
                result.extend(definition_chunks(file_path, child, lines, prefix=name + "."))
        if result:
            return result

    # periya function (or methods illaadha class): line windows-a udai
    sub = line_chunks(file_path, "python", code)
    for n, c in enumerate(sub, 1):
        c["start_line"] += start - 1
        c["end_line"] += start - 1
        c["kind"] = kind
        c["name"] = f"{name} (part {n})"
    return sub


def python_chunks(file_path, text):
    tree = ast.parse(text)
    lines = text.splitlines()
    chunks = []
    pending = []   # imports, constants maadhiri module-level code

    def flush():
        if pending:
            start = node_range(pending[0])[0]
            end = pending[-1].end_lineno
            code = "\n".join(lines[start - 1:end])
            if len(code) > MAX_CHARS:
                sub = line_chunks(file_path, "python", code)
                for n, c in enumerate(sub, 1):
                    c["start_line"] += start - 1
                    c["end_line"] += start - 1
                    c["kind"] = "module"
                    c["name"] = f"module-level (part {n})"
                chunks.extend(sub)
            elif code.strip():
                chunks.append(make_chunk(
                    file_path, "python", "module", "module-level", start, end, code,
                ))
            pending.clear()

    for node in tree.body:
        if isinstance(node, DEF_TYPES):
            flush()
            chunks.extend(definition_chunks(file_path, node, lines))
        else:
            pending.append(node)
    flush()
    return chunks


def chunk_file(file_path, language, text):
    if language == "python":
        try:
            chunks = python_chunks(file_path, text)
        except Exception as e:
            print(f"ast failed for {file_path}: {e}")
            chunks = []
        if chunks:
            return chunks
    return line_chunks(file_path, language, text)


def chunk_repo(repo_path, files):
    all_chunks = []
    for f in files:
        text = read_file(repo_path, f["path"])
        all_chunks.extend(chunk_file(f["path"], f["language"], text))
    return all_chunks


if __name__ == "__main__":
    import sys
    from collections import Counter
    from app.ingest import clone_repo, list_code_files

    repo = clone_repo(sys.argv[1])
    files = list_code_files(repo)
    chunks = chunk_repo(repo, files)

    print(f"\nFiles: {len(files)} | Chunks: {len(chunks)}")
    for kind, count in Counter(c["kind"] for c in chunks).most_common():
        print(f"  {kind}: {count}")
    sizes = [len(c["code"]) for c in chunks]
    print(f"Average chunk size: {sum(sizes) // len(sizes)} chars | Largest: {max(sizes)} chars")

    print("\nSample Python chunks:")
    shown = 0
    for c in chunks:
        if c["language"] == "python" and c["kind"] in ("function", "class"):
            print(f"\n[{c['kind']}] {c['name']}  ({c['file']}:{c['start_line']}-{c['end_line']})")
            print("\n".join(c["code"].splitlines()[:4]))
            shown += 1
            if shown == 5:
                break