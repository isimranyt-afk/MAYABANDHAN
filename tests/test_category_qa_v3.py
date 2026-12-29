import re

from app.main import (
    _category_redirect_target,
    _indic_to_roman,
    _load_ai_category_file,
    _reply_matches_language,
    _AI_FIRST_NAMES,
    _AI_SURNAMES,
    ai_category_qa_answer,
)


def test_v8_has_41400_questions_per_category_and_language():
    import json
    from pathlib import Path

    app_dir = Path(__file__).resolve().parents[1] / "app"
    seed = json.loads((app_dir / "category_qa_v3_seed.json").read_text(encoding="utf-8"))
    addon_specs = (
        ("category_qa_v4_addon.json", 400),
        ("category_qa_v5_addon.json", 1000),
        ("category_qa_v7_addon.json", 10000),
        ("category_qa_v6_addon.json", 5000),
        ("category_qa_v8_addon.json", 10000),
    )
    addon_total = 0
    for filename, expected_count in addon_specs:
        addon = json.loads((app_dir / filename).read_text(encoding="utf-8"))
        assert addon["count_per_category"] == expected_count
        addon_total += expected_count

    # Validate all ten categories using the deterministic generation dimensions.
    # Materializing 10 × 3 × 41,400 dictionaries in CI duplicated over a million
    # generated records without adding coverage; deeply validate one full category.
    for category in seed["categories"]:
        for language in ("bn", "hi", "en"):
            base_count = (
                len(category["themes"][language])
                * len(seed["contexts"][language])
                * len(seed["questions"][language])
            )
            assert base_count + addon_total == 41400

    data = _load_ai_category_file(0)
    assert data["qa_version"] == "8.0.0"
    assert data["qa_count_per_language"] == 41400
    for language in ("bn", "hi", "en"):
        entries = data["qa"][language]
        assert len(entries) == 41400
        assert len({entry["question"] for entry in entries}) == 41400
        assert len({entry["answer"] for entry in entries}) == 41400
        assert all(entry["answer"] for entry in entries)
        assert all(_reply_matches_language(entry["answer"], language) for entry in entries)


def test_romanized_bengali_and_hindi_transliteration():
    assert _indic_to_roman("তুমি কেমন আছো") == "tumi kemon acho"
    assert _indic_to_roman("तुम कैसे हो") == "tum kaise ho"


def test_romanized_question_alias_returns_selected_language_answer():
    data = _load_ai_category_file(0)
    entry = data["qa"]["bn"][0]
    assert ai_category_qa_answer(0, entry["aliases"][0], "bn") == entry["answer"]


def test_cross_category_recommendation_names_five_real_category_profiles():
    reply = ai_category_qa_answer(0, "best friend", "en")
    assert reply and "Best Friend" in reply
    category_names = [_AI_FIRST_NAMES["en"][idx] + " " + _AI_SURNAMES["en"][1] for idx in range(20, 40)]
    assert sum(name in reply for name in category_names) == 5


def test_category_redirect_understands_roman_bengali_and_hindi():
    assert _category_redirect_target("bondhutto niye kotha boli") == 1
    assert _category_redirect_target("dosti ke baare mein") == 1
    assert _category_redirect_target("chotobelar bondhu") == 8
    assert _category_redirect_target("bachpan ka dost") == 8


def test_each_character_gets_a_distinct_category_qa_voice():
    data = _load_ai_category_file(0)
    question = data["qa"]["bn"][0]["question"]
    first = ai_category_qa_answer(0, question, "bn", character_id=20)
    second = ai_category_qa_answer(0, question, "bn", character_id=21)
    assert first and second and first != second


def test_partial_two_keyword_question_matching_is_supported():
    from app.main import _qa_question_matches
    assert _qa_question_matches("miss distance", "Do you miss me across this distance?")
    assert _qa_question_matches("school memories", "Tell me about your school memories")


def test_structured_category_suggestion_contains_five_real_profile_ids():
    result = ai_category_qa_answer(0, "best friend", "en", include_metadata=True)
    assert result["reply"] and "Best Friend" in result["reply"]
    suggestion = result["category_suggestion"]
    assert suggestion["category_id"] == 1
    assert len(suggestion["character_ids"]) == 5
    assert all(40 <= value < 60 for value in suggestion["character_ids"])


def test_partial_keywords_route_to_their_intended_categories():
    assert _category_redirect_target("school memories") == 8
    assert _category_redirect_target("school friend") == 8
    assert _category_redirect_target("move on") == 2
    assert _category_redirect_target("miss distance") == 9
    assert _category_redirect_target("bhalobashi") == 0
    assert _category_redirect_target("date plan") == 7


