import csv
import logging
import os
from abc import ABC, abstractmethod
from datetime import date
from decimal import Decimal, InvalidOperation


PATH = os.path.join("sales_week3_dirty.csv")
OUTDIR = os.path.join("output")


COLUMNS = ["order_id", "order_date", "customer_name", "item_name",
           "quantity", "amount", "payment", "status"]
PAYMENTS = {"bkash", "nagad", "rocket", "card", "cash on delivery"}


class BadRecordError(Exception):
    """This row cannot be used."""

class MissingFieldError(BadRecordError):
    """A column is missing, or a required column is empty."""

class BadValueError(BadRecordError):
    """The column is there, but the value makes no sense."""

class DuplicateOrderError(BadRecordError):
    """This order_id was already seen."""


def setup_logging():
    os.makedirs(OUTDIR, exist_ok=True)

    logger = logging.getLogger("thelagari.assignment")
    logger.setLevel(logging.DEBUG)
    logger.propagate = False

    # Prevent duplicate handlers
    logger.handlers.clear()

    formatter = logging.Formatter(
        "%(asctime)s - %(levelname)s - %(message)s"
    )

    # File Handler
    file_handler = logging.FileHandler(
        os.path.join(OUTDIR, "pipeline.log"),
        encoding="utf-8"
    )

    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)

    # Console Handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.WARNING)
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger

log = setup_logging()


# PARSE ROW
def parse_row(row, seen_ids):
    if len(row) != 8:
        raise MissingFieldError(
            f"Expected 8 columns, got {len(row)}"
        )
    
    record = dict(zip(COLUMNS, row))

    # Clean string values
    record = {
        key: value.strip()
        for key, value in record.items()
    }

    # Order ID cannot be empty
    if not record["order_id"]:
        raise MissingFieldError("Order ID is empty")

    # Customer name cannot be empty
    if not record["customer_name"]:
        raise MissingFieldError("Customer name is empty")

    # Check duplicate order ID
    if record["order_id"] in seen_ids:
        raise DuplicateOrderError(
            f"Duplicate order ID: {record['order_id']}"
        )
    # Validate date
    try:
        record["order_date"] = date.fromisoformat(
            record["order_date"]
        )
    except ValueError:
        raise BadValueError(
            f"Invalid order date: {record['order_date']}"
        )
    # Quantity must be a whole number > 0
    try:
        quantity = int(record["quantity"])

        if quantity <= 0:
            raise ValueError

        record["quantity"] = quantity
    
    except ValueError:
        raise BadValueError(
            f"Invalid quantity: {record['quantity']}"
        )

    # Amount must be a valid number
    try:
        amount = Decimal(record["amount"])

        if not amount.is_finite():
            raise InvalidOperation

        record["amount"] = amount

    except (InvalidOperation, ValueError):
        raise BadValueError(
            f"Invalid amount: {record['amount']}"
        )

    # Payment must be valid
    record["payment"] = record["payment"].lower()

    if record["payment"] not in PAYMENTS:
        raise BadValueError(
            f"Invalid payment method: {record['payment']}"
        )
    # Clean status
    record["status"] = record["status"].lower()

    return record

def level_1():
    with open(PATH, encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    
    data_rows = rows[1:]

    records = []
    rejected = []
    seen_ids = set()

    # Process every row
    for line_no, row in enumerate(data_rows, start=2):

        try:
            record = parse_row(row, seen_ids)

        except BadRecordError as error:
            error_type = type(error).__name__
            reason = str(error)

            rejected.append(
                (line_no, error_type, reason)
            )

            log.error(
                "Line %d rejected: %s - %s",
                line_no,
                error_type,
                reason
            )

        else:
            records.append(record)
            seen_ids.add(record["order_id"])
        
    # WRITE REJECTED ROWS TO CSV
    rejected_path = os.path.join(
        OUTDIR,
        "rejected.csv"
    )
    with open(rejected_path,"w",encoding="utf-8",newline="") as fh:

        writer = csv.writer(fh)
        writer.writerow([
                "line_no",
                "error_type",
                "reason"
            ])
        writer.writerows(rejected)

    # SALES TOTAL BY PAYMENT
    totals = {}
    for record in records:
        if record["status"] == "cancelled":
            continue

        payment = record["payment"]
        amount = record["amount"]

        totals[payment] = (
            totals.get(payment, Decimal("0.00")) + amount
        )

    grand = sum(
        totals.values(),
        Decimal("0.00")
    )


    # FAILURE RATE
    total_rows = len(data_rows)
    good_rows = len(records)
    rejected_rows = len(rejected)

    if total_rows > 0:
        failure_rate = (rejected_rows / total_rows) * 100
    
    else:
        failure_rate = 0

    
    
    # PRINT REPORT
    print("=" * 60)
    print("  Level 1 - ThelaGari week 3")
    print("=" * 60)

    print(f"  Total rows     : {total_rows}")
    print(f"  Good rows      : {good_rows}")
    print(f"  Rejected rows  : {rejected_rows}")

    print(f"  Sales amount   : Tk {grand:.2f}")

    print("\n  Sales by Payment:")

    for payment, amount in sorted(totals.items()):
        print(f"  {payment:<20}: Tk {amount:.2f}")

    print("\n  Rejected Rows:")

    for line_no, error_type, reason in rejected:
        print(
            f"  Line {line_no}: {error_type} - {reason}"
        )
        print(f"\n  Failure rate   : {failure_rate:.1f}%")

        if failure_rate > 5:            
            print("ABOVE LIMIT - check before publishing")

            log.warning(
                "Failure rate %.1f%% exceeds 5%%",
                failure_rate
            )

        else:
            print("Failure rate is within limit.")

        print("=" * 60)

        return grand


if __name__ == "__main__":    
    level_1()



