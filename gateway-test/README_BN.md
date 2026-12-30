# MAYABANDHAN — OmniRoute আলাদা টেস্ট

এই ফোল্ডারটি শুধু আলাদা AI Gateway পরীক্ষার জন্য। মূল MAYABANDHAN অ্যাপের `main` branch বা production service এতে পরিবর্তিত হয় না।

## নিরাপত্তা
- Dashboard/API authentication চালু (`REQUIRE_API_KEY=true`)।
- কোনো Provider API key GitHub-এ রাখা যাবে না।
- প্রথমবার Dashboard খুলে onboarding wizard-এ শক্তিশালী password সেট করতে হবে; wizard-এর নির্দেশনা অনুযায়ী bootstrap token server logs থেকে নিতে হবে।
- Provider credentials শুধু Render-এর Environment settings-এ secret হিসেবে যোগ করতে হবে।

## Render
এই Dockerfile official `cheaperinference/omniroute:latest` image থেকে তৈরি। Render service-টি আলাদা test service হবে, free plan-এ এবং Singapore region-এ। Free instance restart/sleep করতে পারে; persistent storage ছাড়া gateway-এর local configuration/data স্থায়ী নাও থাকতে পারে। তাই production বা MAYABANDHAN integration হিসেবে ব্যবহার করার আগে persistence ও authentication যাচাই আবশ্যক।

## Provider accounts
OmniRoute নিজে free token দেয় না। প্রতিটি provider-এর free tier, credential, quota ও terms আলাদা। একাধিক account দিয়ে provider-এর usage limit এড়ানো যাবে না; শুধু অনুমোদিত account/key যুক্ত করতে হবে।
