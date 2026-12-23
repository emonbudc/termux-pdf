#!/usr/bin/env python3
# termux-pdf — all-in-one PDF tools for Termux (powered by PyMuPDF)
# License: AGPL-3.0 (matching PyMuPDF)
import os
import sys
import getpass
import hashlib
import re
import zlib

try:
    import pymupdf
except ImportError:
    try:
        import fitz as pymupdf
    except ImportError:
        print("PyMuPDF is not installed. Run install.sh first.")
        sys.exit(1)

VERSION = "1.12.0"
# All PDF permission options: (label, PyMuPDF constant, bit value, default allow?)
PERMISSION_OPTIONS = [
    ("Printing", "PDF_PERM_PRINT", 4, True),
    ("High-quality printing", "PDF_PERM_PRINT_HQ", 2048, True),
    ("Copying text and images", "PDF_PERM_COPY", 16, False),
    ("Editing", "PDF_PERM_MODIFY", 8, False),
    ("Comments and annotations", "PDF_PERM_ANNOTATE", 32, False),
    ("Filling in forms", "PDF_PERM_FORM", 256, True),
    ("Inserting, rotating or deleting pages", "PDF_PERM_ASSEMBLE", 1024, True),
    ("Reading aloud (accessibility)", "PDF_PERM_ACCESSIBILITY", 512, True),
]

def perm_bit(const_name, value):
    return getattr(pymupdf, const_name, value)


# ---------- theme ----------
_TTY = sys.stdout.isatty() and not os.environ.get("NO_COLOR") and os.environ.get("TERM") != "dumb"
CYAN = "96"; TEAL = "36"; GREEN = "92"; RED = "91"; YELLOW = "93"
MAGENTA = "95"; BLUE = "94"; BOLD = "1"; DIM = "2"; WHITE = "97"

def c(text, *codes):
    if not _TTY or not codes:
        return text
    return "\033[" + ";".join(codes) + "m" + text + "\033[0m"

def clear():
    if _TTY:
        os.system("clear")

BANNER = r"""
  ██████╗ ██████╗ ███████╗   TERMUX
  ██╔══██╗██╔══██╗██╔════╝   ──────
  ██████╔╝██║  ██║█████╗     PDF
  ██╔═══╝ ██║  ██║██╔══╝     TOOLKIT
  ██║     ██████╔╝██║
  ╚═╝     ╚═════╝ ╚═╝
"""

def banner():
    print(c(BANNER, CYAN, BOLD))
    print(c(f"  Termux PDF v{VERSION}", WHITE, BOLD)
          + c("  •  23 tools  •  PyMuPDF  •  AGPL-3.0", DIM))
    print(c("  Md Abdullah Al Emon (Repdoc)  •  github.com/emonbudc/termux-pdf", DIM))
    print(c("  " + "─" * 56, TEAL))


# ---------- helpers ----------
def clean_path(p):
    p = (p or "").strip().strip('"').strip("'")
    return os.path.expanduser(p)


def ask(prompt, default=""):
    suffix = f" [{default}]" if default else ""
    try:
        v = input(c(f"{prompt}{suffix}: ", YELLOW)).strip()
    except (EOFError, KeyboardInterrupt):
        print()
        raise SystemExit(0)
    return v if v else default


def ask_input_file(prompt="Input PDF path"):
    while True:
        p = clean_path(ask(prompt + " (e.g. ~/storage/downloads/file.pdf)"))
        if not p:
            print(c("  Path cannot be empty.", YELLOW))
            continue
        if os.path.isfile(p):
            return p
        print(c(f"  File not found: {p}", RED))


def default_output_dir(inp):
    """Outputs go to an output/ folder beside the input file."""
    return os.path.join(os.path.dirname(os.path.abspath(inp)), "output")


def default_output(inp, suffix="", ext=None):
    """<input folder>/output/<same filename> (suffix kept for compatibility,
    the output keeps the input's own name)."""
    base = os.path.splitext(os.path.basename(inp))[0]
    e = ext or os.path.splitext(inp)[1] or ".pdf"
    return os.path.join(default_output_dir(inp), f"{base}{e}")


def unique_path(path):
    """file.pdf -> file (1).pdf -> file (2).pdf ... until free."""
    if not os.path.exists(path):
        return path
    folder, name = os.path.split(path)
    base, ext = os.path.splitext(name)
    n = 1
    while True:
        cand = os.path.join(folder, f"{base} ({n}){ext}")
        if not os.path.exists(cand):
            return cand
        n += 1


def ask_overwrite(paths):
    """True if writing may overwrite existing files (asks once)."""
    existing = [p for p in paths if os.path.exists(p)]
    if not existing:
        return True
    for p in existing[:5]:
        print(c(f"  ⚠ Already exists: {p}", YELLOW))
    if len(existing) > 5:
        print(c(f"  ⚠ ...and {len(existing) - 5} more", YELLOW))
    return ask("Overwrite? (y/n)", "n").lower().startswith("y")


def final_path(path, overwrite):
    return path if overwrite else unique_path(path)


def ensure_parent(path):
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    return path


def ask_output(inp, suffix="", ext=None):
    d = default_output(inp, suffix, ext)
    out = clean_path(ask("Output file path", d))
    out = final_path(out, ask_overwrite([out]))
    return ensure_parent(out)


def ask_output_folder(inp):
    folder = clean_path(ask("Output folder", default_output_dir(inp)))
    os.makedirs(folder, exist_ok=True)
    return folder


def human_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def done(out):
    if os.path.isfile(out):
        print(c(f"✓ Done: {out} ({human_size(os.path.getsize(out))})", GREEN))
    else:
        print(c(f"✓ Done: {out}", GREEN))


def ensure_unlocked(doc, password=None):
    """Every tool checks this first: if the PDF has a password, ask for it."""
    if not doc.is_encrypted:
        return doc
    if password is not None:
        if doc.authenticate(password):
            return doc
        doc.close()
        raise ValueError("Wrong password — could not open the PDF.")
    if not doc.needs_pass:
        return doc  # owner-password only: opens, permissions still apply
    print(c("  🔒 This PDF is password protected.", YELLOW, BOLD))
    for attempt in range(3):
        pw = getpass.getpass("  Enter password: ")
        if doc.authenticate(pw):
            print(c("  ✓ Password accepted.", GREEN))
            return doc
        print(c(f"  Wrong password ({attempt + 1}/3).", RED))
    doc.close()
    raise ValueError("Wrong password — could not open the PDF.")


def open_pdf(path, password=None):
    return ensure_unlocked(pymupdf.open(path), password)


def parse_pages(spec, total):
    """'1-3,5,8-' -> 0-based index list"""
    pages = []
    for part in spec.replace(" ", "").split(","):
        if not part:
            continue
        if "-" in part:
            a, _, b = part.partition("-")
            start = int(a) if a else 1
            end = int(b) if b else total
            pages.extend(range(start, end + 1))
        else:
            pages.append(int(part))
    seen, out = set(), []
    for p in pages:
        if 1 <= p <= total and p not in seen:
            seen.add(p)
            out.append(p - 1)
    if not out:
        raise ValueError("No valid page numbers found.")
    return out


def save(doc, out, **kw):
    kw.setdefault("garbage", 3)
    kw.setdefault("deflate", True)
    ensure_parent(out)
    doc.save(out, **kw)


# ---------- tools ----------
def t_info():
    path = ask_input_file()
    doc = pymupdf.open(path)
    print(f"\nFile: {path}")
    print(f"Size: {human_size(os.path.getsize(path))}")
    print(f"Pages: {doc.page_count}")
    print(f"Encrypted: {'yes' if doc.is_encrypted else 'no'}")
    doc = ensure_unlocked(doc)
    perm = doc.permissions
    print("Permissions:")
    for label, const_name, value, _ in PERMISSION_OPTIONS:
        allowed = bool(perm & perm_bit(const_name, value))
        state = c("Allowed", GREEN) if allowed else c("Not allowed", RED)
        print(f"  {label}: {state}")
    meta = doc.metadata or {}
    print("Metadata:")
    for k in ("title", "author", "subject", "keywords", "creator", "producer",
              "creationDate", "modDate"):
        if meta.get(k):
            print(f"  {k}: {meta[k]}")
    try:
        n = doc.embfile_count()
        print(f"Embedded files: {n}")
        for i in range(n):
            info = doc.embfile_info(i)
            print(f"  - {info.get('filename') or info.get('name')}")
    except Exception:
        pass
    js = 0
    for page in doc:
        for annot in page.annots() or []:
            if annot.type[0] in (pymupdf.PDF_ANNOT_LINK,):
                continue
    # JavaScript: check for a name-based JS dictionary
    try:
        xref = doc.pdf_catalog()
        kind, val = doc.xref_get_key(xref, "Names/JavaScript")
        print(f"JavaScript: {'present ⚠' if kind not in ('null',) else 'none'}")
    except Exception:
        print("JavaScript: could not verify")
    doc.close()


def t_merge():
    print("Enter PDF paths one by one, empty Enter to finish.")
    files = []
    while True:
        p = clean_path(ask(f"  File {len(files)+1}"))
        if not p:
            break
        if os.path.isfile(p):
            files.append(p)
        else:
            print(c(f"  File not found: {p}", RED))
    if len(files) < 2:
        print(c("At least 2 files are needed.", YELLOW))
        return
    out = ask_output(files[0], "-merged")
    doc = pymupdf.open()
    for f in files:
        src = open_pdf(f)
        doc.insert_pdf(src)
        src.close()
    save(doc, out)
    print(f"Total pages: {doc.page_count}")
    doc.close()
    done(out)


def t_split():
    path = ask_input_file()
    doc = open_pdf(path)
    mode = ask("1 = one file per page, 2 = page range in one file", "1")
    if mode == "2":
        spec = ask(f"Which pages (total {doc.page_count}, e.g. 1-3,5)")
        pages = parse_pages(spec, doc.page_count)
        out = ask_output(path, "-pages")
        new = pymupdf.open()
        for i in pages:
            new.insert_pdf(doc, from_page=i, to_page=i)
        save(new, out)
        new.close()
        done(out)
    else:
        folder = ask_output_folder(path)
        base = os.path.splitext(os.path.basename(path))[0]
        targets = [os.path.join(folder, f"{base}-page{i+1}.pdf")
                   for i in range(doc.page_count)]
        overwrite = ask_overwrite(targets)
        for i, target in enumerate(targets):
            new = pymupdf.open()
            new.insert_pdf(doc, from_page=i, to_page=i)
            save(new, final_path(target, overwrite))
            new.close()
        print(c(f"✓ {doc.page_count} files created: {folder}", GREEN))
    doc.close()


