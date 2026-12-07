"""Evaluation corpus: synthetic multi-genre PDFs plus question sets.

None of these documents or questions were used to tune the pipeline. The
synthetic documents cover genres the real uploads do not (finance, legal,
manuals, research). Scanned variants are produced by rendering pages to
images, adding noise/rotation, and saving image-only PDFs.

Each question has:
  facts   - list of groups; every group needs at least one alternative
            present in the answer (case-insensitive) for the answer to count.
  pages   - pages that contain the evidence (for citation checks).
  abstain - True when the answer is NOT in the document.
"""
from pathlib import Path
from typing import Dict, List

FINANCIAL_REPORT = [
    """Northwind Renewables plc
Annual Report and Accounts 2025

Chair's Statement

I am pleased to report another year of disciplined growth. Group revenue rose 12.1% to
£412.6 million (2024: £368.1 million), driven by new wind capacity in Scotland and a full
year of trading from our battery storage business. Operating profit increased to
£58.3 million (2024: £49.7 million).

The Board recommends a final dividend of 4.2 pence per share, bringing the total dividend
for the year to 6.5 pence per share.

Margaret Okafor became Chief Executive Officer on 1 April 2025, succeeding Paul Henning,
who retired after nine years in the role. I would like to thank Paul for his leadership.

David Lindqvist
Chair of the Board""",
    """Segment Review

Wind generation remains our largest segment, contributing revenue of £251.0 million
(2024: £229.4 million). Average turbine availability was 97.2%.

Solar revenue was £119.4 million (2024: £112.8 million). Lower irradiance in the second
quarter reduced output, partly offset by higher contracted prices.

Energy storage, acquired in late 2024, contributed revenue of £42.2 million and is
expected to become our fastest-growing segment.

At 31 December 2025 the Group employed 1,184 people (2024: 1,052). Capital expenditure
for the year was £96.5 million, mainly on the Kintyre wind extension.""",
    """Principal Risks and Financial Position

Supply chain: most turbine blades are sourced from a single supplier in Denmark. We are
qualifying a second supplier in Spain to reduce this concentration risk.

Currency: approximately 30% of our equipment purchases are denominated in euros. We hedge
up to 75% of committed euro purchases twelve months ahead.

Regulation: changes to the UK Contracts for Difference regime could affect the pricing
of future projects.

Net debt at year end was £187.0 million (2024: £164.3 million), representing leverage of
2.1 times EBITDA. Our banking covenant limits leverage to 3.5 times EBITDA.

The financial statements were audited by Harland & Pike LLP.""",
    """Outlook

Installed generating capacity reached 940 MW at the end of 2025. Our strategic target is
1.5 GW of installed capacity by 2028, of which at least 300 MW will be battery storage.

We expect revenue growth in 2026 to be in the range of 8% to 10%, with capital expenditure
of approximately £120 million.""",
]

SERVICES_AGREEMENT = [
    """MASTER SERVICES AGREEMENT

This Master Services Agreement (the "Agreement") is entered into between Brightline
Logistics Ltd (the "Client") and Corvex Data Systems Inc. (the "Provider").

1. Term
1.1 This Agreement takes effect on 1 March 2026 (the "Effective Date") and continues for an
initial term of thirty-six (36) months.
1.2 After the initial term, the Agreement renews automatically for successive twelve (12)
month periods unless either party gives written notice of non-renewal at least ninety (90)
days before the end of the then-current term.

2. Fees and Payment
2.1 The Client shall pay a monthly service fee of USD 18,500.
2.2 Invoices are payable within thirty (30) days of the invoice date.
2.3 Overdue amounts accrue interest at 1.5% per month.""",
    """3. Service Levels
3.1 The Provider shall make the hosted platform available 99.9% of the time in each
calendar month, excluding scheduled maintenance announced at least 48 hours in advance.
3.2 If availability falls below the target, the Client is entitled to a service credit
equal to 5% of the monthly fee for each 0.1% (or part thereof) below 99.9%, up to a maximum
of 30% of the monthly fee.

4. Data Protection
4.1 The Provider shall notify the Client of any personal data breach without undue delay
and in any event within seventy-two (72) hours of becoming aware of it.
4.2 All Client data shall be stored in data centres located within the European Union.""",
    """5. Liability
5.1 Each party's total liability under this Agreement is limited to the total fees paid
by the Client in the twelve (12) months preceding the event giving rise to the claim.
5.2 The limitation in clause 5.1 does not apply to gross negligence, wilful misconduct or
breach of confidentiality.

6. Confidentiality
6.1 Confidentiality obligations survive for five (5) years after termination.

7. Termination
7.1 Either party may terminate for material breach if the breach is not cured within
thirty (30) days of written notice.

8. Governing Law
8.1 This Agreement is governed by the laws of the State of New York. Disputes shall be
resolved by arbitration in New York City under the rules of the American Arbitration
Association.""",
]

