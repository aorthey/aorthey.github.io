import os
import re
import shutil
import subprocess
import sys
import tempfile
import platform

# assets/documents/tex/scripts/compile_all_documents.py
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
TEX_ROOT = os.path.dirname(SCRIPT_DIR)
DOCUMENTS_ROOT = os.path.dirname(TEX_ROOT)
FINISHED_DIR = os.path.join(TEX_ROOT, "documents-finished")
PDF_DIR = os.path.join(DOCUMENTS_ROOT, "pdf")
HTML_DIR = os.path.join(DOCUMENTS_ROOT, "html")

MATHJAX_URL = "https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js"

PATH_SEP = ";" if platform.system() == "Windows" else ":"


def tex_env():
    env = os.environ.copy()
    prefix = PATH_SEP.join([".", TEX_ROOT, os.path.join(TEX_ROOT, "util")]) + PATH_SEP
    env["TEXINPUTS"] = prefix + env.get("TEXINPUTS", "")
    env["BIBINPUTS"] = prefix + env.get("BIBINPUTS", "")
    return env


def extract_metadata_from_tex(tex_path):
    try:
        with open(tex_path, "r", encoding="utf-8") as f:
            content = f.read()
    except (IOError, UnicodeDecodeError) as e:
        print(f"Warning: Could not read {tex_path}: {e}")
        return None, None, None, None, None

    def first_group(patterns):
        for pattern in patterns:
            match = re.search(pattern, content, re.DOTALL | re.MULTILINE)
            if match:
                value = match.group(1).strip()
                if value and value not in {
                    "\\pdftitle", "pdftitle", "title",
                    "\\pdfauthor", "pdfauthor", "author",
                    "\\pdfdate", "pdfdate", "date", "1000000",
                }:
                    return value
        return None

    title = first_group([
        r"pdftitle\s*=\s*\{([^}]*?)\}",
        r"\\title\s*\{([^}]*?)\}",
        r"\\newcommand\s*\{\\pdftitle\}\s*\{([^}]*?)\}",
    ])
    author = first_group([
        r"pdfauthor\s*=\s*\{([^}]*?)\}",
        r"\\newcommand\s*\{\\pdfauthor\}\s*\{([^}]*?)\}",
    ])
    subject = first_group([r"pdfsubject\s*=\s*\{([^}]*?)\}"])
    description = first_group([
        r"pdfinfo\s*=\s*\{[^}]*Description\s*=\s*\{([^}]*?)\}(?:,|\})",
    ]) or subject
    date = first_group([
        r"pdfinfo\s*=\s*\{[^}]*Date\s*=\s*\{([^}]*?)\}(?:,|\})",
        r"\\newcommand\s*\{\\pdfdate\}\s*\{([^}]*?)\}",
    ])
    bib_match = re.search(r"\\bibliography\s*\{([^}]*?)\}", content, re.DOTALL)
    bib_file = bib_match.group(1).strip() if bib_match else None
    return title, author, description, date, bib_file


def compile_latex_with_bibtex(tex_file, jobname, directory, env, bib_file):
    def run(cmd):
        return subprocess.run(
            cmd,
            cwd=directory,
            env=env,
            check=True,
            capture_output=True,
            text=True,
        )

    try:
        run(["pdflatex", "-interaction=nonstopmode", f"-jobname={jobname}", tex_file])

        aux_file = os.path.join(directory, f"{jobname}.aux")
        bib_path = os.path.join(TEX_ROOT, f"{bib_file}.bib") if bib_file else None
        if os.path.exists(aux_file) and bib_file and os.path.exists(bib_path):
            try:
                run(["bibtex", jobname])
            except subprocess.CalledProcessError as e:
                print(f"Warning: BibTeX failed for {tex_file}: {e}")
                tail = (e.stdout or "") + "\n" + (e.stderr or "")
                print("\n".join(tail.splitlines()[-20:]))
        elif bib_file and not os.path.exists(bib_path):
            print(f"Warning: Bibliography file {bib_path} not found for {tex_file}")

        run(["pdflatex", "-interaction=nonstopmode", f"-jobname={jobname}", tex_file])
        run(["pdflatex", "-interaction=nonstopmode", f"-jobname={jobname}", tex_file])
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error compiling {tex_file}")
        tail = (e.stdout or "") + "\n" + (e.stderr or "")
        print("\n".join(tail.splitlines()[-40:]))
        return False
    finally:
        for ext in [".aux", ".log", ".bbl", ".blg", ".out", ".toc", ".lof", ".lot"]:
            aux_path = os.path.join(directory, f"{jobname}{ext}")
            if os.path.exists(aux_path):
                try:
                    os.remove(aux_path)
                except OSError as e:
                    print(f"Warning: Could not remove {aux_path}: {e}")


def expand_inputs(text, origin, seen=None):
    seen = set() if seen is None else seen
    pattern = re.compile(r"\\input\{([^}]+)\}")

    def replacer(match):
        name = match.group(1).strip()
        bases = [name]
        if not name.endswith(".tex"):
            bases.append(name + ".tex")
        for directory in (TEX_ROOT, os.path.dirname(origin)):
            for base in bases:
                candidate = os.path.join(directory, base)
                if os.path.isfile(candidate):
                    absolute = os.path.abspath(candidate)
                    if absolute in seen:
                        return ""
                    seen.add(absolute)
                    with open(absolute, encoding="utf-8") as handle:
                        included = handle.read()
                    return "\n" + expand_inputs(included, absolute, seen) + "\n"
        return match.group(0)

    return pattern.sub(replacer, text)


