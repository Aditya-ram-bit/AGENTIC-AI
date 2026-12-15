"""
Lab 9 - download the 3 public documents into docs/ (run once).

All three are public Government of India / UGC documents with no personal data:
  1. UGC Regulations on Curbing the Menace of Ragging in Higher Educational Institutions, 2009 (24 pages)
  2. UGC (Redressal of Grievances of Students) Regulations, 2023, Gazette of India (6 pages)
  3. National Education Policy 2020 booklet, Ministry of Education / PIB (32 pages)
Total: 62 pages.
"""
import sys
from pathlib import Path
from urllib.request import Request, urlopen

DOCS = Path(__file__).resolve().parent / "docs"
SOURCES = {
    "ugc_anti_ragging_regulations_2009.pdf":
        "https://iitg.ac.in/acad/admission/fresher/UGC-regulations-2009.pdf",
    "ugc_student_grievance_regulations_2023.pdf":
        "https://thc.nic.in/Central%20Governmental%20Regulations/University%20Grant%20Commission%20"
        "(Redressal%20of%20Grievances%20of%20Students)%20Regulations,%202023.pdf",
    "nep_2020_booklet.pdf":
        "https://static.pib.gov.in/WriteReadData/userfiles/file/NEPBookletFinalFO2Z.pdf",
}


def main():
    DOCS.mkdir(exist_ok=True)
    ok = True
    for name, url in SOURCES.items():
        path = DOCS / name
        if path.exists() and path.stat().st_size > 10_000:
            print(f"already here: {name}")
            continue
        print(f"downloading {name} ...", end=" ", flush=True)
        try:
            data = urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=120).read()
            if not data.startswith(b"%PDF"):
                raise ValueError("the link did not return a PDF")
            path.write_bytes(data)
            print(f"{len(data) / 1e6:.1f} MB")
        except Exception as e:
            ok = False
            print(f"FAILED ({e}). Download it in the browser from {url} and save it as docs/{name}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
