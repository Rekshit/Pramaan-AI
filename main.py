from pathlib import Path
import fitz
from paddleocr import PaddleOCR
from gemini_service import analyze_contract

# ============================================================
# PRAAMAAN AI - OCR ENGINE
# PDF -> 300 DPI IMAGE -> PADDLEOCR -> TXT
# ============================================================


# ------------------------------------------------------------
# PROJECT PATHS
# ------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output"

INPUT_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)


# ------------------------------------------------------------
# INITIALIZE PADDLEOCR
# ------------------------------------------------------------

ocr = None


def get_ocr():

    global ocr

    if ocr is None:

        print("\nInitializing PaddleOCR...")

        ocr = PaddleOCR(
            use_angle_cls=True,
            lang="en"
        )

        print("PaddleOCR initialized successfully.")

    return ocr


def process_pdf(pdf_path):

    pdf_path = Path(pdf_path)

    # ------------------------------------------------------------
    # START
    # ------------------------------------------------------------

    print("=" * 70)
    print("PRAAMAAN AI - OCR ENGINE")
    print("=" * 70)

    print(f"Input PDF: {pdf_path.name}")

    output_file = (
        OUTPUT_DIR /
        f"{pdf_path.stem}.txt"
    )

    if output_file.exists():
        print(f"\nExisting OCR text found:")
        print(output_file)
        print("Skipping OCR. Using existing extracted text.")
        return output_file, analyze_contract(output_file)


    # ------------------------------------------------------------
    # OPEN PDF
    # ------------------------------------------------------------

    print("\nOpening PDF...")

    doc = fitz.open(pdf_path)

    total_pages = len(doc)

    print(f"Total pages: {total_pages}")


    # ------------------------------------------------------------
    # STORE ALL TEXT
    # ------------------------------------------------------------

    all_text = []

    ocr_engine = get_ocr()


    # ------------------------------------------------------------
    # PROCESS EACH PAGE
    # ------------------------------------------------------------

    for page_num, page in enumerate(doc):

        print("\n" + "-" * 70)

        print(
            f"Processing page "
            f"{page_num + 1}/{total_pages}"
        )

        print("-" * 70)


        # --------------------------------------------------------
        # CONVERT PDF PAGE TO 300 DPI IMAGE
        # --------------------------------------------------------

        pix = page.get_pixmap(
            dpi=300,
            alpha=False
        )


        # Temporary image path
        image_path = (
            OUTPUT_DIR /
            f"_page_{page_num + 1}.png"
        )


        pix.save(image_path)

        print(
            f"Page image created: "
            f"{image_path.name}"
        )


        # --------------------------------------------------------
        # RUN OCR
        # --------------------------------------------------------

        print("Running OCR...")

        result = ocr_engine.ocr(
            str(image_path),
            cls=True
        )


        # --------------------------------------------------------
        # EXTRACT TEXT
        # --------------------------------------------------------

        page_text_count = 0


        if result and result[0]:

            for line in result[0]:

                text = line[1][0]

                if text and text.strip():

                    all_text.append(
                        text.strip()
                    )

                    page_text_count += 1


        print(
            f"Text lines extracted: "
            f"{page_text_count}"
        )


        # --------------------------------------------------------
        # PAGE SEPARATOR
        # --------------------------------------------------------

        all_text.append("")


        # --------------------------------------------------------
        # DELETE TEMP IMAGE
        # --------------------------------------------------------

        image_path.unlink(
            missing_ok=True
        )


    # ------------------------------------------------------------
    # CLOSE PDF
    # ------------------------------------------------------------

    doc.close()


    # ------------------------------------------------------------
    # OUTPUT FILE
    # ------------------------------------------------------------

    # output_file is defined earlier so we can reuse cached OCR text
    # when the same input filename has already been processed.

    # ------------------------------------------------------------
    # WRITE TEXT
    # ------------------------------------------------------------

    with open(
        output_file,
        "w",
        encoding="utf-8"
    ) as f:

        f.write(
            "\n".join(all_text)
        )


    # ------------------------------------------------------------
    # DONE
    # ------------------------------------------------------------

    print("\n")
    print("=" * 70)
    print("OCR COMPLETED SUCCESSFULLY")
    print("=" * 70)

    print(f"PDF      : {pdf_path.name}")
    print(f"Pages    : {total_pages}")
    print(f"Output   : {output_file}")

    print("=" * 70)


    # ============================================================
    # GEMINI ANALYSIS
    # ============================================================
 
    print("\nStarting Gemini analysis...")
    gemini_result = analyze_contract(output_file)
    print("\nGemini analysis ready.")
    return output_file, gemini_result


if __name__ == "__main__":

    # ------------------------------------------------------------
    # FIND PDF
    # ------------------------------------------------------------

    pdf_files = list(INPUT_DIR.glob("*.pdf"))

    if not pdf_files:
        print("ERROR: No PDF found inside input folder.")
        print(f"Expected location: {INPUT_DIR}")
        raise SystemExit(1)

    process_pdf(pdf_files[0])
