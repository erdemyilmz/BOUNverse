# Registry integration change summary (2026-12-13)

Machine-readable report: `data/processed/registry_integration_report.json`. Snapshot of the previous runtime data: `data/snapshots/20261213T1500_before_registry_integration/` (SHA256SUMS inside). To restore, copy `campus/` back to `frontend/public/campus/` and `processed/scene.json` to `data/processed/`; to switch the integration off, set `enabled: false` in `pipeline/config/registry_integration.json` and rerun `python main.py run --stages process,generate,export,validate`.

Counts (applied): {'rename': 37, 'registry_id': 20, 'footprint': 14, 'add': 17}

## Footprints

| Registry | Building | Result | Shift m | Reason |
|---|---|---|---|---|
| BSC-005 | MATEMATİKSEL BİLİMLER MERKEZİ | adopted | 2.97 | registry footprint_differs; official GIS polygon adopted |
| BSC-012 | TRAFİK KONTROL | adopted | 3.51 | registry footprint_differs; official GIS polygon adopted |
| BSC-015 | LOJMAN-12 | adopted | 6.16 | registry footprint_differs; official GIS polygon adopted |
| BSC-016 | BÜMED SOSYAL TESİS | adopted | 3.65 | registry footprint_differs; official GIS polygon adopted |
| BSC-017 | LOJMAN-8 | adopted | 3.62 | registry footprint_differs; official GIS polygon adopted |
| BSC-025 | BÜMED ANA BİNA | adopted | 3.59 | registry footprint_differs; official GIS polygon adopted |
| BSC-026 | BOĞAZİÇİ ÜNİVERSİTESİ VAKIF BİNASI | kept OSM | 3.95 | official polygon would cover more pedestrian path than the current one |
| BSC-033 | LOJMAN 16/A | adopted | 3.4 | registry footprint_differs; official GIS polygon adopted |
| BSC-034 | LOJMAN-11 | adopted | 4.33 | registry footprint_differs; official GIS polygon adopted |
| BSC-038 | Teknoloji Transfer Ofisi | adopted | 3.15 | registry footprint_differs; official GIS polygon adopted |
| BSC-039 | LOJMAN-14 | adopted | 4.38 | registry footprint_differs; official GIS polygon adopted |
| BSC-043 | BEBEK MİSAFİRHANE | adopted | 1.32 | registry footprint_differs; official GIS polygon adopted |
| BSC-046 | LOJMAN-19 | adopted | 3.56 | registry footprint_differs; official GIS polygon adopted |
| BSC-048 | Infirmary | kept OSM | 3.82 | official polygon would cover more pedestrian path than the current one |
| BSC-050 | Anderson Hall | adopted | 3.6 | registry footprint_differs; official GIS polygon adopted |
| BSC-056 | Kennedy Lodge (Faculty Center) | adopted | 3.12 | registry footprint_differs; official GIS polygon adopted |

## Official buildings added or not

| Registry | Building | Result | Reason |
|---|---|---|---|
| BSC-001 | BEBEK AÇIK HAVUZ | not added | open-air structure (official name); kept in registry, not extruded as a building |
| BSC-002 | LOJMANLAR GÜVENLİK KULÜBESİ | added | official building absent from runtime; added from GIS |
| BSC-004 | ETİLER KAPI GÜVENLİK PERSONEL OFİSİ | added | official building absent from runtime; added from GIS |
| BSC-007 | NAFİ BABA LOJMANI | added | official building absent from runtime; added from GIS |
| BSC-008 | GÜNEY MEYDAN GÜVENLİK KULÜBESİ | added | official building absent from runtime; added from GIS |
| BSC-009 | LOJMAN-2 | added | official building absent from runtime; added from GIS |
| BSC-011 | ETİLER KAPI GÜVENLİK YAYA GİRİŞİ | added | official building absent from runtime; added from GIS |
| BSC-013 | GÜNEY OTOPARK LOJMAN-2 | not added | subdivision/duplicate of osm-way-167449860 already linked to BSC-028 |
| BSC-020 | ETİLER KAPI GÜVENLİK ARAÇ GEÇİŞİ | added | official building absent from runtime; added from GIS |
| BSC-024 | BEBEK CAFE | added | official building absent from runtime; added from GIS |
| BSC-027 | LOJMAN-4 | added | official building absent from runtime; added from GIS |
| BSC-029 | VETERİNERLİK | added | official building absent from runtime; added from GIS |
| BSC-030 | GÜNEY OTOPARK LOJMANI 1 | added | official building absent from runtime; added from GIS |
| BSC-035 | LOJMAN-13 | added | official building absent from runtime; added from GIS |
| BSC-036 | LOJMAN-5 | added | official building absent from runtime; added from GIS |
| BSC-042 | LOJMAN 16/B | added | official building absent from runtime; added from GIS |
| BSC-051 | KALE KAPI GÜVENLİK KULÜBESİ | added | official building absent from runtime; added from GIS |
| BSC-054 | SOYUNMA ODALARI | added | official building absent from runtime; added from GIS |
| BSC-055 | MAKİNA LAB VE DEPO | added | official building absent from runtime; added from GIS |

