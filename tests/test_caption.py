import caption as C


def test_band_4_to_1():
    x0, y0, x1, y1 = C.band(1280, 800)
    assert (x1 - x0) == 4 * (y1 - y0) and x0 == 0 and x1 == 1280 and y0 == (800 - 320) // 2
    assert C.SIZE == (1024, 256)


def test_source_bands():
    assert C.band(2560, 1440, C.TOP) == (0, 480, 2560, 1120)
    x0, y0, x1, y1 = C.band(2560, 1440, C.HEADER_TOP, C.HEADER_SIZE)
    assert (y0, y1) == (450, 1182) and C.HEADER_SIZE == (1300, 372)