PURIFIER_MANUAL = [
    """AquaPure X200 Reverse Osmosis Water Purifier
Installation and Maintenance Manual

Technical Specifications
Rated voltage: 220-240 V, 50 Hz
Rated power: 36 W
Inlet water pressure: 0.1 - 0.4 MPa
Operating temperature: 5 - 38 °C
Storage tank capacity: 8 litres
Purification rate: 15 litres per hour

Safety
Do not install the purifier outdoors or in direct sunlight. Do not connect the unit to a
hot water supply. Unplug the purifier before replacing any filter.""",
    """Filter Replacement Schedule
Sediment filter (PP): replace every 6 months.
Pre-carbon filter: replace every 12 months.
RO membrane: replace every 24 months.
Post-carbon filter: replace every 12 months.
UV lamp: replace after 10,000 hours of operation.

After replacing a filter, reset the filter-life indicator by pressing and holding the
FILTER button for 5 seconds until the indicator flashes twice.""",
    """Troubleshooting - Error Codes
E1  Low inlet water pressure. Check that the inlet valve is fully open.
E2  Leak detected. Turn off the water supply and contact service.
E3  UV lamp failure. Replace the UV lamp.
E4  Filter life expired. Replace the indicated filter and reset the indicator.

Warranty
The AquaPure X200 is covered by a two-year limited warranty from the date of purchase.
The RO membrane is covered for one year. Filters are consumables and are not covered.""",
]

RESEARCH_PAPER = [
    """Sparse Attention Distillation for Low-Resource Speech Recognition

Priya Raman, Tomas Ferreira, Yuki Sato

Abstract
We present Sparse Attention Distillation (SAD), a method for compressing transformer
speech recognisers for languages with little training data. A 310M-parameter teacher is
distilled into a 38M-parameter student that attends only to a learned subset of frames.
On 120 hours of read Tamil and Swahili speech, SAD reduces word error rate (WER) from
24.8% for a same-size baseline student to 19.3%, while running 3.2 times faster than the
teacher on a laptop CPU.""",
    """Experimental Setup
Students were trained for 60 epochs with the AdamW optimiser and a peak learning rate of
3e-4. Each language contributed 60 hours of training audio. We evaluate with word error
rate on held-out read speech recorded by speakers not seen during training.

Results
The teacher achieves 17.9% WER. The SAD student closes most of the gap (19.3% WER) while
the baseline student trained without distillation reaches 24.8% WER. Removing the sparse
attention module but keeping distillation gives 21.6% WER, showing that both components
contribute.""",
    """Limitations
All evaluation data is read speech; we have not evaluated conversational or noisy speech,
where performance is likely to be worse. The method also assumes that a strong teacher
model exists for the target language.

Future Work
We plan to extend SAD to code-switched speech, in particular Tamil-English, and to
evaluate on-device latency on mobile phones.""",
]

SYNTHETIC_DOCS: Dict[str, List[str]] = {
    "northwind_annual_report.pdf": FINANCIAL_REPORT,
    "corvex_services_agreement.pdf": SERVICES_AGREEMENT,
    "aquapure_x200_manual.pdf": PURIFIER_MANUAL,
    "sad_speech_paper.pdf": RESEARCH_PAPER,
}


def write_text_pdf(path: Path, pages: List[str]) -> None:
    import pymupdf

    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page(width=595, height=842)
        page.insert_textbox(pymupdf.Rect(60, 60, 535, 800), text, fontsize=10.5, fontname="helv")
    doc.save(str(path))
    doc.close()


def write_scanned_pdf(source: Path, target: Path, rotate_pages=(), noise=12, dpi=150, only_pages=None) -> None:
    """Render pages to noisy grayscale images and save as an image-only PDF.

    only_pages: if given, only these 0-based pages become images (mixed PDF).
    rotate_pages: 0-based pages whose scan is rotated by 90 degrees.
    """
    import numpy as np
    import pymupdf

    rng = np.random.default_rng(7)
    src = pymupdf.open(str(source))
    out = pymupdf.open()
    for i, page in enumerate(src):
        if only_pages is not None and i not in only_pages:
            out.insert_pdf(src, from_page=i, to_page=i)
            continue
        pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width).astype(np.int16)
        img = np.clip(img + rng.normal(0, noise, img.shape), 0, 255).astype(np.uint8)
        if i in rotate_pages:
            img = np.ascontiguousarray(np.rot90(img))
        h, w = img.shape
        gray = pymupdf.Pixmap(pymupdf.csGRAY, w, h, img.tobytes(), False)
        rect = pymupdf.Rect(0, 0, w * 72 / dpi, h * 72 / dpi)
        new_page = out.new_page(width=rect.width, height=rect.height)
        new_page.insert_image(rect, pixmap=gray)
    out.save(str(target))
    out.close()
    src.close()


