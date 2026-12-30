"""Split the project docs into passages. One passage per heading, long sections cut at blank lines."""
import json
import os
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPOS = Path(os.environ.get("CRE_REPOS", HERE.parents[1]))
DOCS = ["nyc-cre-signal/README.md", "nyc-cre-signal/reports/data_quality.md", "cre-bench/README.md",
        "cre-agent-lab/mcp-server/README.md", "site/README.md",
        "transistor-to-agent/ml/regressions/README.md", "transistor-to-agent/ml/neural-net/README.md"]
MAX_WORDS = 140


def split(doc, text):
    out, title, heading, block, code = [], "", "", [], False

    def flush():
        parts, size = [], 0
        for para in "\n".join(block).strip().split("\n\n") + [None]:
            if parts and (para is None or size + len(para.split()) > MAX_WORDS):
                n = sum(c["heading"] == heading for c in out) + 1
                out.append({"id": f"{doc}#{heading or title}" + (f" ({n})" if n > 1 else ""), "doc": doc,
                            "heading": heading, "title": title, "text": "\n\n".join(parts)})
                parts, size = [], 0
            if para:
                parts.append(para)
                size += len(para.split())
        block.clear()

    for line in text.splitlines():
        if line.startswith("```"):
            code = not code
        m = None if code else re.match(r"(#+) (.+)", line)
        if m:
            flush()
            if len(m[1]) == 1:
                title, heading = m[2], ""
            else:
                heading = m[2]
        else:
            block.append(line)
    flush()
    return out


if __name__ == "__main__":
    all_ = [c for d in DOCS for c in split(d, (REPOS / d).read_text(encoding="utf-8"))]
    (HERE / "passages.json").write_text(json.dumps(all_, indent=1) + "\n")
    print(f"{len(all_)} passages from {len(DOCS)} files")
