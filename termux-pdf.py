#!/usr/bin/env python3
# termux-pdf — Termux-এর জন্য all-in-one PDF টুলস (PyMuPDF ভিত্তিক)
# License: AGPL-3.0 (PyMuPDF-এর লাইসেন্সের সঙ্গে মিলিয়ে)
import os
import sys
import getpass

try:
    import pymupdf
except ImportError:
    try:
        import fitz as pymupdf
    except ImportError:
        print("PyMuPDF ইনস্টল নেই। আগে install.sh চালান।")
        sys.exit(1)

VERSION = "1.0.0"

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
        v = input(f"{prompt}{suffix}: ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        raise SystemExit(0)
    return v if v else default


def ask_input_file(prompt="Input PDF ফাইলের পথ"):
    while True:
        p = clean_path(ask(prompt + " (যেমন ~/storage/downloads/file.pdf)"))
        if not p:
            print("  পথ খালি রাখা যাবে না।")
            continue
        if os.path.isfile(p):
            return p
        print(f"  ফাইল পাওয়া যায়নি: {p}")


def default_output(inp, suffix, ext=None):
    folder = os.path.dirname(os.path.abspath(inp))
    base = os.path.splitext(os.path.basename(inp))[0]
    e = ext or os.path.splitext(inp)[1] or ".pdf"
    return os.path.join(folder, f"{base}{suffix}{e}")


def ask_output(inp, suffix, ext=None):
    d = default_output(inp, suffix, ext)
    return clean_path(ask("Output ফাইলের পথ", d))


def human_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def done(out):
    if os.path.isfile(out):
        print(f"✓ সম্পন্ন: {out} ({human_size(os.path.getsize(out))})")
    else:
        print(f"✓ সম্পন্ন: {out}")


def open_pdf(path, password=None):
    doc = pymupdf.open(path)
    if doc.needs_pass:
        pw = password
        if pw is None:
            pw = getpass.getpass("  এই PDF-এ password আছে, password দিন: ")
        if not doc.authenticate(pw):
            doc.close()
            raise ValueError("ভুল password — PDF খোলা যায়নি।")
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
        raise ValueError("কোনো বৈধ পেজ নম্বর পাওয়া যায়নি।")
    return out


def save(doc, out, **kw):
    kw.setdefault("garbage", 3)
    kw.setdefault("deflate", True)
    doc.save(out, **kw)


# ---------- tools ----------
def t_info():
    path = ask_input_file()
    doc = pymupdf.open(path)
    print(f"\nফাইল: {path}")
    print(f"Size: {human_size(os.path.getsize(path))}")
    print(f"পেজ: {doc.page_count}")
    print(f"Encrypted (password আছে): {'হ্যাঁ' if doc.needs_pass else 'না'}")
    if doc.needs_pass:
        pw = getpass.getpass("  বিস্তারিত দেখতে password দিন (Enter = বাদ): ")
        if pw and not doc.authenticate(pw):
            print("  ভুল password, metadata দেখানো যাচ্ছে না।")
            doc.close()
            return
        elif not pw:
            doc.close()
            return
    perm = doc.permissions
    def yn(flag):
        return "হ্যাঁ" if perm & flag else "না"
    print(f"Print করা যাবে: {yn(pymupdf.PDF_PERM_PRINT)}")
    print(f"Copy করা যাবে: {yn(pymupdf.PDF_PERM_COPY)}")
    print(f"Edit করা যাবে: {yn(pymupdf.PDF_PERM_MODIFY)}")
    print(f"Annotate করা যাবে: {yn(pymupdf.PDF_PERM_ANNOTATE)}")
    meta = doc.metadata or {}
    print("Metadata:")
    for k in ("title", "author", "subject", "keywords", "creator", "producer",
              "creationDate", "modDate"):
        if meta.get(k):
            print(f"  {k}: {meta[k]}")
    try:
        n = doc.embfile_count()
        print(f"Embedded ফাইল: {n}")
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
    # JavaScript: নাম-ভিত্তিক JS dictionary আছে কিনা
    try:
        xref = doc.pdf_catalog()
        kind, val = doc.xref_get_key(xref, "Names/JavaScript")
        print(f"JavaScript: {'আছে ⚠' if kind not in ('null',) else 'নেই'}")
    except Exception:
        print("JavaScript: যাচাই করা যায়নি")
    doc.close()


def t_merge():
    print("এক এক করে PDF-এর পথ দিন, শেষ হলে খালি Enter।")
    files = []
    while True:
        p = clean_path(ask(f"  ফাইল {len(files)+1}"))
        if not p:
            break
        if os.path.isfile(p):
            files.append(p)
        else:
            print(f"  ফাইল পাওয়া যায়নি: {p}")
    if len(files) < 2:
        print("কমপক্ষে ২টা ফাইল লাগবে।")
        return
    out = ask_output(files[0], "-merged")
    doc = pymupdf.open()
    for f in files:
        src = open_pdf(f)
        doc.insert_pdf(src)
        src.close()
    save(doc, out)
    print(f"মোট পেজ: {doc.page_count}")
    doc.close()
    done(out)


def t_split():
    path = ask_input_file()
    doc = open_pdf(path)
    mode = ask("1 = প্রতি পেজ আলাদা ফাইল, 2 = page range এক ফাইলে", "1")
    if mode == "2":
        spec = ask(f"কোন পেজগুলো (মোট {doc.page_count}, যেমন 1-3,5)")
        pages = parse_pages(spec, doc.page_count)
        out = ask_output(path, "-pages")
        new = pymupdf.open()
        for i in pages:
            new.insert_pdf(doc, from_page=i, to_page=i)
        save(new, out)
        new.close()
        done(out)
    else:
        folder = clean_path(ask("Output ফোল্ডার",
                                 os.path.join(os.path.dirname(os.path.abspath(path)),
                                              os.path.splitext(os.path.basename(path))[0] + "-split")))
        os.makedirs(folder, exist_ok=True)
        base = os.path.splitext(os.path.basename(path))[0]
        for i in range(doc.page_count):
            new = pymupdf.open()
            new.insert_pdf(doc, from_page=i, to_page=i)
            save(new, os.path.join(folder, f"{base}-page{i+1}.pdf"))
            new.close()
        print(f"✓ {doc.page_count}টা ফাইল তৈরি: {folder}")
    doc.close()


def t_extract_pages():
    path = ask_input_file()
    doc = open_pdf(path)
    spec = ask(f"কোন পেজগুলো রাখবেন (মোট {doc.page_count}, যেমন 1-3,5)")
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
    spec = ask(f"কোন পেজগুলো মুছবেন (মোট {doc.page_count}, যেমন 2,4-6)")
    pages = parse_pages(spec, doc.page_count)
    if len(pages) >= doc.page_count:
        print("সব পেজ মোছা যাবে না।")
        doc.close(); return
    out = ask_output(path, "-deleted")
    doc.delete_pages(pages)
    save(doc, out)
    doc.close()
    done(out)


def t_rotate():
    path = ask_input_file()
    doc = open_pdf(path)
    spec = ask(f"কোন পেজ (মোট {doc.page_count}, খালি = সব)", "")
    angle = int(ask("কত ডিগ্রি ঘোরাবেন (90/180/270)", "90"))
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
    level = ask("1 = হালকা (শুধু clean), 2 = বেশি (ছবি ছোট করা)", "2")
    out = ask_output(path, "-compressed")
    if level == "2":
        try:
            doc.rewrite_images(dpi_threshold=150, dpi_target=110, quality=72)
        except Exception as e:
            print(f"  ছবি ছোট করা যায়নি ({e}), শুধু clean save হচ্ছে।")
    save(doc, out, garbage=4, deflate=True, deflate_images=True, deflate_fonts=True)
    doc.close()
    before, after = os.path.getsize(path), os.path.getsize(out)
    print(f"আগে {human_size(before)} → পরে {human_size(after)}"
          + (f" ({100 - after*100//max(before,1)}% কম)" if after < before else " (কমেনি)"))
    done(out)


def t_pdf_to_images():
    path = ask_input_file()
    doc = open_pdf(path)
    fmt = ask("Format: png / jpg", "png").lower()
    if fmt not in ("png", "jpg", "jpeg"):
        fmt = "png"
    dpi = int(ask("DPI (150 = সাধারণ, 300 = পরিষ্কার)", "200"))
    folder = clean_path(ask("Output ফোল্ডার",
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
    print(f"✓ {doc.page_count}টা ছবি তৈরি: {folder}")
    doc.close()


def t_images_to_pdf():
    print("এক এক করে ছবির পথ দিন (jpg/png), শেষ হলে খালি Enter।")
    files = []
    while True:
        p = clean_path(ask(f"  ছবি {len(files)+1}"))
        if not p:
            break
        if os.path.isfile(p):
            files.append(p)
        else:
            print(f"  ফাইল পাওয়া যায়নি: {p}")
    if not files:
        print("কোনো ছবি দেওয়া হয়নি।")
        return
    out = clean_path(ask("Output PDF-এর পথ", default_output(files[0], "", ".pdf")))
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
            fh.write(f"\n----- পেজ {i+1} -----\n")
            fh.write(page.get_text())
    doc.close()
    done(out)


def t_extract_images():
    path = ask_input_file()
    doc = open_pdf(path)
    folder = clean_path(ask("Output ফোল্ডার",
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
    print(f"✓ {count}টা ছবি বের হয়েছে: {folder}")
    doc.close()


def ask_permissions():
    perm = 0
    if ask("Print করতে দেবেন? (y/n)", "y").lower().startswith("y"):
        perm |= pymupdf.PDF_PERM_PRINT
    if ask("Copy করতে দেবেন? (y/n)", "n").lower().startswith("y"):
        perm |= pymupdf.PDF_PERM_COPY
    if ask("Edit করতে দেবেন? (y/n)", "n").lower().startswith("y"):
        perm |= pymupdf.PDF_PERM_MODIFY
    if ask("Comment/annotate করতে দেবেন? (y/n)", "n").lower().startswith("y"):
        perm |= pymupdf.PDF_PERM_ANNOTATE
    return perm


def t_protect():
    path = ask_input_file()
    doc = open_pdf(path)
    user_pw = getpass.getpass("User password (খুলতে লাগবে): ")
    owner_pw = getpass.getpass("Owner password (খালি = user password-ই): ") or user_pw
    if not user_pw:
        print("Password খালি রাখা যাবে না।")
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
        print("এই PDF-এ password নেই।")
        doc.close(); return
    pw = getpass.getpass("বর্তমান password দিন: ")
    if not doc.authenticate(pw):
        print("ভুল password।")
        doc.close(); return
    out = ask_output(path, "-unlocked")
    doc.save(out, encryption=pymupdf.PDF_ENCRYPT_NONE, garbage=3, deflate=True)
    doc.close()
    done(out)


def t_permissions():
    path = ask_input_file()
    doc = open_pdf(path)
    owner_pw = getpass.getpass("নতুন owner password: ")
    user_pw = getpass.getpass("User password (খালি = password ছাড়া খুলবে): ")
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
    print("বর্তমান metadata:")
    for k, v in meta.items():
        if v:
            print(f"  {k}: {v}")
    mode = ask("1 = সব metadata মুছে ফেলা, 2 = edit করা", "1")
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
    text = ask("Watermark লেখা", "CONFIDENTIAL")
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
    style = ask("1 = শুধু নম্বর, 2 = পেজ X / মোট", "2")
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
    word = ask("যে লেখা স্থায়ীভাবে মুছবেন")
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
    print(f"মোট {total} জায়গা থেকে মুছে ফেলা হয়েছে।")
    done(out)


def t_security_test():
    print("নিজের PDF-এর password দুর্বল কিনা পরীক্ষা (common password list)।")
    path = ask_input_file()
    doc = pymupdf.open(path)
    if not doc.needs_pass:
        print("এই PDF-এ password-ই নেই — যে কেউ খুলতে পারবে।")
        doc.close(); return
    candidates = list(COMMON_PASSWORDS)
    extra = clean_path(ask("নিজের wordlist ফাইল (খালি = শুধু built-in list)", ""))
    if extra and os.path.isfile(extra):
        with open(extra, encoding="utf-8", errors="ignore") as fh:
            candidates += [ln.strip() for ln in fh if ln.strip()]
    found = None
    for i, pw in enumerate(candidates, 1):
        if doc.authenticate(pw):
            found = pw
            break
        if i % 100 == 0:
            print(f"  {i}টা চেষ্টা হয়েছে...")
    doc.close()
    if found is not None:
        print(f"⚠ দুর্বল password পাওয়া গেছে: '{found}' — এখনই শক্ত password দিন।")
    else:
        print(f"✓ {len(candidates)}টা common password-এর কোনোটাই মেলেনি।")


TOOLS = [
    ("PDF তথ্য ও security audit (info)", t_info),
    ("Merge — একাধিক PDF এক করা", t_merge),
    ("Split — PDF ভাগ করা", t_split),
    ("Extract pages — নির্দিষ্ট পেজ রাখা", t_extract_pages),
    ("Delete pages — পেজ মোছা", t_delete_pages),
    ("Rotate — পেজ ঘোরানো", t_rotate),
    ("Compress — size কমানো", t_compress),
    ("PDF → ছবি (PNG/JPG)", t_pdf_to_images),
    ("ছবি → PDF", t_images_to_pdf),
    ("Text বের করা (.txt)", t_extract_text),
    ("Embedded ছবি বের করা", t_extract_images),
    ("Password দেওয়া (AES-256)", t_protect),
    ("Password খোলা (জানা password দিয়ে)", t_unlock),
    ("Permission বদলানো (print/copy/edit)", t_permissions),
    ("Metadata দেখা / edit / মুছে ফেলা", t_metadata),
    ("Watermark লেখা বসানো", t_watermark),
    ("Page number বসানো", t_page_numbers),
    ("Page size বদলানো (A4/Letter)", t_resize),
    ("Repair — পরিষ্কার copy বানানো", t_repair),
    ("Redact — লেখা স্থায়ীভাবে মোছা", t_redact),
    ("Security test — দুর্বল password পরীক্ষা", t_security_test),
]


def menu():
    print(f"\n===== termux-pdf v{VERSION} =====")
    print("সব PDF টুল এক জায়গায় (OCR নেই)\n")
    while True:
        for i, (label, _) in enumerate(TOOLS, 1):
            print(f"  {i:2}. {label}")
        print("   0. বের হওয়া (exit)")
        choice = ask("\nনম্বর সিলেক্ট করুন")
        if choice in ("0", "q", "exit"):
            print("বিদায়!")
            return
        try:
            idx = int(choice)
            if not 1 <= idx <= len(TOOLS):
                raise ValueError
        except ValueError:
            print("ভুল নম্বর, আবার চেষ্টা করুন।")
            continue
        label, fn = TOOLS[idx - 1]
        print(f"\n--- {label} ---")
        try:
            fn()
        except (ValueError, RuntimeError) as e:
            print(f"সমস্যা: {e}")
        except Exception as e:
            print(f"সমস্যা হয়েছে: {e}")
        print()


def cli(argv):
    """সহজ non-interactive ব্যবহার: termux-pdf merge a.pdf b.pdf -o out.pdf"""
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
        print(f"পেজ: {doc.page_count}, encrypted: {doc.needs_pass}, "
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
        print("ব্যবহার:")
        print("  termux-pdf                      মেন্যু খুলবে")
        print("  termux-pdf merge a.pdf b.pdf -o out.pdf")
        print("  termux-pdf info file.pdf")
        print("  termux-pdf text file.pdf -o out.txt")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        try:
            cli(sys.argv[1:])
        except Exception as e:
            print(f"সমস্যা: {e}")
            sys.exit(1)
    else:
        menu()
