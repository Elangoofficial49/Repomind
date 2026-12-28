import sys

PATH = "app/chunker.py"

GAP_CODE = '''def gap_chunks(file_path, lines, start, end, method_chunks, name):
    """Chunks for class-level code (constants, comments) that is not inside any method."""
    covered = set()
    for c in method_chunks:
        covered.update(range(c["start_line"], c["end_line"] + 1))

    runs, run = [], []
    for n in range(start, end + 1):
        if n in covered:
            if run:
                runs.append(run)
                run = []
        else:
            run.append(n)
    if run:
        runs.append(run)

    chunks = []
    for run in runs:
        s, e = run[0], run[-1]
        code = "\\n".join(lines[s - 1:e])
        if not code.strip():
            continue
        if len(code) <= MAX_CHARS:
            chunks.append(make_chunk(file_path, "python", "class", f"{name} (class-level)", s, e, code))
            continue
        for n, c in enumerate(line_chunks(file_path, "python", code), 1):
            c["start_line"] += s - 1
            c["end_line"] += s - 1
            c["kind"] = "class"
            c["name"] = f"{name} (class-level part {n})"
            chunks.append(c)
    return chunks


'''

OLD_CALL = """        if result:
            return result
"""
NEW_CALL = """        if result:
            result.extend(gap_chunks(file_path, lines, start, end, result, name))
            return result
"""
ANCHOR = "def definition_chunks("

with open(PATH, encoding="utf-8-sig", newline="") as fh:
    text = fh.read()

nl = "\r\n" if "\r\n" in text else "\n"


def conv(s):
    return s.replace("\n", nl)


if "def gap_chunks(" in text:
    sys.exit("Already patched.")
if text.count(conv(OLD_CALL)) != 1 or text.count(ANCHOR) != 1:
    sys.exit("Patch failed: the expected code was not found in app/chunker.py. Send me the lines around 'if result' in definition_chunks.")

text = text.replace(conv(OLD_CALL), conv(NEW_CALL))
text = text.replace(ANCHOR, conv(GAP_CODE) + ANCHOR)

with open(PATH, "w", encoding="utf-8", newline="") as fh:
    fh.write(text)
print("Patched app/chunker.py")
