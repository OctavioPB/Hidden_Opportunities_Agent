"""
Runs INSIDE the `tomd` environment (Python 3.12), never inside this application.

    <TOMD_PYTHON> -P bridge.py <file.pdf> <auto|always|never>

Prints one JSON object: {"markdown": str, "diagnostics": [{code, severity, message, page}]}.
Keep this file free of imports from this project.
"""

import json
import sys


def main() -> None:
    from tomd.pipeline.dispatch import prepare_document, read_source
    from tomd.readers.pdf.ocr import OcrMode
    from tomd.writers.markdown import render_markdown

    document = read_source(sys.argv[1], ocr=OcrMode(sys.argv[2]))
    slug, document = prepare_document(document)
    result = render_markdown(document, slug=slug)
    json.dump(
        {
            "markdown": result.text,
            "diagnostics": [
                {
                    "code": d.code,
                    "severity": d.severity,
                    "message": d.message,
                    "page": d.provenance.page if d.provenance else None,
                }
                for d in result.diagnostics
            ],
        },
        sys.stdout,
        ensure_ascii=True,
    )


if __name__ == "__main__":
    main()
