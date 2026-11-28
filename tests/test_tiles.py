from anotador.core.tiles import tile_rect, tiles_in_view


def test_tiles_cover_the_visible_area():
    # Página de 2500 x 3000 px, vista de 1200 x 500 px que empieza en (900, 950).
    tiles = tiles_in_view(2500, 3000, (900, 950, 2100, 1450), tile=1000)
    assert tiles == [(0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (2, 1)]


def test_view_on_a_tile_edge_does_not_take_the_next_one():
    assert tiles_in_view(2500, 3000, (0, 0, 1000, 1000), tile=1000) == [(0, 0)]


def test_view_outside_the_page_has_no_tiles():
    assert tiles_in_view(2500, 3000, (-500, 0, -10, 400), tile=1000) == []
    assert tiles_in_view(2500, 3000, (0, 3100, 800, 3500), tile=1000) == []


def test_view_larger_than_page_is_clipped():
    tiles = tiles_in_view(1500, 900, (-100, -100, 5000, 5000), tile=1000)
    assert tiles == [(0, 0), (1, 0)]


def test_edge_tiles_are_cut_to_the_page():
    assert tile_rect((0, 0), 2500, 3000, tile=1000) == (0, 0, 1000, 1000)
    assert tile_rect((2, 2), 2500, 3000, tile=1000) == (2000, 2000, 2500, 3000)
