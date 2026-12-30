"""DXF R12 (AC1009) writer for the detail atlas.

R12 is chosen deliberately: it is the dialect every shop, every CNC post-processor
and every viewer reads without a converter.  Units are millimetres
(``$INSUNITS = 4``) and the layer table carries the ISO 128 line weights.
"""

from __future__ import annotations

from ..detail.drawing import LAYER_STYLES, Sheet


def _pair(code: int, value: object) -> list[str]:
    if isinstance(value, float):
        return [str(code), f"{value:.4f}"]
    return [str(code), str(value)]


def sheet_to_dxf(sheet: Sheet, author: str = "MEGATRANSIT") -> str:
    out: list[str] = []

    def emit(*pairs: list[str]) -> None:
        for pair in pairs:
            out.extend(pair)

    # -- header ------------------------------------------------------------
    emit(_pair(0, "SECTION"), _pair(2, "HEADER"))
    emit(_pair(9, "$ACADVER"), _pair(1, "AC1009"))
    emit(_pair(9, "$INSUNITS"), _pair(70, 4))
    emit(_pair(9, "$EXTMIN"), _pair(10, 0.0), _pair(20, 0.0), _pair(30, 0.0))
    emit(_pair(9, "$EXTMAX"), _pair(10, sheet.width), _pair(20, sheet.height),
         _pair(30, 0.0))
    emit(_pair(9, "$LIMMIN"), _pair(10, 0.0), _pair(20, 0.0))
    emit(_pair(9, "$LIMMAX"), _pair(10, sheet.width), _pair(20, sheet.height))
    emit(_pair(0, "ENDSEC"))

    # -- tables ------------------------------------------------------------
    emit(_pair(0, "SECTION"), _pair(2, "TABLES"))
    emit(_pair(0, "TABLE"), _pair(2, "LTYPE"), _pair(70, 1))
    emit(_pair(0, "LTYPE"), _pair(2, "CONTINUOUS"), _pair(70, 0),
         _pair(3, "Solid line"), _pair(72, 65), _pair(73, 0), _pair(40, 0.0))
    emit(_pair(0, "ENDTAB"))

    emit(_pair(0, "TABLE"), _pair(2, "LAYER"), _pair(70, len(LAYER_STYLES)))
    for name, (weight, colour) in LAYER_STYLES.items():
        emit(_pair(0, "LAYER"), _pair(2, name), _pair(70, 0), _pair(62, colour),
             _pair(6, "CONTINUOUS"), _pair(370, int(round(weight * 100))))
    emit(_pair(0, "ENDTAB"))
    emit(_pair(0, "ENDSEC"))

    # -- entities ----------------------------------------------------------
    emit(_pair(0, "SECTION"), _pair(2, "ENTITIES"))
    for entity in sheet.entities:
        kind = entity["type"]
        layer = _pair(8, entity["layer"])
        if kind == "line":
            a, b = entity["a"], entity["b"]
            emit(_pair(0, "LINE"), layer,
                 _pair(10, a[0]), _pair(20, a[1]), _pair(30, 0.0),
                 _pair(11, b[0]), _pair(21, b[1]), _pair(31, 0.0))
        elif kind == "circle":
            c = entity["c"]
            emit(_pair(0, "CIRCLE"), layer, _pair(10, c[0]), _pair(20, c[1]),
                 _pair(30, 0.0), _pair(40, float(entity["r"])))
        elif kind in ("solid", "polygon"):
            pts = list(entity["p"])
            if kind == "polygon" and pts:
                pts = pts + [pts[0]]
            for i in range(len(pts) - 1):
                p0, p1 = pts[i], pts[i + 1]
                emit(_pair(0, "SOLID"), layer,
                     _pair(10, p0[0]), _pair(20, p0[1]), _pair(30, 0.0),
                     _pair(11, p1[0]), _pair(21, p1[1]), _pair(31, 0.0),
                     _pair(12, p0[0]), _pair(22, p0[1]), _pair(32, 0.0),
                     _pair(13, p1[0]), _pair(23, p1[1]), _pair(33, 0.0))
        elif kind == "text":
            p = entity["p"]
            anchor = str(entity.get("anchor", "start"))
            just = {"start": 0, "middle": 1, "end": 2}[anchor]
            emit(_pair(0, "TEXT"), layer, _pair(10, p[0]), _pair(20, p[1]),
                 _pair(30, 0.0), _pair(40, float(entity["h"])),
                 _pair(1, entity["t"]), _pair(72, just),
                 _pair(11, p[0]), _pair(21, p[1]), _pair(31, 0.0))
    emit(_pair(0, "ENDSEC"))
    emit(_pair(0, "EOF"))
    return "\n".join(out) + "\n"


__all__ = ["sheet_to_dxf"]
