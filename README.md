# termux-pdf

Termux-এর জন্য all-in-one PDF টুলস — একটাই মেন্যু থেকে সব কাজ। PyMuPDF (lite, PDF-only) ভিত্তিক, OCR নেই।

## ইনস্টল (এক লাইন)

Termux-এ paste করুন:

```bash
curl -fsSL https://raw.githubusercontent.com/emonbudc/termux-pdf/main/install.sh | bash
```

অথবা clone করে:

```bash
git clone https://github.com/emonbudc/termux-pdf.git
cd termux-pdf
./install.sh
```

ইনস্টলার নিজেই Python যাচাই/upgrade, storage permission, PyMuPDF wheel ডাউনলোড+ইনস্টল আর `termux-pdf` executable বসিয়ে দেবে।

## ব্যবহার

```bash
termux-pdf
```

মেন্যু থেকে নম্বর সিলেক্ট করুন, তারপর input ফাইলের পথ আর output পথ দিন (output-এর default নাম সাজেস্ট করা থাকে, Enter দিলেই হবে)।

সরাসরি command-ও চলে:

```bash
termux-pdf merge a.pdf b.pdf -o out.pdf
termux-pdf info file.pdf
termux-pdf text file.pdf -o out.txt
```

## টুলস (২১টা)

1. PDF তথ্য ও security audit — পেজ, size, encrypted কিনা, permission, metadata, embedded ফাইল, JavaScript
2. Merge — একাধিক PDF এক করা
3. Split — প্রতি পেজ আলাদা / page range
4. Extract pages — নির্দিষ্ট পেজ রাখা (যেমন `1-3,5`)
5. Delete pages — পেজ মোছা
6. Rotate — পেজ ঘোরানো
7. Compress — size কমানো (ছবি downscale সহ)
8. PDF → ছবি (PNG/JPG, DPI পছন্দ)
9. ছবি → PDF
10. Text বের করা (.txt)
11. Embedded ছবি বের করা
12. Password দেওয়া (AES-256, user+owner, print/copy/edit permission)
13. Password খোলা (জানা password দিয়ে)
14. Permission বদলানো
15. Metadata দেখা / edit / মুছে ফেলা
16. Watermark লেখা
17. Page number
18. Page size বদলানো (A4/Letter)
19. Repair — পরিষ্কার copy
20. Redact — লেখা স্থায়ীভাবে মোছা
21. Security test — নিজের PDF-এর password common list-এ আছে কিনা পরীক্ষা (নিজের wordlist-ও দেওয়া যায়)

Encrypted PDF দিলে password চাইবে। ভুল input-এ crash না করে বাংলা বার্তা দেবে।

## Requirements

- Termux (Android, **arm64** ফোন)
- Python **3.14** (ইনস্টলার প্রয়োজনে upgrade করে দেবে)
- ~50 MB জায়গা (wheel ~44 MB)

## নোট

- OCR নেই — scanned PDF থেকে text বের হবে না।
- Security test শুধু নিজের PDF-এর password শক্ত কিনা যাচাইয়ের জন্য।
- Wheel-টি [emonbudc/PyMuPDF](https://github.com/emonbudc/PyMuPDF) fork থেকে GitHub Actions-এ build করা (PDF-only trim, OCR/tesseract বন্ধ)।

## License

AGPL-3.0 — PyMuPDF-এর লাইসেন্স অনুযায়ী। Wheel-এর source: https://github.com/emonbudc/PyMuPDF
