#!/usr/bin/env python3
# termux-pdf — all-in-one PDF tools for Termux (powered by PyMuPDF)
# License: AGPL-3.0 (matching PyMuPDF)
import os
import sys
import getpass

try:
    import pymupdf
except ImportError:
    try:
        import fitz as pymupdf
    except ImportError:
        print("PyMuPDF is not installed. Run install.sh first.")
        sys.exit(1)

VERSION = "1.2.0"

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
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.flush()

BANNER = r"""
  ████████╗███████╗██████╗ ███╗   ███╗██╗   ██╗██╗  ██╗
  ╚══██╔══╝██╔════╝██╔══██╗████╗ ████║██║   ██║╚██╗██╔╝
     ██║   █████╗  ██████╔╝██╔████╔██║██║   ██║ ╚███╔╝
     ██║   ██╔══╝  ██╔══██╗██║╚██╔╝██║██║   ██║ ██╔██╗
     ██║   ███████╗██║  ██║██║ ╚═╝ ██║╚██████╔╝██╔╝ ██╗
     ╚═╝   ╚══════╝╚═╝  ╚═╝╚═╝     ╚═╝ ╚═════╝ ╚═╝  ╚═╝
        ██████╗ ██████╗ ███████╗
        ██╔══██╗██╔══██╗██╔════╝
        ██████╔╝██║  ██║█████╗
        ██╔═══╝ ██║  ██║██╔══╝
        ██║     ██████╔╝██║
        ╚═╝     ╚═════╝ ╚═╝
"""

def banner():
    print(c(BANNER, CYAN, BOLD))
    line = "─" * 58
    print(c(line, TEAL))
    print(c(f"  Termux PDF v{VERSION}", WHITE, BOLD) + c("  •  All-in-one PDF toolkit for Termux", DIM))
    print(c("  Tools : 21  (organize, convert, security, edit)", DIM))
    print(c("  Engine: PyMuPDF (MuPDF)  •  PDF only, no OCR", DIM))
    print(c("  Author: Md Abdullah Al Emon (Repdoc)", DIM))
    print(c("  Repo  : github.com/emonbudc/termux-pdf", DIM))
    print(c("  License: AGPL-3.0", DIM))
    print(c(line, TEAL))

COMMON_PASSWORDS = [
    "1234", "12345", "123456", "12345678", "123456789", "1111", "0000",
    "password", "admin", "test", "pdf", "123123", "654321", "qwerty",
    "abc123", "letmein", "welcome", "bangladesh", "dhaka", "emon",
    "2024", "2025", "2026", "112233", "123321", "password123",
]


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


def default_output(inp, suffix, ext=None):
    folder = os.path.dirname(os.path.abspath(inp))
    base = os.path.splitext(os.path.basename(inp))[0]
    e = ext or os.path.splitext(inp)[1] or ".pdf"
    return os.path.join(folder, f"{base}{suffix}{e}")


def ask_output(inp, suffix, ext=None):
    d = default_output(inp, suffix, ext)
    return clean_path(ask("Output file path", d))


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


def open_pdf(path, password=None):
    doc = pymupdf.open(path)
    if doc.needs_pass:
        pw = password
        if pw is None:
            pw = getpass.getpass("  This PDF is password protected, enter password: ")
        if not doc.authenticate(pw):
            doc.close()
            raise ValueError("Wrong password — could not open the PDF.")
    return doc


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
    doc.save(out, **kw)


