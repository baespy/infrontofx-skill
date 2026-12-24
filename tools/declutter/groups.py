import re

GROUPS = [
    ('1_signs', [
        r'prop_sign_road_\w+', r'prop_sign_freewayentrance\w*', r'prop_sign_interstate_\w+',
        r'prop_sign_taxi_\w+', r'prop_sign_parking_\w+',
    ]),
    ('2a_furniture', [
        r'prop_bin_\d+[a-z]?', r'prop_bin_\d+open', r'prop_bin_delpiero\w*', r'prop_bin_beach_\w+', r'prop_recyclebin_\w+', r'prop_cs_bin_\w+',
        r'prop_fire_hydrant_\w+', r'prop_news_disp_\w+', r'prop_phonebox_\w+', r'p_phonebox_\w+', r'prop_parknmeter_\w+',
        r'prop_park_ticket_\w+', r'prop_parkingpay',
    ]),
    ('2b_boxes_trash', [
        r'prop_rub_binbag_\w+', r'prop_ld_rub_binbag_\w+', r'prop_rub_litter_\w+', r'prop_rub_boxpile_\w+', r'prop_rub_cardpile_\w+',
        r'prop_cardbordbox_\w+', r'prop_boxpile_\w+', r'prop_rub_pile_\w+',
    ]),
    ('2c_pallets_junk', [
        r'prop_rub_scrap_\w+', r'prop_rub_planks\w*',
        r'prop_rub_cage\w*', r'prop_rub_couch\w*', r'prop_rub_matress\w*', r'prop_rub_tyre\w*',
        r'prop_rub_trolley\w*', r'prop_rub_bike\w*', r'prop_rub_monitor', r'prop_rub_cabinet\w*', r'prop_rub_table\w*',
        r'prop_rub_trainers\w*', r'prop_rub_wheel\w*', r'prop_rub_carpart\w*', r'prop_rub_stool\w*', r'prop_rub_washer\w*',
        r'prop_rub_flotsam\w*', r'prop_rub_chair\w*', r'prop_pallet_\d+[a-z]?', r'prop_pallet_pile_\w+',
    ]),
    ('3_ped_signals', [r'prop_traffic_03[ab]']),
    ('4_traffic_lights', [r'prop_traffic_01[abd]']),
    ('5_street_lights', [r'prop_streetlight_\w+']),
]

AMBIGUOUS = [
    ('dumpster / skip / roll-off container', r'prop_dumpster_\w+|prop_skip_\w+|prop_rub_cont_\w+'),
    ('garage / parking signs', r'prop_parking_sign_\w+'),
    ('bollard', r'prop_bollard_\w+'),
    ('bench', r'prop_bench_\w+'),
    ('bus stop', r'prop_busstop_\w+'),
    ('planter / pot', r'prop_ld_dstplanter\w*|prop_planter_\w+|prop_bush_ivy_0\d_pot'),
    ('electrical box', r'prop_elecbox_\w+'),
    ('post box', r'prop_postbox_\w+'),
    ('ATM / vending (gameplay)', r'prop_atm_\w+|prop_vend_\w+'),
    ('roadwork cones / barriers', r'prop_roadcone\w*|prop_barrier_work\w+|prop_consign_\w+|prop_barrier_wat_\w+'),
    ('delineator / road pole', r'prop_roadpole_\w+'),
    ('old lamp bracket', r'prop_oldlight_\w+'),
    ('crates / wooden boxes (yards, docks)', r'prop_box_wood\w*|prop_am_box_wood\w*|prop_crate_\w+|prop_cratepile_\w+|prop_skid_box_\w+'),
    ('car / bus / rail wrecks (junkyards)', r'prop_rub_\w*wreck\w*|prop_rub_chassis\w*|prop_rub_frklft'),
    ('security / venice / dock signs on walls', r'prop_sign_sec_\w+|prop_venice_sign_\w+|prop_dock_sign\w*|prop_sign_airp_\w+|prop_ld_dstsign\w*'),
]

_G = [(g, re.compile('^(?:' + '|'.join(p) + ')$')) for g, p in GROUPS]
_A = [(a, re.compile('^(?:' + p + ')$')) for a, p in AMBIGUOUS]


def group(name):
    for g, rx in _G:
        if rx.match(name):
            return g
    return None


def ambiguous(name):
    for a, rx in _A:
        if rx.match(name):
            return a
    return None


if __name__ == '__main__':
    assert group('prop_streetlight_01') == '5_street_lights'
    assert group('prop_traffic_01a') == '4_traffic_lights' and group('prop_traffic_03b') == '3_ped_signals'
    assert group('prop_traffic_rail_1a') is None and group('prop_traffic_02a') is None
    assert group('prop_rub_binbag_01') == '2b_boxes_trash' and group('prop_pallet_01a') == '2c_pallets_junk' and group('prop_rub_cont_01a') is None and ambiguous('prop_rub_cont_01a') and group('prop_bin_05a') == '2a_furniture'
    assert group('prop_bin_beach_01a') == '2a_furniture' and group('prop_parking_sign_06') is None and group('prop_rub_carwreck_3') is None
    assert ambiguous('prop_rub_carwreck_3') and ambiguous('prop_dumpster_01a') and group('prop_dumpster_01a') is None
    assert group('prop_sign_road_05za') == '1_signs' and group('prop_sign_sec_01') is None
    print('groups self-test ok')
