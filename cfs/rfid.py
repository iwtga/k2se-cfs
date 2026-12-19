"""Creality CFS spool RFID record, as cached by the host in
``/usr/data/creality/userdata/box/tn_data.json`` (``base_data.T<n>.vender[slot]``).

The record is 40 ASCII characters:

    date(5) vendor(4) batch(2) material_id(6) color(7) length(4) serial(6) reserved(6)

* ``material_id`` is 6 digits; ``material_database.json`` is keyed by the last 5
  (``101001`` -> ``01001`` = Creality Hyper PLA), and Creality's log prints the 5-digit form.
* ``color`` is ``0`` + RGB hex.
* ``length`` is in metres (0330 = 330 m, a 1 kg spool).

Field boundaries are fitted to real records from four 1 kg Hyper PLA spools: material and
length match the spools, and every record has the same vendor, batch and reserved fields. ``date``, ``batch`` and ``serial`` are labelled from
their position only.
"""
from dataclasses import dataclass
from typing import Optional

RECORD_LEN = 40
EMPTY_SLOT = "-1"


@dataclass(frozen=True)
class TagRecord:
    date: str
    vendor: str
    batch: str
    material_id: str
    color: str
    length_m: int
    serial: str
    reserved: str

    @property
    def database_id(self) -> str:
        """Key into Creality's material_database.json."""
        return self.material_id[1:]


def parse_tag_record(record: str) -> Optional[TagRecord]:
    if record == EMPTY_SLOT:
        return None
    if len(record) != RECORD_LEN:
        raise ValueError(f"tag record must be {RECORD_LEN} characters, got {len(record)}: {record!r}")
    return TagRecord(
        date=record[0:5],
        vendor=record[5:9],
        batch=record[9:11],
        material_id=record[11:17],
        color="#" + record[18:24],
        length_m=int(record[24:28]),
        serial=record[28:34],
        reserved=record[34:40],
    )
