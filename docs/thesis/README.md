# Thesis

An academic-style review of the system, in the OPB Reference Series format (22 Letter pages).

| Language | PDF | Source |
|---|---|---|
| English | [Thesis.pdf](Thesis.pdf) | [Thesis.html](Thesis.html) |
| Español | [Thesis-esp.pdf](Thesis-esp.pdf) | [Thesis-esp.html](Thesis-esp.html) |

The two versions have the same structure: abstract, 18 chapters and references. Every figure comes from the
repository, its CI runs or measurements stated beside each table; all client data is synthetic.

## Rebuilding the PDFs

The HTML files are self-contained apart from web fonts and the screenshots in [../img/](../img/). Print them
from any Chromium browser (paper size Letter, margins none, background graphics on), or from the command line:

```bash
msedge --headless --no-pdf-header-footer --print-to-pdf=Thesis.pdf Thesis.html
msedge --headless --no-pdf-header-footer --print-to-pdf=Thesis-esp.pdf Thesis-esp.html
```

Page numbers and the index are filled in by a script at the end of each HTML file.
