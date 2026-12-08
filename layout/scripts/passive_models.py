"""Installed-model evaluation for supported SKY130A passive primitives."""

import re
from math import ceil


def number(path, key):
    match = re.search(rf"(?im)^\s*(?:\+|\.param)\s*{re.escape(key)}\s*=\s*"
                      r"([-+\d.]+(?:e[-+]?\d+)?)([a-z]?)\b", path.read_text())
    if not match:
        raise ValueError(f"No scalar {key} in {path}")
    value, units = match.groups()
    return float(value)*{"":1, "u":1e-6, "n":1e-9, "p":1e-12, "f":1e-15}[units.lower()]


def mim(w, l, coeff):
    dw = coeff["dimension_bias_um"]
    x, y = w+dw, l+dw
    area = coeff["area_F_per_um2"]*x*y
    fringe = 2*coeff["edge_F_per_um"]*(x+y)
    contact_count = x*y/(.17+.25+.140)**2
    return {"model_ff": (area+fringe)*1e15, "area_ff":area*1e15,
            "perimeter_ff":fringe*1e15, "plate_ohm":coeff["m3_ohm_per_square"]*y/x,
            "contact_ohm":coeff["via3_ohm"]/contact_count,
            "symbol_ff":2*w*l+.38*(w+l)}


def iso_length(w, target_ff, coeff):
    dw = coeff["dimension_bias_um"]
    x = w+dw
    a, b = coeff["area_F_per_um2"], 2*coeff["edge_F_per_um"]
    return (target_ff*1e-15-b*x)/(a*x+b)-dw


def precision_poly(w, l, resistance_file, resistor_model):
    sheet = number(resistor_model,"rsheet")
    body = sheet*l/w
    end = -46.62/(w*w)+331.73/w+20.576
    effective_l = l+2*2.08
    substrate = (effective_l*w*number(resistance_file,"crpf_precision")*1e-12 +
                 2*(effective_l+w)*number(resistance_file,"crpfsw_precision_1_1")*1e-6)
    return {"nominal_body_ohm":body, "nominal_end_ohm":end, "nominal_small_signal_ohm":body+end,
            "model_substrate_ff":substrate*1e15}


def current_ratio(limit, settings):
    if not limit:
        return None
    ratings = limit if isinstance(limit, dict) else {"peak":limit}
    currents = {"peak":settings["peak_budget_A"],"average":settings["dc_or_average_A"],
                "rms":settings["rms_A"]}
    ratios = [currents[basis]/rating for basis,rating in ratings.items() if currents[basis] is not None]
    return max(ratios) if ratios else None


def conductor_budget(lengths, metal_data, settings, transition):
    """Return screening sizes with explicit missing-data coverage."""
    peak = settings["peak_budget_A"]
    delta = settings["screen_temperature_C"]-settings["model_nominal_temperature_C"]
    result = {}
    for layer, length in lengths.items():
        sheet, tc1, tc2 = metal_data[layer]
        hot = sheet*(1+tc1*delta+tc2*delta**2)
        ir = hot*length*peak*settings["metal_series_segments"]/settings["metal_drop_budget_V"]
        em_limit = settings["em_current_limits_A_per_um"].get(layer)
        em = current_ratio(em_limit,settings)
        integration = settings["integration_minimum_by_layer_um"].get(layer,0)
        width = ceil(100*max(ir,em or 0,integration,settings["minimum_width_by_layer_um"][layer]))/100
        result[layer] = {"length_um":length,"width_um":width,"ir_width_um":ir,
                         "em_width_um":em,"sheet_hot_ohm_per_square":hot,
                         "peak_drop_V":hot*length*peak/width}
    via = {}
    for layer, (r, tc1, tc2) in transition.items():
        resistance = r*(1+tc1*delta+tc2*delta**2)
        single_drop = resistance*peak
        allowance = settings["transition_drop_budget_V"]/settings["series_transitions"]
        count_ir = ceil(single_drop/allowance)
        limit = settings["via_limits_A_per_cut"].get(layer)
        count = max(count_ir,ceil(current_ratio(limit,settings) or 0),settings["redundant_cuts"])
        via[layer] = {"cuts":count,"cuts_for_ir":count_ir,"peak_drop_V":single_drop/count,
                      "modeled_cut_resistance_ohm":resistance,"current_limit_A_per_cut":limit}
    return {"metal":result,"via":via,"inputs":settings,
            "missing_reliability_data":[key for key in ("rms_A","lifetime_years","em_current_limits_A_per_um",
                                                        "via_limits_A_per_cut") if not settings.get(key)]}
