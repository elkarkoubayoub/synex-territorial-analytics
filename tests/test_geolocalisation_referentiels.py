import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import geolocalisation_referentiels as pipeline


def official(name="École Sidi Abid", commune="Al Hoceima", province="Al Hoceima", service="education", category="primaire"):
    keys = pipeline.bilingual_keys(name, "مدرسة سيدي عابد" if service == "education" else "")
    return {"official_name": name, "name_keys": keys, "name_signatures": pipeline.name_signatures(keys),
            "commune": commune, "commune_key": pipeline.normalize_name(commune),
            "province": province, "province_key": pipeline.normalize_province(province),
            "category": category, "service": service}


def osm(name="École Sidi Abid مدرسة سيدي عابد", commune="Al Hoceima", province="Al Hoceima", osm_id="way/1", category="school"):
    keys = pipeline.bilingual_keys(name)
    return {"osm_id": osm_id, "osm_name": name, "name_keys": keys,
            "name_signatures": pipeline.name_signatures(keys), "commune": commune,
            "commune_key": pipeline.normalize_name(commune), "province": province,
            "province_key": pipeline.normalize_province(province), "osm_category": category,
            "latitude": 35.25, "longitude": -3.94, "precision": "OSM_POINT",
            "coordinate_source": "OSM_GEOMETRY", "inside_bbox": True,
            "geometry_type": "Point", "source": "OpenStreetMap"}


class MatchingTests(unittest.TestCase):
    def test_normalization_removes_latin_diacritics_and_arabic_marks(self):
        self.assertEqual(pipeline.normalize_name("Tétouan"), "tetouan")
        self.assertEqual(pipeline.normalize_name("مدرسة سيدي عابد"), pipeline.normalize_name("مَدْرَسَة سيدي عابد"))

    def test_province_aliases_are_explicit_but_commune_is_not_fuzzy(self):
        self.assertEqual(pipeline.normalize_province("Tanger-Assila"), pipeline.normalize_province("Tanger-Assilah"))
        self.assertNotEqual(pipeline.normalize_name("Bni Makada"), pipeline.normalize_name("Bni Makhada"))

    def test_unique_exact_name_and_admin_match_is_flagged_for_validation(self):
        item, candidate_rows = pipeline._match_one(official(), [osm()], "education")
        self.assertEqual(item["match_status"], "EXACT_MATCH_NEEDS_VALIDATION")
        self.assertEqual(item["localized_candidate"]["osm_id"], "way/1")
        self.assertEqual(len(candidate_rows), 1)

    def test_duplicate_osm_candidates_are_ambiguous(self):
        item, _ = pipeline._match_one(official(), [osm(osm_id="way/1"), osm(osm_id="node/2")], "education")
        self.assertEqual(item["match_status"], "AMBIGUOUS_NEEDS_VALIDATION")
        self.assertIsNone(item["localized_candidate"])

    def test_signature_only_similarity_is_probable_and_never_localized(self):
        name = "LYCEE COLLEGIAL OMAR IBN ALKHATTAB"
        arabic = "ثانوية عمر بن الخطاب الإعدادية"
        keys = pipeline.bilingual_keys(name, arabic)
        item_official = {"official_name": name, "name_keys": keys,
                         "name_signatures": pipeline.name_signatures(keys),
                         "commune": "Al Hoceima", "commune_key": pipeline.normalize_name("Al Hoceima"),
                         "province": "Al Hoceima", "province_key": pipeline.normalize_province("Al Hoceima"),
                         "category": "collegial", "service": "education"}
        candidate = osm("Omar Ibn Alkhattab (Collège) إعدادية عمر ابن الخطاب")
        item, _ = pipeline._match_one(item_official, [candidate], "education")
        self.assertEqual(item["candidate"]["name_similarity"], 100)
        self.assertFalse(item["candidate"]["name_exact"])
        self.assertEqual(item["match_status"], "PROBABLE_NEEDS_VALIDATION")
        self.assertIsNone(item["localized_candidate"])

    def test_shared_numeric_suffix_is_not_an_exact_name_match(self):
        name = "SECTEUR SCOLAIRE IHAROUNEN 1"
        arabic = "المجموعة المدرسية إهارونن 1"
        keys = pipeline.bilingual_keys(name, arabic)
        item_official = {"official_name": name, "name_keys": keys,
                         "name_signatures": pipeline.name_signatures(keys),
                         "commune": "Bni Hadifa", "commune_key": pipeline.normalize_name("Bni Hadifa"),
                         "province": "Al Hoceima", "province_key": pipeline.normalize_province("Al Hoceima"),
                         "category": "primaire", "service": "education"}
        candidate = osm("Iharounen 1 اهارونن 1", commune="Bni Hadifa", province="Al Hoceima")
        item, _ = pipeline._match_one(item_official, [candidate], "education")
        self.assertNotIn("1", pipeline.bilingual_keys("1"))
        self.assertFalse(item["candidate"]["name_exact"])
        self.assertEqual(item["match_status"], "PROBABLE_NEEDS_VALIDATION")
        self.assertIsNone(item["localized_candidate"])

    def test_name_only_candidate_with_wrong_commune_is_not_localized(self):
        wrong = osm(commune="Tétouan")
        item, _ = pipeline._match_one(official(), [], "education", [wrong])
        self.assertEqual(item["match_status"], "AMBIGUOUS_ADMIN_OR_CATEGORY")
        self.assertIsNone(item["localized_candidate"])

    def test_pharmacy_is_not_a_health_centre_candidate(self):
        off = official("Centre Bir Anzarane", service="health", category="CSU-2")
        pharmacy = osm("Centre Bir Anzarane", category="pharmacy")
        pharmacy["name_keys"] = pipeline.bilingual_keys("Bir Anzarane")
        item, _ = pipeline._match_one(off, [pharmacy], "health")
        self.assertNotEqual(item["match_status"], "EXACT_MATCH_NEEDS_VALIDATION")
        self.assertIsNone(item["localized_candidate"])

    def test_coordinate_range_check(self):
        self.assertTrue(pipeline._valid_xy(35.2, -3.9))
        self.assertFalse(pipeline._valid_xy(120, -3.9))
        self.assertFalse(pipeline._valid_xy(None, None))


if __name__ == "__main__":
    unittest.main()