# ---------- tools ----------
def t_info():
    path = ask_input_file()
    doc = pymupdf.open(path)
    print(f"\nFile: {path}")
    print(f"Size: {human_size(os.path.getsize(path))}")
    print(f"Pages: {doc.page_count}")
    print(f"Encrypted: {'yes' if doc.needs_pass else 'no'}")
    if doc.needs_pass:
        pw = getpass.getpass("  Enter password for details (Enter = skip): ")
        if pw and not doc.authenticate(pw):
            print(c("  Wrong password, metadata cannot be shown.", RED))
            doc.close()
            return
        elif not pw:
            doc.close()
            return
    perm = doc.permissions
    def yn(flag):
        return "yes" if perm & flag else "no"
    print(f"Print allowed: {yn(pymupdf.PDF_PERM_PRINT)}")
    print(f"Copy allowed: {yn(pymupdf.PDF_PERM_COPY)}")
    print(f"Edit allowed: {yn(pymupdf.PDF_PERM_MODIFY)}")
    print(f"Annotate allowed: {yn(pymupdf.PDF_PERM_ANNOTATE)}")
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
        folder = clean_path(ask("Output folder",
                                 os.path.join(os.path.dirname(os.path.abspath(path)),
                                              os.path.splitext(os.path.basename(path))[0] + "-split")))
        os.makedirs(folder, exist_ok=True)
        base = os.path.splitext(os.path.basename(path))[0]
        for i in range(doc.page_count):
            new = pymupdf.open()
            new.insert_pdf(doc, from_page=i, to_page=i)
            save(new, os.path.join(folder, f"{base}-page{i+1}.pdf"))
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
    folder = clean_path(ask("Output folder",
                             os.path.join(os.path.dirname(os.path.abspath(path)),
                                          os.path.splitext(os.path.basename(path))[0] + "-images")))
    os.makedirs(folder, exist_ok=True)
    base = os.path.splitext(os.path.basename(path))[0]
    for i, page in enumerate(doc):
        pix = page.get_pixmap(dpi=dpi)
        if fmt in ("jpg", "jpeg"):
            pix.save(os.path.join(folder, f"{base}-page{i+1}.jpg"))
        else:
            pix.save(os.path.join(folder, f"{base}-page{i+1}.png"))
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
    out = clean_path(ask("Output PDF path", default_output(files[0], "", ".pdf")))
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
    folder = clean_path(ask("Output folder",
                             os.path.join(os.path.dirname(os.path.abspath(path)),
                                          os.path.splitext(os.path.basename(path))[0] + "-embedded")))
    os.makedirs(folder, exist_ok=True)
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
            name = os.path.join(folder, f"image-{xref}.{base['ext']}")
            with open(name, "wb") as fh:
                fh.write(base["image"])
            count += 1
    print(c(f"✓ {count} images extracted: {folder}", GREEN))
    doc.close()


def ask_permissions():
    perm = 0
    if ask("Allow printing? (y/n)", "y").lower().startswith("y"):
        perm |= pymupdf.PDF_PERM_PRINT
    if ask("Allow copying? (y/n)", "n").lower().startswith("y"):
        perm |= pymupdf.PDF_PERM_COPY
    if ask("Allow editing? (y/n)", "n").lower().startswith("y"):
        perm |= pymupdf.PDF_PERM_MODIFY
    if ask("Allow comments/annotations? (y/n)", "n").lower().startswith("y"):
        perm |= pymupdf.PDF_PERM_ANNOTATE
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
        ("PDF info & security audit", t_info),
        ("Merge PDFs", t_merge),
        ("Split PDF", t_split),
        ("Extract pages", t_extract_pages),
        ("Delete pages", t_delete_pages),
        ("Rotate pages", t_rotate),
        ("Compress PDF", t_compress),
    ]),
    ("CONVERT", [
        ("PDF to images (PNG/JPG)", t_pdf_to_images),
        ("Images to PDF", t_images_to_pdf),
        ("Extract text (.txt)", t_extract_text),
        ("Extract embedded images", t_extract_images),
    ]),
    ("SECURITY", [
        ("Add password (AES-256)", t_protect),
        ("Remove password (known password)", t_unlock),
        ("Change permissions (print/copy/edit)", t_permissions),
        ("Metadata view / edit / erase", t_metadata),
        ("Security test (weak password check)", t_security_test),
    ]),
    ("EDIT", [
        ("Add watermark text", t_watermark),
        ("Add page numbers", t_page_numbers),
        ("Change page size (A4/Letter)", t_resize),
        ("Repair (clean copy)", t_repair),
        ("Redact text permanently", t_redact),
    ]),
]

TOOLS = [tool for _, tools in SECTIONS for tool in tools]


def menu():
    while True:
        clear()
        banner()
        n = 0
        for section, tools in SECTIONS:
            print(c(f"\n  {section}", MAGENTA, BOLD))
            for label, _ in tools:
                n += 1
                print(f"    {c(f'{n:2}', CYAN, BOLD)}. {label}")
        print(f"\n    {c(' 0', RED, BOLD)}. Exit")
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
        out = out or "merged.pdf"
        save(doc, out)
        doc.close()
        done(out)
    elif cmd == "info" and args:
        doc = pymupdf.open(clean_path(args[0]))
        print(f"Pages: {doc.page_count}, encrypted: {doc.needs_pass}, "
              f"metadata: {doc.metadata}")
        doc.close()
    elif cmd == "text" and args:
        doc = open_pdf(clean_path(args[0]))
        out = out or default_output(args[0], "", ".txt")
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
    "https://raw.githubusercontent.com/emonbudc/termux-pdf/main/termux-pdf.py",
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
        req = urllib.request.Request(UPDATE_URL, headers={"User-Agent": "termux-pdf"})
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
