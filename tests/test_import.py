import importlib.util
from pathlib import Path

from brainrot.db import Database

spec = importlib.util.spec_from_file_location(
    "import_dataset", Path(__file__).resolve().parent.parent / "scripts" / "import_dataset.py")
import_dataset = importlib.util.module_from_spec(spec)
spec.loader.exec_module(import_dataset)


def test_import_csv(tmp_path):
    csv_file = tmp_path / "slang.csv"
    csv_file.write_text("Slang,Description\nzoomies,running around excitedly. Common with pets\nno cap,should be skipped\n")
    db_file = tmp_path / "t.db"
    assert import_dataset.main([str(csv_file), "--db", str(db_file)]) == 0
    db = Database(db_file)
    row = db.lookup("zoomies")[0]
    assert row["replacement"] == "running around excitedly"
    assert row["source"] == "imported"
    assert db.lookup("no cap")[0]["source"] == "seed"
