"""Shared monochrome outlines, palette indices and OpenType substitutions."""

from enum import IntEnum
from itertools import groupby
from operator import itemgetter
from string import ascii_letters, digits

from fontTools.colorLib.builder import buildCOLR, buildCPAL, populateCOLRv0
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.otlLib.maxContextCalc import maxCtxFont
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables


class Role(IntEnum):
    KEYWORD = 0
    STRING = 1
    COMMENT = 2
    NUMBER = 3
    CALL = 4
    TYPE = 5
    VALUE = 6


# The first palette is for apps with no palette picker. Others target a named surface.
PALETTES = (
    ("Duplex", 0, "ce4165 17865b 757575 2577c9 9a53d7 ad6409 0a8193"),
    ("Paper", 1, "ac204d 06714f 626976 005aba 7041b7 914900 006b7d"),
    ("Ink", 2, "ff829e 89e3ac a2abbc 84bdff c6a2ff f4bf7d 69d5e5"),
    ("Clay", 1, "a03227 436422 70604f 2452a2 894579 814200 18616d"),
    ("Lagoon", 2, "f7a1db 83decf 9baec9 ffc280 b6b4ff dce77c 78caff"),
    ("Signal", 2, "ffd477 70ecb8 acc4ce 9dd8ff f6aef5 ffaf91 92ddff"),
)

IDENT = ascii_letters + digits + "_$"
FOREGROUND = 0xFFFF


def rgba(rgb):
    r, g, b = bytes.fromhex(rgb)
    return (r / 255, g / 255, b / 255, 1.0)


def share_layers(font: TTFont, *, first_use=False) -> None:
    """Group identical paint records without changing the order of base glyphs."""
    colr = font["COLR"]
    table = otTables.COLR()
    table.Version = 0
    layers = {
        name: [(layer.name, layer.colorID) for layer in records]
        for name, records in colr.ColorLayers.items()
    }
    glyph_ids = font.getReverseGlyphMap()
    populateCOLRv0(table, layers, glyph_ids)
    records = table.BaseGlyphRecordArray.BaseGlyphRecord
    original = table.LayerRecordArray.LayerRecord

    # Group by palette so neighboring layer indices form compressible runs.
    def order(record):
        layer = original[record.FirstLayerIndex]
        return layer.PaletteIndex, 0 if first_use else glyph_ids[layer.LayerGlyph]

    indices = {}
    unique = []
    for record in sorted(records, key=order):
        if record.NumLayers != 1:
            raise ValueError("Expected one color layer per glyph")
        layer = original[record.FirstLayerIndex]
        key = layer.LayerGlyph, layer.PaletteIndex
        if key not in indices:
            indices[key] = len(unique)
            unique.append(layer)
        record.FirstLayerIndex = indices[key]
    table.LayerRecordArray.LayerRecord = unique
    table.LayerRecordCount = len(unique)
    colr.table = table


