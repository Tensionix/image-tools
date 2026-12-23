import pytest
from PIL import Image, ImageChops

from system_core.image_tools.pdf_utils import _render_page, fitz


def test_pdf_render_respects_pixel_limit_before_creating_canvas(monkeypatch):
    monkeypatch.setattr(Image, 'MAX_IMAGE_PIXELS', 1000)
    with fitz.open() as doc:
        page = doc.new_page(width=100, height=100)
        with pytest.raises(Image.DecompressionBombError):
            _render_page(page, 72, tile=50)


@pytest.mark.parametrize('rotation', [0, 90, 180, 270])
def test_pdf_render_tile_boundaries_and_rotation(rotation):
    with fitz.open() as doc:
        page = doc.new_page(width=181, height=127)
        page.draw_rect((0, 0, 181, 127), fill=(0.2, 0.6, 0.9), color=None)
        page.draw_rect((23, 33, 129, 111), fill=(1, 0, 0), color=None, fill_opacity=0.5)
        page.set_rotation(rotation)
        whole = _render_page(page, 151)
        tiled = _render_page(page, 151, tile=100)
        assert whole.size == tiled.size
        assert tiled.getpixel((130, 130)) != tiled.getpixel((10, 10))
        assert ImageChops.difference(whole, tiled).getbbox() is None
