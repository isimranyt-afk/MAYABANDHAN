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


def test_v9_has_42740_questions_per_category_and_language():
    for category_id in range(10):
        data = _load_ai_category_file(category_id)
        assert data["qa_version"] == "9.0.0"
        assert data["qa_count_per_language"] == 42740
        for language in ("bn", "hi", "en"):
            entries = data["qa"][language]
            assert len(entries) == 42740
            assert len({entry["question"] for entry in entries}) == 42740
            assert len({entry["answer"] for entry in entries}) == 42740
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
    for category_id in (0, 4, 8):
        for language in ('bn', 'hi', 'en'):
            exact, entries, postings = _category_qa_search_index(category_id, language)
            assert len(entries) == 42740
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



def test_full_category_qa_bank_routes_questions_to_the_matching_other_category():
    # Use real loaded Q&A questions, not hand-picked category keywords.
    source_category = 0
    for target_category in range(1, 10):
        data = _load_ai_category_file(target_category)
        question = data["qa"]["en"][0]["question"]
        assert _category_redirect_target(
            question, language="en", exclude_category=source_category
        ) == target_category


def test_category_suggestion_metadata_uses_the_target_category_profile_ids():
    for source_category, target_category in ((0, 1), (1, 2), (2, 7), (7, 8), (8, 9)):
        data = _load_ai_category_file(target_category)
        question = data["qa"]["en"][0]["question"]
        result = ai_category_qa_answer(
            source_category, question, "en", include_metadata=True
        )
        assert result["category_suggestion"]["category_id"] == target_category
        ids = result["category_suggestion"]["character_ids"]
        assert len(ids) == 5
        assert all(target_category * 20 + 20 <= value < target_category * 20 + 40 for value in ids)

def test_v9_question_and_answer_are_retrievable_through_the_runtime_index():
    from app.main import _find_category_qa_entry
    data = _load_ai_category_file(0)
    for language in ('bn', 'hi', 'en'):
        entry = next(item for item in data['qa'][language] if '_v9_' in item['id'])
        assert _find_category_qa_entry(0, language, entry['question']) == entry['answer']
        assert _find_category_qa_entry(0, language, entry['aliases'][0]) == entry['answer']
