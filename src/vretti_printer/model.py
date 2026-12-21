"""Versioned, portable label documents."""
from dataclasses import asdict, dataclass, field
import json
import math
from pathlib import Path
from uuid import uuid4

DOTS_PER_MM = 8
MAX_WIDTH_MM = 104.0
MAX_HEIGHT_MM = 300.0
KINDS = {"text", "image", "qr", "barcode"}


@dataclass
class Element:
    kind: str
    x: int = 40
    y: int = 40
    width: int = 400
    height: int = 80
    value: str = "Label text"
    font_size: int = 48
    id: str = field(default_factory=lambda: uuid4().hex)

    def validate(self):
        if self.kind not in KINDS:
            raise ValueError(f"Unknown element type: {self.kind}")
        for name in ("x", "y", "width", "height", "font_size"):
            n = getattr(self, name)
            if type(n) is not int or n < (0 if name in ("x", "y") else 1):
                raise ValueError(f"Invalid element {name}")
        if self.width > 2400 or self.height > 2400 or self.font_size > 600:
            raise ValueError("Element dimensions exceed editor limits")
        if not isinstance(self.value, str) or not isinstance(self.id, str) or not self.id:
            raise ValueError("Invalid element content or ID")


@dataclass
class Label:
    width_mm: float = 101.6
    height_mm: float = 152.4
    gap_mm: float = 3.0
    elements: list[Element] = field(default_factory=list)

    @property
    def size(self):
        return round(self.width_mm * DOTS_PER_MM), round(self.height_mm * DOTS_PER_MM)

    def validate(self):
        for name, low, high in (
            ("width_mm", 10, MAX_WIDTH_MM),
            ("height_mm", 10, MAX_HEIGHT_MM),
            ("gap_mm", 0, 20),
        ):
            n = getattr(self, name)
            if type(n) not in (int, float) or not math.isfinite(n) or not low <= n <= high:
                raise ValueError(f"Invalid {name}: {n}")
        seen = set()
        for e in self.elements:
            e.validate()
            if e.id in seen:
                raise ValueError("Duplicate element ID")
            seen.add(e.id)

    def save(self, path: str | Path):
        self.validate()
        Path(path).write_text(json.dumps({"version": 1, **asdict(self)}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.pop("version", None) != 1:
            raise ValueError("Unsupported label document version")
        data["elements"] = [Element(**e) for e in data.get("elements", [])]
        label = cls(**data)
        label.validate()
        return label