def t_extract_pages():
    path = ask_input_file()
    doc = open_pdf(path)
    spec = ask(f"Pages to keep (total {doc.page_count}, e.g. 1-3,5)")
    pages = parse_pages(spec, doc.page_count)
    out = ask_output(path, "-extracted")
    new = pymupdf.open()
    for i in pages:
        new.insert_pdf(doc, from_page=i, to_page=i)
    save(new, out)
    new.close(); doc.close()
    done(out)


def t_delete_pages():
    path = ask_input_file()
    doc = open_pdf(path)
    spec = ask(f"Pages to delete (total {doc.page_count}, e.g. 2,4-6)")
    pages = parse_pages(spec, doc.page_count)
    if len(pages) >= doc.page_count:
        print(c("You cannot delete all pages.", YELLOW))
        doc.close(); return
    out = ask_output(path, "-deleted")
    doc.delete_pages(pages)
    save(doc, out)
    doc.close()
    done(out)


def t_rotate():
    path = ask_input_file()
    doc = open_pdf(path)
    spec = ask(f"Which pages (total {doc.page_count}, empty = all)", "")
    angle = int(ask("Rotate by degrees (90/180/270)", "90"))
    pages = parse_pages(spec, doc.page_count) if spec else list(range(doc.page_count))
    out = ask_output(path, "-rotated")
    for i in pages:
        page = doc[i]
        page.set_rotation((page.rotation + angle) % 360)
    save(doc, out)
    doc.close()
    done(out)


def t_compress():
    path = ask_input_file()
    doc = open_pdf(path)
    level = ask("1 = light (clean only), 2 = strong (shrink images)", "2")
    out = ask_output(path, "-compressed")
    if level == "2":
        try:
            doc.rewrite_images(dpi_threshold=150, dpi_target=110, quality=72)
        except Exception as e:
            print(c(f"  Could not shrink images ({e}), saving clean copy only.", YELLOW))
    save(doc, out, garbage=4, deflate=True, deflate_images=True, deflate_fonts=True)
    doc.close()
    before, after = os.path.getsize(path), os.path.getsize(out)
    print(f"Before {human_size(before)} → after {human_size(after)}"
          + (f" ({100 - after*100//max(before,1)}% smaller)" if after < before else " (no reduction)"))
    done(out)


def t_pdf_to_images():
    path = ask_input_file()
    doc = open_pdf(path)
    fmt = ask("Format: png / jpg", "png").lower()
    if fmt not in ("png", "jpg", "jpeg"):
        fmt = "png"
    dpi = int(ask("DPI (150 = normal, 300 = sharp)", "200"))
    folder = ask_output_folder(path)
    base = os.path.splitext(os.path.basename(path))[0]
    ext = "jpg" if fmt in ("jpg", "jpeg") else "png"
    targets = [os.path.join(folder, f"{base}-page{i+1}.{ext}")
               for i in range(doc.page_count)]
    overwrite = ask_overwrite(targets)
    for i, page in enumerate(doc):
        pix = page.get_pixmap(dpi=dpi)
        pix.save(final_path(targets[i], overwrite))
    print(c(f"✓ {doc.page_count} images created: {folder}", GREEN))
    doc.close()


def t_images_to_pdf():
    print("Enter image paths one by one (jpg/png), empty Enter to finish.")
    files = []
    while True:
        p = clean_path(ask(f"  Image {len(files)+1}"))
        if not p:
            break
        if os.path.isfile(p):
            files.append(p)
        else:
            print(c(f"  File not found: {p}", RED))
    if not files:
        print(c("No images given.", YELLOW))
        return
    out = ask_output(files[0], "", ".pdf")
    doc = pymupdf.open()
    for f in files:
        img = pymupdf.open(f)
        rect = img[0].rect
        pdfbytes = img.convert_to_pdf()
        img.close()
        src = pymupdf.open("pdf", pdfbytes)
        page = doc.new_page(width=rect.width, height=rect.height)
        page.show_pdf_page(rect, src, 0)
        src.close()
    save(doc, out)
    doc.close()
    done(out)


def t_extract_text():
    path = ask_input_file()
    doc = open_pdf(path)
    out = ask_output(path, "", ".txt")
    with open(out, "w", encoding="utf-8") as fh:
        for i, page in enumerate(doc):
            fh.write(f"\n----- Page {i+1} -----\n")
            fh.write(page.get_text())
    doc.close()
    done(out)


def t_extract_images():
    path = ask_input_file()
    doc = open_pdf(path)
    folder = ask_output_folder(path)
    seen, count = set(), 0
    for page in doc:
        for img in page.get_images(full=True):
            xref = img[0]
            if xref in seen:
                continue
            seen.add(xref)
            try:
                base = doc.extract_image(xref)
            except Exception:
                continue
            name = unique_path(os.path.join(
                folder, f"image-{xref}.{base['ext']}"))
            with open(name, "wb") as fh:
                fh.write(base["image"])
            count += 1
    print(c(f"✓ {count} images extracted: {folder}", GREEN))
    doc.close()


def ask_permissions():
    print("Permissions (y = Allowed, n = Not allowed):")
    perm = 0
    for label, const_name, value, default in PERMISSION_OPTIONS:
        ans = ask(f"  {label}? (y/n)", "y" if default else "n")
        if ans.lower().startswith("y"):
            perm |= perm_bit(const_name, value)
    return perm

def t_protect():
    path = ask_input_file()
    doc = open_pdf(path)
    user_pw = getpass.getpass("User password (needed to open): ")
    owner_pw = getpass.getpass("Owner password (empty = same as user): ") or user_pw
    if not user_pw:
        print(c("Password cannot be empty.", YELLOW))
        doc.close(); return
    perm = ask_permissions()
    out = ask_output(path, "-protected")
    doc.save(out, encryption=pymupdf.PDF_ENCRYPT_AES_256,
             user_pw=user_pw, owner_pw=owner_pw, permissions=perm,
             garbage=3, deflate=True)
    doc.close()
    done(out)


def t_unlock():
    path = ask_input_file()
    doc = pymupdf.open(path)
    if not doc.needs_pass:
        print("This PDF has no password.")
        doc.close(); return
    pw = getpass.getpass("Enter current password: ")
    if not doc.authenticate(pw):
        print(c("Wrong password.", RED))
        doc.close(); return
    out = ask_output(path, "-unlocked")
    doc.save(out, encryption=pymupdf.PDF_ENCRYPT_NONE, garbage=3, deflate=True)
    doc.close()
    done(out)


def t_permissions():
    path = ask_input_file()
    doc = open_pdf(path)
    owner_pw = getpass.getpass("New owner password: ")
    user_pw = getpass.getpass("User password (empty = opens without password): ")
    perm = ask_permissions()
    out = ask_output(path, "-permissions")
    doc.save(out, encryption=pymupdf.PDF_ENCRYPT_AES_256,
             user_pw=user_pw, owner_pw=owner_pw, permissions=perm,
             garbage=3, deflate=True)
    doc.close()
    done(out)


def t_metadata():
    path = ask_input_file()
    doc = open_pdf(path)
    meta = doc.metadata or {}
    print("Current metadata:")
    for k, v in meta.items():
        if v:
            print(f"  {k}: {v}")
    mode = ask("1 = erase all metadata, 2 = edit", "1")
    out = ask_output(path, "-metadata")
    if mode == "1":
        doc.set_metadata({k: "" for k in
                          ("title", "author", "subject", "keywords",
                           "creator", "producer", "trapped")})
        try:
            doc.xref_set_key(doc.pdf_catalog(), "Metadata", "null")
        except Exception:
            pass
    else:
        new = dict(meta)
        for k in ("title", "author", "subject", "keywords"):
            new[k] = ask(k, meta.get(k) or "")
        doc.set_metadata(new)
    save(doc, out)
    doc.close()
    done(out)


def t_watermark():
    path = ask_input_file()
    doc = open_pdf(path)
    text = ask("Watermark text", "CONFIDENTIAL")
    out = ask_output(path, "-watermark")
    for page in doc:
        r = page.rect
        center = pymupdf.Point(r.width / 2, r.height / 2)
        page.insert_text((r.width * 0.18, r.height * 0.55), text,
                         fontsize=max(28, r.width / 14),
                         color=(0.75, 0.75, 0.75),
                         morph=(center, pymupdf.Matrix(30)),
                         render_mode=0, overlay=True)
    save(doc, out)
    doc.close()
    done(out)


def t_page_numbers():
    path = ask_input_file()
    doc = open_pdf(path)
    style = ask("1 = number only, 2 = Page X / total", "2")
    out = ask_output(path, "-numbered")
    total = doc.page_count
    for i, page in enumerate(doc):
        label = str(i + 1) if style == "1" else f"{i+1} / {total}"
        r = page.rect
        page.insert_text((r.width / 2 - 14, r.height - 24), label,
                         fontsize=11, color=(0.2, 0.2, 0.2))
    save(doc, out)
    doc.close()
    done(out)


def t_resize():
    path = ask_input_file()
    doc = open_pdf(path)
    size = ask("Page size: a4 / letter", "a4").lower()
    w, h = (595, 842) if size != "letter" else (612, 792)
    out = ask_output(path, f"-{size}")
    new = pymupdf.open()
    for i, page in enumerate(doc):
        np = new.new_page(width=w, height=h)
        np.show_pdf_page(pymupdf.Rect(0, 0, w, h), doc, i)
    save(new, out)
    new.close(); doc.close()
    done(out)


def t_repair():
    path = ask_input_file()
    doc = open_pdf(path)
    out = ask_output(path, "-repaired")
    save(doc, out, garbage=4, deflate=True, clean=True)
    doc.close()
    done(out)


def t_redact():
    path = ask_input_file()
    doc = open_pdf(path)
    word = ask("Text to permanently redact")
    if not word:
        doc.close(); return
    out = ask_output(path, "-redacted")
    total = 0
    for page in doc:
        hits = page.search_for(word)
        for rect in hits:
            page.add_redact_annot(rect, fill=(0, 0, 0))
        if hits:
            page.apply_redactions()
            total += len(hits)
    save(doc, out, garbage=4)
    doc.close()
    print(c(f"Redacted from {total} places.", GREEN))
    done(out)


