#!/usr/bin/env python3
"""The map's caption picture T_RG_Caption (CaptionImage of the Mod_LevelTable row, also AltMapsUI's start bar picture): a full-width
4:1 band, 1024 x 256 (the Mods list under Additional Modes squeezes the picture into a 4:1 card). Written to
assets/roseglade/T_RG_Caption.png (committed); inside the editor the same file is imported (UI texture group, never streamed).
gen_textures.py does not touch it.

Source since 2026-12-26: the owner's game screenshot 20261226004433_1.jpg (pavilion with climbing roses, a rose in front; 2560 x 1440,
no HUD), copied to assets/roseglade/caption_source.jpg; band y 480..1120 (TOP 1/3), finial to the pavilion's foot. From the same shot the
Nexus header release/nexus/header-1300x372.jpg (band y 450..1182, HEADER_TOP). Before: an editor capture (shots_glade.json, "caption").
Remake: build/venv/bin/python scripts/roseglade/caption.py [<screenshot> [top fraction]]   (no argument: SHOT and TOP, and the header)
Inside the editor (edtest.sh): imports the picture as T_RG_Caption."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rg import ASSETS, REPO
PNG = os.path.join(ASSETS, "T_RG_Caption.png")
SIZE = (1024, 256)
SHOT = os.path.join(ASSETS, "caption_source.jpg")   # copy of the screenshot, committed
TOP = 1.0 / 3.0                                     # band y 480..1120 of 1440
HEADER = os.path.join(REPO, "release", "nexus", "header-1300x372.jpg")
HEADER_SIZE, HEADER_TOP = (1300, 372), 0.3125       # band y 450..1182 of 1440


def band(w, h, top=None, size=SIZE):
    """(x0, y0, x1, y1) of the full-width band (aspect of size) of a w x h picture, its top edge at the fraction top of the height (None: centred)."""
    ch = w * size[1] // size[0]
    y = (h - ch) // 2 if top is None else min(h - ch, int(round(float(top) * h)))
    return 0, y, w, y + ch


def make(shot=SHOT, top=TOP, out=PNG):
    from PIL import Image
    im = Image.open(shot).convert("RGB")
    im.crop(band(*im.size, top)).resize(SIZE, Image.LANCZOS).save(out)
    print("caption", out, SIZE, "from", shot, "band", band(*im.size, top))


def make_header(shot=SHOT, top=HEADER_TOP, out=HEADER):
    from PIL import Image
    im = Image.open(shot).convert("RGB"); b = band(*im.size, top, HEADER_SIZE)
    im.crop(b).resize(HEADER_SIZE, Image.LANCZOS).save(out, quality=92)
    print("header", out, HEADER_SIZE, "band", b)


def import_caption():
    """Editor: T_RG_Caption into the kit (UI texture group, never streamed: a plain import streamed it in an earlier map build 41)."""
    import unreal
    from rg import TEX
    task = unreal.AssetImportTask(); task.set_editor_property("filename", PNG)
    task.set_editor_property("destination_path", TEX); task.set_editor_property("destination_name", "T_RG_Caption")
    task.set_editor_property("automated", True); task.set_editor_property("replace_existing", True); task.set_editor_property("save", False)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    t = unreal.load_asset(TEX + "/T_RG_Caption")
    if not t: unreal.log_error("EDTEST FAIL T_RG_Caption not imported"); raise SystemExit(1)
    t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI); t.set_editor_property("never_stream", True)
    unreal.EditorAssetLibrary.save_asset(TEX + "/T_RG_Caption", only_if_is_dirty=False)
    unreal.log_warning("EDTEST PASS caption imported")


if __name__ == "__main__":
    try:
        import unreal  # noqa: F401  (inside the editor: import)
        import_caption()
    except ImportError:
        make(*sys.argv[1:3])
        if len(sys.argv) == 1: make_header()
