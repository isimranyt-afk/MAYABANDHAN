import app.main as main


def test_two_universal_knowledge_partner_categories_are_registered():
    assert len(main.AI_COMPANION_CATEGORIES) == 12
    assert main.AI_COMPANION_CATEGORIES[10]["bn"] == "সর্বজ্ঞানী পার্টনার"
    assert main.AI_COMPANION_CATEGORIES[10]["en"] == "All-Knowing Partner"
    assert main.AI_COMPANION_CATEGORIES[11]["bn"] == "বিশ্বজ্ঞানী পার্টনার"
    assert main.AI_COMPANION_CATEGORIES[11]["en"] == "World-Knowledge Partner"


def test_universal_partners_answer_custom_qa_from_any_category_without_suggestions(monkeypatch):
    monkeypatch.setattr(
        main,
        "_find_custom_category_qa_match",
        lambda text, language, **kwargs: (7, "This is the saved answer.", text),
    )
    for category_id, character_id in ((10, 220), (11, 240)):
        result = main.ai_category_qa_answer(
            category_id, "a question saved in another category", "en",
            character_id=character_id, include_metadata=True,
        )
        assert result["reply"]
        assert "This is the saved answer." in result["reply"]
        assert result["category_suggestion"] is None


def test_universal_partners_search_all_ten_builtin_banks_without_suggestions(monkeypatch):
    monkeypatch.setattr(main, "_find_custom_category_qa_match", lambda *args, **kwargs: None)
    searched = []

    def find_entry(category_id, language, text):
        searched.append(category_id)
        return "Here is the built-in answer." if category_id == 8 else None

    monkeypatch.setattr(main, "_find_category_qa_entry", find_entry)
    result = main.ai_category_qa_answer(10, "question from another category", "en", include_metadata=True)
    assert result == {
        "reply": "Here is the built-in answer.",
        "category_suggestion": None,
    }
    assert searched == list(range(9))


def test_universal_partners_do_not_suggest_when_no_saved_answer_exists(monkeypatch):
    monkeypatch.setattr(main, "_find_custom_category_qa_match", lambda *args, **kwargs: None)
    monkeypatch.setattr(main, "_find_category_qa_entry", lambda *args, **kwargs: None)
    result = main.ai_category_qa_answer(11, "unknown question", "en", include_metadata=True)
    assert result == {"reply": None, "category_suggestion": None}


def test_new_partner_profiles_and_chat_models_accept_ids_220_to_259():
    first = main.ai_companion_profile(220)
    last = main.ai_companion_profile(259)
    assert first["category_id"] == 10
    assert last["category_id"] == 11
    assert main.Chat(user_id="test-user", character_id=220, text="hello").character_id == 220
    assert main.Chat(user_id="test-user", character_id=259, text="hello").character_id == 259
    assert main.ChatEvent(
        user_id="test-user", character_id=259, event_type="typing"
    ).character_id == 259