def _base14_code(font_name):
    """Map a PDF font name to a PyMuPDF Base-14 code, or None."""
    name = (font_name or "").lower()
    name = name.split("+")[-1]  # strip subset prefix ABCDEF+
    bold = "bold" in name
    italic = "italic" in name or "oblique" in name
    if "helvetica" in name or "arial" in name:
        return {  # helv / heit / hebo / hebi
            (False, False): "helv", (False, True): "heit",
            (True, False): "hebo", (True, True): "hebi"}[(bold, italic)]
    if "times" in name:
        return {
            (False, False): "tiro", (False, True): "tiit",
            (True, False): "tibo", (True, True): "tibi"}[(bold, italic)]
    if "courier" in name:
        return {
            (False, False): "cour", (False, True): "coit",
            (True, False): "cobo", (True, True): "cobi"}[(bold, italic)]
    if "symbol" in name:
        return "symb"
    if "zapf" in name or "dingbat" in name:
        return "zadb"
    return None


def _span_for_rect(page, rect):
    """Best-overlapping text span for a search rect (font/size/color/origin)."""
    best, best_area = None, 0.0
    try:
        data = page.get_text("dict")
    except Exception:
        return None
    for block in data.get("blocks", []):
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                inter = pymupdf.Rect(span["bbox"]) & rect
                area = abs(inter.width * inter.height) if not inter.is_empty else 0.0
                if area > best_area:
                    best, best_area = span, area
    return best


def _embedded_font(doc, page, font_name, new_text, cache):
    """Try the PDF's own embedded font. Returns (refname, Font) or (None, None).

    Embedded fonts are usually subsets: only glyphs already used in the PDF
    exist, so every character of the new text must have a glyph.
    """
    key = (page.number, font_name)
    if key in cache:
        return cache[key]
    result = (None, None)
    norm = lambda s: re.sub(r"[^a-z0-9]", "", (s or "").split("+")[-1].lower())
    want = norm(font_name)
    try:
        fonts = page.get_fonts(full=True)
    except Exception:
        fonts = []
    for entry in fonts:
        xref, basefont = entry[0], (entry[3] or "")
        if not xref or not want or want not in norm(basefont):
            continue
        try:
            _, ext, _, buf = doc.extract_font(xref)
        except Exception:
            continue
        if not buf or ext in ("", "n/a"):
            continue
        try:
            font = pymupdf.Font(fontbuffer=buf)
            if any(not font.has_glyph(ord(ch)) for ch in new_text if ch != " "):
                continue  # subset lacks a needed glyph
            ref = f"emb{xref}"
            page.insert_font(fontname=ref, fontbuffer=buf)
            result = (ref, font)
        except Exception:
            continue
        break
    cache[key] = result
    return result


def _encrypt_info(doc):
    """Real /P, /V, /R from the trailer Encrypt dict (None values if plain)."""
    info = {"P": None, "V": None, "R": None}
    try:
        kind, val = doc.xref_get_key(-1, "Encrypt")
    except Exception:
        return info
    if kind == "dict":
        for key in info:
            m = re.search(r"/" + key + r"\s+(-?\d+)", val)
            if m:
                info[key] = int(m.group(1))
    return info


def _md5(path):
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------- in-place text edit: old text gone, xref byte-identical ----------
# The edited content stream is rebuilt to exactly its original byte length
# (comment padding inside the stream / stored deflate block), then written
# over the original stream bytes. File length, every object offset, the
# xref table/stream, trailer, metadata, password and permissions are
# therefore untouched; only the stream bytes (and so the MD5) change.
# Encrypted files: the rebuilt stream is re-encrypted with the same key
# and IV (RC4, AES-128 V4, AES-256 V5 R5/R6), same ciphertext length.

def _gf_mul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = ((a << 1) ^ 0x11b) & 0xff if a & 0x80 else a << 1
        b >>= 1
    return r


def _gf_pow(a, e):
    r = 1
    while e:
        if e & 1:
            r = _gf_mul(r, a)
        a = _gf_mul(a, a)
        e >>= 1
    return r


_AES_SBOX = []
_AES_INV_SBOX = [0] * 256
for _i in range(256):
    _inv = 0 if _i == 0 else _gf_pow(_i, 254)
    _s = (_inv ^ ((_inv << 1) | (_inv >> 7)) ^ ((_inv << 2) | (_inv >> 6))
          ^ ((_inv << 3) | (_inv >> 5)) ^ ((_inv << 4) | (_inv >> 4))
          ^ 0x63) & 0xff
    _AES_SBOX.append(_s)
    _AES_INV_SBOX[_s] = _i
_AES_MUL = {n: [_gf_mul(i, n) for i in range(256)] for n in (2, 3, 9, 11, 13, 14)}
_AES_RCON = [1]
for _i in range(14):
    _AES_RCON.append(_gf_mul(_AES_RCON[-1], 2))