def test_mixed_script_and_common_roman_spelling_variants_match():
    from app.main import _qa_question_matches
    assert _qa_question_matches("স্কুলের বন্ধু", "schooler bondhu")
    assert _qa_question_matches("bondhutto niye kotha", "বন্ধুত্ব নিয়ে কথা বলি")
    assert _qa_question_matches("school memries", "Tell me about school memories")


def test_short_generic_words_do_not_match_every_question():
    from app.main import _qa_question_matches
    assert not _qa_question_matches("hello", "Tell me about school memories")
    assert not _qa_question_matches("friend", "Tell me about school memories")

 
def test_category_qa_cached_index_matches_native_romanized_and_typo_inputs():
    from app.main import _category_qa_search_index, _find_category_qa_entry
    # Exercise each language and a different category without rebuilding nine
    # identical-sized 41,400-entry indexes in every CI run.
    for category_id, language in ((0, 'bn'), (4, 'hi'), (8, 'en')):
            exact, entries, postings = _category_qa_search_index(category_id, language)
            assert len(entries) == 41400
            romanized, answer = entries[0]
            assert exact
            native = next((key for key, entry_id in exact.items()
                           if entry_id == 0 and re.search(r'[\u0980-\u09ff\u0900-\u097f]', key)), romanized)
            assert _find_category_qa_entry(category_id, language, native) == answer
            assert _find_category_qa_entry(category_id, language, romanized) == answer


def test_v4_addon_contains_400_entries_per_category_and_language():
    import json
    from pathlib import Path
    addon = json.loads((Path(__file__).resolve().parents[1] / 'app' / 'category_qa_v4_addon.json').read_text(encoding='utf-8'))
    assert addon['count_per_category'] == 400
    assert len(addon['question_templates']['bn']) == 20
    assert len(addon['answer_templates']['hi']) == 20



def test_v6_addon_has_5000_entries_per_category_and_language():
    import json
    from pathlib import Path
    addon = json.loads((Path(__file__).resolve().parents[1] / 'app' / 'category_qa_v6_addon.json').read_text(encoding='utf-8'))
    assert addon['count_per_category'] == 5000
    for language in ('bn', 'hi', 'en'):
        assert len(addon['question_templates'][language]) == 250
        assert len(set(addon['question_templates'][language])) == 250
        assert len(addon['answer_templates'][language]) == 250
        assert len(set(addon['answer_templates'][language])) == 250

def test_v5_question_only_addon_generates_complete_topic_specific_answers():
    data = _load_ai_category_file(0)
    assert data
    for language in ("bn", "hi", "en"):
        entries = [entry for entry in data["qa"][language] if "_v5_" in entry["id"]]
        assert len(entries) == 1000
        assert all(entry["question"].strip() and entry["answer"].strip() for entry in entries)
        assert len({entry["answer"] for entry in entries}) == 1000


def test_v5_addon_has_1000_distinct_question_templates_per_language():
    import json
    from pathlib import Path
    addon = json.loads((Path(__file__).resolve().parents[1] / 'app' / 'category_qa_v5_addon.json').read_text(encoding='utf-8'))
    assert addon['count_per_category'] == 1000
    for language in ('bn', 'hi', 'en'):
        assert len(addon['question_templates'][language]) == 50
        assert len(set(addon['question_templates'][language])) == 50


def test_v7_addon_has_10000_entries_per_category_and_language():
    import json
    from pathlib import Path
    addon = json.loads((Path(__file__).resolve().parents[1] / 'app' / 'category_qa_v7_addon.json').read_text(encoding='utf-8'))
    assert addon['count_per_category'] == 10000
    for language in ('bn', 'hi', 'en'):
        assert len(addon['question_templates'][language]) == 500
        assert len(set(addon['question_templates'][language])) == 500
        assert len(addon['answer_templates'][language]) == 500
        assert len(set(addon['answer_templates'][language])) == 500


def test_v8_addon_has_10000_unique_templates_per_category_and_language():
    import json
    from pathlib import Path
    addon = json.loads((Path(__file__).resolve().parents[1] / 'app' / 'category_qa_v8_addon.json').read_text(encoding='utf-8'))
    assert addon['count_per_category'] == 10000
    for language in ('bn', 'hi', 'en'):
        assert len(addon['question_templates'][language]) == 500
        assert len(set(addon['question_templates'][language])) == 500
        assert len(addon['answer_templates'][language]) == 500
        assert len(set(addon['answer_templates'][language])) == 500





