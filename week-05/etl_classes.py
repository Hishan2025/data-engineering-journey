import os
import csv
from abc import ABC, abstractmethod
from decimal import Decimal, InvalidOperation
from robust_report import parse_row, BadRecordError




BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(BASE_DIR, "sales_week3_dirty.csv")
OUTDIR = os.path.join(BASE_DIR, "output")
os.makedirs(OUTDIR, exist_ok=True)

class Extractor(ABC):
    def __init__(self, source):
        self.source = source
        self.rows_read = 0

    @abstractmethod
    def extract(self):
        """Return a list of (line_no, row) pairs."""

class Transformer(ABC):
    def __init__(self):
        self.rejected = []

    @abstractmethod
    def transform(self, rows):
        """Transform rows and return good records."""

class Loader(ABC):
    def __init__(self, target):
        self.target = target
        self.rows_written = 0

    @abstractmethod
    def load(self, records):
        """Write records to target."""

# ---------- CSV EXTRACTOR ----------

# ---------- CSV EXTRACTOR ----------
class CsvExtractor(Extractor):
    def extract(self):
        rows = []

        with open(
            self.source,
            "r",
            newline="",
            encoding="utf-8"
        ) as file:

            reader = csv.reader(file)

            # Skip CSV header
            next(reader, None)

            for line_no, row in enumerate(reader, start=2):
                rows.append((line_no, row))

        self.rows_read = len(rows)

        return rows


# ---------- WEEK TRANSFORMER ----------

class WeekTransformer(Transformer):
    def __init__(self):
        super().__init__()
        self.seen_ids = set()

    def transform(self, rows):
        good_records = []

        for line_no, row in rows:
            try:
                record = parse_row(row, self.seen_ids)

            except BadRecordError as error:
                self.rejected.append(
                    (line_no, type(error).__name__, str(error))
                )

            else:
                good_records.append(record)

                # Remember successfully processed order IDs
                self.seen_ids.add(record["order_id"])

        return good_records



# ---------- CSV LOADER ----------
class CsvLoader(Loader):
    def load(self, records):
        if not records:
            self.rows_written = 0
            return

        os.makedirs(os.path.dirname(self.target), exist_ok=True)
        fieldnames = list(records[0].keys())

        with open(self.target, "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=fieldnames)

            writer.writeheader()
            writer.writerows(records)

        self.rows_written = len(records)

# ---------- REJECT LOADER ----------
class RejectLoader(Loader):
    def load(self, records):
        os.makedirs(os.path.dirname(self.target), exist_ok=True)

        with open(self.target, "w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)

            writer.writerow(["line_no", "error_type", "reason"])
            writer.writerows(records)


        self.rows_written = len(records)

# ---------- PIPELINE ----------
class Pipeline:
    def __init__(self, extractor, transformer, loaders, reject_loader):
        self.extractor = extractor
        self.transformer = transformer
        self.loaders = loaders
        self.reject_loader = reject_loader

    def run(self):
        rows = self.extractor.extract()

        records = self.transformer.transform(rows)

        for loader in self.loaders:
            loader.load(records)

        self.reject_loader.load(self.transformer.rejected)
        return records

# ---------- LEVEL 2 ----------
def level_2():
    pipeline = Pipeline(
        extractor=CsvExtractor(PATH),
        transformer=WeekTransformer(),
        loaders=[
            CsvLoader(
                os.path.join(OUTDIR, "orders_week3_clean.csv")
            )
        ],
        reject_loader=RejectLoader(
            os.path.join(OUTDIR, "rejected.csv")
        ),
    )

    records = pipeline.run()

    print("=" * 60)
    print("LEVEL 2 REPORT")
    print("=" * 60)

    print(f"Rows read: {pipeline.extractor.rows_read}")
    print(f"Rows accepted: {len(records)}")
    print(f"Rows rejected: {len(pipeline.transformer.rejected)}")

    grand = sum(
    (
        record["amount"]
        for record in records
        if record["status"] != "cancelled"
    ),
    Decimal("0.00")
)

    print(f"Grand total: Tk {grand:.2f}")

    for loader in pipeline.loaders:
        print(f"Clean rows written: {loader.rows_written}")

    print(
        f"Rejected rows written: "
        f"{pipeline.reject_loader.rows_written}"
    )

if __name__ == "__main__":    
    level_2()
