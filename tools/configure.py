from pathlib import Path

import shutil

assets_dir = Path(__file__).parent.parent.resolve() / "assets"


def configure_ocr_model():
    ocr_dir = assets_dir / "resource" / "model" / "ocr"
    if not all((ocr_dir / f).is_file() for f in ("det.onnx", "rec.onnx", "keys.txt")):
        shutil.copytree(
            assets_dir / "MaaCommonAssets" / "OCR" / "ppocr_v6" / "small",
            ocr_dir,
            dirs_exist_ok=True,
        )
    else:
        print("Found existing OCR directory, skipping default OCR model import.")


if __name__ == "__main__":
    configure_ocr_model()

    print("OCR model configured.")
