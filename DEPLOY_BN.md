# মায়াবন্ধন — A থেকে Z চালু করার নির্দেশনা

## এখন কী প্রস্তুত
- স্বাধীন FastAPI backend + responsive web frontend/PWA
- SQLite database (প্রথম চালুতে স্বয়ংক্রিয়ভাবে তৈরি) ও Q&A corpus
- ১০টি চরিত্র (৫টি মেয়ে + ৫টি ছেলের নাম/ছবি), মূল ব্যাকআপে ছেলেদের পূর্ণ প্রোফাইল ছিল না
- চরিত্রের ছবি, রোমান্টিক Q&A ফাইল, chat history
- Gemini → Groq → OpenRouter → SambaNova → Cohere fallback
- API key শুধু server-side environment variable-এ
- Dockerfile, docker-compose এবং Render Blueprint

## ফোনে অ্যাপের মতো ইনস্টল
সার্ভার deploy হওয়ার পর Android Chrome-এ নিজের app URL খুলুন → Chrome-এর ⋮ মেনু → Install app (বা Add to Home screen)। এটি PWA; signed APK নয়।

## Render-এ deploy
1. ZIP extract করে `MAYABANDHAN_APP` ফোল্ডারের সব ফাইল GitHub repository-তে upload করুন।
2. Render dashboard-এ New → Blueprint নির্বাচন করে ওই GitHub repository connect করুন।
3. Render `render.yaml` পড়ে web service এবং persistent disk তৈরি করবে। Blueprint-এ `starter` plan/persistent disk ব্যবহার করা হয়েছে; এর জন্য hosting provider-এর চার্জ হতে পারে।
4. Render service → Environment-এ নিজের বৈধ API key বসান: `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `SAMBANOVA_API_KEY`, `COHERE_API_KEY`। অন্তত একটি key দিলেই online AI চালু হবে। সবগুলো ঐচ্ছিক; key না থাকলে local Q&A চলবে।
5. Deploy শেষ হলে `/health` খুলে `{"ok":true,...}` দেখুন। এরপর মূল URL খুলুন।
6. Android Chrome → ⋮ → Install app।

## API key সংক্রান্ত জরুরি তথ্য
আপনি API key-গুলো চ্যাটে পেস্ট করেছেন। এগুলোকে এখন প্রকাশিত/কম্প্রোমাইজড ধরে নিন এবং সংশ্লিষ্ট provider dashboard থেকে revoke/delete করে নতুন key তৈরি করুন। নতুন key-গুলো Render → Environment-এ সংশ্লিষ্ট variable-এ বসান। এই ZIP-এ কোনো আসল key রাখা হয়নি। API key কখনো GitHub, frontend বা screenshot-এ দেবেন না।

## স্থানীয় পরীক্ষা
Python 3.11+ লাগবে:
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# .env-এ ADMIN_PASSWORD এবং প্রয়োজনীয় API key বসান
uvicorn app.main:app --host 0.0.0.0 --port 8080
```
তারপর `http://localhost:8080` খুলুন।

## গুরুত্বপূর্ণ সীমা
- এই প্যাকেজ deploy-ready source project/PWA; ইতিমধ্যে live-hosted app বা signed Android APK নয়।
- hosting account, domain, billing approval এবং provider API key ব্যবহারকারীর নিজের account-এ তৈরি করতে হবে; এগুলো এই চ্যাট থেকে তৈরি/অ্যাক্টিভেট করা যায় না।
- Render Blueprint-এর persistent disk/plan-এর মূল্য হতে পারে। free hosting-এ persistent database storage নিশ্চিত নয়।
- Play Store প্রকাশের আগে signed Android package, privacy policy, store listing ও Play Console testing আলাদাভাবে করতে হবে।