def matching_brace(text, open_index):
    depth = 0
    for index in range(open_index, len(text)):
        char = text[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return index
    return -1


def replace_cbox(text):
    token = "\\cbox"
    pieces = []
    cursor = 0
    while True:
        start = text.find(token, cursor)
        if start < 0:
            pieces.append(text[cursor:])
            break
        brace = start + len(token)
        while brace < len(text) and text[brace].isspace():
            brace += 1
        if brace >= len(text) or text[brace] != "{":
            pieces.append(text[cursor:start + len(token)])
            cursor = start + len(token)
            continue
        end = matching_brace(text, brace)
        if end < 0:
            pieces.append(text[cursor:])
            break
        inner = text[brace + 1:end]
        pieces.append(text[cursor:start])
        pieces.append("\\begin{quote}\n" + inner + "\n\\end{quote}\n")
        cursor = end + 1
    return "".join(pieces)


def iter_tikzpicture(text):
    begin = re.compile(r"\\begin\{tikzpicture\}")
    nested = re.compile(r"\\begin\{tikzpicture\}|\\end\{tikzpicture\}")
    for match in begin.finditer(text):
        depth = 1
        cursor = match.end()
        found = None
        for token in nested.finditer(text, cursor):
            if token.group(0).startswith("\\begin"):
                depth += 1
            else:
                depth -= 1
                if depth == 0:
                    found = token.end()
                    break
        if found is None:
            continue
        yield match.start(), found, text[match.start():found]


def strip_unclosed_environments(fragment):
    token = re.compile(r"\\(begin|end)\{([^}]+)\}")
    stack = []
    for match in token.finditer(fragment):
        if match.group(1) == "begin":
            stack.append(match.start())
        elif stack:
            stack.pop()
    if not stack:
        return fragment
    return fragment[:stack[0]]


def render_tikzpicture(preamble, body_before, picture, svg_path):
    earlier = body_before
    for start, end, _picture in reversed(list(iter_tikzpicture(body_before))):
        earlier = earlier[:start] + earlier[end:]
    earlier = strip_unclosed_environments(earlier)
    document = (
        preamble
        + "\n\\usepackage[active,tightpage]{preview}\n"
        + "\\PreviewEnvironment{tikzpicture}\n"
        + "\\begin{document}\n"
        + earlier
        + "\n"
        + picture
        + "\n\\end{document}\n"
    )
    with tempfile.TemporaryDirectory() as directory:
        tex_path = os.path.join(directory, "fig.tex")
        with open(tex_path, "w", encoding="utf-8") as handle:
            handle.write(document)
        result = subprocess.run(
            ["pdflatex", "-interaction=nonstopmode", "fig.tex"],
            cwd=directory,
            env=tex_env(),
            capture_output=True,
            text=True,
        )
        pdf_path = os.path.join(directory, "fig.pdf")
        if result.returncode != 0 or not os.path.exists(pdf_path):
            return False
        svg_result = subprocess.run(
            ["pdftocairo", "-svg", "-f", "1", "-l", "1", pdf_path, svg_path],
            capture_output=True,
            text=True,
        )
        return svg_result.returncode == 0 and os.path.exists(svg_path)


def expand_picture_macros(text, marker="\\begin{tikzpicture}"):
    """Replace calls to macros whose body contains marker."""
    header = re.compile(r"\\newcommand\*?\{?\\([A-Za-z]+)\}?\s*\[(\d+)\]\s*")
    macros = []
    for match in header.finditer(text):
        brace = match.end()
        while brace < len(text) and text[brace].isspace():
            brace += 1
        if brace >= len(text) or text[brace] != "{":
            continue
        end = matching_brace(text, brace)
        if end < 0:
            continue
        body = text[brace + 1:end]
        if marker not in body:
            continue
        macros.append((match.start(), end + 1, match.group(1), int(match.group(2)), body))
    if not macros:
        return text

    names = {name: (nargs, body) for _, _, name, nargs, body in macros}
    definitions = [(start, end) for start, end, *_rest in macros]

    def inside_definition(pos):
        return any(start <= pos < end for start, end in definitions)

    def visible_argument(argument):
        argument = argument.strip()
        if (
            len(argument) >= 2
            and argument[0] == "{"
            and matching_brace(argument, 0) == len(argument) - 1
        ):
            return argument[1:-1]
        return argument

    def substitute(body, args):
        values = [visible_argument(argument) for argument in args]
        return re.sub(
            r"#(\d+)",
            lambda match: values[int(match.group(1)) - 1]
            if 1 <= int(match.group(1)) <= len(values)
            else match.group(0),
            body,
        )

    pieces = []
    cursor = 0
    call_re = re.compile(r"\\([A-Za-z]+)")
    while cursor < len(text):
        match = call_re.search(text, cursor)
        if not match:
            pieces.append(text[cursor:])
            break
        name = match.group(1)
        if name not in names or inside_definition(match.start()):
            pieces.append(text[cursor:match.end()])
            cursor = match.end()
            continue
        nargs, body = names[name]
        pos = match.end()
        args = []
        ok = True
        for _ in range(nargs):
            while pos < len(text) and text[pos].isspace():
                pos += 1
            if pos >= len(text) or text[pos] != "{":
                ok = False
                break
            end = matching_brace(text, pos)
            if end < 0:
                ok = False
                break
            args.append(text[pos + 1:end])
            pos = end + 1
        if not ok:
            pieces.append(text[cursor:match.end()])
            cursor = match.end()
            continue
        pieces.append(text[cursor:match.start()])
        pieces.append(substitute(body, args))
        cursor = pos
    return "".join(pieces)


MATH_ENVIRONMENTS = {
    "equation", "align", "aligned", "gather", "multline", "eqnarray",
    "math", "displaymath", "split", "cases", "flalign", "alignat",
}


def _drop_ensuremath(text):
    """Replace \\ensuremath{...} with its argument."""
    command = "\\ensuremath"
    pieces = []
    cursor = 0
    while True:
        start = text.find(command, cursor)
        if start < 0:
            pieces.append(text[cursor:])
            break
        after = start + len(command)
        if after < len(text) and text[after].isalpha():
            pieces.append(text[cursor:after])
            cursor = after
            continue
        pos = after
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if pos >= len(text) or text[pos] != "{":
            pieces.append(text[cursor:after])
            cursor = after
            continue
        end = matching_brace(text, pos)
        if end < 0:
            pieces.append(text[cursor:])
            break
        pieces.append(text[cursor:start])
        pieces.append(text[pos + 1:end].strip())
        cursor = end + 1
    return "".join(pieces)


def _definition_body_spans(text):
    pattern = re.compile(
        r"\\(?:renewcommand|providecommand|newcommand|edef|gdef|xdef|def)\*?"
    )
    spans = []
    for match in pattern.finditer(text):
        pos = match.end()
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if pos >= len(text):
            break
        if text[pos] == "{":
            end = matching_brace(text, pos)
            if end < 0:
                break
            pos = end + 1
        elif text[pos] == "\\":
            pos += 1
            while pos < len(text) and (text[pos].isalpha() or text[pos] == "@"):
                pos += 1
        else:
            continue
        while True:
            while pos < len(text) and text[pos].isspace():
                pos += 1
            if pos < len(text) and text[pos] == "[":
                end = text.find("]", pos)
                if end < 0:
                    break
                pos = end + 1
                continue
            break
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if pos >= len(text) or text[pos] != "{":
            continue
        end = matching_brace(text, pos)
        if end < 0:
            continue
        spans.append((pos + 1, end))
    return spans


def unwrap_ensuremath(text):
    """Remove \\ensuremath before Pandoc.

    Pandoc expands \\def and \\newcommand, then leaves \\ensuremath in the
    MathJax source. MathJax does not define that command, so the formula
    fails. Inside a macro body the argument is kept bare, because the call
    is already in math. Elsewhere a text-mode use becomes $...$.
    """
    for start, end in reversed(_definition_body_spans(text)):
        text = text[:start] + _drop_ensuremath(text[start:end]) + text[end:]

    command = "\\ensuremath"
    pieces = []
    cursor = 0
    inline = False
    display = False
    env_depth = 0
    length = len(text)
    while cursor < length:
        if text[cursor] == "%" and (cursor == 0 or text[cursor - 1] != "\\"):
            newline = text.find("\n", cursor)
            if newline < 0:
                pieces.append(text[cursor:])
                break
            pieces.append(text[cursor:newline + 1])
            cursor = newline + 1
            continue
        if text.startswith(command, cursor) and not (
            cursor + len(command) < length and text[cursor + len(command)].isalpha()
        ):
            pos = cursor + len(command)
            while pos < length and text[pos].isspace():
                pos += 1
            if pos < length and text[pos] == "{":
                end = matching_brace(text, pos)
                if end >= 0:
                    inner = text[pos + 1:end].strip()
                    if inline or display or env_depth:
                        pieces.append(inner)
                    else:
                        pieces.append("$" + inner + "$")
                    cursor = end + 1
                    continue
        if text.startswith("$$", cursor):
            display = not display
            pieces.append("$$")
            cursor += 2
            continue
        if text[cursor] == "$" and (cursor == 0 or text[cursor - 1] != "\\"):
            inline = not inline
            pieces.append("$")
            cursor += 1
            continue
        if text.startswith("\\(", cursor) or text.startswith("\\[", cursor):
            env_depth += 1
            pieces.append(text[cursor:cursor + 2])
            cursor += 2
            continue
        if text.startswith("\\)", cursor) or text.startswith("\\]", cursor):
            env_depth = max(0, env_depth - 1)
            pieces.append(text[cursor:cursor + 2])
            cursor += 2
            continue
        env = re.match(r"\\(begin|end)\{([^}]+)\}", text[cursor:])
        if env:
            name = env.group(2).rstrip("*")
            if name in MATH_ENVIRONMENTS:
                if env.group(1) == "begin":
                    env_depth += 1
                else:
                    env_depth = max(0, env_depth - 1)
            pieces.append(env.group(0))
            cursor += len(env.group(0))
            continue
        pieces.append(text[cursor])
        cursor += 1
    return "".join(pieces)


def unwrap_sizing_commands(text):
    """Drop resizebox/scalebox wrappers so Pandoc keeps the inner figure."""

    def unwrap(source, command, nargs, keep):
        pieces = []
        cursor = 0
        while True:
            start = source.find(command, cursor)
            if start < 0:
                pieces.append(source[cursor:])
                break
            pos = start + len(command)
            if pos < len(source) and source[pos] == "*":
                pos += 1
            args = []
            ok = True
            for _ in range(nargs):
                while pos < len(source) and source[pos].isspace():
                    pos += 1
                if pos >= len(source) or source[pos] != "{":
                    ok = False
                    break
                end = matching_brace(source, pos)
                if end < 0:
                    ok = False
                    break
                args.append(source[pos + 1:end])
                pos = end + 1
            if not ok:
                pieces.append(source[cursor:start + len(command)])
                cursor = start + len(command)
                continue
            pieces.append(source[cursor:start])
            pieces.append(args[keep])
            cursor = pos
        return "".join(pieces)

    text = unwrap(text, "\\resizebox", 3, 2)
    text = unwrap(text, "\\scalebox", 2, 1)
    return text


def embed_figures(text, slug):
    marker = "\\begin{document}"
    split_at = text.find(marker)
    if split_at < 0:
        return text
    preamble = text[:split_at]
    body = text[split_at + len(marker):]
    pictures = list(iter_tikzpicture(body))
    if not pictures:
        return text
    for number, (start, end, picture) in enumerate(reversed(pictures), start=1):
        index = len(pictures) - number + 1
        svg_name = f"{slug}-fig{index}.svg"
        svg_path = os.path.join(HTML_DIR, svg_name)
        body_before = body[:start]
        if render_tikzpicture(preamble, body_before, picture, svg_path):
            replacement = f"\\includegraphics{{{svg_name}}}"
            print(f"  Figure {index} -> {svg_name}")
        else:
            replacement = ""
            print(f"  Warning: could not render TikZ figure {index} in {slug}")
        body = body[:start] + replacement + body[end:]
    return preamble + marker + body


def citeproc_bibliography(bib_file):
    if not bib_file:
        return None
    converted = []
    for name in bib_file.split(","):
        name = name.strip()
        if not name:
            continue
        source = os.path.join(TEX_ROOT, name if name.endswith(".bib") else name + ".bib")
        if not os.path.isfile(source):
            print(f"Warning: bibliography {source} not found")
            continue
        with open(source, encoding="utf-8") as handle:
            raw = handle.read()
        raw = re.sub(r"(?i)@String\((.*)\)\s*$", r"@String{\1}", raw, flags=re.MULTILINE)
        handle_out = tempfile.NamedTemporaryFile("w", suffix=".bib", delete=False, encoding="utf-8")
        handle_out.write(raw)
        handle_out.close()
        converted.append(handle_out.name)
    return converted


THEME_BOOT_SCRIPT = """<script>
    (function () {
      var stored = null;
      try { stored = localStorage.getItem("theme"); } catch (e) {}
      var theme = stored === "light" || stored === "dark"
        ? stored
        : (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
      document.documentElement.setAttribute("data-theme", theme);
    })();
  </script>"""

SITE_HEADER = """<header class="site-header" role="banner">
  <div class="wrapper">
    <a class="site-title" rel="author" href="/">Andreas Orthey</a>
    <nav class="site-nav">
      <input type="checkbox" id="nav-trigger" class="nav-trigger" />
      <label for="nav-trigger">
        <span class="menu-icon">
          <svg viewBox="0 0 18 15" width="18px" height="15px">
            <path d="M18,1.484c0,0.82-0.665,1.484-1.484,1.484H1.484C0.665,2.969,0,2.304,0,1.484l0,0C0,0.665,0.665,0,1.484,0 h15.032C17.335,0,18,0.665,18,1.484L18,1.484z M18,7.516C18,8.335,17.335,9,16.516,9H1.484C0.665,9,0,8.335,0,7.516l0,0 c0-0.82,0.665-1.484,1.484-1.484h15.032C17.335,6.031,18,6.696,18,7.516L18,7.516z M18,13.516C18,14.335,17.335,15,16.516,15H1.484 C0.665,15,0,14.335,0,13.516l0,0c0-0.82,0.665-1.483,1.484-1.483h15.032C17.335,12.031,18,12.695,18,13.516L18,13.516z"/>
          </svg>
        </span>
      </label>
      <div class="trigger">
        <a class="page-link" href="/">Home</a>
        <a class="page-link" href="/src/publications.html">Publications</a>
        <a class="page-link" href="/src/talks.html">Talks</a>
        <a class="page-link" href="/src/resources.html">Resources</a>
        <a class="page-link" href="/src/podcast.html">Podcast</a>
        <a class="page-link" href="/src/about.html">About</a>
      </div>
    </nav>
    <button type="button" class="theme-toggle" data-theme-toggle aria-label="Switch to dark mode" title="Switch to dark mode" aria-pressed="false">
      <svg class="theme-icon theme-icon-moon" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
        <path d="M21 12.79A9 9 0 1 1 11.21 3 8.4 8.4 0 0 0 21 12.79z"/>
      </svg>
      <svg class="theme-icon theme-icon-sun" viewBox="0 0 24 24" aria-hidden="true">
        <path d="M12 18a6 6 0 1 1 0-12 6 6 0 0 1 0 12zm0-16h1.5v3H12V2zm0 17h1.5v3H12v-3zM2 11h3v1.5H2V11zm17 0h3v1.5h-3V11zM4.2 4.2l1.1-1.1 2.1 2.1-1.1 1.1-2.1-2.1zm12.4 12.4 1.1-1.1 2.1 2.1-1.1 1.1-2.1-2.1zM4.2 19.8l2.1-2.1 1.1 1.1-2.1 2.1-1.1-1.1zm12.4-12.4 2.1-2.1 1.1 1.1-2.1 2.1-1.1-1.1z"/>
      </svg>
    </button>
  </div>
</header>"""


def document_toolbar(slug):
    href = f"../pdf/{slug}.pdf"
    pdf_icon = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 34 18" aria-hidden="true">'
        '<rect width="34" height="18" rx="2" fill="#c62828"/>'
        '<text x="17" y="13" text-anchor="middle" font-family="Arial,sans-serif" '
        'font-size="10" font-weight="700" fill="#ffffff">PDF</text>'
        "</svg>"
    )
    back_icon = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" aria-hidden="true">'
        '<path fill="currentColor" d="M10.78 3.22a.75.75 0 0 1 0 1.06L7.06 8l3.72 3.72a.75.75 0 1 1-1.06 1.06l-4.25-4.25a.75.75 0 0 1 0-1.06l4.25-4.25a.75.75 0 0 1 1.06 0z"/>'
        "</svg>"
    )
    return (
        '<nav class="doc-toolbar" aria-label="Document">'
        f'<a class="back-link" href="/src/resources.html">{back_icon}Back</a>'
        '<div class="doc-toolbar-actions">'
        '<p class="pdf-download">'
        f'<a href="{href}" target="_blank" rel="noopener noreferrer" aria-label="Download as PDF">{pdf_icon}</a>'
        f'<a href="{href}" target="_blank" rel="noopener noreferrer">Download as PDF</a>'
        "</p>"
        "</div>"
        "</nav>"
    )


