# Koribali Calculation Report

[![Python Version](https://img.shields.io/badge/python-3.12-blue)](https://www.python.org/)
[![Linting: Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Architecture: Feature--Based](https://img.shields.io/badge/Architecture-Feature--Based-green)](#struktur-folder)

Backend service yang dirancang untuk melakukan kalkulasi teknis otomatis dan menghasilkan laporan perhitungan (report) untuk proyek **Koribali**. Proyek ini menerapkan standar engineering yang ketat dengan pemisahan logika kalkulasi dan orkestrasi layanan.

## Fitur Utama

* **Automated Engineering Calculation:** Eksekusi formula teknis secara presisi melalui layer *calculators*.
* **Modular Report Generation:** Pembuatan laporan perhitungan yang sistematis.
* **Clean Architecture:** Pemisahan tanggung jawab yang jelas antara API logic (*routes*), business logic (*services*), dan formula (*calculators*).
* **Standardized Environment:** Manajemen dependensi yang aman dan terisolasi menggunakan Pipenv.

## Tech Stacks

* **Language:** Python 3.12
* **Web Framework:** FastAPI (ASGI) + Uvicorn, dijalankan lewat Gunicorn di production
* **Dependency Management:** Pipenv
* **Testing Framework:** Pytest (Target Coverage >80%)
* **Linter:** Ruff
* **Standards:** Conventional Commits & Gitflow

## Struktur Folder

Kode dibagi menjadi **engine** (rumus, Python murni) dan **fitur** (pintu HTTP). Arah dependensi selalu fitur → engine, tidak pernah sebaliknya.

```text
calculation_service/
├── app/
│   ├── __init__.py            # create_app: error handler + registrasi router
│   ├── engine/                # MESIN: salinan python_calc, TANPA FastAPI/pydantic
│   │   ├── basic_function.py  # = python_calc BasicFunction.py (penampang + massa pipa)
│   │   ├── calculation_service.py  # = application/calculation_service.py
│   │   ├── domain/            # = python_calc domain/: pole, direct object, OHW, arm,
│   │   │                      #   material, kondisi, standards/ (DesignStandard + factory)
│   │   └── calculation/       # = python_calc calculation/: calculator per objek,
│   │                          #   policy (wind, seismic, stress, rounding), workflow per d_st
│   ├── shared/                # dipakai lebih dari satu fitur
│   │   ├── schemas/           # sub-schema input (pydantic): pole, direct object, OHW, arm,
│   │   │                      #   pole_request.py (body pole/calculate, juga dipakai opening part,
│   │   │                      #   baseplate, foundation caisson, structure)
│   │   ├── adapters.py        # schema -> objek engine
│   │   ├── pole_inputs.py     # request tiang -> design standard + objek engine
│   │   ├── moment_equations.py # persamaan momen d_st 3 (pole, arm, opening part)
│   │   ├── errors.py          # 400 body bukan JSON object, 422 input tidak valid
│   │   └── response.py        # amplop {success, data, unique_code}
│   └── <fitur>/               # pole/ (POST /api/pole/calculate),
│       │                      #   opening_part/ (POST /api/opening-part/calculate, d_st 3),
│       │                      #   baseplate/ (POST /api/baseplate/calculate, d_st 3),
│       │                      #   foundation_caisson/ (POST /api/foundation-caisson/calculate, d_st 3),
│       │                      #   structure/ (POST /api/structure/calculate: semuanya sekaligus)
│       ├── routes.py          # APIRouter + endpoint, tanpa logika hitung
│       ├── docs.py            # deskripsi + contoh OpenAPI
│       ├── schemas.py         # request khusus fitur (memakai shared/schemas)
│       ├── services.py        # schema -> adapter -> engine -> mapper
│       └── mappers.py         # hasil engine -> data response (per design standard)
├── tools/                     # alat pengembangan (tidak dipakai runtime)
│   ├── port_engine.sh         # port seluruh engine + test dari python_calc
│   ├── engine_additions.patch # tambahan engine milik service ini, diterapkan port_engine.sh
│   ├── port.sh, port_python_calc.sed   # port satu file (hanya import yang ditulis ulang)
│   └── make_python_calc_v2_fixtures.py # output python_calc d_st 3 + opening part + baseplate + caisson untuk test paritas
└── tests/
    ├── engine/                # test python_calc, diport + tambahan engine_additions.patch
    ├── api/                   # test endpoint lewat FastAPI TestClient
    └── fixtures/python_calc_v2/  # request + output python_calc (d_st 3, opening part, baseplate, caisson)
```

Aturan:

- `app/engine/` hanya boleh meng-import stdlib dan `app.engine.*` (dijaga `tests/test_engine_boundary.py`).
- Folder fitur tidak boleh meng-import folder fitur lain. Yang dipakai bersama dipindah ke `app/shared/`.
  Pengecualian: `app/structure/` meng-import `schemas`, `services`, dan `docs` dari `pole`,
  `opening_part`, `baseplate`, dan `foundation_caisson`, supaya hasilnya sama persis dengan
  endpoint masing-masing.
  Arahnya satu: tidak ada fitur yang meng-import `structure`.
- Engine adalah salinan python_calc commit `f247ef0` (python_calc_v3: rumus, rounding,
  policy per design standard, baseplate d_st 3, Smart opening, Foundation Caisson d_st 3). Commit-nya tercatat di
  `PYTHON_CALC_COMMIT` (`app/engine/__init__.py`) dan tampil di `GET /`. `tools/port_engine.sh` menyalin file, menulis
  ulang import (`domain.` → `app.engine.domain.`, dst.), lalu menerapkan
  `tools/engine_additions.patch`. Perubahan rumus dilakukan di python_calc dulu, lalu
  engine diport ulang.
- `tools/engine_additions.patch` berisi tambahan yang dibutuhkan service ini dan belum ada
  di python_calc: input `air_density_kg_m3`, `mass_per_meter_kg_m` pada properti
  penampang, dan method `PoleCalculator.section_properties()`, beserta test-nya. Patch juga membuang
  bagian test caisson yang memakai `application/output/` (tidak diport). Engine
  jangan diubah langsung tanpa memperbarui patch, karena port berikutnya menimpanya.
- Yang tidak diport: `application/output/` python_calc (penyusun nomor report PDF
  lama), kecuali `equations.py` (notasi persamaan momen d_st 3) yang disalin ke
  `app/engine/equations.py` dan dipakai lewat `app/shared/moment_equations.py`. Response API disusun `app/<fitur>/mappers.py`; layout report adalah tugas gateway.
  Untuk d_st 3, setiap nilai angka output python_calc tetap ada di response dengan
  rumus python_calc, dijaga `tests/api/test_dst3_python_calc_v2_parity.py`. Setelah
  port commit python_calc baru, jalankan ulang
  `PYTHONPATH=../python_calc_v3 python3 tools/make_python_calc_v2_fixtures.py`.
- Engine membulatkan setiap nilai menurut rounding profile design standard
  (`app/engine/calculation/rounding/`). Mapper tidak membulatkan ulang nilai engine; nilai
  yang ia turunkan sendiri (mis. wind load per arm) memakai rounding profile yang sama.
  Setiap angka di response sudah final (gateway tidak membulatkan): nilai d_st 3 yang di
  python_calc_V2 tidak dibulatkan, di sini dibulatkan dengan rounding profile yang sama
  (`V2_ROUNDED_BY_CALC` di test paritas).
- Opening part (`app/opening_part/`) dan baseplate (`app/baseplate/`): layout milik service
  (schema `1.0` masing-masing, terpisah dari pole). Semua nilai `opening_parts` dan
  `baseplates` dari output JSON d_st 3 python_calc dibawa, dijaga
  `tests/api/test_opening_part_python_calc_v2_parity.py` dan
  `tests/api/test_baseplate_python_calc_parity.py`. Nilai opening part yang python_calc
  biarkan presisi penuh dibulatkan untuk tampilan saja: mm, mm², cm⁴ 2 desimal, rad 3 desimal.
- Foundation Caisson (`app/foundation_caisson/`, schema `1.0`): aturan dan angka engine
  diteruskan apa adanya. Beban diambil engine dari posisi terendah di `evaluated_positions_m`,
  dan angkanya **tidak dibulatkan** (pengecualian dari aturan angka final di atas), karena
  python_calc hanya membulatkan koefisien reaksi tanah. Dijaga
  `tests/api/test_foundation_caisson_python_calc_parity.py`. `recommendation` tiap caisson
  berasal dari `recommend()` engine, dibatasi 1.000 percobaan ukuran per caisson; `null` bila
  tidak ditemukan.

## Instalasi & Persiapan

1.  **Clone Repository:**
    ```bash
    git clone [https://github.com/YantUgli/koribali_calculation_report.git](https://github.com/YantUgli/koribali_calculation_report.git)
    cd koribali_calculation_report
    ```

2.  **Install Dependencies:**
    Pastikan kamu sudah menginstal `pipenv`. Jika belum, jalankan `pip install pipenv`.
    ```bash
    pipenv install
    ```

3.  **Aktifkan Virtual Environment:**
    ```bash
    pipenv shell
    ```

## Cara Menjalankan

Mode development (auto-reload bila `DEBUG=True`):
```bash
python run.py
```

Mode production (sama seperti `Dockerfile`/`Procfile`):
```bash
gunicorn run:app -k uvicorn_worker.UvicornWorker -w 4 -b 0.0.0.0:5000
```

Dokumentasi API otomatis tersedia di `http://localhost:5000/docs` (Swagger UI) dan `/redoc`.

Lewat Docker Compose, service ini dipublish di port host **5001** (`calculation-service-fastapi`) supaya bisa jalan berdampingan dengan versi Flask di port 5000.

## Testing & Quality Gate

Kami menjaga kualitas kode dengan pengujian rutin dan linting otomatis:

* **Menjalankan Unit Test:**
    ```bash
    pipenv run pytest -q
    ```
* **Port ulang engine** (bila python_calc berubah; butuh clone python_calc di `../python_calc_v3`):
    ```bash
    PYTHON_CALC_REF=<commit> tools/port_engine.sh
    ```
    Lihat dulu perubahannya tanpa mengubah repo (label commit di tiap file tidak ditampilkan):
    ```bash
    PREVIEW=1 PYTHON_CALC_REF=<commit> tools/port_engine.sh
    ```
    Lokasi clone lain: `PYTHON_CALC=<path>`. Setelah port, perbarui `PYTHON_CALC_COMMIT` di
    `app/engine/__init__.py`.

    Bila `engine_additions.patch` bentrok dengan python_calc baru, script berhenti tanpa
    mengubah repo. Perbarui patch-nya dari working tree yang bersih:
    ```bash
    # 1. Port python_calc tanpa tambahan, simpan di index sebagai pembanding
    PYTHON_CALC_REF=<commit> SKIP_ADDITIONS=1 tools/port_engine.sh
    git add app/engine tests/engine
    # 2. Terapkan patch lama; bagian yang bentrok ditulis ke file *.rej.
    #    Selesaikan manual, lalu hapus file *.rej
    git apply --reject tools/engine_additions.patch
    # 3. Tulis ulang patch, lalu port seperti biasa untuk memastikan patch cocok
    git diff -- app/engine tests/engine > tools/engine_additions.patch
    PYTHON_CALC_REF=<commit> tools/port_engine.sh
    ```
    Langkah 2 dan 3 juga dipakai untuk menambah atau menghapus isi patch.
* **Linting (Ruff):**
    ```bash
    ruff check .
    ```

## Kontribusi

1.  Lakukan **Fork** pada repository ini.
2.  Buat branch fitur baru (`git checkout -b fitur/NamaFitur`).
3.  Gunakan **Conventional Commits** (contoh: `feat: add calculation for wind pressure`).
4.  Commit perubahan kamu dan lakukan **Push** (`git push origin fitur/NamaFitur`).
5.  Buka **Pull Request**.