def _aes_expand(key):
    nk = len(key) // 4
    nr = nk + 6
    w = [list(key[4 * i:4 * i + 4]) for i in range(nk)]
    for i in range(nk, 4 * (nr + 1)):
        t = list(w[i - 1])
        if i % nk == 0:
            t = [_AES_SBOX[t[1]] ^ _AES_RCON[i // nk - 1],
                 _AES_SBOX[t[2]], _AES_SBOX[t[3]], _AES_SBOX[t[0]]]
        elif nk > 6 and i % nk == 4:
            t = [_AES_SBOX[x] for x in t]
        w.append([w[i - nk][j] ^ t[j] for j in range(4)])
    return w, nr


def _aes_block(w, nr, block, encrypt):
    s = list(block)

    def add_rk(rnd):
        for c_ in range(4):
            word = w[rnd * 4 + c_]
            for r in range(4):
                s[r + 4 * c_] ^= word[r]

    def shift(inv):
        o = s[:]
        for r in range(4):
            for c_ in range(4):
                src = (c_ - r) % 4 if inv else (c_ + r) % 4
                o[r + 4 * c_] = s[r + 4 * src]
        return o

    def mix(inv):
        o = [0] * 16
        m = _AES_MUL
        for c_ in range(4):
            a = s[4 * c_:4 * c_ + 4]
            if not inv:
                o[4 * c_] = m[2][a[0]] ^ m[3][a[1]] ^ a[2] ^ a[3]
                o[4 * c_ + 1] = a[0] ^ m[2][a[1]] ^ m[3][a[2]] ^ a[3]
                o[4 * c_ + 2] = a[0] ^ a[1] ^ m[2][a[2]] ^ m[3][a[3]]
                o[4 * c_ + 3] = m[3][a[0]] ^ a[1] ^ a[2] ^ m[2][a[3]]
            else:
                o[4 * c_] = m[14][a[0]] ^ m[11][a[1]] ^ m[13][a[2]] ^ m[9][a[3]]
                o[4 * c_ + 1] = m[9][a[0]] ^ m[14][a[1]] ^ m[11][a[2]] ^ m[13][a[3]]
                o[4 * c_ + 2] = m[13][a[0]] ^ m[9][a[1]] ^ m[14][a[2]] ^ m[11][a[3]]
                o[4 * c_ + 3] = m[11][a[0]] ^ m[13][a[1]] ^ m[9][a[2]] ^ m[14][a[3]]
        return o

    if encrypt:
        add_rk(0)
        for rnd in range(1, nr):
            s = [_AES_SBOX[x] for x in s]
            s = shift(False)
            s = mix(False)
            add_rk(rnd)
        s = [_AES_SBOX[x] for x in s]
        s = shift(False)
        add_rk(nr)
    else:
        add_rk(nr)
        for rnd in range(nr - 1, 0, -1):
            s = shift(True)
            s = [_AES_INV_SBOX[x] for x in s]
            add_rk(rnd)
            s = mix(True)
        s = shift(True)
        s = [_AES_INV_SBOX[x] for x in s]
        add_rk(0)
    return bytes(s)


def _aes_cbc(key, iv, data, encrypt=True):
    w, nr = _aes_expand(key)
    out = bytearray()
    prev = iv
    for i in range(0, len(data), 16):
        blk = data[i:i + 16]
        if encrypt:
            x = bytes(a ^ b for a, b in zip(blk, prev))
            prev = _aes_block(w, nr, x, True)
            out += prev
        else:
            dec = _aes_block(w, nr, blk, False)
            out += bytes(a ^ b for a, b in zip(dec, prev))
            prev = blk
    return bytes(out)


def _rc4(key, data):
    s = list(range(256))
    j = 0
    for i in range(256):
        j = (j + s[i] + key[i % len(key)]) & 0xff
        s[i], s[j] = s[j], s[i]
    out = bytearray()
    i = j = 0
    for byte in data:
        i = (i + 1) & 0xff
        j = (j + s[i]) & 0xff
        s[i], s[j] = s[j], s[i]
        out.append(byte ^ s[(s[i] + s[j]) & 0xff])
    return bytes(out)


_PW_PADDING = bytes.fromhex(
    "28bf4e5e4e758a4164004e56fffa01082e2e00b6d0683e802f0ca9fe6453697a")


def _alg2b(password, salt, udata=b""):
    """ISO 32000-2 Algorithm 2.B hash (R6); R5 is plain SHA-256."""
    k = hashlib.sha256(password + salt + udata).digest()
    count = 0
    while True:
        count += 1
        e = _aes_cbc(k[:16], k[16:32], (password + k + udata) * 64, True)
        k = (hashlib.sha256, hashlib.sha384,
             hashlib.sha512)[sum(e[:16]) % 3](e).digest()
        if count >= 64 and e[-1] <= count - 32:
            break
    return k[:32]


def _alg2_key(password, o_value, p_value, file_id, revision, key_len,
              encrypt_metadata=True):
    """Standard security handler Algorithm 2 (R<=4) file key."""
    pw = (password + _PW_PADDING)[:32]
    data = pw + o_value + (p_value & 0xffffffff).to_bytes(4, "little") + file_id
    if revision >= 4 and not encrypt_metadata:
        data += b"\xff\xff\xff\xff"
    digest = hashlib.md5(data).digest()
    if revision >= 3:
        for _ in range(50):
            digest = hashlib.md5(digest[:key_len]).digest()
    return digest[:key_len]


def _enc_dict(doc):
    info = {}
    try:
        kind, val = doc.xref_get_key(-1, "Encrypt")
    except Exception:
        return info
    if kind != "dict":
        return info
    for key in ("R", "V", "P", "Length"):
        m = re.search(r"/" + key + r"\s+(-?\d+)", val)
        if m:
            info[key] = int(m.group(1))
    for key in ("O", "U", "OE", "UE"):
        m = re.search(r"/" + key + r"\s*<([0-9A-Fa-f\s]+)>", val)
        if m:
            info[key] = bytes.fromhex(re.sub(r"\s", "", m.group(1)))
    m = re.search(r"/StmF\s*/(\w+)", val)
    if m:
        info["StmF"] = m.group(1)
    m = re.search(r"/CFM\s*/(\w+)", val)
    if m:
        info["CFM"] = m.group(1)
    m = re.search(r"/StdCF\s*<<.*?/Length\s+(\d+)", val, re.S)
    if m:
        info["CFLength"] = int(m.group(1))
    info["EncryptMetadata"] = "/EncryptMetadata false" not in val
    try:
        kind, val = doc.xref_get_key(-1, "ID")
        ids = re.findall(r"<([0-9A-Fa-f]+)>", val or "")
        if ids:
            info["ID0"] = bytes.fromhex(ids[0])
    except Exception:
        pass
    return info


def _derive_file_key(enc, password):
    """Return (file_key, scheme) or (None, reason). Scheme: AESV3/AESV2/V2/Identity."""
    if enc.get("StmF") == "Identity":
        return None, "Identity"
    revision = enc.get("R", 0)
    version = enc.get("V", 0)
    if version >= 5:
        pw = password.encode("utf-8")[:127]
        u, ue, o, oe = enc.get("U"), enc.get("UE"), enc.get("O"), enc.get("OE")
        if not (u and ue):
            return None, "missing /U or /UE"
        hashfn = (lambda p, s, d=b"": hashlib.sha256(p + s + d).digest()
                  ) if revision < 6 else _alg2b
        if hashfn(pw, u[32:40]) == u[:32]:
            key = _aes_cbc(hashfn(pw, u[40:48]), b"\0" * 16, ue, False)
            return key, "AESV3"
        if o and oe and hashfn(pw, o[32:40], u) == o[:32]:
            key = _aes_cbc(hashfn(pw, o[40:48], u), b"\0" * 16, oe, False)
            return key, "AESV3"
        return None, "password does not match /U or /O"
    # R <= 4
    if version >= 4:
        key_len = enc.get("CFLength", 16)
        scheme = enc.get("CFM", "V2")
    elif version == 2:
        key_len = enc.get("Length", 40) // 8
        scheme = "V2"
    else:
        key_len = 5
        scheme = "V2"
    o, u = enc.get("O"), enc.get("U")
    if not (o and u):
        return None, "missing /O or /U"
    file_id = enc.get("ID0", b"")
    p_value = enc.get("P", 0)
    enc_meta = enc.get("EncryptMetadata", True)

    def validate(key):
        if revision >= 3:
            val = hashlib.md5(_PW_PADDING + file_id).digest()
            for i in range(20):
                val = _rc4(bytes(b ^ i for b in key), val)
            return val == u[:16]
        return _rc4(key, _PW_PADDING) == u

    pw_bytes = password.encode("latin-1", "ignore")[:32]
    key = _alg2_key(pw_bytes, o, p_value, file_id, revision, key_len, enc_meta)
    if validate(key):
        return key, scheme
    # maybe it is the owner password: recover the user password from /O
    owner_key = (pw_bytes + _PW_PADDING)[:32]
    digest = hashlib.md5(owner_key).digest()
    if revision >= 3:
        for _ in range(50):
            digest = hashlib.md5(digest).digest()
    owner_key = digest[:key_len]
    if revision >= 3:
        user_pw = o
        for i in range(19, -1, -1):
            user_pw = _rc4(bytes(b ^ i for b in owner_key), user_pw)
    else:
        user_pw = _rc4(owner_key, o)
    key = _alg2_key(user_pw, o, p_value, file_id, revision, key_len, enc_meta)
    if validate(key):
        return key, scheme
    return None, "password does not match /U or /O"


def _obj_key(file_key, xref, gen, aes):
    data = (file_key
            + bytes([xref & 0xff, (xref >> 8) & 0xff, (xref >> 16) & 0xff,
                     gen & 0xff, (gen >> 8) & 0xff])
            + (b"sAlT" if aes else b""))
    return hashlib.md5(data).digest()[:min(len(file_key) + 5, 16)]


def _crypt_stream(data, scheme, file_key, xref, gen, encrypt, iv=None):
    """Encrypt/decrypt one stream's raw bytes (same length both ways)."""
    if scheme in (None, "Identity"):
        return data
    if scheme == "AESV3":
        if encrypt:
            pad = 16 - (len(data) % 16)
            return iv + _aes_cbc(file_key, iv, data + bytes([pad]) * pad, True)
        plain = _aes_cbc(file_key, data[:16], data[16:], False)
        return plain[:len(plain) - plain[-1]] if plain else plain
    if scheme == "AESV2":
        key = _obj_key(file_key, xref, gen, True)
        if encrypt:
            pad = 16 - (len(data) % 16)
            return iv + _aes_cbc(key, iv, data + bytes([pad]) * pad, True)
        plain = _aes_cbc(key, data[:16], data[16:], False)
        return plain[:len(plain) - plain[-1]] if plain else plain
    # V2 = RC4
    return _rc4(_obj_key(file_key, xref, gen, False), data)


def _string_tokens(data):
    """All PDF string tokens: (start, end, kind, decoded_bytes)."""
    tokens = []
    i, n = 0, len(data)
    escapes = {ord("n"): 10, ord("r"): 13, ord("t"): 9,
               ord("b"): 8, ord("f"): 12}
    while i < n:
        ch = data[i]
        if ch == 0x25:  # % comment to end of line
            while i < n and data[i] not in (10, 13):
                i += 1
        elif ch == 0x28:  # ( literal string
            start = i
            i += 1
            depth = 1
            buf = bytearray()
            while i < n and depth:
                c_ = data[i]
                if c_ == 0x5c and i + 1 < n:  # backslash escape
                    nxt = data[i + 1]
                    if nxt in escapes:
                        buf.append(escapes[nxt])
                        i += 2
                    elif nxt in (0x28, 0x29, 0x5c):
                        buf.append(nxt)
                        i += 2
                    elif 0x30 <= nxt <= 0x37:  # octal, up to 3 digits
                        j = i + 1
                        val = 0
                        while j < n and j < i + 4 and 0x30 <= data[j] <= 0x37:
                            val = val * 8 + (data[j] - 0x30)
                            j += 1
                        buf.append(val & 0xff)
                        i = j
                    elif nxt in (10, 13):  # line continuation
                        i += 2
                        if nxt == 13 and i < n and data[i] == 10:
                            i += 1
                    else:
                        buf.append(nxt)
                        i += 2
                elif c_ == 0x28:
                    depth += 1
                    buf.append(c_)
                    i += 1
                elif c_ == 0x29:
                    depth -= 1
                    if depth:
                        buf.append(c_)
                    i += 1
                else:
                    buf.append(c_)
                    i += 1
            tokens.append((start, i, "lit", bytes(buf)))
        elif ch == 0x3c and data[i + 1:i + 2] != b"<":  # < hex string
            end = data.find(b">", i)
            if end == -1:
                break
            inner = re.sub(rb"\s", b"", data[i + 1:end])
            if re.fullmatch(rb"[0-9A-Fa-f]*", inner or b""):
                if len(inner) % 2:
                    inner += b"0"
                tokens.append((i, end + 1, "hex",
                               bytes.fromhex(inner.decode("ascii"))))
            i = end + 1
        else:
            i += 1
    return tokens


def _encode_literal(data):
    out = bytearray()
    for byte in data:
        if byte in (0x28, 0x29, 0x5c):
            out.append(0x5c)
            out.append(byte)
        elif 32 <= byte <= 126:
            out.append(byte)
        else:
            out += ("\\%03o" % byte).encode("ascii")
    return bytes(out)


def _encode_token(data):
    """Shortest string-token encoding (literal usually beats hex 2:1)."""
    lit = b"(" + _encode_literal(data) + b")"
    hexs = b"<" + data.hex().upper().encode("ascii") + b">"
    return lit if len(lit) <= len(hexs) else hexs


def _apply_edits(data, edits):
    for start, end, repl in sorted(edits, reverse=True):
        data = data[:start] + repl + data[end:]
    return data


def _replace_tokens(data, byte_pairs, skip):
    """Replace find->repl byte sequences inside string tokens.

    byte_pairs: [(pair_index, find_bytes, repl_bytes)]; skip: pair indexes
    already replaced in this stream via another encoding.
    Returns (new_data, {pair_index: count}).
    """
    counts = {}
    edits = []
    for start, end, kind, decoded in _string_tokens(data):
        new = decoded
        for idx, find_b, repl_b in byte_pairs:
            if idx in skip or not find_b:
                continue
            if find_b in new:
                counts[idx] = counts.get(idx, 0) + new.count(find_b)
                new = new.replace(find_b, repl_b)
        if new != decoded:
            enc = _encode_token(new)
            edits.append((start, end, enc))
    return _apply_edits(data, edits), counts


def _replace_tj_arrays(data, byte_pairs, skip):
    """Replace text split across TJ array pieces: [(Hel) 20 (lo)]TJ."""
    counts = {}
    edits = []
    i, n = 0, len(data)
    while i < n:
        if data[i] != 0x5b:  # [
            i += 1
            continue
        # find matching ] respecting string tokens
        depth = 0
        j = i
        token_ends = {t[0]: t[1] for t in _string_tokens(data[i:])}
        while j < n:
            if (j - i) in token_ends:
                j = i + token_ends[j - i]
                continue
            if data[j] == 0x5b:
                depth += 1
            elif data[j] == 0x5d:
                depth -= 1
                if depth == 0:
                    break
            j += 1
        if j >= n:
            break
        k = j + 1
        while k < n and data[k] in b" \t\r\n":
            k += 1
        if data[k:k + 2] != b"TJ":
            i = j + 1
            continue
        inner = data[i:j + 1]
        concat = b"".join(t[3] for t in _string_tokens(inner))
        new = concat
        for idx, find_b, repl_b in byte_pairs:
            if idx in skip or not find_b:
                continue
            if find_b in new:
                counts[idx] = counts.get(idx, 0) + new.count(find_b)
                new = new.replace(find_b, repl_b)
        if new != concat:
            edits.append((i, k + 2, b"[" + _encode_token(new) + b"]TJ"))
        i = k + 2
    return _apply_edits(data, edits), counts


def _tounicode_maps(doc):
    """Reverse ToUnicode maps: [{unicode_char: code_bytes}, ...] for subset fonts."""
    maps = []
    for xref in range(1, doc.xref_length()):
        try:
            if not doc.xref_is_stream(xref):
                continue
            if doc.xref_get_key(xref, "Type")[1] in (
                    "/FontFile", "/FontFile2", "/FontFile3"):
                continue
            if doc.xref_get_key(xref, "Subtype")[1] == "/Image":
                continue
            data = doc.xref_stream(xref)
        except Exception:
            continue
        if not data or b"beginbf" not in data:
            continue
        rev = {}
        for block in re.findall(rb"beginbfchar(.*?)endbfchar", data, re.S):
            for src, dst in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>",
                                       block):
                try:
                    text = bytes.fromhex(dst.decode()).decode("utf-16-be")
                except Exception:
                    continue
                if len(text) == 1 and text not in rev:
                    rev[text] = bytes.fromhex(src.decode())
        for block in re.findall(rb"beginbfrange(.*?)endbfrange", data, re.S):
            for line in block.splitlines():
                m = re.match(rb"\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>"
                             rb"\s*<([0-9A-Fa-f]+)>", line)
                if m:
                    a, b, c_ = (int(m.group(g), 16) for g in (1, 2, 3))
                    width = len(m.group(1)) // 2
                    for off in range(b - a + 1):
                        text = chr(c_ + off)
                        if text not in rev:
                            rev[text] = (a + off).to_bytes(width, "big")
                    continue
                m = re.match(rb"\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>"
                             rb"\s*\[(.*)\]", line)
                if m:
                    a = int(m.group(1), 16)
                    width = len(m.group(1)) // 2
                    for off, dst in enumerate(
                            re.findall(rb"<([0-9A-Fa-f]+)>", m.group(3))):
                        try:
                            text = bytes.fromhex(
                                dst.decode()).decode("utf-16-be")
                        except Exception:
                            continue
                        if len(text) == 1 and text not in rev:
                            rev[text] = (a + off).to_bytes(width, "big")
        if rev:
            maps.append(rev)
    return maps


