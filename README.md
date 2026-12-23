# Termux PDF

All-in-one PDF toolkit for [Termux](https://termux.dev) on Android (arm64),
powered by [PyMuPDF](https://github.com/emonbudc/PyMuPDF). One command
installs everything; running `termux-pdf` opens a colored menu with
23 tools. Pick a number, give the input file and output path — done.

## Install

In Termux:

```bash
curl -fsSL https://raw.githubusercontent.com/emonbudc/termux-pdf/main/install.sh | bash
```

Then run:

```bash
termux-pdf
```

Or clone and install locally:

```bash
git clone https://github.com/emonbudc/termux-pdf
cd termux-pdf
./install.sh
```

The installer checks Python (3.14 required by the wheel, upgrades if
needed), asks for storage permission, downloads the custom Termux
PyMuPDF wheel from this repo's releases (~44 MB, PDF-only, no OCR),
installs it with pip, and puts the `termux-pdf` executable in
`$PREFIX/bin`. After that, `termux-pdf` auto-updates itself: on every
launch it checks GitHub, and if a newer version exists it downloads it,
replaces itself and relaunches. Offline it just runs the current version.
Disable with `TERMUX_PDF_NO_UPDATE=1 termux-pdf`.

## Tools (menu)

**Organize** — PDF info & security audit, merge, split, extract pages,
delete pages, rotate, compress (with image shrinking).

**Convert** — PDF to images (PNG/JPG, DPI choice), images to PDF,
extract text (.txt), extract embedded images.

**Security** — add password (AES-256, user + owner, print/copy/edit
permissions), remove a known password, change permissions, metadata
view/edit/erase, weak-password security test (built-in common list +
your own wordlist), permission & metadata checker (check one PDF:
encryption status, all 8 permissions allowed/not allowed, full
metadata report, MD5/SHA256 hash, text-extraction test, image-only
(scanned) page detection and xref/structure info — or compare two
PDFs side by side with differences marked).

**Edit** — watermark text, page numbers, page size (A4/Letter),
repair (clean copy), permanent text redaction.

Encrypted input PDFs prompt for their password. Outputs default to an
`output/` folder beside the input file, keeping the same filename
(`<input folder>/output/<same filename>.pdf`); press Enter to accept or
type a custom path. Existing outputs ask before overwriting, otherwise
a ` (1)` suffix is added. The menu is in English with a colored
theme; set `NO_COLOR=1` to disable colors and screen clearing.

## Command line

```bash
termux-pdf merge a.pdf b.pdf -o out.pdf
termux-pdf info file.pdf
termux-pdf text file.pdf -o out.txt
```

## Requirements

- Termux on Android, arm64 (aarch64)
- Python 3.14 (installer upgrades automatically)
- ~50 MB free space

## Project

- Author: Md Abdullah Al Emon (Repdoc) — Bogura, Bangladesh
- Engine: custom Termux build of PyMuPDF (MuPDF), PDF-only, no OCR.
  Wheel source: https://github.com/emonbudc/PyMuPDF
- License: AGPL-3.0 (same as PyMuPDF)