STATEMENT_COMMANDS = {
    "State", "Statex", "While", "EndWhile", "If", "ElsIf", "Else", "EndIf",
    "For", "ForAll", "EndFor", "Repeat", "Until", "Loop", "EndLoop",
    "Procedure", "EndProcedure", "Function", "EndFunction",
    "Require", "Ensure", "Input", "Output",
}
OPENING_COMMANDS = {"While", "If", "For", "ForAll", "Loop", "Repeat", "Procedure", "Function"}
CLOSING_COMMANDS = {"EndWhile", "EndIf", "EndFor", "EndLoop", "Until", "EndProcedure", "EndFunction"}
MID_COMMANDS = {"Else", "ElsIf"}
UNNUMBERED_COMMANDS = {"Input", "Output", "Require", "Ensure", "Statex"}
ARGUMENT_COMMANDS = {
    "While": 1, "If": 1, "ElsIf": 1, "For": 1, "ForAll": 1, "Until": 1,
    "Procedure": 2, "Function": 2,
}


def read_brace_group(text, index):
    while index < len(text) and text[index].isspace():
        index += 1
    if index >= len(text) or text[index] != "{":
        return None, index
    end = matching_brace(text, index)
    if end < 0:
        return None, index
    return text[index + 1:end], end + 1


def skip_space_and_comments(text, index):
    while index < len(text):
        if text[index].isspace():
            index += 1
        elif text[index] == "%":
            newline = text.find("\n", index)
            index = len(text) if newline < 0 else newline + 1
        else:
            break
    return index