def _minify_content(data):
    """Strip comments / collapse whitespace outside string tokens."""
    out = bytearray()
    i, n = 0, len(data)
    token_map = {t[0]: t for t in _string_tokens(data)}
    pending_space = False
    while i < n:
        if i in token_map:
            start, end, kind, decoded = token_map[i]
            if pending_space and out:
                out.append(0x20)
            pending_space = False
            out += data[start:end]
            i = end
            continue
        ch = data[i]
        if ch == 0x25:  # comment
            while i < n and data[i] not in (10, 13):
                i += 1
            pending_space = True
        elif ch in b" \t\r\n\x0c\x00":
            pending_space = True
            i += 1
        else:
            if pending_space and out:
                out.append(0x20)
            pending_space = False
            out.append(ch)
            i += 1
    return bytes(out)


def _fit_exact_length(decoded, target, flate):
    """Rebuild stream bytes at exactly `target` length, or None.

    Flate: recompress; pad with a stored deflate block whose data is a PDF
    comment, giving exact length control. Uncompressed: pad with comment.
    """
    if not flate:
        if len(decoded) > target:
            decoded = _minify_content(decoded)
        if len(decoded) > target:
            return None
        diff = target - len(decoded)
        if diff == 0:
            return decoded
        if diff < 3:
            return decoded + b"\n" * diff
        return decoded + b"\n%" + b"x" * (diff - 3) + b"\n"
    candidates = [decoded]
    comp = zlib.compress(decoded, 9)
    if len(comp) > target:
        candidates.append(_minify_content(decoded))
    for cand in candidates:
        for level in (9, 6):
            comp = zlib.compress(cand, level)
            if len(comp) == target:
                return comp
            if len(comp) > target:
                continue
            # stored-block comment padding: exact length
            co = zlib.compressobj(level, zlib.DEFLATED, -15)
            body = co.compress(cand) + co.flush(zlib.Z_SYNC_FLUSH)
            base = 2 + len(body) + 5 + 5 + 4
            pad = target - base
            if pad >= 0 and pad <= 65535:
                if pad == 0:
                    comment = b""
                elif pad < 3:
                    comment = b"\n" * pad
                else:
                    comment = b"\n%" + b"x" * (pad - 3) + b"\n"
                stored = (b"\x00" + pad.to_bytes(2, "little")
                          + (0xffff - pad).to_bytes(2, "little") + comment)
                out = (b"\x78\xda" + body + stored + b"\x01\x00\x00\xff\xff"
                       + (zlib.adler32(cand + comment) & 0xffffffff
                          ).to_bytes(4, "big"))
                if len(out) == target and zlib.decompress(out) == cand + comment:
                    return out
            # small gap: trailing whitespace / comment search
            for pad_byte in (b" ", b"\n"):
                for k in range(1, 65):
                    comp2 = zlib.compress(cand + pad_byte * k, level)
                    if len(comp2) == target:
                        return comp2
                    if len(comp2) > target + 2:
                        break
            for trial in range(20):
                for plen in range(0, 200):
                    body_b = bytearray(hashlib.shake_256(
                        b"pad%d" % trial).digest(plen))
                    for x in range(len(body_b)):
                        if body_b[x] in (10, 13):
                            body_b[x] = 11
                    comp2 = zlib.compress(
                        cand + b"\n%" + bytes(body_b) + b"\n", level)
                    if len(comp2) == target:
                        return comp2
                    if len(comp2) > target + 3:
                        break
    return None


def _stream_region(raw, xref, length):
    """Locate stream data bytes for object xref in the raw file.

    Returns (start, generation) of the latest occurrence whose data is
    followed by endstream, or None. Caller verifies the bytes decrypt /
    decompress to the expected stream, so a false match cannot pass.
    """
    best = None
    for m in re.finditer(rb"(?<!\d)" + str(xref).encode()
                         + rb"\s+(\d+)\s+obj\b", raw):
        seg_end = raw.find(b"endobj", m.end())
        s = re.search(rb"stream(\r\n|\n)", raw[m.end():seg_end
                                               if seg_end != -1 else None])
        if not s:
            continue
        start = m.end() + s.end()
        tail = raw[start + length:start + length + 24]
        if re.match(rb"\r?\n?endstream", tail):
            best = (start, int(m.group(1)))
    return best


def _inplace_edit(path, pairs, password):
    """Try xref-identical in-place edit. Returns (new_bytes, info) or (None, reason)."""
    raw = open(path, "rb").read()
    doc = pymupdf.open(path)
    try:
        was_encrypted = bool(doc.is_encrypted or doc.needs_pass)
        if doc.needs_pass and not doc.authenticate(password):
            return None, "password not accepted"
        enc = _enc_dict(doc) if was_encrypted else {}
        scheme = None
        file_key = None
        if was_encrypted:
            file_key, scheme_or_reason = _derive_file_key(enc, password)
            if scheme_or_reason == "Identity":
                scheme = "Identity"
            elif file_key is None:
                return None, f"encryption key derivation failed ({scheme_or_reason})"
            else:
                scheme = scheme_or_reason
        # encoding variants for each pair
        encodings = []
        latin = []
        utf16 = []
        for idx, (find, repl) in enumerate(pairs):
            try:
                latin.append((idx, find.encode("latin-1"),
                              repl.encode("latin-1")))
            except UnicodeEncodeError:
                pass
            utf16.append((idx, find.encode("utf-16-be"),
                          repl.encode("utf-16-be")))
        if latin:
            encodings.append(latin)
        encodings.append(utf16)
        for rev in _tounicode_maps(doc):
            variant = []
            for idx, (find, repl) in enumerate(pairs):
                if all(ch in rev for ch in find + repl):
                    variant.append((idx,
                                    b"".join(rev[ch] for ch in find),
                                    b"".join(rev[ch] for ch in repl)))
            if variant:
                encodings.append(variant)
        # scan streams
        edited = {}       # xref -> (new_decoded, orig_decoded, flate, raw_len)
        pair_counts = {idx: 0 for idx in range(len(pairs))}
        other_hits = []
        for xref in range(1, doc.xref_length()):
            try:
                if not doc.xref_is_stream(xref):
                    continue
                subtype = doc.xref_get_key(xref, "Subtype")[1]
                otype = doc.xref_get_key(xref, "Type")[1]
                if subtype in ("/Image",) or otype in (
                        "/FontFile", "/FontFile2", "/FontFile3"):
                    continue
                decoded = doc.xref_stream(xref)
            except Exception:
                continue
            if decoded is None:
                continue
            content_like = b"Tj" in decoded or b"TJ" in decoded
            if not content_like:
                # old text hiding in metadata / other streams blocks in-place
                for idx, (find, repl) in enumerate(pairs):
                    probes = [find.encode("utf-16-be")]
                    try:
                        probes.append(find.encode("latin-1"))
                    except UnicodeEncodeError:
                        pass
                    if any(p and p in decoded for p in probes):
                        other_hits.append((xref, find))
                continue
            new_data = decoded
            done_here = set()
            for variant in encodings:
                new_data, counts = _replace_tokens(new_data, variant, done_here)
                for idx, cnt in counts.items():
                    pair_counts[idx] += cnt
                    done_here.add(idx)
                new_data, counts = _replace_tj_arrays(
                    new_data, variant, done_here)
                for idx, cnt in counts.items():
                    pair_counts[idx] += cnt
                    done_here.add(idx)
            if new_data != decoded:
                filt = doc.xref_get_key(xref, "Filter")[1]
                if filt in (None, "null", ""):
                    filt = ""
                flate = "FlateDecode" in filt
                if filt and not flate:
                    return None, f"stream {xref} uses unsupported filter {filt}"
                if "DecodeParms" in str(doc.xref_object(xref)):
                    return None, f"stream {xref} uses DecodeParms"
                length = doc.xref_get_key(xref, "Length")[1]
                edited[xref] = (new_data, decoded, flate, int(length))
        missing = [pairs[idx][0] for idx, cnt in pair_counts.items() if not cnt]
        if missing:
            return None, ("text not found as plain bytes in content stream "
                          f"(subset-font encoding?): {missing}")
        if other_hits:
            return None, (f"old text also present in non-content stream "
                          f"{other_hits[0][0]} (metadata?)")
        # old text in raw bytes outside edited regions (Info dict, outlines)
        regions = []
        out = bytearray(raw)
        for xref, (new_data, orig_decoded, flate, raw_len) in edited.items():
            region = _stream_region(raw, xref, raw_len)
            if not region:
                return None, f"stream {xref} not located in file"
            start, gen = region
            orig_raw = raw[start:start + raw_len]
            # strong verification: region must decrypt to the known stream
            plain = _crypt_stream(orig_raw, scheme, file_key, xref, gen,
                                  encrypt=False)
            try:
                check = zlib.decompress(plain) if flate else plain
            except Exception:
                return None, f"stream {xref} verification failed"
            if check != orig_decoded:
                return None, f"stream {xref} verification failed"
            target = len(plain)  # compressed (or plain) length to rebuild
            fitted = _fit_exact_length(new_data, target, flate)
            if fitted is None:
                return None, ("new text does not fit the original stream "
                              "length (longer text, no compression slack)")
            iv = orig_raw[:16] if scheme in ("AESV2", "AESV3") else None
            new_raw = _crypt_stream(fitted, scheme, file_key, xref, gen,
                                    encrypt=True, iv=iv)
            if len(new_raw) != raw_len:
                return None, f"stream {xref} rebuilt length mismatch"
            out[start:start + raw_len] = new_raw
            regions.append((start, start + raw_len))
        # raw scan outside edited regions
        masked = bytearray(raw)
        for start, end in regions:
            masked[start:end] = b"\0" * (end - start)
        for find, repl in pairs:
            probes = [find.encode("utf-16-be"),
                      find.encode("utf-16-be").hex().upper().encode()]
            try:
                probes.append(find.encode("latin-1"))
                probes.append(find.encode("latin-1").hex().upper().encode())
            except UnicodeEncodeError:
                pass
            if any(p and p in bytes(masked) for p in probes):
                return None, ("old text also present outside content streams "
                              "(metadata/outline)")
        new_bytes = bytes(out)
        if len(new_bytes) != len(raw):
            return None, "file length changed"
        info = {"streams": len(edited), "counts": pair_counts,
                "scheme": scheme or "none", "regions": regions}
        return new_bytes, info
    finally:
        doc.close()


