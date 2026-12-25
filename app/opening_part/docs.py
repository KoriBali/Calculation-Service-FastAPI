"""OpenAPI text and examples for POST /api/opening-part/calculate."""

DESCRIPTION = """
Hitung kekuatan **bukaan (opening part)** pada tiang design standard 3 (Old Lighting
Pole). Rumus dari python_calc (port VBA `Opening_Part_Box_Type.bas`,
`Opening_Part_R_Type.bas`, dan Smart Opening). Stateless: tidak ada yang disimpan.

### Request
- `pole_request`: body `POST /api/pole/calculate` design standard 3, **persis** seperti
  yang dikirim untuk run tiang. Tiang dihitung ulang di sini, jadi momen dan penampang
  bukaan berasal dari tiang yang sama dengan report tiang.
- `opening_parts[]` (minimal 1, `name` unik), union pada `opening_type`:
  - `BOX`: `opening_width_mm`, `box_width_mm`, `box_dehaba_mm`, `box_thickness_mm`
    (2 × tebal < lebar box).
  - `R_TYPE`: `opening_width_mm`.
  - `SMART`: `opening_width_mm`, `flat_bar_thickness_mm`, `flat_bar_length_mm`,
    `flat_bar_distance_mm` (jarak > 2 × tebal flat bar).
  - `TOTSURESU`, `STRESS_RELIEF`: belum punya rumus, ditolak 422 pada `opening_type`.
  - Semua tipe: `name`, `evaluation_height_m` (base ≤ tinggi < puncak tiang),
    `moment_source`.
- Diameter, tebal, material, dan allowable **tidak dikirim**: diambil dari tiang di
  `evaluation_height_m`. Momen = momen gabungan angin lurus 90° di posisi cek terendah
  `pole_request.evaluated_positions_m` (`LOWEST_EVALUATED_HEIGHT`) atau di tinggi bukaan
  (`ACTUAL_OPENING_HEIGHT`).

### Response 200
Envelope `{"success": true, "data": {...}}`. Semua angka sudah final.
- `schema_version`: `"1.0"`, terpisah dari versi `pole/calculate`.
- `summary.status`: `"OK"`/`"NG"` dari bukaan di request ini saja (status tiang tidak
  ikut). `summary.governing`: bukaan dengan `utilization_ratio` terbesar.
- `opening_parts[]`, urutan sama dengan request:
  - input bukaan (`opening_type`, `evaluation_height_m`, `moment_source`, ukuran bukaan);
  - `moment_evaluation_height_m`, `max_bending_moment_nm`: dari mana momen diambil;
  - `pole_name`, `material`, `pole_diameter_mm`, `pole_thickness_mm`: tiang di tinggi bukaan;
  - `geometry`: R, R0, sudut (rad), serta c..h dan sin/cos sudut (Box), h/g (R-Type), atau
    titik potong, titik berat, dan luas tiang terpotong serta flat bar (Smart);
  - `section_properties`: Ix/Iy dan Zx/Zy1/Zy2 (Box: per bagian dan gabungan; Smart: juga
    jarak serat terluar x, y1, y2);
  - `governing_section_modulus_name` / `_cm3` = min(Zx, Zy1, Zy2);
  - `bending_stress_n_mm2` = momen / Z penentu, `allowable_stress_n_mm2`,
    `utilization_ratio` = stress / allowable (python_calc: `safety_factor`),
    `limit_ratio` 1.0, `status` OK bila ratio ≤ 1.0;
  - `engineering_note`: catatan report (bahasa Jepang) dari python_calc;
  - `equations`: persamaan momen angin di `moment_evaluation_height_m`, bentuknya sama
    dengan `evaluated_positions[].equations` di `pole/calculate`. Hanya momen angin; stress
    opening memakai momen gabungan `max_bending_moment_nm`.

Pembulatan: nilai yang dibulatkan python_calc (R/R0, sudut Box dan R-Type, Ix/Iy, Z,
stress, ratio) dikirim apa adanya. Nilai yang python_calc biarkan presisi penuh (Box c..h,
R-Type h dan g, R-Type Iy, geometri Smart) dibulatkan di sini **untuk tampilan saja**:
panjang dan luas 2 desimal, sudut Smart 3 desimal. Z, stress, dan ratio tetap dari engine,
jadi tidak bisa dihitung ulang persis dari geometri yang ditampilkan.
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
    "case3_box_and_r_type": {
        "summary": "Case 3 + Box (python_calc manual_check) + R-Type",
        "value": {
            "pole_request": _CASE_3_POLE,
            "opening_parts": [
                {"name": "Box Type Opening Part", "opening_type": "BOX", "evaluation_height_m": 0.45,
                 "moment_source": "LOWEST_EVALUATED_HEIGHT", "opening_width_mm": 130,
                 "box_width_mm": 150, "box_dehaba_mm": 15, "box_thickness_mm": 4.5},
                {"name": "R-Type Opening Part", "opening_type": "R_TYPE", "evaluation_height_m": 1.2,
                 "moment_source": "ACTUAL_OPENING_HEIGHT", "opening_width_mm": 80},
            ],
        },
    },
    "case3_box_and_smart": {
        "summary": "Case 3 + Box + Smart (python_calc manual_check)",
        "value": {
            "pole_request": _CASE_3_POLE,
            "opening_parts": [
                {"name": "Box Type Opening Part", "opening_type": "BOX", "evaluation_height_m": 0.45,
                 "moment_source": "LOWEST_EVALUATED_HEIGHT", "opening_width_mm": 130,
                 "box_width_mm": 150, "box_dehaba_mm": 15, "box_thickness_mm": 4.5},
                {"name": "Smart Opening Type", "opening_type": "SMART", "evaluation_height_m": 0.45,
                 "moment_source": "LOWEST_EVALUATED_HEIGHT", "opening_width_mm": 130,
                 "flat_bar_thickness_mm": 6, "flat_bar_length_mm": 60, "flat_bar_distance_mm": 155},
            ],
        },
    },
}

RESPONSES = {
    200: {"description": "Hasil perhitungan bukaan. Struktur `data` dijelaskan di deskripsi endpoint."},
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
            "juga 422: bila penyebabnya satu bukaan, `errors[].field` menunjuk bukaan itu; "
            "bila penyebabnya tiang, hanya `message`."
        ),
        "content": {
            "application/json": {
                "example": {
                    "success": False,
                    "message": "Input tidak valid",
                    "errors": [
                        {
                            "field": "opening_parts.1.opening_type",
                            "message": (
                                "Value error, opening_type TOTSURESU has no formula yet; "
                                "use BOX, R_TYPE or SMART"
                            ),
                            "type": "value_error",
                        }
                    ],
                }
            }
        },
    },
}
