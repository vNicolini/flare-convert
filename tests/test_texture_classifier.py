from pathlib import Path

from converter import TextureRole
from texture_classifier import classify, group_key, classify_many


def test_classify_diffuse_stem_returns_color():
    result = classify(Path('Urgot_DiffBody.1001.tif'))
    assert result == TextureRole.COLOR


def test_classify_albedo_returns_color():
    result = classify(Path('albedo_basecol.1002.exr'))
    assert result == TextureRole.COLOR


def test_classify_basecolor_returns_color():
    result = classify(Path('baseColor_diffuse.1001.png'))
    assert result == TextureRole.COLOR


def test_classify_sss_scatter_radius_returns_color():
    result = classify(Path('sss_scatter_radius.0042.tif'))
    assert result == TextureRole.COLOR


def test_classify_emissive_returns_color():
    result = classify(Path('emissive_emission_incandescence.png'))
    assert result == TextureRole.COLOR


def test_classify_sheen_coat_returns_color():
    result = classify(Path('sheen_coat.1001.exr'))
    assert result == TextureRole.COLOR


def test_classify_col_returns_color():
    result = classify(Path('color_col_tint_1001.jpg'))
    assert result == TextureRole.COLOR


def test_classify_hdri_stem_returns_hdri():
    result = classify(Path('sky_HDRI.1001.exr'))
    assert result == TextureRole.HDRI


def test_classify_env_returns_hdri():
    result = classify(Path('env_dome_light.2048.exr'))
    assert result == TextureRole.HDRI


def test_classify_skydome_returns_hdri():
    result = classify(Path('skydome_ipl.hdr'))
    assert result == TextureRole.HDRI


def test_classify_ibl_returns_hdri():
    result = classify(Path('ibl_lighting_data.exr'))
    assert result == TextureRole.HDRI


def test_classify_hdr_stem_returns_hdri():
    result = classify(Path('HDRI_map_01.exr'))
    assert result == TextureRole.HDRI


def test_classify_normal_returns_data():
    result = classify(Path('Urgot_NormalBody.1001.tif'))
    assert result == TextureRole.DATA


def test_classify_nrm_short_returns_data():
    result = classify(Path('normal_nrm.1001.tif'))
    assert result == TextureRole.DATA


def test_classify_bump_returns_data():
    result = classify(Path('bump_map.0042.exr'))
    assert result == TextureRole.DATA


def test_classify_disp_returns_data():
    result = classify(Path('disp_height.0001.tif'))
    assert result == TextureRole.DATA


def test_classify_roughness_returns_data():
    result = classify(Path('roughness_mat.1001.png'))
    assert result == TextureRole.DATA


def test_classify_rgh_short_returns_data():
    result = classify(Path('metal_rgh.1002.tif'))
    assert result == TextureRole.DATA


def test_classify_metallic_returns_data():
    result = classify(Path('metallic_tex.1001.exr'))
    assert result == TextureRole.DATA


def test_classify_ao_returns_data():
    result = classify(Path('ambient_occlusion_cavity.1002.png'))
    assert result == TextureRole.DATA


def test_classify_mask_returns_data():
    result = classify(Path('alpha_mask.msk.tif'))
    assert result == TextureRole.DATA


def test_classify_specular_returns_data():
    result = classify(Path('spec_gloss.1001.exr'))
    assert result == TextureRole.DATA


def test_classify_thickness_returns_data():
    result = classify(Path('thickness_curvature.flow.tif'))
    assert result == TextureRole.DATA


def test_classify_mtl_long_returns_data():
    result = classify(Path('metal.1001.png'))
    assert result == TextureRole.DATA


def test_classify_id_returns_data():
    result = classify(Path('id_layer_data.exr'))
    assert result == TextureRole.DATA


def test_classify_opacity_returns_data():
    result = classify(Path('opacity_translucency.1001.tif'))
    assert result == TextureRole.DATA


def test_classify_glossiness_returns_data():
    result = classify(Path('gloss.1002.png'))
    assert result == TextureRole.DATA


def test_classify_aniso_returns_data():
    result = classify(Path('fuzz.aniso.1001.exr'))
    assert result == TextureRole.DATA


