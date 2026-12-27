"""Coordinator-only visit schedule for one wave. Keep separate from scoring."""

from dataclasses import dataclass

PLATFORMS = (
    "iOS Safari", "Android Chrome", "Windows Chrome", "macOS Safari", "Desktop Firefox",
)
CHECKPOINTS = ("5-30 min", "24h +/-4h", "7d +/-1d", "30d +/-3d")
SPLITS = ("pilot", "fit", "tuning", "blind", "challenge")


@dataclass(frozen=True, slots=True)
class Slot:
    """One planned visit. A unit identifies a browser installation on a device.

    Role is fixed per unit as in the pilot template. Only anchors have no
    checkpoint. Network describes a planned return, never an actual address.
    """

    visit_id: str
    unit_id: str
    device_id: str
    household_id: str
    split: str
    platform: str
    role: str
    checkpoint: str | None = None
    network: str | None = None
    firefox_os: str | None = None

    def __post_init__(self):
        for label in (self.visit_id, self.unit_id, self.device_id, self.household_id):
            if type(label) is not str or not label or label != label.strip():
                raise ValueError("Missing schedule identifier")
        if self.split not in SPLITS or self.platform not in PLATFORMS:
            raise ValueError("Unknown split or platform")
        if self.platform == "Desktop Firefox":
            if self.firefox_os not in ("Windows", "macOS"):
                raise ValueError("Expected Firefox OS")
        elif self.firefox_os is not None:
            raise ValueError("Unexpected Firefox OS")
        if self.checkpoint is not None and self.checkpoint not in CHECKPOINTS:
            raise ValueError("Unknown checkpoint")
        if self.role == "unseen":
            if self.checkpoint is None or self.network is not None:
                raise ValueError("U requires a checkpoint and no network comparison")
        elif self.role in ("normal", "private"):
            if self.checkpoint is None:
                if self.network is not None:
                    raise ValueError("Anchor cannot have a network comparison")
            elif self.network not in ("same", "changed"):
                raise ValueError("Return requires a planned network comparison")
        else:
            raise ValueError("Unknown enrollment role")

    @property
    def case(self) -> str | None:
        if self.role == "unseen":
            return "U"
        if self.network is None:
            return None
        arm = "N" if self.role == "normal" else "P"
        return arm + ("-S" if self.network == "same" else "-C")


@dataclass(frozen=True, slots=True)
class Manifest:
    rows: tuple[Slot, ...]

    def __post_init__(self):
        if type(self.rows) is not tuple:
            raise ValueError("Expected a frozen schedule")
        _validate_rows(self.rows)


def validate_roster(rows: list[Slot]) -> Manifest:
    """Check a complete schedule regardless of input order and freeze its rows."""
    return Manifest(tuple(rows))


def _validate_rows(rows: tuple[Slot, ...]) -> None:
    visits = set()
    scheduled = set()
    households = {}
    devices = {}
    units = {}
    anchors = set()
    returns = set()

    for row in rows:
        if type(row) is not Slot:
            raise ValueError("Expected a coordinator slot")
        cell = (row.unit_id, row.checkpoint, row.network)
        if row.visit_id in visits or cell in scheduled:
            raise ValueError("Duplicate visit, anchor or scheduled cell")
        visits.add(row.visit_id)
        scheduled.add(cell)

        if households.setdefault(row.household_id, row.split) != row.split:
            raise ValueError("Household crosses study splits")
        previous = devices.get(row.device_id)
        if previous is not None:
            if previous.household_id != row.household_id:
                raise ValueError("Device changes household")
            if "unseen" in (previous.role, row.role):
                raise ValueError("U requires an independent, previously unused device")
            if previous.unit_id != row.unit_id and row.split != "challenge":
                raise ValueError("Multiple installations on one device require a challenge split")
        devices[row.device_id] = row

        identity = (row.device_id, row.platform, row.firefox_os, row.role)
        if units.setdefault(row.unit_id, identity) != identity:
            raise ValueError("Inconsistent unit assignment")
        if row.checkpoint is None:
            anchors.add(row.unit_id)
        elif row.role != "unseen":
            returns.add(row.unit_id)

    if not returns.issubset(anchors):
        raise ValueError("Return without an anchor")
