"""OpenAPI text and examples for POST /api/structure/calculate."""

from app.baseplate.docs import REQUEST_EXAMPLES as BASEPLATE_EXAMPLES
from app.foundation_caisson.docs import REQUEST_EXAMPLES as FOUNDATION_CAISSON_EXAMPLES
from app.opening_part.docs import REQUEST_EXAMPLES as OPENING_PART_EXAMPLES

DESCRIPTION = """
Hitung **tiang, opening part, baseplate, dan Foundation Caisson** design standard 3 (Old
Lighting Pole) dalam satu call. Isinya sama persis dengan memanggil
`POST /api/pole/calculate`, `POST /api/opening-part/calculate`,
`POST /api/baseplate/calculate`, dan `POST /api/foundation-caisson/calculate` satu per satu
dengan `pole_request` yang sama, kecuali simbol H di persamaan momen tiang: di sini tinggi
opening ikut diberi nomor, supaya satu gambar berlaku untuk seluruh report. Stateless: tidak
ada yang disimpan.

### Request
- `pole_request`: body `POST /api/pole/calculate` design standard 3, **persis** seperti
  yang dikirim untuk run tiang.
- `opening_parts[]`: item `POST /api/opening-part/calculate` (aturan sama). Boleh kosong
  atau tidak dikirim.
- `baseplates[]`: item `POST /api/baseplate/calculate` (aturan sama). Boleh kosong atau
  tidak dikirim.
- `foundation_caissons[]`: item `POST /api/foundation-caisson/calculate` (aturan sama). Boleh
  kosong atau tidak dikirim.
- `name` unik di dalam masing-masing list.

### Response 200
Envelope `{"success": true, "data": {...}}`. Semua angka sudah final, kecuali blok
`foundation_caisson` (presisi penuh dari python_calc).
- `schema_version`: `"1.0"`, terpisah dari versi endpoint lain.
- `design_standard`: `{code, name}`.
- `pole`: `data` dari `pole/calculate`.
- `opening_part`: `data` dari `opening-part/calculate`, atau `null` bila `opening_parts`
  kosong.
- `baseplate`: `data` dari `baseplate/calculate`, atau `null` bila `baseplates` kosong.
- `foundation_caisson`: `data` dari `foundation-caisson/calculate`, atau `null` bila
  `foundation_caissons` kosong.
- `summary.status`: `"NG"` bila salah satu blok `summary.status`-nya NG. Status disalin dari
  tiap blok, karena batasnya berbeda (baseplate dan Foundation Caisson OK hanya bila ratio < 1.0).
- `summary.governing`: `governing` blok dengan `utilization_ratio` terbesar, ditambah
  `component` (`pole`, `arm`, `opening_part`, `baseplate`, atau `foundation_caisson`). Bila
  ratio sama, urutannya pole, opening part, baseplate, lalu Foundation Caisson.

Opening part, baseplate, dan Foundation Caisson tetap dihitung walau tiang NG.

### Error
All or nothing: bila satu bagian ditolak, seluruh request 422 dan tidak ada hasil sebagian.
`errors[].field` memakai path request ini (`pole_request.*`, `opening_parts.N.*`,
`baseplates.N.*`, `foundation_caissons.N.*`).
"""

REQUEST_EXAMPLES = {
    "case3_box_smart_square_round": {
        "summary": "Case 3 + Box + Smart + Square 4 rib + Round 4 rib",
        "value": {
            **OPENING_PART_EXAMPLES["case3_box_and_smart"]["value"],
            "baseplates": BASEPLATE_EXAMPLES["case3_square_and_round"]["value"]["baseplates"],
        },
    },
    "case3_all_parts": {
        "summary": "Case 3 + opening part + baseplate + Foundation Caisson",
        "value": {
            **OPENING_PART_EXAMPLES["case3_box_and_smart"]["value"],
            "baseplates": BASEPLATE_EXAMPLES["case3_square_and_round"]["value"]["baseplates"],
            "foundation_caissons": FOUNDATION_CAISSON_EXAMPLES["case3_round_and_square"]["value"][
                "foundation_caissons"
            ],
        },
    },
    "case3_pole_only": {
        "summary": "Case 3, tiang saja",
        "value": {"pole_request": OPENING_PART_EXAMPLES["case3_box_and_smart"]["value"]["pole_request"]},
    },
}

RESPONSES = {
    200: {"description": "Hasil tiang dan setiap bagiannya. Struktur `data` dijelaskan di deskripsi endpoint."},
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
            "Input tidak valid; `errors[].field` menunjuk field yang salah. Input yang lolos "
            "schema tetapi ditolak engine juga 422: bila penyebabnya satu opening part, "
            "baseplate, atau caisson, `errors[].field` menunjuk item itu; bila penyebabnya tiang, hanya `message`."
        ),
        "content": {
            "application/json": {
                "example": {
                    "success": False,
                    "message": "Input tidak valid",
                    "errors": [
                        {
                            "field": "baseplates.0.concrete_strength_n_mm2",
                            "message": "Value error, concrete_strength_n_mm2 must be 18, 21, or 24",
                            "type": "value_error",
                        }
                    ],
                }
            }
        },
    },
}