def t_edit_text():
    import shutil
    path = ask_input_file()
    work = path + ".edit-tmp.pdf"
    shutil.copyfile(path, work)
    doc = pymupdf.open(work)
    was_encrypted = bool(doc.needs_pass or doc.is_encrypted)
    entered_pw = ""
    if doc.needs_pass:
        print(c("  🔒 This PDF is password protected.", YELLOW, BOLD))
        for attempt in range(3):
            entered_pw = getpass.getpass("  Enter password: ")
            if doc.authenticate(entered_pw):
                print(c("  ✓ Password accepted.", GREEN))
                break
            print(c(f"  Wrong password ({attempt + 1}/3).", RED))
        else:
            doc.close()
            os.remove(work)
            raise ValueError("Wrong password — could not open the PDF.")
    before = {
        "encrypted": was_encrypted,
        "metadata": dict(doc.metadata or {}),
        "pages": doc.page_count,
        "enc": _encrypt_info(doc),
        "md5": _md5(path),
    }
    before_info = collect_perm_meta(
        path, entered_pw if was_encrypted else None)
    # 1) collect replace pairs (confirm against visible matches)
    pairs = []
    while True:
        find = ask("Text to find")
        if not find:
            break
        repl = ask("Replace with")
        matches = []
        for page in doc:
            for rect in page.search_for(find):
                matches.append(page.number + 1)
        if not matches:
            print(c(f"  No match found for '{find}'.", YELLOW))
        else:
            pages = sorted(set(matches))
            print(c(f"  Found {len(matches)} match(es) on page(s): "
                    + ", ".join(str(p) for p in pages), CYAN))
            if ask("Replace all? (y/n)", "y").lower().startswith("y"):
                pairs.append((find, repl))
        if not ask("Replace another text? (y/n)", "n").lower().startswith("y"):
            break
    if not pairs:
        print(c("Nothing replaced — no file saved.", YELLOW))
        doc.close()
        os.remove(work)
        return
    out = ask_output(path, "-edited")
    same = os.path.abspath(out) == os.path.abspath(path)
    if same:
        print(c("  ⚠ Output is the same as the input file — it will be "
                "overwritten.", YELLOW, BOLD))
        if not ask("Overwrite the original? (y/n)", "n").lower().startswith("y"):
            print(c("Cancelled — original kept, nothing saved.", YELLOW))
            doc.close()
            os.remove(work)
            return
    # 2) first choice: in-place edit — old text gone, xref byte-identical
    new_bytes, info_or_reason = _inplace_edit(path, pairs, entered_pw)
    if new_bytes is not None:
        with open(out, "wb") as fh:
            fh.write(new_bytes)
        doc.close()
        os.remove(work)
        total = sum(info_or_reason["counts"].values())
        print(c(f"Replaced {total} place(s) in total "
                f"({info_or_reason['streams']} stream(s), in-place).", GREEN))
        print(c("  ✓ Xref untouched: file size, object offsets, trailer, "
                "password, permissions and metadata are byte-identical; "
                "only the edited stream bytes (and MD5) changed.",
                GREEN, BOLD))
        after_info = collect_perm_meta(
            out, entered_pw if was_encrypted else None)
        print(c("\n  ── Full comparison: input (A) vs output (B) ──",
                MAGENTA, BOLD))
        print_full_compare(before_info, after_info, expected={
            "File name", "MD5", "SHA256", "Text characters"})
        _report_old_gone(out, pairs, entered_pw if was_encrypted else "")
        done(out)
        return
    print(c(f"  ⚠ In-place (xref-same) edit not possible: {info_or_reason}",
            YELLOW, BOLD))
    print(c("  Falling back to full save — old text removed, permissions/"
            "metadata kept, but xref will change.", YELLOW))
    # 3) fallback: redact + insert + full save (garbage-collected)
    font_cache = {}
    total_replaced = 0
    replaced_old = []
    for find, repl in pairs:
        matches = []
        for page in doc:
            for rect in page.search_for(find):
                matches.append((page, rect, _span_for_rect(page, rect)))
        by_page = {}
        for page, rect, span in matches:
            by_page.setdefault(page.number, []).append((rect, span))
        for pno, items in by_page.items():
            page = doc[pno]
            for rect, _ in items:
                page.add_redact_annot(rect, fill=False)
            try:
                page.apply_redactions(
                    images=getattr(pymupdf, "PDF_REDACT_IMAGE_NONE", 0),
                    graphics=getattr(pymupdf, "PDF_REDACT_LINE_ART_NONE", 0),
                    text=getattr(pymupdf, "PDF_REDACT_TEXT_REMOVE", 0))
            except TypeError:
                page.apply_redactions()
            for rect, span in items:
                size = span["size"] if span else max(6.0, rect.height * 0.8)
                color_int = span["color"] if span else 0
                color = ((color_int >> 16 & 255) / 255,
                         (color_int >> 8 & 255) / 255,
                         (color_int & 255) / 255)
                baseline = span["origin"][1] if span else rect.y1 - size * 0.2
                font_name = span["font"] if span else ""
                ref, font = _embedded_font(doc, page, font_name, repl,
                                           font_cache)
                used = f"embedded {font_name}" if ref else None
                if not ref:
                    code = _base14_code(font_name) or "helv"
                    ref, font = code, pymupdf.Font(code)
                    used = f"{code} (fallback for {font_name or 'unknown'})"
                width = font.text_length(repl, size) if repl else 0
                if width > rect.width * 1.02 and width > 0:
                    shrunk = max(4.0, size * rect.width / width)
                    print(c(f"  ⚠ Page {pno + 1}: new text is wider — "
                            f"font shrunk {size:.1f} → {shrunk:.1f} pt "
                            "to fit.", YELLOW))
                    size = shrunk
                if repl:
                    page.insert_text((rect.x0, baseline), repl,
                                     fontname=ref, fontsize=size,
                                     color=color)
                total_replaced += 1
                if find not in replaced_old:
                    replaced_old.append(find)
                print(c(f"  ✓ Page {pno + 1}: replaced, font {used}, "
                        f"{size:.1f} pt", GREEN))
    if not total_replaced:
        print(c("Nothing replaced — no file saved.", YELLOW))
        doc.close()
        os.remove(work)
        return
    doc.set_metadata(before["metadata"])
    kw = {"garbage": 4, "deflate": True, "clean": True}
    if before["encrypted"]:
        owner_pw = getpass.getpass(
            "  Owner password (empty = same as entered): ") or entered_pw
        v, r = before["enc"]["V"], before["enc"]["R"]
        kw["encryption"] = (
            pymupdf.PDF_ENCRYPT_AES_256 if (v or 0) >= 5 else
            pymupdf.PDF_ENCRYPT_AES_128 if (v or 0) >= 4 else
            pymupdf.PDF_ENCRYPT_RC4_128)
        kw["user_pw"] = entered_pw
        kw["owner_pw"] = owner_pw
        if before["enc"]["P"] is not None:
            kw["permissions"] = before["enc"]["P"]
    tmp = work + ".full.pdf"
    try:
        doc.save(tmp, **kw)
    except Exception:
        kw.pop("clean", None)  # retry without content-stream cleaning
        doc.save(tmp, **kw)
    doc.close()
    os.remove(work)
    os.replace(tmp, out)
    print(c(f"Replaced {total_replaced} place(s) in total.", GREEN))
    after_info = collect_perm_meta(
        out, entered_pw if was_encrypted else None)
    print(c("\n  ── Full comparison: input (A) vs output (B) ──",
            MAGENTA, BOLD))
    print_full_compare(before_info, after_info, expected={
        "File name", "Size", "MD5", "SHA256", "Xref objects",
        "Trailer ID", "Text characters", "Linearized"})
    _report_old_gone(out, pairs, entered_pw if was_encrypted else "")
    done(out)


def _report_old_gone(out, pairs, password):
    chk = pymupdf.open(out)
    if chk.needs_pass and password:
        chk.authenticate(password)
    extracted = "".join(p.get_text() for p in chk)
    decoded_all = b""
    for xref in range(1, chk.xref_length()):
        try:
            if chk.xref_is_stream(xref):
                decoded_all += chk.xref_stream(xref) or b""
        except Exception:
            pass
    chk.close()
    raw = open(out, "rb").read()
    old_gone = True
    for find, repl in pairs:
        if find == repl:
            continue
        if find in extracted and find not in repl:
            old_gone = False
        if find in repl:
            continue  # new text contains the old string; cannot distinguish
        for probe in (find.encode("utf-16-be"),):
            if probe in raw or probe in decoded_all:
                old_gone = False
        try:
            probe = find.encode("latin-1")
            if probe in raw or probe in decoded_all:
                old_gone = False
        except UnicodeEncodeError:
            pass
    print(c(f"  Old text removed: {'yes' if old_gone else 'NO ⚠'}",
            GREEN if old_gone else RED, BOLD))

