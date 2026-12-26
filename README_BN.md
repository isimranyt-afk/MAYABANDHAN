# মায়াবন্ধন (MAYABANDHAN)

মনের কাছে, গল্পের পাশে 💗

এটি মূল Telegram বটের পাঁচটি চরিত্র, Q&A ও ছবি ব্যবহার করে তৈরি responsive web app/PWA। এতে FastAPI backend, HTML/CSS/JavaScript frontend, SQLite, চরিত্রের প্রোফাইল ও ছবি, মূল Q&A ডেটা, chat history এবং server-side multi-provider AI integration রয়েছে।

## ডেটা
- প্রথম চালুর সময় SQLite-এ ৫৫২,৮৮৩টি Q&A row তৈরি হয় (মূল দুইটি Q&A ফাইল থেকে; romantic100 ডেটা লোড করা হয় না)
- মূল Telegram বটের পাঁচটি মেয়ে চরিত্রের পূর্ণ প্রোফাইল
- প্রতিটি চরিত্রের জন্য ১০টি করে, মোট ৫০টি মূল প্রোফাইল ছবি
- বয়স/লিঙ্গ নির্বাচন বা রোমান্টিক মোড নেই; সব চ্যাট বন্ধুত্বপূর্ণ

## AI Provider
ক্রম: Gemini → Groq → OpenRouter → SambaNova → Cohere। অন্তত একটি provider-এর বৈধ API key লাগবে online AI উত্তরের জন্য। কোনো key না থাকলে local Q&A এবং offline fallback চলবে। API key কেবল server environment variable-এ রাখতে হবে।

## API key সতর্কতা
ব্যবহারকারী চ্যাটে API key দিয়েছেন, ফলে সেগুলোকে প্রকাশিত/কম্প্রোমাইজড ধরে নিতে হবে। নিরাপত্তার জন্য ওই key-গুলো ব্যবহার না করে সংশ্লিষ্ট provider dashboard থেকে নতুন key তৈরি করুন এবং কেবল server secrets-এ যোগ করুন। কোনো key এই ZIP-এ রাখা হয়নি।

## চালানো ও deploy
বাংলায় সম্পূর্ণ নির্দেশনা `DEPLOY_BN.md`-এ। Render Blueprint `render.yaml`-এ রয়েছে। Android-এ deploy হওয়া URL Chrome-এ খুলে Install app করা যায়। এটি PWA, Play Store-এর signed APK নয়।

## পরীক্ষা
`python smoke_test.py` চালিয়ে backend/frontend ও character image-এর smoke test করা যায়।
