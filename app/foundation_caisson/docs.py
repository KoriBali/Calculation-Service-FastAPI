"""OpenAPI text and examples for POST /api/foundation-caisson/calculate."""

DESCRIPTION = """
Hitung **Foundation Caisson** (pondasi) tiang design standard 3 (Old Lighting Pole).
Rumus dan aturan dari python_calc, diteruskan apa adanya. Stateless: tidak ada yang disimpan.

### Request
- `pole_request`: body `POST /api/pole/calculate` design standard 3, **persis** seperti
  yang dikirim untuk run tiang. Tiang dihitung ulang di sini.
- `foundation_caissons[]` (minimal 1, `name` unik):
  - `caisson_type`: `ROUND` atau `SQUARE`.
  - `width_a_mm`, `width_b_mm`: ukuran denah, harus sama (ROUND: diameter, SQUARE: sisi).
  - `depth_mm`: kedalaman, 0,5 sampai 5,8 kali ukuran denah.
  - `soil_n_value` (10), `soil_unit_weight_kn_m3` (17), `foundation_unit_weight_kn_m3` (23),
    `ground_reaction_coefficient_factor` (2): boleh tidak dikirim, default python_calc di
    dalam kurung.
- Beban diambil dari posisi **terendah** di `evaluated_positions_m`, pada arah angin dengan
  momen gabungan terbesar. Untuk beban di dasar tiang, sertakan posisi dasar tiang
  (berbeda dengan baseplate, yang selalu dihitung di 0,0 m).

### Response 200
Envelope `{"success": true, "data": {...}}`.
- `schema_version`: `"1.0"`, terpisah dari versi `pole/calculate`.
- `summary.status`: `"OK"`/`"NG"` dari caisson di request ini saja (status tiang tidak
  ikut). `summary.governing`: caisson dengan `utilization_ratio` terbesar.
- `foundation_caissons[]`, urutan sama dengan request:
  - input caisson seperti yang dipakai engine (default ikut tampil);
  - `evaluation_height_m`, `wind_case`, `horizontal_load_n`, `combined_moment_nm`: beban dan asalnya;
  - `calculation_method`: `TRIANGULAR`, atau `TRAPEZOIDAL` bila persamaan β tidak punya solusi;
  - `soil_coefficients`: sudut geser, koefisien tekanan tanah pasif, koefisien reaksi tanah;
  - `beta_solver`: hasil dan jejak pencarian β (`null` bila tidak ada solusi);
  - `calculation_values`: nilai antara, K1 sampai K3, dan sudut rotasi. Nilai yang hanya
    dipakai metode lain `null`;
  - `stability_demand` (h・θ), `stability_capacity` (2.4・L・γ・Kp/KH),
    `utilization_ratio` (demand / capacity), `limit_ratio` 1.0, `status`;
  - `recommendation`: ukuran yang disarankan engine untuk beban dan tanah yang sama
    (`width_a_mm`, `width_b_mm`, `depth_mm`, `utilization_ratio`, `target_ratio` 0.9, `status`).
    `null` bila tidak ditemukan. Tidak mengubah hasil, status, maupun `summary` caisson.

**Recommendation** adalah ukuran pertama dengan `utilization_ratio` < `target_ratio`. Pencarian
mulai dari ukuran denah input dan kedalaman minimum, naik per 100 mm. Bila batas 5,8 kali ukuran
denah terlewati, ukuran denah naik 100 mm. Ukuran denah tidak pernah diperkecil. Selalu dicari,
juga saat input OK, sehingga kedalamannya bisa lebih kecil dari input.

**Angka tidak dibulatkan.** Berbeda dengan endpoint lain, python_calc hanya membulatkan
koefisien reaksi tanah; nilai lain presisi penuh dan dikirim apa adanya.

**Status caisson:** OK hanya bila `utilization_ratio` **< 1.0** (aturan python_calc). Salin
`status`, jangan membandingkan ratio sendiri.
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
    "case3_round_and_square": {
        "summary": "Case 3 + Round + Square",
        "value": {
            "pole_request": _CASE_3_POLE,
            "foundation_caissons": [
                {"name": "F-1", "caisson_type": "ROUND", "width_a_mm": 1000, "width_b_mm": 1000,
                 "depth_mm": 2100},
                {"name": "F-2", "caisson_type": "SQUARE", "width_a_mm": 700, "width_b_mm": 700,
                 "depth_mm": 1700, "soil_n_value": 10, "soil_unit_weight_kn_m3": 17,
                 "foundation_unit_weight_kn_m3": 23, "ground_reaction_coefficient_factor": 2},
            ],
        },
    },
}

RESPONSES = {
    200: {"description": "Hasil perhitungan Foundation Caisson. Struktur `data` dijelaskan di deskripsi endpoint."},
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
            "juga 422: bila penyebabnya satu caisson (mis. aturan ukuran), `errors[].field` "
            "menunjuk caisson itu; bila penyebabnya tiang, hanya `message`."
        ),
        "content": {
            "application/json": {
                "example": {
                    "success": False,
                    "message": "Caisson depth_mm must be at least one-half of the shortest plan size",
                    "errors": [
                        {
                            "field": "foundation_caissons.0",
                            "message": "Caisson depth_mm must be at least one-half of the shortest plan size",
                            "type": "calculation_input",
                        }
                    ],
                }
            }
        },
    },
}