META_KEYS = ("title", "author", "subject", "keywords", "creator",
             "producer", "creationDate", "modDate", "trapped")
PERM_SHORT = {
    "Printing": "Printing",
    "High-quality printing": "High-quality printing",
    "Copying text and images": "Copying",
    "Editing": "Editing",
    "Comments and annotations": "Comments/annotations",
    "Filling in forms": "Filling in forms",
    "Inserting, rotating or deleting pages": "Insert/rotate/delete pages",
    "Reading aloud (accessibility)": "Reading aloud",
}


def file_hashes(path):
    md5, sha = hashlib.md5(), hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 256), b""):
            md5.update(chunk)
            sha.update(chunk)
    return md5.hexdigest(), sha.hexdigest()


def page_ranges(pages):
    """[1,2,3,5,7,8] -> '1-3, 5, 7-8'"""
    if not pages:
        return ""
    parts, start, prev = [], pages[0], pages[0]
    for p in pages[1:]:
        if p == prev + 1:
            prev = p
            continue
        parts.append(str(start) if start == prev else f"{start}-{prev}")
        start = prev = p
    parts.append(str(start) if start == prev else f"{start}-{prev}")
    return ", ".join(parts)


def collect_content_structure(doc, path):
    """Text extraction test, image-only (scanned) pages, hashes, xref info."""
    total_chars = 0
    pages_with_text, image_only, blank = [], [], []
    sample = ""
    for i, page in enumerate(doc, 1):
        try:
            text = page.get_text() or ""
        except Exception:
            text = ""
        total_chars += len(text)
        if text.strip():
            pages_with_text.append(i)
            if not sample:
                for line in text.splitlines():
                    if line.strip():
                        sample = line.strip()
                        break
            continue
        try:
            has_image = bool(page.get_images(full=True))
        except Exception:
            has_image = False
        (image_only if has_image else blank).append(i)
    pages = doc.page_count
    if pages and len(pages_with_text) == pages:
        verdict = "Yes"
    elif pages_with_text:
        verdict = "Partial"
    else:
        verdict = "No"
    md5, sha = file_hashes(path)
    try:
        with open(path, "rb") as fh:
            linearized = b"/Linearized" in fh.read(4096)
    except Exception:
        linearized = False
    trailer_id = ""
    try:
        kind, val = doc.xref_get_key(-1, "ID")
        if kind not in ("null", "xref") and val and val != "null":
            ids = re.findall(r"<([0-9A-Fa-f]+)>", val)
            trailer_id = " / ".join(ids) if ids else val.strip("[]<> ")
    except Exception:
        pass
    try:
        embfile_count = doc.embfile_count()
    except Exception:
        embfile_count = 0
    try:
        xref_length = doc.xref_length()
    except Exception:
        xref_length = 0
    return {
        "md5": md5,
        "sha256": sha,
        "text_verdict": verdict,
        "text_chars": total_chars,
        "pages_with_text": pages_with_text,
        "image_only": image_only,
        "blank": blank,
        "sample": sample,
        "xref_length": xref_length,
        "linearized": linearized,
        "repaired": bool(getattr(doc, "is_repaired", False)),
        "trailer_id": trailer_id,
        "embfile_count": embfile_count,
    }


def collect_perm_meta(path, password=None):
    """Open a PDF (password check first) and gather permission/metadata info."""
    doc = pymupdf.open(path)
    was_encrypted = doc.is_encrypted
    needed_pass = doc.needs_pass
    doc = ensure_unlocked(doc, password)
    meta = doc.metadata or {}
    # True file permissions come from the /P value in the Encrypt dict;
    # doc.permissions reports "all allowed" after owner-password login.
    perm = doc.permissions
    if was_encrypted:
        try:
            kind, val = doc.xref_get_key(-1, "Encrypt/P")
            if kind == "int":
                perm = int(val)
        except Exception:
            pass
    info = {
        "path": path,
        "name": os.path.basename(path),
        "size": os.path.getsize(path),
        "pages": doc.page_count,
        "format": meta.get("format") or "",
        "encrypted": was_encrypted,
        "needed_pass": needed_pass,
        "encryption": meta.get("encryption") or "",
        "perm": perm,
        "meta": {k: (meta.get(k) or "") for k in META_KEYS},
        "content": collect_content_structure(doc, path),
    }
    doc.close()
    return info


def perm_allowed(info, const_name, value):
    return bool(info["perm"] & perm_bit(const_name, value))


def perm_state(allowed):
    if allowed:
        return c("✓ Allowed", GREEN, BOLD)
    return c("✗ Not allowed", RED, BOLD)


def encryption_state(info):
    if not info["encrypted"]:
        return "No"
    if info["needed_pass"]:
        return "Yes (password)"
    return "Yes (owner only)"


def perm_meta_single():
    path = ask_input_file()
    info = collect_perm_meta(path)

    print()
    print(c("  ── File ──", MAGENTA, BOLD))
    print(f"  Name: {info['name']}")
    print(f"  Path: {info['path']}")
    print(f"  Size: {human_size(info['size'])}")
    print(f"  Pages: {info['pages']}")
    if info["format"]:
        print(f"  PDF version: {info['format']}")

    print(c("\n  ── Encryption ──", MAGENTA, BOLD))
    if info["encrypted"]:
        print(f"  Encrypted: {c('yes', YELLOW, BOLD)}")
        print(f"  Password needed to open: {'yes' if info['needed_pass'] else 'no (owner password only)'}")
        print(f"  Authenticated: {c('yes', GREEN)}")
        if info["encryption"]:
            print(f"  Algorithm: {info['encryption']}")
    else:
        print(f"  Encrypted: {c('no', GREEN)}")
        print("  Password needed to open: no")

    print(c("\n  ── Permissions ──", MAGENTA, BOLD))
    for label, const_name, value, _ in PERMISSION_OPTIONS:
        allowed = perm_allowed(info, const_name, value)
        mark = c("✓", GREEN) if allowed else c("✗", RED)
        print(f"  {mark} {label}: {perm_state(allowed)}")

    print(c("\n  ── Metadata ──", MAGENTA, BOLD))
    for k in META_KEYS:
        v = info["meta"][k]
        print(f"  {k}: {v if v else c('(empty)', DIM)}")

    cs = info["content"]
    print(c("\n  ── Content & structure ──", MAGENTA, BOLD))
    print(f"  MD5: {cs['md5']}")
    print(f"  SHA256: {cs['sha256']}")
    vcolor = GREEN if cs["text_verdict"] == "Yes" else (
        YELLOW if cs["text_verdict"] == "Partial" else RED)
    print(f"  Text extractable: {c(cs['text_verdict'], vcolor, BOLD)}")
    print(f"  Extractable characters: {cs['text_chars']:,}")
    print(f"  Pages with text: {len(cs['pages_with_text'])}/{info['pages']}")
    if cs["sample"]:
        print(f"  First text line: {_short(cs['sample'], 60)}")
    img = cs["image_only"]
    print(f"  Image-only (scanned) pages: {len(img)}/{info['pages']}"
          + (f"  (pages {page_ranges(img)})" if img else ""))
    if cs["blank"]:
        print(f"  Blank pages: {len(cs['blank'])}  (pages {page_ranges(cs['blank'])})")
    print(f"  Xref objects: {cs['xref_length']:,}")
    print(f"  Linearized (fast web view): {'yes' if cs['linearized'] else 'no'}")
    print(f"  Repaired/damaged: "
          f"{c('yes', YELLOW, BOLD) if cs['repaired'] else 'no'}")
    print(f"  Embedded files/attachments: {cs['embfile_count']}")
    if cs["trailer_id"]:
        print(f"  Trailer ID: {_short(cs['trailer_id'], 60)}")


def _vis_len(s):
    return len(re.sub(r"\033\[[0-9;]*m", "", s))


def _pad(s, width):
    return s + " " * max(1, width - _vis_len(s))


def _short(v, width):
    v = v if v else "(empty)"
    return v if len(v) <= width else v[:width - 1] + "…"


def print_full_compare(a, b, expected=()):
    """A-Z comparison table: every field SAME or CHANGED. Returns counts."""
    expected = set(expected)
    rows = []  # (section, label, va, vb)
    rows += [
        ("File", "File name", a["name"], b["name"]),
        ("File", "Size", human_size(a["size"]), human_size(b["size"])),
        ("File", "Pages", str(a["pages"]), str(b["pages"])),
        ("File", "PDF version", a["format"] or "(unknown)",
         b["format"] or "(unknown)"),
        ("Encryption", "Encrypted", encryption_state(a), encryption_state(b)),
        ("Encryption", "Algorithm", a["encryption"] or "(none)",
         b["encryption"] or "(none)"),
    ]
    for label, const_name, value, _ in PERMISSION_OPTIONS:
        rows.append(("Permissions", PERM_SHORT.get(label, label),
                     "Allowed" if perm_allowed(a, const_name, value)
                     else "Not allowed",
                     "Allowed" if perm_allowed(b, const_name, value)
                     else "Not allowed"))
    for k in META_KEYS:
        rows.append(("Metadata", k, a["meta"][k] or "(empty)",
                     b["meta"][k] or "(empty)"))
    ca, cb = a["content"], b["content"]
    rows += [
        ("Content & structure", "MD5", ca["md5"], cb["md5"]),
        ("Content & structure", "SHA256", ca["sha256"], cb["sha256"]),
        ("Content & structure", "Text extractable", ca["text_verdict"],
         cb["text_verdict"]),
        ("Content & structure", "Text characters",
         f"{ca['text_chars']:,}", f"{cb['text_chars']:,}"),
        ("Content & structure", "Pages with text",
         f"{len(ca['pages_with_text'])}/{a['pages']}",
         f"{len(cb['pages_with_text'])}/{b['pages']}"),
        ("Content & structure", "Image-only pages",
         f"{len(ca['image_only'])}/{a['pages']}",
         f"{len(cb['image_only'])}/{b['pages']}"),
        ("Content & structure", "Blank pages", str(len(ca["blank"])),
         str(len(cb["blank"]))),
        ("Content & structure", "Xref objects", f"{ca['xref_length']:,}",
         f"{cb['xref_length']:,}"),
        ("Content & structure", "Linearized",
         "yes" if ca["linearized"] else "no",
         "yes" if cb["linearized"] else "no"),
        ("Content & structure", "Repaired/damaged",
         "yes" if ca["repaired"] else "no",
         "yes" if cb["repaired"] else "no"),
        ("Content & structure", "Embedded files", str(ca["embfile_count"]),
         str(cb["embfile_count"])),
        ("Content & structure", "Trailer ID",
         ca["trailer_id"] or "(none)", cb["trailer_id"] or "(none)"),
    ]
    same = changed = exp_changed = 0
    section = None
    print("  " + _pad("", 26) + _pad(c("Before (A)", CYAN, BOLD), 24)
          + _pad(c("After (B)", CYAN, BOLD), 24) + c("Result", CYAN, BOLD))
    for sec, label, va, vb in rows:
        if sec != section:
            section = sec
            print(c(f"\n  ── {sec} ──", MAGENTA, BOLD))
        if va == vb:
            same += 1
            mark = c("SAME", GREEN, BOLD)
        else:
            changed += 1
            if label in expected:
                exp_changed += 1
                mark = c("CHANGED (expected)", YELLOW, BOLD)
            else:
                mark = c("CHANGED", RED, BOLD)
        print("  " + _pad(label, 26) + _pad(_short(va, 23), 24)
              + _pad(_short(vb, 23), 24) + mark)
    print()
    print(c(f"  Summary: {same} same, {changed} changed "
            f"({exp_changed} expected, {changed - exp_changed} unexpected) "
            f"out of {same + changed} fields.",
            GREEN if changed == exp_changed else YELLOW, BOLD))
    return same, changed, exp_changed


