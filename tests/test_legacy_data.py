import json
import app.main as main


def test_legacy_translation_and_profile_cache_lookups():
    c=main.db()
    c.execute("CREATE TABLE IF NOT EXISTS legacy_translations(cache_key TEXT PRIMARY KEY,payload TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS legacy_profile_translations(cache_key TEXT PRIMARY KEY,translation TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS legacy_ai_cache(cache_key TEXT PRIMARY KEY,answer TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS legacy_i18n_cache(cache_key TEXT PRIMARY KEY,translation TEXT NOT NULL)")
    payload={"keys_en":["Hello"],"keys_hl":["hello"],"ans_en":["Hi there"],"ans_hi":["नमस्ते"]}
    c.execute("INSERT OR REPLACE INTO legacy_translations(cache_key,payload) VALUES(?,?)",("9001|হ্যালো",json.dumps(payload,ensure_ascii=False)))
    c.execute("INSERT OR REPLACE INTO legacy_profile_translations(cache_key,translation) VALUES(?,?)",("hi|আমি ঠিক আছি।","मैं ठीक हूँ।"))
    c.execute("INSERT OR REPLACE INTO legacy_ai_cache(cache_key,answer) VALUES(?,?)",("en|who are you","I am your virtual companion."))
    c.execute("INSERT OR REPLACE INTO legacy_i18n_cache(cache_key,translation) VALUES(?,?)",("en|শুভ সকাল","Good morning"))
    c.commit(); c.close()
    main._LEGACY_TRANSLATION_CACHE={"count":-1,"index":{}}
    try:
        assert main._legacy_question("Hello")=="হ্যালো"
        assert main._legacy_answer("Hello","en")=="Hi there"
        assert main._legacy_answer("Hello","hi")=="नमस्ते"
        assert main._legacy_profile_translation("আমি ঠিক আছি।","hi")=="मैं ठीक हूँ।"
        assert main._legacy_cached_answer("legacy_ai_cache","en","who are you")=="I am your virtual companion."
        assert main._legacy_cached_answer("legacy_i18n_cache","en","শুভ সকাল")=="Good morning"
    finally:
        c=main.db()
        for table in ("legacy_translations","legacy_profile_translations","legacy_ai_cache","legacy_i18n_cache"):
            c.execute(f"DELETE FROM {table} WHERE cache_key LIKE '9001|%' OR cache_key IN ('hi|আমি ঠিক আছি।','en|who are you','en|শুভ সকাল')")
        c.commit(); c.close()
        main._LEGACY_TRANSLATION_CACHE={"count":-1,"index":{}}