def replace_calls(latex):
    pieces = []
    cursor = 0
    token = "\\Call"
    while True:
        start = latex.find(token, cursor)
        if start < 0:
            pieces.append(latex[cursor:])
            break
        after = start + len(token)
        if after < len(latex) and latex[after].isalpha():
            pieces.append(latex[cursor:after])
            cursor = after
            continue
        name, next_index = read_brace_group(latex, after)
        arguments, next_index = read_brace_group(latex, next_index) if name is not None else (None, next_index)
        if name is None:
            pieces.append(latex[cursor:after])
            cursor = after
            continue
        rendered = f"\\text{{{name}}}"
        if arguments and arguments.strip():
            rendered += f"({arguments})"
        pieces.append(latex[cursor:start])
        pieces.append(rendered)
        cursor = next_index
    return "".join(pieces)


def extract_comments(latex):
    comments = []
    pieces = []
    cursor = 0
    token = "\\Comment"
    while True:
        start = latex.find(token, cursor)
        if start < 0:
            pieces.append(latex[cursor:])
            break
        after = start + len(token)
        if after < len(latex) and latex[after].isalpha():
            pieces.append(latex[cursor:after])
            cursor = after
            continue
        comment, next_index = read_brace_group(latex, after)
        if comment is None:
            pieces.append(latex[cursor:after])
            cursor = after
            continue
        comments.append(comment.strip())
        pieces.append(latex[cursor:start])
        cursor = next_index
    return "".join(pieces), comments


def statement_body(text, index):
    depth = 0
    cursor = index
    while cursor < len(text):
        char = text[cursor]
        if char == "{":
            depth += 1
        elif char == "}":
            depth = max(0, depth - 1)
        elif char == "\\" and depth == 0:
            match = re.match(r"\\([A-Za-z]+)", text[cursor:])
            if match and match.group(1) in STATEMENT_COMMANDS:
                return text[index:cursor], cursor
        cursor += 1
    return text[index:], len(text)


def line_latex(command, arguments, body, labels=None):
    labels = labels or {}
    body = body.strip()
    if command == "While":
        return f"\\textbf{{while}} {arguments[0]} \\textbf{{do}}"
    if command == "EndWhile":
        return "\\textbf{end while}"
    if command == "If":
        return f"\\textbf{{if}} {arguments[0]} \\textbf{{then}}"
    if command == "ElsIf":
        return f"\\textbf{{else if}} {arguments[0]} \\textbf{{then}}"
    if command == "Else":
        return "\\textbf{else}"
    if command == "EndIf":
        return "\\textbf{end if}"
    if command == "For":
        return f"\\textbf{{for}} {arguments[0]} \\textbf{{do}}"
    if command == "ForAll":
        return f"\\textbf{{for all}} {arguments[0]} \\textbf{{do}}"
    if command == "EndFor":
        return "\\textbf{end for}"
    if command == "Repeat":
        return "\\textbf{repeat}"
    if command == "Until":
        return f"\\textbf{{until}} {arguments[0]}"
    if command == "Loop":
        return "\\textbf{loop}"
    if command == "EndLoop":
        return "\\textbf{end loop}"
    if command in {"Procedure", "Function"} and arguments:
        name = arguments[0]
        args = arguments[1] if len(arguments) > 1 else ""
        suffix = f"({args})" if args.strip() else ""
        keyword = "procedure" if command == "Procedure" else "function"
        return f"\\textbf{{{keyword}}} \\text{{{name}}}{suffix}"
    if command == "EndProcedure":
        return "\\textbf{end procedure}"
    if command == "EndFunction":
        return "\\textbf{end function}"
    if command == "Require":
        return f"{labels.get('Require', r'\\textbf{Require:}')} {body}"
    if command == "Ensure":
        return f"{labels.get('Ensure', r'\\textbf{Ensure:}')} {body}"
    if command == "Input":
        return f"\\textbf{{Input:}} {body}"
    if command == "Output":
        return f"\\textbf{{Output:}} {body}"
    return body