def perm_meta_compare():
    print(c("  PDF A", CYAN, BOLD))
    a = collect_perm_meta(ask_input_file("PDF A path"))
    print(c("\n  PDF B", CYAN, BOLD))
    b = collect_perm_meta(ask_input_file("PDF B path"))
    print()
    print(c("  ── Compare (A-Z) ──", MAGENTA, BOLD))
    print_full_compare(a, b)
    if a["content"]["md5"] == b["content"]["md5"]:
        print(c("  Files are byte-identical (same MD5).", GREEN, BOLD))


def t_perm_meta_checker():
    while True:
        clear()
        banner()
        print(c("\n  ▶ Permission & metadata checker", WHITE, BOLD))
        print(c("  " + "─" * 56, TEAL))
        print(f"    {c('1', CYAN, BOLD)}. Check one PDF")
        print(f"    {c('2', CYAN, BOLD)}. Compare two PDFs")
        print(f"    {c('0', RED, BOLD)}. Back")
        choice = ask("\nSelect a number")
        if choice in ("0", "q", "back"):
            return
        if choice not in ("1", "2"):
            print(c("Invalid number, try again.", RED))
            ask("Press Enter to continue")
            continue
        clear()
        banner()
        title = "Check one PDF" if choice == "1" else "Compare two PDFs"
        print(c(f"\n  ▶ {title}", WHITE, BOLD))
        print(c("  " + "─" * 56, TEAL))
        try:
            if choice == "1":
                perm_meta_single()
            else:
                perm_meta_compare()
        except (ValueError, RuntimeError) as e:
            print(c(f"Error: {e}", RED))
        print()
        ask("Press Enter to continue")


def t_security_test():
    print("Check whether your PDF password is weak (common password list).")
    path = ask_input_file()
    doc = pymupdf.open(path)
    if not doc.needs_pass:
        print(c("This PDF has no password — anyone can open it.", YELLOW))
        doc.close(); return
    candidates = list(COMMON_PASSWORDS)
    extra = clean_path(ask("Your wordlist file (empty = built-in list only)", ""))
    if extra and os.path.isfile(extra):
        with open(extra, encoding="utf-8", errors="ignore") as fh:
            candidates += [ln.strip() for ln in fh if ln.strip()]
    found = None
    for i, pw in enumerate(candidates, 1):
        if doc.authenticate(pw):
            found = pw
            break
        if i % 100 == 0:
            print(f"  {i} tried...")
    doc.close()
    if found is not None:
        print(c(f"⚠ Weak password found: '{found}' — set a strong password now.", RED))
    else:
        print(c(f"✓ None of the {len(candidates)} common passwords matched.", GREEN))


SECTIONS = [
    ("ORGANIZE", [
        ("Info & security audit", t_info),
        ("Merge PDFs", t_merge),
        ("Split PDF", t_split),
        ("Extract pages", t_extract_pages),
        ("Delete pages", t_delete_pages),
        ("Rotate pages", t_rotate),
        ("Compress PDF", t_compress),
    ]),
    ("CONVERT", [
        ("PDF to images", t_pdf_to_images),
        ("Images to PDF", t_images_to_pdf),
        ("Extract text", t_extract_text),
        ("Extract images", t_extract_images),
    ]),
    ("SECURITY", [
        ("Add password", t_protect),
        ("Remove password", t_unlock),
        ("Change permissions", t_permissions),
        ("Metadata", t_metadata),
        ("Security test", t_security_test),
        ("Permission & metadata checker", t_perm_meta_checker),
    ]),
    ("EDIT", [
        ("Edit text (search & replace)", t_edit_text),
        ("Watermark", t_watermark),
        ("Page numbers", t_page_numbers),
        ("Page size A4/Letter", t_resize),
        ("Repair PDF", t_repair),
        ("Redact text", t_redact),
    ]),
]

TOOLS = [tool for _, tools in SECTIONS for tool in tools]


def menu():
    while True:
        clear()
        banner()
        n = 0
        for section, tools in SECTIONS:
            print(c(f"  {section}", MAGENTA, BOLD))
            cells = []
            for label, _ in tools:
                n += 1
                cells.append(f"{c(f'{n:2}', CYAN, BOLD)}. {label}")
            for i in range(0, len(cells), 2):
                left = cells[i]
                # pad by visible length (strip ANSI)
                vis = len(re.sub(r"\033\[[0-9;]*m", "", left))
                row = "    " + left + " " * max(1, 30 - vis)
                if i + 1 < len(cells):
                    row += cells[i + 1]
                print(row.rstrip())
        print(f"    {c(' 0', RED, BOLD)}. Exit")
        choice = ask("\nSelect a number")
        if choice in ("0", "q", "exit"):
            clear()
            print(c("Goodbye!", GREEN, BOLD))
            return
        try:
            idx = int(choice)
            if not 1 <= idx <= len(TOOLS):
                raise ValueError
        except ValueError:
            print(c("Invalid number, try again.", RED))
            ask("Press Enter to continue")
            continue
        label, fn = TOOLS[idx - 1]
        clear()
        banner()
        print(c(f"\n  ▶ {label}", WHITE, BOLD))
        print(c("  " + "─" * 56, TEAL))
        try:
            fn()
        except (ValueError, RuntimeError) as e:
            print(c(f"Error: {e}", RED))
        except Exception as e:
            print(c(f"Something went wrong: {e}", RED))
        print()
        ask("Press Enter to return to the menu")


def cli(argv):
    """Simple non-interactive use: termux-pdf merge a.pdf b.pdf -o out.pdf"""
    cmd, args = argv[0], argv[1:]
    out = None
    if "-o" in args:
        i = args.index("-o")
        out = args[i + 1]
        args = args[:i] + args[i + 2:]
    if cmd == "merge" and len(args) >= 2:
        doc = pymupdf.open()
        for f in args:
            src = open_pdf(clean_path(f))
            doc.insert_pdf(src)
            src.close()
        out = out or default_output(clean_path(args[0]))
        save(doc, out)
        doc.close()
        done(out)
    elif cmd == "info" and args:
        doc = open_pdf(clean_path(args[0]))
        print(f"Pages: {doc.page_count}, encrypted: {doc.needs_pass}, "
              f"metadata: {doc.metadata}")
        doc.close()
    elif cmd == "text" and args:
        doc = open_pdf(clean_path(args[0]))
        out = ensure_parent(out or default_output(args[0], "", ".txt"))
        with open(out, "w", encoding="utf-8") as fh:
            for page in doc:
                fh.write(page.get_text() + "\n")
        doc.close()
        done(out)
    else:
        print(__doc__ or "")
        print("Usage:")
        print("  termux-pdf                      open the menu")
        print("  termux-pdf merge a.pdf b.pdf -o out.pdf")
        print("  termux-pdf info file.pdf")
        print("  termux-pdf text file.pdf -o out.txt")


# ---------- auto-update ----------
UPDATE_URL = os.environ.get(
    "TERMUX_PDF_UPDATE_URL",
    "https://api.github.com/repos/emonbudc/termux-pdf/contents/termux-pdf.py?ref=main",
)

def _version_tuple(v):
    try:
        return tuple(int(x) for x in v.split("."))
    except ValueError:
        return (0,)

def auto_update():
    """Check GitHub for a newer termux-pdf; if found, replace self and relaunch."""
    if os.environ.get("TERMUX_PDF_NO_UPDATE") or os.environ.get("TERMUX_PDF_UPDATED"):
        return
    try:
        import re
        import urllib.request
        import time
        sep = "&" if "?" in UPDATE_URL else "?"
        url = f"{UPDATE_URL}{sep}t={int(time.time())}"  # bypass raw CDN cache (5 min)
        req = urllib.request.Request(url, headers={
            "User-Agent": "termux-pdf",
            "Accept": "application/vnd.github.raw",
            "Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            new_code = resp.read().decode("utf-8")
    except Exception:
        return  # offline / unreachable: run current version silently
    m = re.search(r'^VERSION = "([0-9.]+)"', new_code, re.M)
    if not m or _version_tuple(m.group(1)) <= _version_tuple(VERSION):
        return
    if "def menu(" not in new_code or "termux-pdf" not in new_code:
        return  # sanity: not our script
    try:
        compile(new_code, "termux-pdf.py", "exec")  # must be valid Python
        me = os.path.realpath(__file__)
        tmp = me + ".new"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(new_code)
        os.chmod(tmp, 0o755)
        os.replace(tmp, me)
    except Exception:
        return
    print(c(f"Updated termux-pdf v{VERSION} -> v{m.group(1)}, relaunching...", GREEN, BOLD), flush=True)
    os.environ["TERMUX_PDF_UPDATED"] = "1"
    os.execv(sys.executable, [sys.executable, me] + sys.argv[1:])


if __name__ == "__main__":
    auto_update()
    if len(sys.argv) > 1:
        try:
            cli(sys.argv[1:])
        except Exception as e:
            print(c(f"Error: {e}", RED))
            sys.exit(1)
    else:
        menu()
