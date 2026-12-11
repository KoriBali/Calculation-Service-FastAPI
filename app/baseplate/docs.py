"""OpenAPI text and examples for POST /api/baseplate/calculate."""

DESCRIPTION = """
Hitung **baseplate** (plate dasar dan anchor bolt) tiang design standard 3 (Old Lighting
Pole). Rumus dari python_calc. Stateless: tidak ada yang disimpan.

### Request
- `pole_request`: body `POST /api/pole/calculate` design standard 3, **persis** seperti
  yang dikirim untuk run tiang. Tiang dihitung ulang di sini.
- `baseplates[]` (minimal 1, `name` unik), union pada `baseplate_type`:
  - `SQUARE_4_RIB_4_BOLT`: `width_mm`, `bolt_pitch_mm` (pitch < lebar).
  - `SQUARE_8_RIB_4_BOLT`, `SQUARE_8_RIB_8_BOLT`: seperti di atas, plus `rib_angle_deg`
    (0 < sudut < 180, tidak dikirim = 45).
  - `ROUND_4_RIB_4_BOLT`: `diameter_mm`, `pitch_circle_diameter_mm` (PCD < diameter).
    Diameter plate harus lebih besar dari diameter tiang di 0 m.
  - `TAFUBASE`, `STRONGBASE`, `N_BASE`: belum punya rumus, ditolak 422 pada `baseplate_type`.
  - Semua tipe: `name`, `plate_thickness_mm`, `bolt_diameter_mm`, `concrete_strength_n_mm2`
    (18, 21, atau 24; tidak dikirim = 18).
- Baseplate **selalu** dihitung di 0,0 m: momen = momen gabungan terbesar dari semua arah
  angin di 0,0 m (posisi 0,0 m tidak perlu ada di `evaluated_positions_m`), diameter =
  diameter tiang di 0,0 m. Aturan python_calc, tidak bergantung pada `base_elevation_m`.

### Response 200
Envelope `{"success": true, "data": {...}}`. Semua angka sudah final (dibulatkan python_calc).
- `schema_version`: `"1.0"`, terpisah dari versi `pole/calculate`.
- `summary.status`: `"OK"`/`"NG"` dari baseplate di request ini saja (status tiang tidak
  ikut). `summary.governing`: check dengan `utilization_ratio` terbesar (`name`, `check`).
- `baseplates[]`, urutan sama dengan request:
  - input baseplate seperti yang dipakai engine (default ikut tampil);
  - `evaluation_height_m` (0,0), `wind_case` asal momen, `pole_name`, `pole_diameter_mm`,
    `max_combined_moment_nm`;
  - `geometry`: ukuran turunan per tipe (nama field python_calc);
  - `anchor_bolt`: jumlah bolt, luas, gaya tarik per bolt, tegangan lekat, panjang anchor
    (hitung, 20d, minimum);
  - `plate`: `bending_effect_value` dan `bending_effect_unit` (`N.mm` untuk Square 4 rib,
    `N.m/m` untuk tipe lain);
  - `checks[]`: `anchor_tension` (allowable 180) dan `plate_bending` (allowable 235), masing-masing
    `stress_n_mm2`, `allowable_stress_n_mm2`, `utilization_ratio`, `limit_ratio` 1.0, `status`;
  - `status`: OK bila kedua check OK.

**Status baseplate:** OK hanya bila `utilization_ratio` **< 1.0** (aturan python_calc). Ratio
tepat 1.0 adalah NG, berbeda dengan tiang dan opening part (OK bila ≤ 1.0). Salin `status`,
jangan membandingkan ratio sendiri.
"""

_CASE_3_POLE = {
    "design_standard": 3,
    "wind_speed_m_s": 60,
    "air_density_kg_m3": 1.23,
    "poles": [
        {"name": "Pole-2", "pole_type": "Straight", "material": "STK400", "top_elevation_m": 0.1,
         "diameter_lower_mm": 175, "thickness_lower_mm": 4},
        {"name": "Pole-1", "pole_type": "Taper", "material": "STK400", "top_elevation_m": 10.1,
         "diameter_lower_mm": 175, "thickness_lower_mm": 4, "diameter_upper_mm": 75, "thickness_upper_mm": 4},
    ],
    "overhead_wires": [
        {"name": "OHW-1", "mass_per_length_kg_m": 0.19, "diameter_mm": 11.5, "elevation_m": 6,
         "span_length_m": 10, "sag_ratio_percent": 3, "base_wind_coefficient": 1.0},
    ],
    "arms": [
        {"name": "Arm-1", "material": "STK400", "diameter_mm": 60.5, "thickness_mm": 3.8,
         "total_length_m": 0.18, "exposed_length_m": 0.18, "installation_height_m": 10.1,
         "objects": [
             {"name": "AO-11", "object_type": "Omni", "front_area_m2": 0.13, "mass_per_unit_kg": 14,
              "horizontal_load_distance_m": 0.18, "base_wind_coefficient": 1.0, "quantity": 1},
         ]},
    ],
    "evaluated_positions_m": [0.0],
}

REQUEST_EXAMPLES = {
    "case3_square_and_round": {
        "summary": "Case 3 + Square 4 rib (python_calc manual_check) + Round 4 rib",
        "value": {
            "pole_request": _CASE_3_POLE,
            "baseplates": [
                {"name": "BP-1", "baseplate_type": "SQUARE_4_RIB_4_BOLT", "width_mm": 350,
                 "bolt_pitch_mm": 250, "plate_thickness_mm": 25, "bolt_diameter_mm": 24,
                 "concrete_strength_n_mm2": 18},
                {"name": "BP-2", "baseplate_type": "ROUND_4_RIB_4_BOLT", "diameter_mm": 450,
                 "pitch_circle_diameter_mm": 350, "plate_thickness_mm": 22, "bolt_diameter_mm": 24,
                 "concrete_strength_n_mm2": 18},
            ],
        },
    },
}

RESPONSES = {
    200: {"description": "Hasil perhitungan baseplate. Struktur `data` dijelaskan di deskripsi endpoint."},
    400: {
        "description": "Body bukan JSON object (JSON rusak, kosong, atau berupa list).",
        "content": {
            "application/json": {
                "example": {"success": False, "message": "Request body harus berupa JSON object"}
            }
        },
    },
    422: {
        "description": (
            "Input tidak valid; `errors[].field` menunjuk field yang salah (`pole_request.*` "
            "sama seperti `pole/calculate`). Input yang lolos schema tetapi ditolak engine "
            "juga 422: bila penyebabnya satu baseplate, `errors[].field` menunjuk baseplate itu; "
            "bila penyebabnya tiang, hanya `message`."
        ),
        "content": {
            "application/json": {
                "example": {
                    "success": False,
                    "message": "Input tidak valid",
                    "errors": [
                        {
                            "field": "baseplates.0.baseplate_type",
                            "message": (
                                "Value error, baseplate_type TAFUBASE has no formula yet; use "
                                "SQUARE_4_RIB_4_BOLT, SQUARE_8_RIB_4_BOLT, SQUARE_8_RIB_8_BOLT "
                                "or ROUND_4_RIB_4_BOLT"
                            ),
                            "type": "value_error",
                        }
                    ],
                }
            }
        },
    },
}