def redefined_keyword(block, command_name):
    token = f"\\renewcommand{{\\{command_name}}}"
    start = block.find(token)
    if start < 0:
        return None
    body, _end = read_brace_group(block, start + len(token))
    return body.strip() if body else None


def parse_algorithmic(body, labels=None):
    lines = []
    indent = 0
    index = 0
    while index < len(body):
        index = skip_space_and_comments(body, index)
        if index >= len(body):
            break
        match = re.match(r"\\([A-Za-z]+)", body[index:])
        if not match:
            index += 1
            continue
        command = match.group(1)
        if command not in STATEMENT_COMMANDS:
            index += match.end()
            continue
        cursor = index + match.end()
        arguments = []
        for _ in range(ARGUMENT_COMMANDS.get(command, 0)):
            argument, cursor = read_brace_group(body, cursor)
            arguments.append("" if argument is None else argument)
        if ARGUMENT_COMMANDS.get(command, 0) == 0 and command not in {
            "EndWhile", "EndIf", "EndFor", "EndLoop", "Else", "Repeat", "Loop",
            "EndProcedure", "EndFunction",
        }:
            raw_body, cursor = statement_body(body, cursor)
        else:
            raw_body = ""
        raw_body, comments = extract_comments(raw_body)
        raw_body = replace_calls(raw_body).replace("\\Return", "\\textbf{return} ")
        if command in CLOSING_COMMANDS or command in MID_COMMANDS:
            indent = max(0, indent - 1)
        latex = line_latex(command, arguments, raw_body, labels).strip()
        if latex or comments:
            lines.append({
                "indent": indent,
                "numbered": command not in UNNUMBERED_COMMANDS,
                "latex": latex or "\\ ",
                "comments": comments,
            })
        if command in OPENING_COMMANDS or command in MID_COMMANDS:
            indent += 1
        index = cursor
    return lines


def short_macros(text):
    macros = []
    pattern = re.compile(r"\\(?:def|newcommand\*?|renewcommand\*?)")
    cursor = 0
    while True:
        match = pattern.search(text, cursor)
        if not match:
            break
        index = match.end()
        if index < len(text) and text[index] == "{":
            _name, index = read_brace_group(text, index)
        elif index < len(text) and text[index] == "\\":
            name = re.match(r"\\[A-Za-z]+", text[index:])
            if not name:
                cursor = match.end()
                continue
            index += name.end()
        while index < len(text) and text[index] == "#":
            index += 2
        if index < len(text) and text[index] == "[":
            closing = text.find("]", index)
            if closing < 0:
                break
            index = closing + 1
        if index >= len(text) or text[index] != "{":
            cursor = index
            continue
        _body, end = read_brace_group(text, index)
        if end == index:
            cursor = match.end()
            continue
        definition = text[match.start():end].strip()
        if len(definition) <= 500 and "\\begin" not in definition and "tikzpicture" not in definition:
            macros.append(definition)
        cursor = end
    return "\n".join(macros)