class Rules:
    def __init__(self, font: TTFont, *, labels=True):
        self.font = font
        self.labels = labels
        self.cmap = {chr(cp): name for cp, name in font.getBestCmap().items()}
        mapped = set(self.cmap.values())
        self.alphabet = [
            g
            for g in font.getGlyphOrder()
            if g in mapped and font["hmtx"][g][0] and g not in {"uni2028", "uni2029"}
        ]
        self.layers = {}
        self.bases = {}
        self.definitions = []
        self.passes = []
        self.group(
            "word", self.names(ch for ch in self.cmap if ch.isalnum() or ch in "_$")
        )

    def names(self, chars):
        return list(dict.fromkeys(self.cmap[c] for c in chars))

    def group(self, label, names):
        self.definitions.append(f"@{label} = [{' '.join(names)}];")

    def variants(
        self,
        tag: str,
        role: Role | None,
        chars=None,
        *,
        word_ends=False,
        aliases=False,
        borrow=None,
    ):
        # Matched input and output orders let OpenType encode contiguous
        # substitutions as a single offset instead of a list of glyph IDs.
        bases = (
            self.alphabet
            if chars is None
            else sorted(self.names(chars), key=self.font.getGlyphID)
        )
        if aliases:
            included = set(bases)
            bases.extend(g for g in self.alphabet if self.bases.get(g) in included)
        glyf = self.font["glyf"]
        source, target = f"src{tag}", f"v{tag}"
        copies = []
        for previous in bases:
            name = f"{previous}.{tag}"
            # A language-specific delimiter can reuse the colored glyph of
            # its base once the delimiter is inside a string or comment.
            base = self.bases.get(previous, previous)
            if borrow and f"{base}.{borrow}" in self.bases:
                copies.append(f"{base}.{borrow}")
                continue
            if previous != base:
                copies.append(f"{base}.{tag}")
                continue
            self.bases[name] = base
            pen = TTGlyphPen(glyf)
            if glyf[base].numberOfContours:
                # Route plain and colored text through the same rasterizer. The
                # foreground sentinel follows the app's text color, even on selection.
                self.layers[name] = [(base, FOREGROUND if role is None else int(role))]
            if glyf[base].isComposite():
                # Reuse the parts rather than nesting accented forms. A monochrome
                # renderer still needs the original component offsets at every weight.
                glyf[name] = glyf[base]
                if "gvar" in self.font:
                    variations = self.font["gvar"].variations
                    variations[name] = variations[base]
            else:
                if glyf[base].numberOfContours:
                    pen.addComponent(base, (1, 0, 0, 1, 0, 0))
                glyf[name] = pen.glyph()
            self.font["hmtx"][name] = self.font["hmtx"][base]
            copies.append(name)
        self.group(source, bases)
        self.group(target, copies)
        substitutions = f"sub @{source} by @{target};"
        if word_ends:
            self.group(f"end{tag}", [f"{base}.Call" for base in bases])
            substitutions += f" sub @end{tag} by @{target};"
            if tag == "Key":
                self.group("sqlEnd", [f"{base}.Hint" for base in bases])
                substitutions += " sub @sqlEnd by @vKey; sub @vMaybe by @confirmed;"
        self.definitions.append(f"lookup to{tag} {{ {substitutions} }} to{tag};")
        return copies

    def option(self, tag, label, body):
        names = f'featureNames {{ name "{label}"; }};' if self.labels else ""
        self.definitions.append(f"feature {tag} {{ {names} {body} }} {tag};")

    def stage(self, body: str, feature: str = "calt"):
        self.passes.append((feature, body))

    def scan(self, name: str, body: str, feature: str = "calt"):
        self.stage(
            f"lookup {name} {{ lookupflag IgnoreMarks; {body} }} {name};", feature
        )

    def _extend_anchors(self):
        if "GPOS" not in self.font:
            return
        # The variants are appended in glyph-ID order, as required by Coverage.
        classes = self.font["GDEF"].table.GlyphClassDef.classDefs
        for name, base in self.bases.items():
            if base in classes:
                classes[name] = classes[base]
        for lookup in self.font["GPOS"].table.LookupList.Lookup:
            if lookup.LookupType != 4:
                continue
            for table in lookup.SubTable:
                names = table.BaseCoverage.glyphs
                records = table.BaseArray.BaseRecord
                anchors = dict(zip(names, records, strict=True))
                for name, base in self.bases.items():
                    if base in anchors:
                        names.append(name)
                        records.append(anchors[base])
                table.BaseArray.BaseCount = len(records)

    def compile(self):
        font = self.font
        font.getReverseGlyphMap(rebuild=True)
        source = [
            "languagesystem DFLT dflt; languagesystem latn dflt; languagesystem cyrl dflt;",
            *self.definitions,
        ]
        for tag, group in groupby(self.passes, key=itemgetter(0)):
            source.append(f"feature {tag} {{")
            source.extend(body for _, body in group)
            source.append(f"}} {tag};")
        addOpenTypeFeaturesFromString(font, "\n".join(source), tables=["GSUB", "name"])
        self._extend_anchors()
        font["OS/2"].usMaxContext = maxCtxFont(font)
        font["COLR"] = buildCOLR(self.layers, version=0)
        font["CPAL"] = buildCPAL(
            [[rgba(c) for c in row.split()] for _, _, row in PALETTES],
            paletteTypes=[kind for _, kind, _ in PALETTES],
            paletteLabels=[name for name, _, _ in PALETTES] if self.labels else None,
            paletteEntryLabels=[role.name.title() for role in Role]
            if self.labels
            else None,
            nameTable=font["name"],
        )
        names = font["name"]
        names.names = [record for record in names.names if record.platformID != 1]