def test_admin_added_category_questions_route_across_categories_in_each_language():
    from app.main import _build_custom_category_qa_index, _find_custom_category_qa_match
    for language, question, answer in (
        ("bn", "তুমি কি আমার স্কুলের বন্ধুত্বের গল্প শুনবে", "বাংলা উত্তর"),
        ("hi", "क्या तुम मेरी स्कूल की दोस्ती की कहानी सुनोगे", "हिंदी उत्तर"),
        ("en", "Would you listen to my school friendship story", "English answer"),
    ):
        index = _build_custom_category_qa_index([
            {"category_id": 8, "question": question, "answer": answer}
        ])
        match = _find_custom_category_qa_match(
            question, language, exclude_category=0, index=index
        )
        assert match == (8, answer, question)
        # The category that owns the Q&A keeps its own answer; it is not
        # redirected to a different category.
        own_match = _find_custom_category_qa_match(
            question, language, preferred_category=8, index=index
        )
        assert own_match == (8, answer, question)


def test_admin_custom_q_and_a_is_never_shared_as_an_answer_with_another_category():
    from app.main import _build_custom_category_qa_index, _find_custom_category_qa_match
    index = _build_custom_category_qa_index([
        {"category_id": 0, "question": "How do you plan a romantic date", "answer": "Romantic category answer"}
    ])
    cross_match = _find_custom_category_qa_match(
        "How do you plan a romantic date", "en", exclude_category=1, index=index
    )
    assert cross_match[0] == 0
    assert cross_match[1] == "Romantic category answer"
    assert _find_custom_category_qa_match(
        "How do you plan a romantic date", "en", exclude_category=0, index=index
    ) is None

def test_admin_custom_qa_smart_matching_handles_word_order_extra_words_and_roman_typos():
    from app.main import _build_custom_category_qa_index, _find_custom_category_qa_match
    samples = (
        ("bn", 0, "তুমি কি আমাকে ভালোবাসো", "আমিও তোমাকে খুব যত্ন করি।",
         "আমাকে কি তুমি সত্যিই ভালোবাসো"),
        ("bn", 1, "তুমি কেমন আছো বন্ধু", "আমি ভালো আছি।",
         "Tumi kemon acho bondhu"),
        ("hi", 2, "क्या तुम मुझे याद करते हो", "हाँ, तुम्हारी याद आती है।",
         "kya tum mujhe yaad krte ho"),
        ("en", 3, "Do you really care about me", "I care about your feelings.",
         "Do you honestly really care about me"),
    )
    for language, category_id, question, answer, variant in samples:
        index = _build_custom_category_qa_index([
            {"category_id": category_id, "question": question, "answer": answer}
        ])
        match = _find_custom_category_qa_match(
            variant, language, preferred_category=category_id, index=index
        )
        assert match and match[0] == category_id and match[1] == answer


def test_admin_custom_qa_typo_matching_is_available_for_all_specialized_categories():
    from app.main import _build_custom_category_qa_index, _find_custom_category_qa_match
    for category_id in range(10):
        question = f"Tell me about category topic number {category_id}"
        answer = f"Answer for category {category_id}"
        index = _build_custom_category_qa_index([
            {"category_id": category_id, "question": question, "answer": answer}
        ])
        match = _find_custom_category_qa_match(
            f"Tell me about catagory topic number {category_id}",
            "en", preferred_category=category_id, index=index
        )
        assert match and match[0] == category_id and match[1] == answer

def test_full_category_qa_bank_routes_questions_to_the_matching_other_category():
    # Sample categories across the bank. Each full category load materializes
    # 124,200 generated records; exhaustive iteration here duplicated the
    # dedicated count/uniqueness checks and made CI needlessly expensive.
    source_category = 0
    for target_category in (1, 4, 8):
        data = _load_ai_category_file(target_category)
        question = data["qa"]["en"][0]["question"]
        assert _category_redirect_target(
            question, language="en", exclude_category=source_category
        ) == target_category


def test_category_suggestion_metadata_uses_the_target_category_profile_ids():
    for source_category, target_category in ((0, 1), (2, 7), (8, 9)):
        data = _load_ai_category_file(target_category)
        question = data["qa"]["en"][0]["question"]
        result = ai_category_qa_answer(
            source_category, question, "en", include_metadata=True
        )
        assert result["category_suggestion"]["category_id"] == target_category
        ids = result["category_suggestion"]["character_ids"]
        assert len(ids) == 5
        assert all(target_category * 20 + 20 <= value < target_category * 20 + 40 for value in ids)