def pandoc_snippets(macros, snippets):
    if not snippets:
        return []
    sentinel = "HTMLFRAGSPLIT998"
    document = macros + "\n\n" + "".join(
        f"\n\n{sentinel}\n\n{snippet.strip() or r'\\ '}\n" for snippet in snippets
    )
    result = subprocess.run(
        ["pandoc", "-f", "latex", "-t", "html5", "--mathjax"],
        input=document,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(result.stderr.strip())
        return [snippet for snippet in snippets]
    parts = re.split(rf"<p>\s*{sentinel}\s*</p>", result.stdout)

    def unwrap(fragment):
        fragment = fragment.strip()
        match = re.fullmatch(r"<p>(.*)</p>", fragment, re.S)
        return match.group(1).strip() if match else fragment

    rendered = [unwrap(part) for part in parts[1:]]
    if len(rendered) < len(snippets):
        rendered.extend(snippets[len(rendered):])
    return rendered[:len(snippets)]


def find_environment_end(text, start, name):
    token = f"\\end{{{name}}}"
    cursor = start
    while True:
        found = text.find(token, cursor)
        if found < 0:
            return -1
        return found


def skip_brackets(text, index):
    if index >= len(text) or text[index] != "[":
        return index
    depth = 0
    brace = 0
    while index < len(text):
        char = text[index]
        if char == "{":
            brace += 1
        elif char == "}":
            brace = max(0, brace - 1)
        elif brace == 0:
            if char == "[":
                depth += 1
            elif char == "]":
                depth -= 1
                if depth == 0:
                    return index + 1
        index += 1
    return index


def unwrap_makecell(text):
    """Keep makecell contents. Line breaks must not be TeX row breaks."""
    pieces = []
    cursor = 0
    token = "\\makecell"
    while True:
        start = text.find(token, cursor)
        if start < 0:
            pieces.append(text[cursor:])
            break
        index = start + len(token)
        if index < len(text) and text[index].isalpha():
            pieces.append(text[cursor:index])
            cursor = index
            continue
        index = skip_brackets(text, index)
        body, index = read_brace_group(text, index)
        if body is None:
            pieces.append(text[cursor:index])
            cursor = index
            continue
        pieces.append(text[cursor:start])
        pieces.append(body.replace("\\\\", " CELLBREAK998 "))
        cursor = index
    return "".join(pieces)


def unwrap_adjustbox(text):
    """Pandoc drops \\adjustbox and everything inside it."""
    pieces = []
    cursor = 0
    token = "\\adjustbox"
    while True:
        start = text.find(token, cursor)
        if start < 0:
            pieces.append(text[cursor:])
            break
        index = start + len(token)
        if index < len(text) and text[index].isalpha():
            pieces.append(text[cursor:index])
            cursor = index
            continue
        index = skip_brackets(text, index)
        _options, index = read_brace_group(text, index)
        content, index = read_brace_group(text, index)
        if content is None:
            pieces.append(text[cursor:index])
            cursor = index
            continue
        pieces.append(text[cursor:start])
        pieces.append(content)
        cursor = index
    return "".join(pieces)


def strip_tikzstyle(text):
    """Drop style declarations. Pandoc prints their option lists as text."""
    pieces = []
    cursor = 0
    token = "\\tikzstyle"
    while True:
        start = text.find(token, cursor)
        if start < 0:
            pieces.append(text[cursor:])
            break
        index = start + len(token)
        if index < len(text) and text[index].isalpha():
            pieces.append(text[cursor:index])
            cursor = index
            continue
        _name, index = read_brace_group(text, index)
        while index < len(text) and text[index].isspace():
            index += 1
        if index < len(text) and text[index] == "=":
            index += 1
        while index < len(text) and text[index].isspace():
            index += 1
        if index < len(text) and text[index] == "[":
            index = skip_brackets(text, index)
        pieces.append(text[cursor:start])
        cursor = index
    return "".join(pieces)


def render_algorithms(text):
    macros = short_macros(text)
    pieces = []
    blocks = []
    cursor = 0
    number = 0
    begin = re.compile(r"\\begin\{algorithm\}(?:\[[^\]]*\])?")
    while True:
        match = begin.search(text, cursor)
        if not match:
            pieces.append(text[cursor:])
            break
        end = find_environment_end(text, match.end(), "algorithm")
        if end < 0:
            pieces.append(text[cursor:])
            break
        block = text[match.end():end]
        number += 1
        caption_match = re.search(r"\\caption\{", block)
        caption = ""
        if caption_match:
            brace = caption_match.end() - 1
            caption_end = matching_brace(block, brace)
            if caption_end > brace:
                caption = block[brace + 1:caption_end].strip()
        label_match = re.search(r"\\label\{([^}]+)\}", block)
        label = label_match.group(1).strip() if label_match else ""
        algorithmic = re.search(
            r"\\begin\{algorithmic\}(?:\[[^\]]*\])?(.*)\\end\{algorithmic\}",
            block,
            re.S,
        )
        keyword_labels = {}
        require_label = redefined_keyword(block, "algorithmicrequire")
        ensure_label = redefined_keyword(block, "algorithmicensure")
        if require_label:
            keyword_labels["Require"] = require_label
        if ensure_label:
            keyword_labels["Ensure"] = ensure_label
        lines = parse_algorithmic(algorithmic.group(1) if algorithmic else "", keyword_labels)
        snippets = [f"\\textbf{{Algorithm {number}}} {caption}".strip()]
        snippets.extend(line["latex"] for line in lines)
        for line in lines:
            snippets.extend(line["comments"])
        rendered = pandoc_snippets(macros, snippets)
        caption_html = rendered[0] if rendered else f"Algorithm {number}"
        line_html = rendered[1:1 + len(lines)]
        comment_html = rendered[1 + len(lines):]
        comment_cursor = 0
        rows = []
        for index, line in enumerate(lines):
            comments = []
            for _ in line["comments"]:
                if comment_cursor < len(comment_html):
                    comments.append(comment_html[comment_cursor])
                    comment_cursor += 1
            comment = "".join(
                f'<span class="alg-comment">▹ {comment}</span>' for comment in comments
            )
            kind = "numbered" if line["numbered"] else "plain"
            text_html = line_html[index] if index < len(line_html) else line["latex"]
            rows.append(
                f'<div class="alg-line {kind}" style="--indent:{line["indent"]}">'
                f'<span class="alg-text">{text_html}{comment}</span></div>'
            )
        ident = f' id="{label}"' if label else ""
        html_block = (
            f'<div class="algorithm"{ident}>'
            f'<p class="algorithm-caption">{caption_html}</p>'
            f'<div class="algorithmic">{"".join(rows)}</div></div>'
        )
        placeholder = f"HTMLALGBLOCK{number:03d}"
        blocks.append((placeholder, html_block))
        pieces.append(text[cursor:match.start()])
        pieces.append(f"\n\n{placeholder}\n\n")
        cursor = end + len("\\end{algorithm}")
    return "".join(pieces), blocks


def fix_tagged_align(html):
    """Use align instead of aligned when a row has \\tag.

    Pandoc rewrites align as aligned inside \\[ \\]. MathJax allows \\tag
    in align and rejects it in aligned, which shows up as
    "tag not allowed in aligned environment". A line break inside the tag
    text is also collapsed to a normal space.
    """
    def flatten_tag(match):
        label = re.sub(r"\s+", " ", match.group(1)).strip()
        return "\\tag{" + label + "}"

    html = re.sub(r"\\tag\{([^{}]*)\}", flatten_tag, html, flags=re.DOTALL)
    begin = "\\begin{aligned}"
    end = "\\end{aligned}"
    pieces = []
    cursor = 0
    while True:
        start = html.find(begin, cursor)
        if start < 0:
            pieces.append(html[cursor:])
            break
        stop = html.find(end, start)
        if stop < 0:
            pieces.append(html[cursor:])
            break
        block = html[start:stop + len(end)]
        if "\\tag" in block:
            block = "\\begin{align}" + block[len(begin):-len(end)] + "\\end{align}"
        pieces.append(html[cursor:start])
        pieces.append(block)
        cursor = stop + len(end)
    return "".join(pieces)


def _strip_nested_math_dollars(html):
    """Drop $...$ that survived inside MathJax delimiters.

    A scalebox around an already-math fragment is unwrapped to its contents,
    which leaves a second pair of dollar signs. MathJax then stops at the
    inner dollar.
    """

    def strip(match):
        opener, body, closer = match.group(1), match.group(2), match.group(3)
        body = re.sub(r"(?<!\\)\$([^$]*)(?<!\\)\$", r"\1", body)
        return opener + body + closer

    return re.sub(r"(\\\[|\\\()(.*?)(\\\]|\\\))", strip, html, flags=re.S)


def _number_labeled_equations(html):
    """Number display formulas and remove \\label commands from the math."""
    numbers = {}
    counter = {"n": 0}

    def replace(match):
        counter["n"] += 1
        attrs = match.group(1)
        body = match.group(2)
        labels = re.findall(r"\\label\{([^}]+)\}", body)
        body = re.sub(r"\s*\\label\{[^}]+\}", "", body)
        existing = re.findall(r'\bid="([^"]+)"', attrs)
        for label in existing + labels:
            numbers[label] = str(counter["n"])
        if labels and not existing:
            attrs += f' id="{labels[0]}"'
        return f'<span class="math display"{attrs}>{body}</span>'

    html = re.sub(
        r'<span\s+class="math display"([^>]*)>(.*?)</span>',
        replace,
        html,
        flags=re.S,
    )
    return html, numbers


def _section_numbers(html):
    numbers = {}
    section = 0
    subsection = 0
    for match in re.finditer(r"<h([23])([^>]*)>(.*?)</h\1>", html, flags=re.S):
        level = int(match.group(1))
        if level == 2:
            section += 1
            subsection = 0
            number = str(section)
        else:
            subsection += 1
            number = f"{section}.{subsection}" if section else str(subsection)
        for ident in re.findall(r'\bid="([^"]+)"', match.group(2) + match.group(3)):
            numbers[ident] = number
    return numbers


def _algorithm_numbers(html):
    numbers = {}
    pattern = re.compile(
        r'<div class="algorithm" id="([^"]+)"[\s\S]*?'
        r'<p class="algorithm-caption">([\s\S]*?)</p>'
    )
    for match in pattern.finditer(html):
        caption = re.sub(r"<[^>]+>", "", match.group(2))
        found = re.search(r"Algorithm\s+(\d+)", caption)
        if found:
            numbers[match.group(1)] = found.group(1)
    return numbers


def _assumption_numbers(html):
    numbers = {}
    pattern = re.compile(
        r'<div id="([^"]+)" class="assumption">[\s\S]*?<strong>Assumption\s+(\d+)'
    )
    for match in pattern.finditer(html):
        numbers[match.group(1)] = match.group(2)
    return numbers


def _replace_raw_references(html, names):
    def replace(match):
        target = match.group(1)
        if target not in names:
            return match.group(0)
        return f'<a href="#{target}"{match.group(2)}>{names[target]}</a>'

    return re.sub(
        r'<a\s+href="#([^"]+)"([^>]*)>[\s\S]*?</a>',
        replace,
        html,
    )


def repair_converted_html(html):
    """Clean conversion leftovers Pandoc leaves in the note HTML."""
    html = _strip_nested_math_dollars(html)
    html, equation_numbers = _number_labeled_equations(html)
    names = {}
    names.update(_section_numbers(html))
    names.update(_algorithm_numbers(html))
    names.update(_assumption_numbers(html))
    names.update(equation_numbers)
    html = _replace_raw_references(html, names)
    html = html.replace("<em></em>", "")
    html = re.sub(
        r'\s*<script src="https://polyfill\.io/v3/polyfill\.min\.js\?features=es6"></script>',
        "",
        html,
    )
    html = html.replace('lang=""', 'lang="en"').replace('xml:lang=""', 'xml:lang="en"')
    html = _add_figure_alt_text(html)
    return html


FIGURE_ALT_TEXT = {
    "box-on-polytope-surface-element-fig1.svg": "Cuboid hovering above a surface element of a polytope",
    "max-ball-on-polytope-surface-fig1.svg": "Maximum ball inscribed in a polytope surface element",
    "convexity-in-functional-spaces-fig1.svg": "Circle contained in a polygonal surface element",
    "principle-of-maximum-entropy-fig1.svg": "Histogram of the maximum-entropy distribution with no extra constraints",
    "principle-of-maximum-entropy-fig2.svg": "Histogram of the maximum-entropy distribution given a mean value",
    "projection-point-onto-hyperplane-fig1.svg": "Orthogonal projection of a point onto a hyperplane",
    "probabilistic-completeness-fig1.svg": "Path with clearance covered by spaced balls",
    "probabilistic-completeness-fig2.svg": "Search tree that has reached one ball and must reach the next",
    "polytope-split-by-polytope-fig1.svg": "Projected polytope that does not intersect the walkable surface",
    "polytope-split-by-polytope-fig2.svg": "Projected polytope that intersects the walkable surface without cutting a hole",
    "polytope-split-by-polytope-fig3.svg": "Projected polytope that cuts a hole in the walkable surface",
}


def _add_figure_alt_text(html):
    def replace_img(match):
        tag = match.group(0)
        src_match = re.search(r'src="([^"]+)"', tag)
        if not src_match:
            return tag
        src = src_match.group(1)
        alt = FIGURE_ALT_TEXT.get(src)
        if alt is None and src.startswith("monte-carlo-tree-search-fig"):
            number = src.rsplit("fig", 1)[-1].removesuffix(".svg")
            alt = f"MCTS search tree, figure {number}"
        if alt is None:
            return tag
        if re.search(r'\salt="[^"]*"', tag):
            return re.sub(r'\salt="[^"]*"', f' alt="{alt}"', tag, count=1)
        if tag.endswith("/>"):
            return tag[:-2].rstrip() + f' alt="{alt}" />'
        if tag.endswith(">"):
            return tag[:-1] + f' alt="{alt}">'
        return tag

    return re.sub(r"<img\b[^>]*>", replace_img, html)


def _ensure_references_heading(html):
    """Give the bibliography a quiet section title if Pandoc omitted one."""
    if 'id="refs"' not in html:
        return html
    if re.search(r'class="references-title"', html):
        return html
    html = re.sub(
        r'<h[1-6][^>]*\bid="bibliography"[^>]*>\s*References\s*</h[1-6]>\s*',
        "",
        html,
        count=1,
        flags=re.I,
    )
    return re.sub(
        r'(<div id="refs" class="references)',
        r'<h2 id="references" class="references-title">References</h2>\n\1',
        html,
        count=1,
    )


def _citation_back_label(index, total):
    if total == 1:
        return "↩︎"
    return f"↩︎{index}"


def _link_citation_backs(html):
    """Make citations jump to the bibliography, and bibliography entries jump back."""
    if 'id="refs"' not in html:
        return html

    cite_counts = {}
    backrefs = {}

    def wrap_unlinked_span(match):
        span = match.group(0)
        if re.search(r'href="#ref-', span):
            return span
        cites = re.search(r'data-cites="([^"]+)"', span)
        if not cites or " " in cites.group(1).strip():
            return span
        key = cites.group(1).strip()
        inner = re.sub(r"^<span\s+class=\"citation\"[^>]*>|</span>$", "", span)
        return (
            f'<span class="citation" data-cites="{key}">'
            f'<a href="#ref-{key}" role="doc-biblioref">{inner}</a>'
            f"</span>"
        )

    html = re.sub(
        r'<span\s+class="citation"[^>]*>.*?</span>',
        wrap_unlinked_span,
        html,
        flags=re.S,
    )

    def annotate_link(link_match):
        key = link_match.group(1)
        attrs = link_match.group(2)
        text = link_match.group(3)
        if re.search(r'\bid="', attrs):
            existing = re.search(r'\bid="([^"]+)"', attrs)
            if existing:
                backrefs.setdefault(key, []).append(existing.group(1))
            return link_match.group(0)
        cite_counts[key] = cite_counts.get(key, 0) + 1
        cite_id = f"cite-{key}-{cite_counts[key]}"
        backrefs.setdefault(key, []).append(cite_id)
        return f'<a href="#ref-{key}" id="{cite_id}"{attrs}>{text}</a>'

    html = re.sub(
        r'<a\s+href="#ref-([^"]+)"([^>]*)>(.*?)</a>',
        annotate_link,
        html,
        flags=re.S,
    )

    def add_backlinks(match):
        key = match.group(1)
        opening = match.group(0)[: match.group(0).find(">") + 1]
        body = match.group(2)
        ids = backrefs.get(key, [])
        if not ids or 'class="citation-backs"' in body:
            return match.group(0)
        links = []
        total = len(ids)
        for index, cite_id in enumerate(ids, 1):
            label = _citation_back_label(index, total)
            links.append(
                f'<a href="#{cite_id}" class="citation-back" '
                f'role="doc-backlink" title="Back to citation">{label}</a>'
            )
        back = ' <span class="citation-backs">' + " ".join(links) + "</span>"
        return f"{opening}{body.rstrip()}{back}\n</div>"

    return re.sub(
        r'<div id="ref-([^"]+)" class="csl-entry"[^>]*>(.*?)</div>',
        add_backlinks,
        html,
        flags=re.S,
    )


def _comma_before_citation_year(html):
    """Write author-year citations as (Author, 2000) instead of (Author 2000)."""

    def replace(match):
        opening, text = match.group(1), match.group(2)
        if re.search(r",\s*(?:1[0-9]|20)\d{2}[a-z]?\s*$", text):
            return match.group(0)
        updated = re.sub(
            r"(\S)(\s+)((?:1[0-9]|20)\d{2}[a-z]?)\s*$",
            r"\1, \3",
            text,
        )
        return f"{opening}{updated}</a>"

    return re.sub(
        r'(<a\s+href="#ref-[^"]+"[^>]*>)(.*?)</a>',
        replace,
        html,
        flags=re.S,
    )


def add_reference_navigation(html):
    """Link citations to the bibliography and mark that section clearly."""
    html = _ensure_references_heading(html)
    html = _link_citation_backs(html)
    html = _comma_before_citation_year(html)
    return html


def splice_algorithms(html, blocks):
    for placeholder, block in blocks:
        html = re.sub(rf"<p>\s*{placeholder}\s*</p>", lambda _match: block, html, count=1)
    return html


def compile_html(tex_path, slug, bib_file):
    with open(tex_path, encoding="utf-8") as handle:
        expanded = expand_inputs(handle.read(), tex_path)
    expanded = replace_cbox(expanded)
    expanded = expand_picture_macros(expanded)
    expanded = embed_figures(expanded, slug)
    expanded = expand_picture_macros(expanded, "\\makecell")
    expanded = unwrap_makecell(expanded)
    expanded = unwrap_adjustbox(expanded)
    expanded = strip_tikzstyle(expanded)
    expanded = unwrap_sizing_commands(expanded)
    expanded = unwrap_ensuremath(expanded)
    expanded, algorithm_blocks = render_algorithms(expanded)
    expanded = re.sub(r"\\bibliographystyle\{[^}]*\}\s*", "", expanded)
    expanded = re.sub(r"\\bibliography\{[^}]*\}\s*", "", expanded)

    os.makedirs(HTML_DIR, exist_ok=True)
    html_path = os.path.join(HTML_DIR, f"{slug}.html")
    bib_paths = citeproc_bibliography(bib_file) or []
    with tempfile.NamedTemporaryFile("w", suffix=".tex", delete=False, encoding="utf-8") as handle:
        handle.write(expanded)
        expanded_path = handle.name

    command = [
        "pandoc",
        expanded_path,
        "-f", "latex",
        "-t", "html5",
        "--standalone",
        f"--mathjax={MATHJAX_URL}",
        "--shift-heading-level-by=1",
        f"--resource-path={TEX_ROOT}{PATH_SEP}{HTML_DIR}{PATH_SEP}{FINISHED_DIR}",
        "-o", html_path,
    ]
    if bib_paths:
        command.append("--citeproc")
        command.extend(["--metadata", "link-citations=true"])
        for bib_path in bib_paths:
            command.extend(["--bibliography", bib_path])

    result = subprocess.run(command, capture_output=True, text=True)
    for bib_path in bib_paths:
        try:
            os.remove(bib_path)
        except OSError:
            pass
    try:
        os.remove(expanded_path)
    except OSError:
        pass

    if result.returncode != 0:
        print(f"Error writing HTML for {slug}")
        print(result.stderr.strip())
        return False
    if result.stderr.strip():
        for line in result.stderr.strip().splitlines():
            if "WARNING" in line.upper() or "Error" in line:
                print(f"  {line}")

    with open(html_path, encoding="utf-8") as handle:
        html = handle.read()
    banner = document_toolbar(slug)
    html = splice_algorithms(html, algorithm_blocks)
    html = fix_tagged_align(html)
    html = repair_converted_html(html)
    html = add_reference_navigation(html)
    html = html.replace("CELLBREAK998", "<br />")
    html = re.sub(
        r"<body[^>]*>",
        lambda match: match.group(0) + "\n" + SITE_HEADER + '\n<div class="doc-page">\n' + banner,
        html,
        count=1,
    )
    html = html.replace("</body>", "</div>\n</body>", 1)
    html = html.replace("<head>", "<head>\n  " + THEME_BOOT_SCRIPT, 1)
    theme_assets = (
        '<link rel="stylesheet" href="/assets/css/theme.css" />\n'
        + '<link rel="stylesheet" href="notes.css" />\n'
        + '<script src="/assets/js/theme.js" defer></script>'
    )
    html = html.replace("</head>", theme_assets + "\n</head>", 1)
    with open(html_path, "w", encoding="utf-8") as handle:
        handle.write(html)
    print(f"Wrote {html_path}")
    return True


def report_pdf_metadata(path):
    name = os.path.basename(path)
    try:
        from PyPDF2 import PdfReader
        reader = PdfReader(path)
        metadata = reader.metadata or {}
        title = metadata.get("/Title")
        author = metadata.get("/Author")
        description = metadata.get("/Description") or metadata.get("/Subject")
        date = metadata.get("/Date") or metadata.get("/CreationDate")
    except Exception:
        result = subprocess.run(["pdfinfo", path], capture_output=True, text=True)
        if result.returncode != 0:
            print(f"Warning: Could not read metadata from {name}")
            return
        info = {}
        for line in result.stdout.splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                info[key.strip()] = value.strip()
        title = info.get("Title")
        author = info.get("Author")
        description = info.get("Subject")
        date = info.get("CreationDate")

    if not title:
        print(f"*** Error: Title not found in {name} ***")
    else:
        print(f"File {name} has title '{title}'")
    print(f"  Author: '{author}'" if author else f"  No author found in {name}")
    print(f"  Description: '{description}'" if description else f"  No description found in {name}")
    print(f"  Date: '{date}'" if date else f"  No date found in {name}")


def main():
    requested = set(sys.argv[1:])
    env = tex_env()
    os.makedirs(PDF_DIR, exist_ok=True)
    os.makedirs(HTML_DIR, exist_ok=True)
    print(f"TeX project: {TEX_ROOT}")
    print(f"PDF output:  {PDF_DIR}")
    print(f"HTML output: {HTML_DIR}")

    produced = []
    tex_files = sorted(name for name in os.listdir(FINISHED_DIR) if name.endswith(".tex"))
    for tex_file in tex_files:
        slug = tex_file[:-4]
        if requested and slug not in requested and tex_file not in requested:
            continue
        tex_path = os.path.join(FINISHED_DIR, tex_file)
        title, author, description, date, bib_file = extract_metadata_from_tex(tex_path)
        print(f"Compiling {tex_file}" + (f" — {title}" if title else ""))
        if compile_latex_with_bibtex(tex_file, slug, FINISHED_DIR, env, bib_file):
            source_pdf = os.path.join(FINISHED_DIR, f"{slug}.pdf")
            dest_pdf = os.path.join(PDF_DIR, f"{slug}.pdf")
            if os.path.exists(source_pdf):
                shutil.move(source_pdf, dest_pdf)
                produced.append(dest_pdf)
                print(f"Wrote {dest_pdf}")
            else:
                print(f"Warning: {source_pdf} was not produced")
        compile_html(tex_path, slug, bib_file)

    print("-" * 80)
    for path in produced:
        report_pdf_metadata(path)


if __name__ == "__main__":
    main()