def build_corpus(out_dir: Path) -> Dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: Dict[str, Path] = {}
    for name, pages in SYNTHETIC_DOCS.items():
        p = out_dir / name
        write_text_pdf(p, pages)
        paths[name] = p
    scanned = out_dir / "northwind_annual_report_scanned.pdf"
    write_scanned_pdf(paths["northwind_annual_report.pdf"], scanned)
    paths[scanned.name] = scanned
    rotated = out_dir / "aquapure_x200_manual_rotated_scan.pdf"
    write_scanned_pdf(paths["aquapure_x200_manual.pdf"], rotated, rotate_pages={1})
    paths[rotated.name] = rotated
    mixed = out_dir / "corvex_services_agreement_mixed.pdf"
    write_scanned_pdf(paths["corvex_services_agreement.pdf"], mixed, only_pages={1})
    paths[mixed.name] = mixed
    return paths


def q(question, facts=(), pages=(), abstain=False):
    return {"q": question, "facts": [list(f) for f in facts], "pages": list(pages), "abstain": abstain}


QUESTIONS: Dict[str, List[dict]] = {
    "northwind_annual_report.pdf": [
        q("What was group revenue in 2025?", [["412.6"]], [1]),
        q("Who became Chief Executive Officer in 2025?", [["okafor"]], [1]),
        q("What is the total dividend per share for the year?", [["6.5"]], [1]),
        q("How much revenue did the solar segment generate?", [["119.4"]], [2]),
        q("How many people did the Group employ at the end of 2025?", [["1,184", "1184"]], [2]),
        q("Which country supplies most of the turbine blades?", [["denmark"]], [3]),
        q("What leverage does the banking covenant allow?", [["3.5"]], [3]),
        q("Who audited the financial statements?", [["harland"]], [3]),
        q("What installed capacity does the company target by 2028?", [["1.5 gw", "1.5gw"]], [4]),
        q("How did operating profit change compared with 2024?", [["58.3"], ["49.7"]], [1]),
        q("What was the company's carbon intensity per MWh?", abstain=True),
        q("Who is the Chief Financial Officer?", abstain=True),
    ],
    "corvex_services_agreement.pdf": [
        q("When does the agreement take effect?", [["1 march 2026"]], [1]),
        q("How long is the initial term?", [["36", "thirty-six"]], [1]),
        q("What is the monthly service fee?", [["18,500", "18500"]], [1]),
        q("What uptime does the provider commit to?", [["99.9"]], [2]),
        q("Within how many hours must a personal data breach be notified?", [["72", "seventy-two"]], [2]),
        q("What is the maximum service credit?", [["30%", "30 %", "30 percent"]], [2]),
        q("Which law governs the agreement?", [["new york"]], [3]),
        q("How long do confidentiality obligations survive after termination?", [["five", "5"]], [3]),
        q("How much notice is required to stop automatic renewal?", [["90", "ninety"]], [1]),
        q("What is the early termination fee?", abstain=True),
        q("Who signed the agreement on behalf of the Provider?", abstain=True),
    ],
    "aquapure_x200_manual.pdf": [
        q("What is the storage tank capacity?", [["8 litres", "8 liters", "8l", "8 l"]], [1]),
        q("What does error code E2 mean?", [["leak"]], [3]),
        q("How often should the RO membrane be replaced?", [["24 months", "two years", "2 years"]], [2]),
        q("How do I reset the filter-life indicator?", [["filter"], ["5 seconds", "five seconds"]], [2]),
        q("What is the rated power of the purifier?", [["36 w", "36w", "36 watts"]], [1]),
        q("What is the allowed inlet water pressure?", [["0.1"], ["0.4"]], [1]),
        q("How long is the warranty on the RO membrane?", [["one year", "1 year", "12 months"]], [3]),
        q("Can the purifier be connected to a hot water supply?", [["not", "no"]], [1]),
        q("What is the noise level of the purifier in decibels?", abstain=True),
    ],
    "sad_speech_paper.pdf": [
        q("Who are the authors of the paper?", [["raman"], ["ferreira"], ["sato"]], [1]),
        q("How many parameters does the student model have?", [["38m", "38 m", "38 million"]], [1]),
        q("What word error rate does the SAD student achieve?", [["19.3"]], [1, 2]),
        q("How much faster is the student than the teacher?", [["3.2"]], [1]),
        q("What WER does the model get without the sparse attention module?", [["21.6"]], [2]),
        q("Which optimiser was used for training?", [["adamw"]], [2]),
        q("What are the limitations of the study?", [["read speech", "conversational", "noisy"]], [3]),
        q("What dataset size in hours was used for each language?", [["60"]], [2]),
        q("What GPU was used to train the models?", abstain=True),
    ],
    # Real documents from the project's uploads; questions written fresh for this evaluation.
    "cloud_notes.pdf": [
        q("In which containers does Amazon S3 store data?", [["bucket"]], [48]),
        q("What type of cloud service is Google App Engine?", [["paas", "platform as a service"]], [47]),
        q("What does SQS stand for?", [["simple queue service"]], [48]),
        q("Which virtualization software is given as an example for running SAP systems on virtual machines?", [["vmware", "esxi"]], [58]),
        q("What does CRM stand for?", [["customer relationship management"]], [58]),
        q("What is the purpose of the testing step in the seven step model of cloud migration?", [["works properly", "work properly", "works correctly"]], [30]),
        q("What is the hourly price of an Amazon EC2 t3.micro instance?", abstain=True),
    ],
    "vmax_study_guide.pdf": [
        q("What is the maximum size of a local file that can be added?", [["200 mb", "200mb"]], [1, 6]),
        q("Which keyboard shortcut saves the current page?", [["alt+shift+s", "alt + shift + s"]], [1]),
        q("How many unit tests does the project have?", [["40"]], [10]),
        q("What is the maximum length of the longest side of a thumbnail?", [["480"]], [9]),
        q("What is the minimum Chrome version required?", [["110"]], [3]),
        q("Which tool is used for end-to-end tests?", [["playwright"]], [3, 10]),
        q("How many cards does the library render at first?", [["60"]], [6]),
        q("How much does the premium plan of the extension cost per month?", abstain=True),
    ],
    "smart_bank_report.pdf": [
        q("Which database service stores customer data and booking history?", [["mongodb"]], [8]),
        q("Which templating engine renders the frontend?", [["ejs", "embedded javascript"]], [8]),
        q("How do customers check in at the bank in the proposed system?", [["qr"]], [9, 10]),
        q("Which cloud provider hosts the production servers of the bank?", abstain=True),
    ],
    "human_nature_book.pdf": [
        q("According to the book, how much stronger is methane than CO2 as a greenhouse gas?", [["twenty", "20", "70"]], [268, 352]),  # the book states both figures
        q("What percentage of marine species became extinct in the Permian-Triassic event?", [["96"]], [352]),
        q("What is the albedo effect described in the book?", [["reflect"]], [352]),
    ],
    # Scanned and mixed variants reuse a subset of the digital questions.
    "northwind_annual_report_scanned.pdf": [
        q("What was group revenue in 2025?", [["412.6"]], [1]),
        q("How many people did the Group employ at the end of 2025?", [["1,184", "1184"]], [2]),
        q("Who audited the financial statements?", [["harland"]], [3]),
        q("What installed capacity does the company target by 2028?", [["1.5 gw", "1.5gw"]], [4]),
        q("Who is the Chief Financial Officer?", abstain=True),
    ],
    "aquapure_x200_manual_rotated_scan.pdf": [
        q("How often should the RO membrane be replaced?", [["24 months", "two years", "2 years"]], [2]),
        q("How do I reset the filter-life indicator?", [["filter"], ["5 seconds", "five seconds"]], [2]),
        q("What does error code E2 mean?", [["leak"]], [3]),
    ],
    "corvex_services_agreement_mixed.pdf": [
        q("What uptime does the provider commit to?", [["99.9"]], [2]),
        q("Within how many hours must a personal data breach be notified?", [["72", "seventy-two"]], [2]),
        q("What is the monthly service fee?", [["18,500", "18500"]], [1]),
    ],
}

# Real PDFs copied from uploads/ (matched by content hash prefix, not by DB row).
REAL_DOCS = {
    "cloud_notes.pdf": "80dfc318173c43e0a81982408023bf57.pdf",
    "vmax_study_guide.pdf": "69364821d84d4e2891b28740de2b557f.pdf",
    "smart_bank_report.pdf": "0ead4323096f40209634679c36d620c2.pdf",
    "human_nature_book.pdf": "18d833d6d3224285b42a89f5c981cf92.pdf",
}

# Questions asked across ALL of the user's documents (no document scope).
CROSS_DOC_QUESTIONS = [
    q("What is the monthly service fee in the Corvex agreement?", [["18,500", "18500"]], [1]),
    q("How often should the sediment filter of the AquaPure X200 be replaced?", [["6 months", "six months"]], [2]),
    q("What was Northwind Renewables' net debt at year end?", [["187.0", "187"]], [3]),
    q("What is the capital of Australia?", abstain=True),
]
CROSS_DOC_SOURCES = {
    0: "corvex_services_agreement.pdf",
    1: "aquapure_x200_manual.pdf",
    2: "northwind_annual_report.pdf",
}