## Renames

| Registry | Before | After |
|---|---|---|
| BSC-003 | Sloane Hall (Sociology and Psychology Building) | Sloane Hall |
| BSC-005 | (unnamed) | MATEMATİKSEL BİLİMLER MERKEZİ |
| BSC-006 | Atatürk İlkeleri ve İnkılap Tarihi Enstitüsü | Atatürk Institute |
| BSC-010 | John Freely | John Freely Hall |
| BSC-012 | (unnamed) | TRAFİK KONTROL |
| BSC-014 | Kız Yurdu | Theodorus Hall |
| BSC-015 | (unnamed) | LOJMAN-12 |
| BSC-016 | Boğaziçi Üniversitesi Mezunlar Derneği | BÜMED SOSYAL TESİS |
| BSC-017 | (unnamed) | LOJMAN-8 |
| BSC-018 | İşletme Fakültesi (Washburn Hall) | Washburn Hall |
| BSC-019 | Mühendislik Fakültesi (Perkins Hall) | Perkins Hall |
| BSC-021 | 1. Erkek Yurdu | Hamlin Hall |
| BSC-022 | Sosyal Bilimler Enstitüsü | Institute of Social Sciences |
| BSC-023 | (unnamed) | Gates Hall |
| BSC-025 | (unnamed) | BÜMED ANA BİNA |
| BSC-026 | (unnamed) | BOĞAZİÇİ ÜNİVERSİTESİ VAKIF BİNASI |
| BSC-028 | Park 2 | PREFABRIK DERSLIK |
| BSC-031 | (unnamed) | TESTİNG OFİS VE LOJMAN |
| BSC-032 | (unnamed) | EXECUTIVE MBA BİNASI |
| BSC-033 | (unnamed) | LOJMAN 16/A |
| BSC-034 | (unnamed) | LOJMAN-11 |
| BSC-037 | Bilgi İşlem Merkezi | Veri Bilimi ve Yapay Zeka Enstitüsü |
| BSC-039 | Lojman | LOJMAN-14 |
| BSC-040 | Okulöncesi Eğitim Birimi (Kreş) | OKUL ÖNCESİ EĞİTİM MERKEZİ |
| BSC-041 | Öğrenci Faaliyetleri Binasi (Social Hall) | Henrietta Washburn Hall (Student Activities Building) |
| BSC-043 | Boğaziçi Üniversitesi Bebek Kapısı | BEBEK MİSAFİRHANE |
| BSC-044 | Hülya Bozkurt Güzel Sanatlar Atölyesi | Hülya Bozkurt Fine Arts Workshop |
| BSC-046 | (unnamed) | LOJMAN-19 |
| BSC-047 | Rektörlük Konutu | REKTÖRLÜK LOJMANI |
| BSC-048 | (unnamed) | Infirmary |
| BSC-049 | Mithat Alam Film Merkezi | Mithat Alam Film Center |
| BSC-050 | Fen Edebiyat Fakültesi (Anderson Hall) | Anderson Hall |
| BSC-053 | Rektörlük Binası | Van Millingen Library (Rectorate) |
| BSC-056 | Kennedy Lodge | Kennedy Lodge (Faculty Center) |
| BSC-058 | Heritage Museum | University Cultural Heritage Museum |
| BSC-059 | (unnamed) | KÜÇÜK GYM VE LOJMAN |
| BSC-060 | Park 1 | OKUL ÖNCESİ EĞİTİM BİRİMİ BEBEKLER BİNASI |

## Validation

- No new building overlaps (4 pre-existing OSM overlaps unchanged) and no new pedestrian path crossings (6 pre-existing unchanged).
- Hamlin–Washburn Atlas reconstruction: GLB, collider, asset position and footprints byte-identical to the snapshot.
- Terrain heightfield and terrain mesh vertices unchanged; the terrain texture changed only where building imprints moved. 3 trees under newly added buildings were dropped by the existing vegetation clearance.
- campus.json validates against contracts/campus.schema.json (0 errors, 0 warnings); pipeline tests 14/14.
- Heights of all added buildings are defaults with heightStatus `estimated`; nothing was given a measured height.
- Official footprints come from the university GIS (cbs.bogazici.edu.tr). No licence or terms of use are published for it; metadata.json marks those footprints accordingly.