def test_classify_transmission_returns_data():
    result = classify(Path('transmission_ior.1002.tif'))
    assert result == TextureRole.DATA


def test_classify_rgbmix_returns_data():
    result = classify(Path('rgbmix.1001.exr'))
    assert result == TextureRole.DATA


def test_classify_uppercase_hdri_keyword_matches():
    """Classification is case-insensitive."""
    result = classify(Path('SKY_HDRI_MAP.1001.tif'))
    assert result == TextureRole.HDRI


def test_classify_uppercase_data_keyword_matches():
    """Classification is case-insensitive."""
    result = classify(Path('NORMAL_BUMP.1001.EXR'))
    assert result == TextureRole.DATA


def test_classify_unrecognised_stem_returns_none():
    result = classify(Path('unknown_texture_name.1001.tif'))
    assert result is None


def test_classify_empty_stem_returns_none():
    result = classify(Path('.1001.tif'))
    assert result is None


def test_classify_only_numbers_returns_none():
    result = classify(Path('1001.2048.exr'))
    assert result is None


# ===========================================================================
# group_key
# ===========================================================================


def test_group_key_strips_one_udim():
    result = group_key(Path('Urgot_DiffBody.1001.tif'))
    assert result == 'Urgot_DiffBody'


def test_group_key_strips_frame_number():
    result = group_key(Path('sky_HDRI_light.0042.exr'))
    assert result == 'sky_HDRI_light'


def test_group_key_keeps_simple_no_numbers():
    result = group_key(Path('diffuse.tif'))
    assert result == 'diffuse'


def test_group_key_strips_multiple_udim_parts():
    result = group_key(Path('char.DirtNormal.1001.2048.exr'))
    assert result == 'char.DirtNormal'


def test_group_key_no_extension_keeps_stem_without_numbers():
    result = group_key(Path('map_name.1001'))
    assert result == 'map_name'


def test_group_key_all_numeric_returns_original_stem():
    result = group_key(Path('1001.2048.tif'))
    assert result == '1001.2048'


def test_group_key_mixed_dots_keeps_text_parts():
    result = group_key(Path('map.1001.normal.2.exr'))
    assert result == 'map.normal.2'


# ===========================================================================
# classify_many
# ===========================================================================


def test_classify_many_returns_dict():
    paths = [Path('a.tif'), Path('b.png')]
    result = classify_many(paths)
    assert isinstance(result, dict)


def test_classify_many_preserves_order():
    paths = [Path('a.tif'), Path('b.exr'), Path('c.png')]
    result = classify_many(paths)
    assert list(result.keys()) == paths


def test_classify_many_produces_correct_roles():
    paths = [
        Path('diffuse_albedo.tif'),
        Path('normal.1001.exr'),
        Path('sky_HDRI.2048.png'),
        Path('unknown_texture.jpg'),
    ]
    result = classify_many(paths)
    assert result[paths[0]] == TextureRole.COLOR
    assert result[paths[1]] == TextureRole.DATA
    assert result[paths[2]] == TextureRole.HDRI
    assert result[paths[3]] is None


# ===========================================================================
# _meaningful_tokens (internal function)
# ===========================================================================

from texture_classifier import _meaningful_tokens


def test_meaningful_tokens_underscore_separated():
    result = _meaningful_tokens('Urgot_DiffBody')
    assert result == ['DiffBody', 'Urgot']


def test_meaningful_tokens_dot_numeric_stripped():
    result = _meaningful_tokens('sky_env_light.0042')
    assert result == ['light', 'env', 'sky']


def test_meaningful_tokens_dash_separated():
    result = _meaningful_tokens('base-color-map')
    assert result == ['map', 'color', 'base']


def test_meaningful_tokens_space_separated():
    result = _meaningful_tokens('roughness metallic')
    assert result == ['metallic', 'roughness']


def test_meaningful_tokens_empty_stem():
    result = _meaningful_tokens('')
    assert result == []


def test_meaningful_tokens_only_numbers_dropped():
    result = _meaningful_tokens('map.1001.normal')
    assert result == ['normal', 'map']
