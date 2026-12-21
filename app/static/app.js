const $=s=>document.querySelector(s);
let installPrompt=null;
let uid=localStorage.maya_uid||'';
let authMode='login';
const ACTIVE_LANGUAGES=['bn','hi','en'];
const COMING_SOON_LANGUAGES={ta:'Tamil',te:'Telugu',mr:'Marathi',gu:'Gujarati',kn:'Kannada',ml:'Malayalam',pa:'Punjabi',ur:'Urdu',or:'Odia',as:'Assamese'};
let chars=[],active=null,chatSessionId=null,language=['bn','hi','en','ta','te','mr','gu','kn','ml','pa','ur','or','as'].includes(localStorage.maya_language)?localStorage.maya_language:'bn',busy=false,fullPhotoSprite=true,adultMode=false,displayName=localStorage.maya_name||'বন্ধু';

const words={
bn:{authTitle:'Love Is Everything',login:'লগইন',register:'নতুন অ্যাকাউন্ট',authHintRegister:'প্রথমবার ব্যবহার করলে নতুন অ্যাকাউন্ট তৈরি করুন। পরে একই মোবাইল নম্বর/ইমেইল ও পাসওয়ার্ড দিয়ে লগইন করবেন।',authHintLogin:'আগে অ্যাকাউন্ট তৈরি করে থাকলে মোবাইল নম্বর/ইমেইল ও পাসওয়ার্ড দিয়ে লগইন করুন।',authName:'নাম',identifier:'মোবাইল নম্বর / ইমেইল',password:'পাসওয়ার্ড',create:'অ্যাকাউন্ট তৈরি করুন',authNote:'একই পাসওয়ার্ড দিয়ে মোবাইল নম্বর অথবা ইমেইল ব্যবহার করে লগইন করা যাবে।',logout:'লগআউট',shareApp:'অ্যাপ শেয়ার',shareAppText:'MAYABANDHAN অ্যাপটি ব্যবহার করে দেখুন:',shareAppCopied:'অ্যাপের লিংক কপি হয়েছে।',shareAppFailed:'অ্যাপ শেয়ার করা যায়নি। আবার চেষ্টা করুন।',install:'অ্যাপ ইনস্টল',adult:'১৮+ মোড',deleteAccount:'আমার সব চ্যাট ও তথ্য মুছে দাও',wallTitle:'চ্যাটের ওয়ালপেপার',wallDesc:'এই চরিত্রের চ্যাটের জন্য পছন্দের ব্যাকগ্রাউন্ড বেছে নাও।',wallClose:'বন্ধ করো',wallNames:['রোজ গার্ডেন','হার্টবিট','লাভ লেটার','মুনলাইট লাভ','পিঙ্ক রোমান্স','সাকুরা লাভ','ড্রিমি হার্টস','রোজ পেটাল','স্টারলাইট লাভ','ইটারনাল লাভ'],clearLabel:'চ্যাট মুছুন',backLabel:'ফিরে যাও',sendLabel:'পাঠাও',editName:'নাম',title:'কার সঙ্গে গল্প করবে?',subtitle:'তোমার পছন্দের সঙ্গীকে বেছে নাও',action:'চ্যাট শুরু করো',empty:'হ্যালো! আজ তোমার সঙ্গে গল্প করতে ভালো লাগবে। 💗',placeholder:'মনের কথা লিখো…',typing:'লিখছি…',failed:'দুঃখিত, এখন উত্তর দিতে পারছি না। একটু পরে আবার চেষ্টা করো।',clear:'এই চরিত্রের সঙ্গে তোমার পুরো চ্যাট মুছে ফেলবে?',cleared:'চ্যাট মুছে ফেলা হয়েছে। আবার গল্প শুরু করি। 💗',sub:'অনলাইন • তোমার সঙ্গে গল্প করছে',home:'হোম',privacy:'এরা AI-চালিত ভার্চুয়াল চরিত্র, বাস্তব মানুষ নয়।',language:'ভাষা',about:'পরিচয়',confirm:'মুছে ফেলো',brand:'মনের কথা, নিজের ভাষায় 💗',foot:'মায়াবন্ধন একটি ভার্চুয়াল সঙ্গী • ব্যক্তিগত তথ্য শেয়ারে সতর্ক থাকো',inshallah:'ইনশাআল্লাহ'},
hi:{brand:'दिल की बात, अपनी भाषा में 💗',foot:'मायाबंधन एक वर्चुअल साथी है • निजी जानकारी साझा करने में सावधान रहें',language:'भाषा',home:'होम',privacy:'ये AI द्वारा संचालित वर्चुअल किरदार हैं, असली लोग नहीं।',typing:'लिख रही हूँ…',failed:'माफ़ करना, अभी जवाब नहीं दे पा रही। थोड़ी देर बाद कोशिश करें।',cleared:'चैट मिटा दी गई। फिर से बात शुरू करें। 💗',sub:'ऑनलाइन • आपसे बातें कर रही है',placeholder:'अपने दिल की बात लिखो…',action:'चैट शुरू करें',empty:'नमस्ते! आज तुमसे बातें करके अच्छा लगेगा। 💗',clear:'क्या इस किरदार के साथ पूरी चैट मिटानी है?',confirm:'मिटाएँ',inshallah:'इंशाअल्लाह',authTitle:'मायाबंधन',login:'लॉगिन',register:'नया अकाउंट',authHintRegister:'पहली बार उपयोग कर रहे हैं तो नया अकाउंट बनाएँ। बाद में उसी मोबाइल नंबर/ईमेल और पासवर्ड से लॉगिन करें।',authHintLogin:'पहले से अकाउंट है तो मोबाइल नंबर/ईमेल और पासवर्ड से लॉगिन करें।',authName:'नाम',identifier:'मोबाइल नंबर / ईमेल',password:'पासवर्ड',create:'अकाउंट बनाएँ',authNote:'उसी पासवर्ड से मोबाइल नंबर या ईमेल द्वारा लॉगिन किया जा सकता है।',logout:'लॉगआउट',shareApp:'ऐप शेयर करें',shareAppText:'MAYABANDHAN ऐप इस्तेमाल करके देखें:',shareAppCopied:'ऐप लिंक कॉपी हो गया।',shareAppFailed:'ऐप शेयर नहीं हो पाया। फिर कोशिश करें।',install:'ऐप इंस्टॉल',adult:'18+ मोड',deleteAccount:'मेरी सभी चैट और जानकारी मिटाएँ',wallTitle:'चैट वॉलपेपर',wallDesc:'इस किरदार की चैट के लिए बैकग्राउंड चुनें।',wallClose:'बंद करें',wallNames:['रोज़ गार्डन','हार्टबीट','लव लेटर','मूनलाइट लव','पिंक रोमांस','सकुरा लव','ड्रीमी हार्ट्स','रोज़ पेटल','स्टारलाइट लव','इटरनल लव'],clearLabel:'चैट मिटाएँ',backLabel:'वापस',sendLabel:'भेजें',editName:'नाम',title:'किससे बातें करोगे?',subtitle:'अपनी पसंद की साथी चुनें',action:'चैट शुरू करें',empty:'नमस्ते! आज तुमसे बातें करके अच्छा लगेगा। 💗',placeholder:'अपने दिल की बात लिखो…',typing:'लिख रही हूँ…',failed:'माफ़ करना, अभी जवाब नहीं दे पा रही। थोड़ी देर बाद कोशिश करो।',clear:'क्या इस किरदार के साथ पूरी चैट मिटानी है?',cleared:'चैट मिटा दी गई। फिर से बात शुरू करें। 💗',sub:'ऑनलाइन • आपसे बातें कर रही है',home:'होम',privacy:'ये AI वर्चुअल किरदार हैं, असली लोग नहीं।',language:'भाषा',confirm:'मिटाएँ',inshallah:'इंशाअल्लाह'},
en:{brand:'Speak your heart, in your language 💗',foot:'Love Is Everything is a virtual companion • Be careful sharing personal information',language:'Language',home:'Home',privacy:'These are AI-powered virtual characters, not real people.',typing:'Typing…',failed:'Sorry, I can’t reply right now. Please try again shortly.',cleared:'Chat cleared. Let’s start again. 💗',sub:'Online • Here to chat with you',placeholder:'Write what’s on your mind…',action:'Start chatting',empty:'Hello! I’m happy to chat with you today. 💗',clear:'Delete the entire chat with this character?',confirm:'Delete',inshallah:'Inshallah',authTitle:'Love Is Everything',login:'Login',register:'Create account',authHintRegister:'Create an account to get started. You can log in later with the same mobile number/email and password.',authHintLogin:'Log in with your mobile number/email and password.',authName:'Name',identifier:'Mobile number / email',password:'Password',create:'Create account',authNote:'You can log in using either your mobile number or email with the same password.',logout:'Log out',shareApp:'Share app',shareAppText:'Try the MAYABANDHAN app:',shareAppCopied:'App link copied.',shareAppFailed:'Could not share the app. Please try again.',install:'Install app',adult:'18+ mode',deleteAccount:'Delete all my chats and data',wallTitle:'Chat wallpaper',wallDesc:'Choose a background for chats with this character.',wallClose:'Close',wallNames:['Rose Garden','Heartbeat','Love Letter','Moonlight Love','Pink Romance','Sakura Love','Dreamy Hearts','Rose Petal','Starlight Love','Eternal Love'],clearLabel:'Clear chat',backLabel:'Back',sendLabel:'Send',editName:'Name',title:'Who would you like to chat with?',subtitle:'Choose your favourite companion',action:'Start chatting',empty:'Hello! I’m happy to chat with you today. 💗',placeholder:'Write what’s on your mind…',typing:'Typing…',failed:'Sorry, I can’t reply right now. Please try again shortly.',clear:'Delete the entire chat with this character?',cleared:'Chat cleared. Let’s start again. 💗',sub:'Online • Here to chat with you',home:'Home',privacy:'These are AI-powered virtual characters, not real people.',language:'Language',confirm:'Delete'},
ta:{brand:'உங்கள் மொழியில் மனம் திறந்து பேசுங்கள் 💗',foot:'மாயாபந்தன் ஒரு மெய்நிகர் AI துணை • தனிப்பட்ட தகவல்களைப் பகிரும்போது கவனமாக இருங்கள்',language:'மொழி',home:'முகப்பு',privacy:'இவை AI இயக்கும் மெய்நிகர் கதாபாத்திரங்கள்; உண்மையான மனிதர்கள் அல்ல.',typing:'தட்டச்சு செய்கிறேன்…',failed:'மன்னிக்கவும், இப்போது பதிலளிக்க முடியவில்லை. மீண்டும் முயற்சிக்கவும்.',cleared:'உரையாடல் அழிக்கப்பட்டது. மீண்டும் தொடங்கலாம். 💗',sub:'ஆன்லைன் • உங்களுடன் பேசுகிறது',placeholder:'உங்கள் மனதில் உள்ளதை எழுதுங்கள்…',action:'உரையாடலைத் தொடங்கு',empty:'வணக்கம்! இன்று உங்களுடன் பேசுவதில் மகிழ்ச்சி. 💗',clear:'இந்தக் கதாபாத்திரத்துடனான முழு உரையாடலையும் அழிக்கவா?',confirm:'அழி',login:'உள்நுழை',register:'புதிய கணக்கு',authName:'பெயர்',identifier:'மொபைல் எண் / மின்னஞ்சல்',password:'கடவுச்சொல்',create:'கணக்கை உருவாக்கு',logout:'வெளியேறு',install:'செயலியை நிறுவு',deleteAccount:'எனது உரையாடல்கள் மற்றும் தரவை நீக்கு',wallTitle:'அரட்டை வால்பேப்பர்',wallDesc:'இந்தக் கதாபாத்திரத்திற்கான பின்னணியைத் தேர்ந்தெடுக்கவும்',wallClose:'மூடு',editName:'பெயர்',title:'யாருடன் பேச விரும்புகிறீர்கள்?',subtitle:'உங்களுக்குப் பிடித்த துணையைத் தேர்ந்தெடுக்கவும்'},
te:{brand:'మీ మనసులోని మాటను మీ భాషలో చెప్పండి 💗',foot:'మాయాబంధన్ ఒక వర్చువల్ AI సహచరుడు • వ్యక్తిగత సమాచారాన్ని పంచుకునేటప్పుడు జాగ్రత్తగా ఉండండి',language:'భాష',home:'హోమ్',privacy:'ఇవి AI ఆధారిత వర్చువల్ పాత్రలు; నిజమైన వ్యక్తులు కావు.',typing:'టైప్ చేస్తోంది…',failed:'క్షమించండి, ఇప్పుడు సమాధానం ఇవ్వలేకపోతున్నాను. మళ్లీ ప్రయత్నించండి.',cleared:'చాట్ తొలగించబడింది. మళ్లీ ప్రారంభిద్దాం. 💗',sub:'ఆన్‌లైన్ • మీతో మాట్లాడుతోంది',placeholder:'మీ మనసులోని మాట రాయండి…',action:'చాట్ ప్రారంభించండి',empty:'నమస్కారం! ఈ రోజు మీతో మాట్లాడటం ఆనందంగా ఉంది. 💗',clear:'ఈ పాత్రతో ఉన్న మొత్తం చాట్‌ను తొలగించాలా?',confirm:'తొలగించు',login:'లాగిన్',register:'కొత్త ఖాతా',authName:'పేరు',identifier:'మొబైల్ నంబర్ / ఇమెయిల్',password:'పాస్‌వర్డ్',create:'ఖాతా సృష్టించండి',logout:'లాగ్ అవుట్',install:'యాప్ ఇన్‌స్టాల్',deleteAccount:'నా చాట్‌లు మరియు డేటా తొలగించు',wallTitle:'చాట్ వాల్‌పేపర్',wallDesc:'ఈ పాత్ర చాట్‌కు నేపథ్యాన్ని ఎంచుకోండి',wallClose:'మూసివేయి',editName:'పేరు',title:'ఎవరితో మాట్లాడాలనుకుంటున్నారు?',subtitle:'మీకు నచ్చిన సహచరుడిని ఎంచుకోండి'},
mr:{brand:'तुमच्या मनातील गोष्ट, तुमच्या भाषेत 💗',foot:'मायाबंधन हा AI-आधारित आभासी साथी आहे • वैयक्तिक माहिती शेअर करताना काळजी घ्या',language:'भाषा',home:'मुख्यपृष्ठ',privacy:'ही AI-आधारित आभासी पात्रे आहेत; खरी माणसे नाहीत.',typing:'लिहित आहे…',failed:'माफ करा, आत्ता उत्तर देता येत नाही. पुन्हा प्रयत्न करा.',cleared:'चॅट हटवली. पुन्हा सुरू करूया. 💗',sub:'ऑनलाइन • तुमच्याशी बोलत आहे',placeholder:'मनातले लिहा…',action:'गप्पा सुरू करा',empty:'नमस्कार! आज तुमच्याशी बोलून आनंद होईल. 💗',clear:'या पात्रासोबतची संपूर्ण चॅट हटवायची का?',confirm:'हटवा',login:'लॉगिन',register:'नवीन खाते',authName:'नाव',identifier:'मोबाईल नंबर / ईमेल',password:'पासवर्ड',create:'खाते तयार करा',logout:'लॉगआउट',install:'अॅप इंस्टॉल करा',deleteAccount:'माझ्या सर्व चॅट आणि माहिती हटवा',wallTitle:'चॅट वॉलपेपर',wallDesc:'या पात्राच्या चॅटसाठी पार्श्वभूमी निवडा',wallClose:'बंद करा',editName:'नाव',title:'कोणाशी गप्पा मारायच्या?',subtitle:'तुमचा आवडता साथी निवडा'},
gu:{brand:'તમારા મનની વાત, તમારી ભાષામાં 💗',foot:'માયાબંધન એક વર્ચ્યુઅલ AI સાથી છે • વ્યક્તિગત માહિતી શેર કરતી વખતે સાવચેત રહો',language:'ભાષા',home:'હોમ',privacy:'આ AI દ્વારા સંચાલિત વર્ચ્યુઅલ પાત્રો છે, વાસ્તવિક લોકો નથી.',typing:'લખી રહ્યું છે…',failed:'માફ કરશો, અત્યારે જવાબ આપી શકતો નથી. ફરી પ્રયાસ કરો.',cleared:'ચેટ દૂર થઈ. ફરી શરૂ કરીએ. 💗',sub:'ઓનલાઇન • તમારી સાથે વાત કરે છે',placeholder:'તમારા મનની વાત લખો…',action:'વાતચીત શરૂ કરો',empty:'નમસ્તે! આજે તમારી સાથે વાત કરીને આનંદ થશે. 💗',clear:'આ પાત્ર સાથેની આખી ચેટ કાઢી નાખવી છે?',confirm:'કાઢી નાખો',login:'લૉગિન',register:'નવું ખાતું',authName:'નામ',identifier:'મોબાઇલ નંબર / ઇમેઇલ',password:'પાસવર્ડ',create:'ખાતું બનાવો',logout:'લૉગઆઉટ',install:'ઍપ ઇન્સ્ટોલ કરો',deleteAccount:'મારી બધી ચેટ અને માહિતી કાઢી નાખો',wallTitle:'ચેટ વૉલપેપર',wallDesc:'આ પાત્રની ચેટ માટે પૃષ્ઠભૂમિ પસંદ કરો',wallClose:'બંધ કરો',editName:'નામ',title:'કોની સાથે વાત કરશો?',subtitle:'તમારા મનપસંદ સાથીને પસંદ કરો'},
kn:{brand:'ನಿಮ್ಮ ಮನದ ಮಾತು, ನಿಮ್ಮ ಭಾಷೆಯಲ್ಲಿ 💗',foot:'ಮಾಯಾಬಂಧನ್ ಒಂದು ವರ್ಚುವಲ್ AI ಸಂಗಾತಿ • ವೈಯಕ್ತಿಕ ಮಾಹಿತಿಯನ್ನು ಹಂಚುವಾಗ ಎಚ್ಚರಿಕೆ ವಹಿಸಿ',language:'ಭಾಷೆ',home:'ಮುಖಪುಟ',privacy:'ಇವು AI ಚಾಲಿತ ವರ್ಚುವಲ್ ಪಾತ್ರಗಳು; ನಿಜವಾದ ವ್ಯಕ್ತಿಗಳಲ್ಲ.',typing:'ಟೈಪ್ ಮಾಡುತ್ತಿದೆ…',failed:'ಕ್ಷಮಿಸಿ, ಈಗ ಉತ್ತರಿಸಲು ಸಾಧ್ಯವಾಗುತ್ತಿಲ್ಲ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.',cleared:'ಚಾಟ್ ಅಳಿಸಲಾಗಿದೆ. ಮತ್ತೆ ಆರಂಭಿಸೋಣ. 💗',sub:'ಆನ್‌ಲೈನ್ • ನಿಮ್ಮೊಂದಿಗೆ ಮಾತನಾಡುತ್ತಿದೆ',placeholder:'ನಿಮ್ಮ ಮನದ ಮಾತು ಬರೆಯಿರಿ…',action:'ಚಾಟ್ ಪ್ರಾರಂಭಿಸಿ',empty:'ನಮಸ್ಕಾರ! ಇಂದು ನಿಮ್ಮೊಂದಿಗೆ ಮಾತನಾಡಲು ಸಂತೋಷವಾಗುತ್ತದೆ. 💗',clear:'ಈ ಪಾತ್ರದೊಂದಿಗೆ ಇರುವ ಸಂಪೂರ್ಣ ಚಾಟ್ ಅಳಿಸಬೇಕೇ?',confirm:'ಅಳಿಸಿ',login:'ಲಾಗಿನ್',register:'ಹೊಸ ಖಾತೆ',authName:'ಹೆಸರು',identifier:'ಮೊಬೈಲ್ ಸಂಖ್ಯೆ / ಇಮೇಲ್',password:'ಪಾಸ್‌ವರ್ಡ್',create:'ಖಾತೆ ರಚಿಸಿ',logout:'ಲಾಗ್ ಔಟ್',install:'ಆ್ಯಪ್ ಸ್ಥಾಪಿಸಿ',deleteAccount:'ನನ್ನ ಎಲ್ಲಾ ಚಾಟ್ ಮತ್ತು ಮಾಹಿತಿಯನ್ನು ಅಳಿಸಿ',wallTitle:'ಚಾಟ್ ವಾಲ್‌ಪೇಪರ್',wallDesc:'ಈ ಪಾತ್ರದ ಚಾಟ್‌ಗೆ ಹಿನ್ನೆಲೆ ಆಯ್ಕೆಮಾಡಿ',wallClose:'ಮುಚ್ಚಿ',editName:'ಹೆಸರು',title:'ಯಾರೊಂದಿಗೆ ಮಾತನಾಡಲು ಬಯಸುತ್ತೀರಿ?',subtitle:'ನಿಮ್ಮ ಮೆಚ್ಚಿನ ಸಂಗಾತಿಯನ್ನು ಆಯ್ಕೆಮಾಡಿ'},
ml:{brand:'നിങ്ങളുടെ മനസ്സ്, നിങ്ങളുടെ ഭാഷയിൽ 💗',foot:'മായാബന്ധൻ ഒരു വെർച്വൽ AI കൂട്ടുകാരനാണ് • സ്വകാര്യ വിവരങ്ങൾ പങ്കിടുമ്പോൾ ശ്രദ്ധിക്കുക',language:'ഭാഷ',home:'ഹോം',privacy:'ഇവ AI നിയന്ത്രിക്കുന്ന വെർച്വൽ കഥാപാത്രങ്ങളാണ്; യഥാർത്ഥ ആളുകളല്ല.',typing:'ടൈപ്പ് ചെയ്യുന്നു…',failed:'ക്ഷമിക്കണം, ഇപ്പോൾ മറുപടി നൽകാനാകുന്നില്ല. വീണ്ടും ശ്രമിക്കുക.',cleared:'ചാറ്റ് നീക്കം ചെയ്തു. വീണ്ടും തുടങ്ങാം. 💗',sub:'ഓൺലൈൻ • നിങ്ങളോട് സംസാരിക്കുന്നു',placeholder:'മനസ്സിലുള്ളത് എഴുതൂ…',action:'സംസാരം തുടങ്ങുക',empty:'നമസ്കാരം! ഇന്ന് നിങ്ങളോട് സംസാരിക്കാൻ സന്തോഷം. 💗',clear:'ഈ കഥാപാത്രവുമായുള്ള മുഴുവൻ ചാറ്റും നീക്കണോ?',confirm:'നീക്കുക',login:'ലോഗിൻ',register:'പുതിയ അക്കൗണ്ട്',authName:'പേര്',identifier:'മൊബൈൽ നമ്പർ / ഇമെയിൽ',password:'പാസ്‌വേഡ്',create:'അക്കൗണ്ട് സൃഷ്ടിക്കുക',logout:'ലോഗ് ഔട്ട്',install:'ആപ്പ് ഇൻസ്റ്റാൾ ചെയ്യുക',deleteAccount:'എന്റെ എല്ലാ ചാറ്റുകളും വിവരങ്ങളും നീക്കുക',wallTitle:'ചാറ്റ് വാൾപേപ്പർ',wallDesc:'ഈ കഥാപാത്രത്തിന്റെ ചാറ്റിനായി പശ്ചാത്തലം തിരഞ്ഞെടുക്കുക',wallClose:'അടയ്ക്കുക',editName:'പേര്',title:'ആരോടാണ് സംസാരിക്കാൻ ആഗ്രഹിക്കുന്നത്?',subtitle:'ഇഷ്ടപ്പെട്ട കൂട്ടുകാരനെ തിരഞ്ഞെടുക്കൂ'},
pa:{brand:'ਆਪਣੇ ਦਿਲ ਦੀ ਗੱਲ, ਆਪਣੀ ਭਾਸ਼ਾ ਵਿੱਚ 💗',foot:'ਮਾਇਆਬੰਧਨ ਇੱਕ ਵਰਚੁਅਲ AI ਸਾਥੀ ਹੈ • ਨਿੱਜੀ ਜਾਣਕਾਰੀ ਸਾਂਝੀ ਕਰਦੇ ਸਮੇਂ ਸਾਵਧਾਨ ਰਹੋ',language:'ਭਾਸ਼ਾ',home:'ਮੁੱਖ ਪੰਨਾ',privacy:'ਇਹ AI ਨਾਲ ਚੱਲਣ ਵਾਲੇ ਵਰਚੁਅਲ ਕਿਰਦਾਰ ਹਨ, ਅਸਲੀ ਲੋਕ ਨਹੀਂ।',typing:'ਲਿਖ ਰਿਹਾ/ਰਹੀ ਹੈ…',failed:'ਮਾਫ਼ ਕਰਨਾ, ਹੁਣ ਜਵਾਬ ਨਹੀਂ ਦੇ ਸਕਦਾ/ਸਕਦੀ। ਫਿਰ ਕੋਸ਼ਿਸ਼ ਕਰੋ।',cleared:'ਚੈਟ ਮਿਟਾ ਦਿੱਤੀ। ਫਿਰ ਸ਼ੁਰੂ ਕਰੀਏ। 💗',sub:'ਆਨਲਾਈਨ • ਤੁਹਾਡੇ ਨਾਲ ਗੱਲ ਕਰ ਰਿਹਾ/ਰਹੀ ਹੈ',placeholder:'ਆਪਣੇ ਦਿਲ ਦੀ ਗੱਲ ਲਿਖੋ…',action:'ਗੱਲਬਾਤ ਸ਼ੁਰੂ ਕਰੋ',empty:'ਸਤ ਸ੍ਰੀ ਅਕਾਲ! ਅੱਜ ਤੁਹਾਡੇ ਨਾਲ ਗੱਲ ਕਰਕੇ ਖੁਸ਼ੀ ਹੋਵੇਗੀ। 💗',clear:'ਕੀ ਇਸ ਕਿਰਦਾਰ ਨਾਲ ਪੂਰੀ ਚੈਟ ਮਿਟਾਉਣੀ ਹੈ?',confirm:'ਮਿਟਾਓ',login:'ਲਾਗਇਨ',register:'ਨਵਾਂ ਖਾਤਾ',authName:'ਨਾਮ',identifier:'ਮੋਬਾਈਲ ਨੰਬਰ / ਈਮੇਲ',password:'ਪਾਸਵਰਡ',create:'ਖਾਤਾ ਬਣਾਓ',logout:'ਲਾਗ ਆਉਟ',install:'ਐਪ ਇੰਸਟਾਲ ਕਰੋ',deleteAccount:'ਮੇਰੀਆਂ ਸਾਰੀਆਂ ਚੈਟਾਂ ਅਤੇ ਜਾਣਕਾਰੀ ਮਿਟਾਓ',wallTitle:'ਚੈਟ ਵਾਲਪੇਪਰ',wallDesc:'ਇਸ ਕਿਰਦਾਰ ਦੀ ਚੈਟ ਲਈ ਪਿਛੋਕੜ ਚੁਣੋ',wallClose:'ਬੰਦ ਕਰੋ',editName:'ਨਾਮ',title:'ਤੁਸੀਂ ਕਿਸ ਨਾਲ ਗੱਲ ਕਰਨੀ ਚਾਹੁੰਦੇ ਹੋ?',subtitle:'ਆਪਣਾ ਪਸੰਦੀਦਾ ਸਾਥੀ ਚੁਣੋ'},
ur:{brand:'اپنے دل کی بات، اپنی زبان میں 💗',foot:'مایابندھن ایک ورچوئل AI ساتھی ہے • ذاتی معلومات شیئر کرتے وقت احتیاط کریں',language:'زبان',home:'ہوم',privacy:'یہ AI سے چلنے والے ورچوئل کردار ہیں، حقیقی انسان نہیں۔',typing:'لکھ رہی ہوں…',failed:'معاف کیجیے، ابھی جواب نہیں دے پا رہی۔ دوبارہ کوشش کریں۔',cleared:'چیٹ صاف کر دی گئی۔ دوبارہ شروع کرتے ہیں۔ 💗',sub:'آن لائن • آپ سے بات کر رہی ہوں',placeholder:'اپنے دل کی بات لکھیں…',action:'بات چیت شروع کریں',empty:'السلام علیکم! آج آپ سے بات کر کے خوشی ہوگی۔ 💗',clear:'کیا اس کردار کے ساتھ پوری چیٹ حذف کرنی ہے؟',confirm:'حذف کریں',login:'لاگ اِن',register:'نیا اکاؤنٹ',authName:'نام',identifier:'موبائل نمبر / ای میل',password:'پاس ورڈ',create:'اکاؤنٹ بنائیں',logout:'لاگ آؤٹ',install:'ایپ انسٹال کریں',deleteAccount:'میری تمام چیٹس اور معلومات حذف کریں',wallTitle:'چیٹ وال پیپر',wallDesc:'اس کردار کی چیٹ کے لیے پس منظر منتخب کریں',wallClose:'بند کریں',editName:'نام',title:'آپ کس سے بات کرنا چاہیں گے؟',subtitle:'اپنا پسندیدہ ساتھی منتخب کریں'},
or:{brand:'ଆପଣଙ୍କ ମନର କଥା, ନିଜ ଭାଷାରେ 💗',foot:'ମାୟାବନ୍ଧନ ଏକ ଭର୍ଚୁଆଲ୍ AI ସାଥୀ • ବ୍ୟକ୍ତିଗତ ତଥ୍ୟ ସେୟାର କରିବାବେଳେ ସାବଧାନ ରୁହନ୍ତୁ',language:'ଭାଷା',home:'ମୂଳପୃଷ୍ଠା',privacy:'ଏଗୁଡ଼ିକ AI ଦ୍ୱାରା ପରିଚାଳିତ ଭର୍ଚୁଆଲ୍ ଚରିତ୍ର; ପ୍ରକୃତ ମଣିଷ ନୁହେଁ।',typing:'ଲେଖୁଛି…',failed:'ଦୁଃଖିତ, ଏବେ ଉତ୍ତର ଦେଇପାରୁନି। ପୁଣି ଚେଷ୍ଟା କରନ୍ତୁ।',cleared:'ଚାଟ୍ ହଟାଗଲା। ପୁଣି ଆରମ୍ଭ କରିବା। 💗',sub:'ଅନଲାଇନ୍ • ଆପଣଙ୍କ ସହ କଥା ହେଉଛି',placeholder:'ମନର କଥା ଲେଖନ୍ତୁ…',action:'କଥା ଆରମ୍ଭ କରନ୍ତୁ',empty:'ନମସ୍କାର! ଆଜି ଆପଣଙ୍କ ସହ କଥା ହୋଇ ଖୁସି ଲାଗିବ। 💗',clear:'ଏହି ଚରିତ୍ର ସହ ସମସ୍ତ ଚାଟ୍ ହଟାଇବେ କି?',confirm:'ହଟାନ୍ତୁ',login:'ଲଗ୍ଇନ୍',register:'ନୂଆ ଖାତା',authName:'ନାମ',identifier:'ମୋବାଇଲ୍ ନମ୍ବର / ଇମେଲ୍',password:'ପାସୱାର୍ଡ',create:'ଖାତା ତିଆରି କରନ୍ତୁ',logout:'ଲଗ୍ଆଉଟ୍',install:'ଆପ୍ ଇନଷ୍ଟଲ୍ କରନ୍ତୁ',deleteAccount:'ମୋର ସମସ୍ତ ଚାଟ୍ ଓ ତଥ୍ୟ ହଟାନ୍ତୁ',wallTitle:'ଚାଟ୍ ୱାଲପେପର୍',wallDesc:'ଏହି ଚରିତ୍ରର ଚାଟ୍ ପାଇଁ ପୃଷ୍ଠଭୂମି ବାଛନ୍ତୁ',wallClose:'ବନ୍ଦ କରନ୍ତୁ',editName:'ନାମ',title:'ଆପଣ କାହା ସହ କଥା ହେବାକୁ ଚାହାନ୍ତି?',subtitle:'ଆପଣଙ୍କ ପସନ୍ଦର ସାଥୀ ବାଛନ୍ତୁ'},
as:{brand:'মনৰ কথা, নিজৰ ভাষাত 💗',foot:'মায়াবন্ধন এটা ভাৰ্চুৱেল AI সংগী • ব্যক্তিগত তথ্য ভাগ-বতৰা কৰোঁতে সাৱধান হওক',language:'ভাষা',home:'মুখ্যপৃষ্ঠা',privacy:'এইবোৰ AI-চালিত ভাৰ্চুৱেল চৰিত্ৰ, বাস্তৱ মানুহ নহয়।',typing:'লিখি আছে…',failed:'ক্ষমা কৰিব, এতিয়া উত্তৰ দিব পৰা নাই। আকৌ চেষ্টা কৰক।',cleared:'চাট মচি পেলোৱা হ’ল। আকৌ আৰম্ভ কৰোঁ। 💗',sub:'অনলাইন • আপোনাৰ সৈতে কথা পাতিছে',placeholder:'মনৰ কথাখিনি লিখক…',action:'কথা আৰম্ভ কৰক',empty:'নমস্কাৰ! আজি আপোনাৰ সৈতে কথা পাতি ভাল লাগিব। 💗',clear:'এই চৰিত্ৰটোৰ সৈতে হোৱা সম্পূৰ্ণ চাট মচি পেলাব নেকি?',confirm:'মচক',login:'লগইন',register:'নতুন একাউণ্ট',authName:'নাম',identifier:'মোবাইল নম্বৰ / ইমেইল',password:'পাছৱৰ্ড',create:'একাউণ্ট সৃষ্টি কৰক',logout:'লগআউট',install:'এপ ইনষ্টল কৰক',deleteAccount:'মোৰ সকলো চাট আৰু তথ্য মচি পেলাওক',wallTitle:'চাট ৱালপেপাৰ',wallDesc:'এই চৰিত্ৰৰ চাটৰ বাবে পটভূমি বাছনি কৰক',wallClose:'বন্ধ কৰক',editName:'নাম',title:'আপুনি কাৰ সৈতে কথা পাতিব বিচাৰে?',subtitle:'আপোনাৰ পছন্দৰ সংগী বাছনি কৰক'}
};
const names={bn:['রিয়া','প্রিয়া','অনন্যা','মেঘা','তানিয়া','সায়ন্তনী','ইশিতা','মৌসুমী','সোহিনী','তৃষা','আরফাজ','ফিরদৌস','রফিজুল','আলিম','শামিম','রিপন','শাহিন','ইমরান','ব্যঙ্গোল','আকরাম'],hi:['रिया','प्रिया','अनन्या','मेघा','तान्या','सायंतनी','इशिता','मौसुमी','सोहिनी','त्रिशा','आरफ़ाज़','फ़िरदौस','रफ़ीज़ुल','आलिम','शामिम','रिपन','शाहिन','इमरान','बेंगॉल','अकरम'],en:['Riya','Priya','Ananya','Megha','Taniya','Sayantani','Ishita','Mousumi','Sohini','Trisha','Arfaz','Firdous','Rafizul','Alim','Shamim','Ripon','Shahin','Imran','Bengol','Akram']}

// Native-script fallbacks ensure character names never revert to Bengali/English
// when the live profile/status translation service is temporarily unavailable.
Object.assign(names,{
 ta:['ரியா','பிரியா','அனன்யா','மேகா','தானியா','சாயந்தனி','இஷிதா','மௌசுமி','சோஹினி','திரிஷா','அர்ஃபாஸ்','ஃபிர்தௌஸ்','ரஃபிசுல்','ஆலிம்','ஷமிம்','ரிப்பன்','ஷாஹின்','இம்ரான்','பெங்கோல்','அக்ரம்'],
 te:['రియా','ప్రియా','అనన్య','మేఘా','తానియా','సాయంతని','ఇషితా','మౌసుమి','సోహిని','త్రిషా','అర్ఫాజ్','ఫిర్దౌస్','రఫీజుల్','ఆలిమ్','షమీమ్','రిపన్','షాహిన్','ఇమ్రాన్','బెంగోల్','అక్రమ్'],
 mr:['रिया','प्रिया','अनन्या','मेघा','तानिया','सायंतनी','इशिता','मौसुमी','सोहिनी','त्रिशा','अरफाज','फिरदौस','रफीजुल','आलिम','शमीम','रिपन','शाहिन','इम्रान','बेंगोल','अकरम'],
 gu:['રિયા','પ્રિયા','અનન્યા','મેઘા','તાનિયા','સાયંતની','ઇશિતા','મૌસુમી','સોહિની','ત્રિશા','અરફાઝ','ફિરદૌસ','રફીઝુલ','આલિમ','શમીમ','રિપન','શાહિન','ઇમરાન','બેંગોલ','અક્રમ'],
 kn:['ರಿಯಾ','ಪ್ರಿಯಾ','ಅನನ್ಯಾ','ಮೇಘಾ','ತಾನಿಯಾ','ಸಾಯಂತನಿ','ಇಶಿತಾ','ಮೌಸುಮಿ','ಸೋಹಿನಿ','ತ್ರಿಷಾ','ಅರ್ಫಾಜ್','ಫಿರ್ದೌಸ್','ರಫೀಜುಲ್','ಆಲಿಂ','ಶಮೀಮ್','ರಿಪನ್','ಶಾಹಿನ್','ಇಮ್ರಾನ್','ಬೆಂಗೋಲ್','ಅಕ್ರಮ್'],
 ml:['റിയ','പ്രിയ','അനന്യ','മേഘ','താനിയ','സായന്തനി','ഇഷിത','മൗസുമി','സോഹിനി','ത്രിഷ','അർഫാസ്','ഫിർദൗസ്','റഫീസുൽ','ആലിം','ഷമീം','റിപ്പൺ','ഷാഹിൻ','ഇമ്രാൻ','ബെംഗോൾ','അക്രം'],
 pa:['ਰਿਆ','ਪ੍ਰਿਆ','ਅਨਨਿਆ','ਮੇਘਾ','ਤਾਨੀਆ','ਸਾਇੰਤਨੀ','ਇਸ਼ਿਤਾ','ਮੌਸੁਮੀ','ਸੋਹਿਨੀ','ਤ੍ਰਿਸ਼ਾ','ਅਰਫਾਜ਼','ਫਿਰਦੌਸ','ਰਫੀਜ਼ੁਲ','ਆਲਿਮ','ਸ਼ਮੀਮ','ਰਿਪਨ','ਸ਼ਾਹਿਨ','ਇਮਰਾਨ','ਬੇਂਗੋਲ','ਅਕਰਮ'],
 ur:['ریا','پریا','اننیا','میگھا','تانیا','ساینتنی','ایشیتا','موسومی','سوہنی','تریشا','ارفاظ','فردوس','رفیع الزول','عالم','شمیم','رپن','شاہین','عمران','بنگول','اکرم'],
 or:['ରିୟା','ପ୍ରିୟା','ଅନନ୍ୟା','ମେଘା','ତାନିଆ','ସାୟନ୍ତନୀ','ଇଶିତା','ମୌସୁମୀ','ସୋହିନୀ','ତ୍ରିଶା','ଆରଫାଜ','ଫିରଦୌସ','ରଫିଜୁଲ','ଆଲିମ','ଶାମିମ','ରିପନ','ଶାହିନ','ଇମ୍ରାନ','ବେଙ୍ଗୋଲ','ଅକ୍ରମ'],
 as:['ৰিয়া','প্ৰিয়া','অনন্যা','মেঘা','তানিয়া','সায়ন্তনী','ইশিতা','মৌচুমী','সোহিনী','তৃষা','আৰফাজ','ফিৰদৌস','ৰফিজুল','আলিম','শ্বামীম','ৰিপন','শ্বাহিন','ইমৰান','বেংগল','আকৰাম']
});
const bios={bn:['কলকাতা • বই ও গান ভালোবাসে','দিল্লি • নাচ ও আড্ডা পছন্দ','বন্ধুত্বপূর্ণ ও প্রাণবন্ত','শান্ত স্বভাবের, গল্প করতে ভালোবাসে','হাসিখুশি, গানপ্রেমী','বই ও গান পছন্দ','বন্ধুত্বপূর্ণ','গল্প করতে ভালোবাসে','হাসিখুশি','প্রাণবন্ত','পশ্চিমবঙ্গ • বন্ধুত্বপূর্ণ','পশ্চিমবঙ্গ • গানপ্রেমী','পশ্চিমবঙ্গ • গল্পপ্রিয়','পশ্চিমবঙ্গ • শান্ত স্বভাব','পশ্চিমবঙ্গ • হাসিখুশি','পশ্চিমবঙ্গ • আড্ডাপ্রিয়','পশ্চিমবঙ্গ • বইপ্রেমী','পশ্চিমবঙ্গ • প্রাণবন্ত','পশ্চিমবঙ্গ • বন্ধুত্বপূর্ণ','পশ্চিমবঙ্গ • গল্পপ্রিয়'],hi:['कोलकाता • किताबें और संगीत','दिल्ली • नृत्य और दोस्ती','मिलनसार और खुशमिज़ाज','शांत स्वभाव, बातें पसंद','हँसमुख और संगीत प्रेमी','किताबें और संगीत पसंद','मिलनसार','बातें करना पसंद','हँसमुख','खुशमिज़ाज','पश्चिम बंगाल • दोस्ताना','पश्चिम बंगाल • संगीत प्रेमी','पश्चिम बंगाल • बातचीत पसंद','पश्चिम बंगाल • शांत','पश्चिम बंगाल • खुशमिज़ाज','पश्चिम बंगाल • दोस्ताना','पश्चिम बंगाल • किताबें पसंद','पश्चिम बंगाल • मिलनसार','पश्चिम बंगाल • दोस्ताना','पश्चिम बंगाल • बातचीत पसंद'],en:['Kolkata • Loves books & music','Delhi • Loves dance & friends','Friendly and lively','Calm, loves conversations','Cheerful and loves music','Loves books and music','Friendly','Loves conversations','Cheerful','Lively','West Bengal • Friendly','West Bengal • Music lover','West Bengal • Loves chatting','West Bengal • Calm','West Bengal • Cheerful','West Bengal • Sociable','West Bengal • Book lover','West Bengal • Lively','West Bengal • Friendly','West Bengal • Loves chatting']}
function tr(k){const w=words[language]||words.en;return w[k]??words.en[k]??words.bn[k]??k}
function charName(id){return (names[language]||names.en)[id]||(names.en||[])[id]||' '}
function toast(t){const x=$('#toast');x.textContent=t;x.classList.add('show');setTimeout(()=>x.classList.remove('show'),2400)}
async function refreshAdultMode(){try{const m=await api('/api/mode/'+encodeURIComponent(uid));if(!m.adult_mode){await api('/api/mode/'+encodeURIComponent(uid),{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({adult:true})})}adultMode=true}catch(e){console.warn('Could not enable Adult Plus mode:',e)}}
async function api(url,opts){const r=await fetch(url,{credentials:'same-origin',...(opts||{})});let j={};try{j=await r.json()}catch{}if(!r.ok)throw Error(j.detail||'Request failed');return j}
function showComingSoon(selected,source='app'){
 const screen=$('#comingSoonScreen');if(!screen)return;
 const label=$('#comingSoonLanguage');if(label)label.textContent=COMING_SOON_LANGUAGES[selected]||'This language';
 const heading=$('#comingSoonHeading');if(heading)heading.textContent='Coming Soon';
 const detail=$('#comingSoonDetail');if(detail)detail.textContent='This language is coming soon to MAYABANDHAN. For now, please use Bengali, Hindi, or English.';
 const back=$('#comingSoonBack');if(back)back.textContent='Go back';
 screen.dataset.source=source;screen.classList.remove('hidden');screen.setAttribute('aria-hidden','false');
}
function closeComingSoon(){const screen=$('#comingSoonScreen');if(!screen)return;screen.classList.add('hidden');screen.setAttribute('aria-hidden','true');['#language','#authLanguage','#gateLanguage'].forEach(id=>{const el=$(id);if(el)el.value=language})}
$('#comingSoonBack')?.addEventListener('click',closeComingSoon);
function setSupportedLanguage(selected){
 if(!ACTIVE_LANGUAGES.includes(selected)){showComingSoon(selected,'app');return}
 language=selected;localStorage.maya_language=language;$('#language').value=language;closeComingSoon();applyLanguage();renderCards();
 if(active){$('#activeName').textContent=charName(active.id);$('#chatSub').textContent=tr('sub');$('#messageInput').placeholder=tr('placeholder');if(!$('#characterProfile').classList.contains('hidden'))renderCharacterProfile()}
}
// Bengali, Hindi, and English are active; the remaining ten choices open Coming Soon.

let liveOtherUser=null,liveLastMessageId=0,livePollTimer=null;
function liveT(key){
 const copy={
  bn:{title:'🌐 লাইভ ইউজার',subtitle:'অ্যাপের অন্যান্য ইউজারের সঙ্গে কথা বলুন',loading:'ইউজার লোড হচ্ছে…',empty:'এখনো অন্য কোনো রেজিস্টার্ড ইউজার নেই।',online:'● অনলাইন',offline:'○ অফলাইন',chat:'চ্যাট',placeholder:'মেসেজ লিখুন…',send:'পাঠান',profileEdit:'নাম পরিবর্তন',namePrompt:'নতুন নাম লিখুন',nameRequired:'নাম লিখুন',nameSaved:'নাম পরিবর্তন হয়েছে'},
  hi:{title:'🌐 लाइव उपयोगकर्ता',subtitle:'ऐप के दूसरे उपयोगकर्ताओं से बात करें',loading:'उपयोगकर्ता लोड हो रहे हैं…',empty:'अभी कोई अन्य पंजीकृत उपयोगकर्ता नहीं है।',online:'● ऑनलाइन',offline:'○ ऑफलाइन',chat:'चैट',placeholder:'संदेश लिखें…',send:'भेजें',profileEdit:'नाम बदलें',namePrompt:'नया नाम लिखें',nameRequired:'नाम लिखें',nameSaved:'नाम बदल दिया गया'},
  en:{title:'🌐 Live Users',subtitle:'Chat with other app users',loading:'Loading users…',empty:'No other registered users yet.',online:'● Online',offline:'○ Offline',chat:'Chat',placeholder:'Write a message…',send:'Send',profileEdit:'Change name',namePrompt:'Enter a new name',nameRequired:'Please enter a name',nameSaved:'Name updated'},
  ta:{title:'🌐 நேரலை பயனர்கள்',subtitle:'பிற செயலி பயனர்களுடன் பேசுங்கள்',loading:'பயனர்கள் ஏற்றப்படுகின்றனர்…',empty:'வேறு பதிவு செய்த பயனர்கள் இல்லை.',online:'● ஆன்லைன்',offline:'○ ஆஃப்லைன்',chat:'அரட்டை',placeholder:'செய்தி எழுதுங்கள்…',send:'அனுப்பு',profileEdit:'பெயரை மாற்று',namePrompt:'புதிய பெயரை உள்ளிடவும்',nameRequired:'பெயரை உள்ளிடவும்',nameSaved:'பெயர் புதுப்பிக்கப்பட்டது'},
  te:{title:'🌐 లైవ్ యూజర్లు',subtitle:'ఇతర యాప్ వినియోగదారులతో మాట్లాడండి',loading:'వినియోగదారులను లోడ్ చేస్తోంది…',empty:'ఇతర నమోదు చేసిన వినియోగదారులు లేరు.',online:'● ఆన్‌లైన్',offline:'○ ఆఫ్‌లైన్',chat:'చాట్',placeholder:'సందేశం రాయండి…',send:'పంపు',profileEdit:'పేరు మార్చు',namePrompt:'కొత్త పేరు నమోదు చేయండి',nameRequired:'పేరు నమోదు చేయండి',nameSaved:'పేరు నవీకరించబడింది'},
  mr:{title:'🌐 लाइव्ह वापरकर्ते',subtitle:'इतर अॅप वापरकर्त्यांशी बोला',loading:'वापरकर्ते लोड होत आहेत…',empty:'इतर नोंदणीकृत वापरकर्ते नाहीत.',online:'● ऑनलाइन',offline:'○ ऑफलाइन',chat:'चॅट',placeholder:'संदेश लिहा…',send:'पाठवा',profileEdit:'नाव बदला',namePrompt:'नवीन नाव लिहा',nameRequired:'नाव लिहा',nameSaved:'नाव बदलले'},
  gu:{title:'🌐 લાઇવ યુઝર્સ',subtitle:'અન્ય એપ વપરાશકર્તાઓ સાથે વાત કરો',loading:'યુઝર્સ લોડ થઈ રહ્યા છે…',empty:'હજુ અન્ય નોંધાયેલા યુઝર્સ નથી.',online:'● ઑનલાઇન',offline:'○ ઑફલાઇન',chat:'ચેટ',placeholder:'મેસેજ લખો…',send:'મોકલો',profileEdit:'નામ બદલો',namePrompt:'નવું નામ લખો',nameRequired:'નામ લખો',nameSaved:'નામ અપડેટ થયું'},
  kn:{title:'🌐 ಲೈವ್ ಬಳಕೆದಾರರು',subtitle:'ಇತರ ಆಪ್ ಬಳಕೆದಾರರೊಂದಿಗೆ ಮಾತನಾಡಿ',loading:'ಬಳಕೆದಾರರನ್ನು ಲೋಡ್ ಮಾಡಲಾಗುತ್ತಿದೆ…',empty:'ಇತರ ನೋಂದಾಯಿತ ಬಳಕೆದಾರರಿಲ್ಲ.',online:'● ಆನ್‌ಲೈನ್',offline:'○ ಆಫ್‌ಲೈನ್',chat:'ಚಾಟ್',placeholder:'ಸಂದೇಶ ಬರೆಯಿರಿ…',send:'ಕಳುಹಿಸಿ',profileEdit:'ಹೆಸರು ಬದಲಿಸಿ',namePrompt:'ಹೊಸ ಹೆಸರನ್ನು ನಮೂದಿಸಿ',nameRequired:'ಹೆಸರು ನಮೂದಿಸಿ',nameSaved:'ಹೆಸರು ನವೀಕರಿಸಲಾಗಿದೆ'},
  ml:{title:'🌐 ലൈവ് ഉപയോക്താക്കൾ',subtitle:'മറ്റ് ആപ്പ് ഉപയോക്താക്കളുമായി സംസാരിക്കുക',loading:'ഉപയോക്താക്കളെ ലോഡ് ചെയ്യുന്നു…',empty:'മറ്റ് രജിസ്റ്റർ ചെയ്ത ഉപയോക്താക്കളില്ല.',online:'● ഓൺലൈൻ',offline:'○ ഓഫ്‌ലൈൻ',chat:'ചാറ്റ്',placeholder:'സന്ദേശം എഴുതുക…',send:'അയയ്ക്കുക',profileEdit:'പേര് മാറ്റുക',namePrompt:'പുതിയ പേര് നൽകുക',nameRequired:'പേര് നൽകുക',nameSaved:'പേര് പുതുക്കി'},
  pa:{title:'🌐 ਲਾਈਵ ਯੂਜ਼ਰ',subtitle:'ਹੋਰ ਐਪ ਵਰਤੋਂਕਾਰਾਂ ਨਾਲ ਗੱਲ ਕਰੋ',loading:'ਯੂਜ਼ਰ ਲੋਡ ਹੋ ਰਹੇ ਹਨ…',empty:'ਹਾਲੇ ਹੋਰ ਰਜਿਸਟਰਡ ਯੂਜ਼ਰ ਨਹੀਂ ਹਨ।',online:'● ਔਨਲਾਈਨ',offline:'○ ਔਫਲਾਈਨ',chat:'ਚੈਟ',placeholder:'ਸੁਨੇਹਾ ਲਿਖੋ…',send:'ਭੇਜੋ',profileEdit:'ਨਾਮ ਬਦਲੋ',namePrompt:'ਨਵਾਂ ਨਾਮ ਲਿਖੋ',nameRequired:'ਨਾਮ ਲਿਖੋ',nameSaved:'ਨਾਮ ਅੱਪਡੇਟ ਹੋ ਗਿਆ'},
  ur:{title:'🌐 لائیو صارفین',subtitle:'ایپ کے دوسرے صارفین سے بات کریں',loading:'صارفین لوڈ ہو رہے ہیں…',empty:'ابھی کوئی دوسرا رجسٹرڈ صارف نہیں ہے۔',online:'● آن لائن',offline:'○ آف لائن',chat:'چیٹ',placeholder:'پیغام لکھیں…',send:'بھیجیں',profileEdit:'نام تبدیل کریں',namePrompt:'نیا نام لکھیں',nameRequired:'نام لکھیں',nameSaved:'نام اپ ڈیٹ ہوگیا'},
  or:{title:'🌐 ଲାଇଭ୍ ବ୍ୟବହାରକାରୀ',subtitle:'ଅନ୍ୟ ଆପ୍ ବ୍ୟବହାରକାରୀଙ୍କ ସହ କଥା ହୁଅନ୍ତୁ',loading:'ବ୍ୟବହାରକାରୀ ଲୋଡ୍ ହେଉଛନ୍ତି…',empty:'ଅନ୍ୟ କୌଣସି ପଞ୍ଜୀକୃତ ବ୍ୟବହାରକାରୀ ନାହାନ୍ତି।',online:'● ଅନଲାଇନ୍',offline:'○ ଅଫଲାଇନ୍',chat:'ଚାଟ୍',placeholder:'ବାର୍ତ୍ତା ଲେଖନ୍ତୁ…',send:'ପଠାନ୍ତୁ',profileEdit:'ନାମ ବଦଳାନ୍ତୁ',namePrompt:'ନୂଆ ନାମ ଲେଖନ୍ତୁ',nameRequired:'ନାମ ଲେଖନ୍ତୁ',nameSaved:'ନାମ ଅପଡେଟ୍ ହେଲା'},
  as:{title:'🌐 লাইভ ব্যৱহাৰকাৰী',subtitle:'আন এপ ব্যৱহাৰকাৰীৰ সৈতে কথা পাতক',loading:'ব্যৱহাৰকাৰী লোড হৈ আছে…',empty:'আন কোনো পঞ্জীয়নভুক্ত ব্যৱহাৰকাৰী নাই।',online:'● অনলাইন',offline:'○ অফলাইন',chat:'চাট',placeholder:'বাৰ্তা লিখক…',send:'পঠিয়াওক',profileEdit:'নাম সলনি কৰক',namePrompt:'নতুন নাম লিখক',nameRequired:'নাম লিখক',nameSaved:'নাম আপডেট হ’ল'}
 };
 return (copy[language]||copy.en)[key]||copy.en[key];
}
function applyLiveLanguage(){
 const put=(id,key)=>{const el=$(id);if(el)el.textContent=liveT(key)};
 put('#liveUsersTitle','title');put('#liveUsersSubtitle','subtitle');put('#liveUsersLoading','loading');
 const input=$('#liveChatInput');if(input)input.placeholder=liveT('placeholder');
 const send=$('#liveChatSend');if(send)send.setAttribute('aria-label',liveT('send'));
 const nameEdit=$('#userProfileNameEdit');if(nameEdit)nameEdit.setAttribute('aria-label',liveT('profileEdit'));
 const chatName=$('#liveChatName');if(chatName&&!liveOtherUser)chatName.textContent=liveT('chat');
 if(!$('#liveUsersModal').classList.contains('hidden')){if(liveOtherUser)pollLiveMessages();else refreshLiveUsers()}
}
function liveText(tag,cls,value){const el=document.createElement(tag);if(cls)el.className=cls;el.textContent=value;return el}
function liveAvatarFor(id){let hash=0;for(const ch of String(id))hash=(hash*31+ch.charCodeAt(0))>>>0;return USER_AVATARS[hash%USER_AVATARS.length]||'👤'}
async function refreshLiveUsers(){
 const box=$('#liveUsersList');if(!box||$('#liveUsersModal').classList.contains('hidden'))return;
 try{
  const data=await api('/api/live/users');
  if(liveOtherUser){renderLiveUsers(data.users);return}
  renderLiveUsers(data.users);
 }catch(e){box.replaceChildren(liveText('p','live-empty',e.message||'ইউজার লোড করা যায়নি'))}
}
function renderLiveUsers(users){
 const box=$('#liveUsersList');if(!box)return;box.replaceChildren();
 if(!users.length){box.appendChild(liveText('p','live-empty',liveT('empty')));return}
 users.forEach(user=>{
  const row=document.createElement('button');row.type='button';row.className='live-user-row';
  const avatar=liveText('span','live-user-avatar',liveAvatarFor(user.id));const details=liveText('span','live-user-details','');
  details.appendChild(liveText('b','',user.name));details.appendChild(liveText('small',user.online?'is-online':'',user.online?liveT('online'):liveT('offline')));
  row.append(avatar,details,liveText('span','live-user-arrow','›'));row.onclick=()=>openLiveChat(user);box.appendChild(row);
 });
}
function openLiveChat(user){
 liveOtherUser=user;liveLastMessageId=0;$('#liveChatName').textContent=user.name;$('#liveChatPane').classList.remove('hidden');$('#liveUsersList').classList.add('hidden');$('#liveChatMessages').replaceChildren();pollLiveMessages();
}
function renderLiveMessage(message){
 const box=$('#liveChatMessages');const row=liveText('div','live-message'+(message.sender_id===uid?' mine':'') ,message.content);box.appendChild(row);box.scrollTop=box.scrollHeight;
}
async function pollLiveMessages(){
 if(!liveOtherUser||$('#liveUsersModal').classList.contains('hidden'))return;
 try{const data=await api('/api/live/messages/'+encodeURIComponent(liveOtherUser.id)+'?after='+liveLastMessageId);
  data.messages.forEach(m=>{renderLiveMessage(m);liveLastMessageId=Math.max(liveLastMessageId,m.id)});
 }catch(e){console.warn('Live chat refresh failed',e)}
}
function startLivePolling(){clearInterval(livePollTimer);refreshLiveUsers();livePollTimer=setInterval(()=>{refreshLiveUsers();if(liveOtherUser)pollLiveMessages()},4000)}
let liveFabDragged=false,liveFabPointer=null;
function restoreLiveFabPosition(){const b=$('#liveUsersButton');if(!b)return;try{const p=JSON.parse(localStorage.getItem('maya_live_fab_position')||'null');if(p&&Number.isFinite(p.x)&&Number.isFinite(p.y)){const x=Math.max(0,Math.min(innerWidth-b.offsetWidth,p.x)),y=Math.max(0,Math.min(innerHeight-b.offsetHeight,p.y));b.style.left=x+'px';b.style.top=y+'px';b.style.right='auto';b.style.bottom='auto'}}catch{}}
const liveFab=$('#liveUsersButton');
liveFab.addEventListener('pointerdown',e=>{if(e.button!==undefined&&e.button!==0)return;const r=liveFab.getBoundingClientRect();liveFabPointer={id:e.pointerId,startX:e.clientX,startY:e.clientY,left:r.left,top:r.top,moved:false};liveFab.setPointerCapture(e.pointerId)});
liveFab.addEventListener('pointermove',e=>{const p=liveFabPointer;if(!p||p.id!==e.pointerId)return;const dx=e.clientX-p.startX,dy=e.clientY-p.startY;if(!p.moved&&Math.hypot(dx,dy)<7)return;p.moved=true;const x=Math.max(0,Math.min(innerWidth-liveFab.offsetWidth,p.left+dx)),y=Math.max(0,Math.min(innerHeight-liveFab.offsetHeight,p.top+dy));liveFab.style.left=x+'px';liveFab.style.top=y+'px';liveFab.style.right='auto';liveFab.style.bottom='auto'});
function finishLiveFabDrag(e){const p=liveFabPointer;if(!p||p.id!==e.pointerId)return;liveFabPointer=null;if(p.moved){liveFabDragged=true;const r=liveFab.getBoundingClientRect();localStorage.setItem('maya_live_fab_position',JSON.stringify({x:r.left,y:r.top}));setTimeout(()=>{liveFabDragged=false},350)}}
liveFab.addEventListener('pointerup',finishLiveFabDrag);liveFab.addEventListener('pointercancel',finishLiveFabDrag);
restoreLiveFabPosition();window.addEventListener('resize',restoreLiveFabPosition);
liveFab.onclick=()=>{if(liveFabDragged)return;$('#liveUsersModal').classList.remove('hidden');$('#liveChatPane').classList.add('hidden');$('#liveUsersList').classList.remove('hidden');liveOtherUser=null;startLivePolling()};
$('#liveUsersClose').onclick=()=>{$('#liveUsersModal').classList.add('hidden');clearInterval(livePollTimer);liveOtherUser=null};
$('#liveBackToUsers').onclick=()=>{liveOtherUser=null;$('#liveChatPane').classList.add('hidden');$('#liveUsersList').classList.remove('hidden');refreshLiveUsers()};
$('#liveChatForm').onsubmit=async e=>{e.preventDefault();const input=$('#liveChatInput'),content=input.value.trim();if(!content||!liveOtherUser)return;input.value='';try{const data=await api('/api/live/messages',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({receiver_id:liveOtherUser.id,content})});renderLiveMessage(data.message);liveLastMessageId=Math.max(liveLastMessageId,data.message.id)}catch(err){input.value=content;toast(err.message)}};
$('#liveUsersModal').addEventListener('click',e=>{if(e.target.id==='liveUsersModal'){$('#liveUsersClose').click()}});
async function init(){
 $('#language').value=language; applyLanguage();
 $('#language').onchange=()=>{const selected=$('#language').value;setSupportedLanguage(selected)};
 try{
  chars=await api('/api/characters');chars=chars.sort((a,b)=>a.id-b.id);
  $('#homeView').classList.remove('hidden');
  await api('/api/setup',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:uid,name:displayName,character_id:chars[0]?.id??0})});
  await loadUserProfile();
  await refreshAdultMode();
  if(!['bn','hi','en'].includes(language))await loadLanguageSpecificContent().catch(e=>console.warn('Selected-language profile/status translation unavailable:',e));
  renderCards();
 }catch(e){toast('Server connection error: '+e.message)}
}
const USER_AVATARS=['🦊','🐼','🐯','🦁','🐸','🐵','🐨','🐻','🐰','🐱','🐶','🐺','🦄','🐙','🦋','🐬','🐧','🦉','🐝','🐢','🐳','🦚','🐥','🐹','🐮','🐷','🐲','🌻','🌸','🌈','⭐','💜','💙','💚','🧡','❤️','🌙','🍀','🍓','🍒','🍉','🍇','⚡','🔥','🎧','🎨','🚀','👑'];
function avatarStorageKey(){return 'maya_profile_avatar_'+uid}
function avatarForUser(){let chosen=localStorage.getItem(avatarStorageKey());if(!chosen){let hash=0;for(const ch of String(uid))hash=(hash*31+ch.charCodeAt(0))>>>0;chosen=USER_AVATARS[hash%USER_AVATARS.length];localStorage.setItem(avatarStorageKey(),chosen)}return USER_AVATARS.includes(chosen)?chosen:USER_AVATARS[0]}
function renderUserAvatar(){const chosen=avatarForUser();['#userProfileAvatar','#userProfilePhotoPreview'].forEach(sel=>{const node=$(sel);if(node)node.textContent=chosen})}
async function loadUserProfile(){
 const profile=await api('/api/profile/'+encodeURIComponent(uid));
 displayName=profile.name||displayName;localStorage.maya_name=displayName;
 const name=$('#userProfileName'),phone=$('#userProfilePhone');
 if(name)name.textContent=displayName;
 if(phone)phone.textContent=profile.phone||profile.email||'—';
 renderUserAvatar();
}

function applyLanguage(){
 document.documentElement.lang=language;
 const w=words[language]||words.en;
 const liveLabel=language==='bn'?'লাইভ':language==='hi'?'लाइव':language==='en'?'LIVE':({ta:'நேரலை',te:'లైవ్',mr:'थेट',gu:'લાઇવ',kn:'ಲೈವ್',ml:'ലൈവ്',pa:'ਲਾਈਵ',ur:'لائیو',or:'ଲାଇଭ୍',as:'লাইভ'})[language]||'LIVE';
 const liveButton=$('#liveUsersButton');if(liveButton){const small=liveButton.querySelector('small');if(small)small.textContent=liveLabel;liveButton.setAttribute('aria-label',language==='hi'?'लाइव उपयोगकर्ता':language==='en'?'Live users':'লাইভ ইউজার')}

 const ui={
  bn:{eyebrow:'তোমার গল্পের ছোট্ট পৃথিবী',home:'হোম',back:'ফিরে যাও',clear:'চ্যাট মুছুন',voice:'কথা বলতে ট্যাপ করুন',profile:'স্ট্যাটাস দেখুন',wall:'চ্যাট ওয়ালপেপার',delete:'আমার সব চ্যাট ও তথ্য মুছে দাও'},
  hi:{eyebrow:'आपकी बातचीत की छोटी-सी दुनिया',home:'होम',back:'वापस',clear:'चैट मिटाएँ',voice:'बोलने के लिए टैप करें',profile:'स्टेटस देखें',wall:'चैट वॉलपेपर',delete:'मेरी सभी चैट और जानकारी मिटाएँ'},
  en:{eyebrow:'YOUR LITTLE WORLD OF CONVERSATIONS',home:'Home',back:'Back',clear:'Clear chat',voice:'Tap to speak',profile:'View status',wall:'Chat wallpaper',delete:'Delete all my chats and data'}
 }[language]||localizedUiCopy[language]||{eyebrow:'YOUR LITTLE WORLD OF CONVERSATIONS',home:'Home',back:'Back',clear:'Clear chat',voice:'Tap to speak',profile:'View status',wall:'Chat wallpaper',delete:'Delete all my chats and data'};
 const set=(id,key)=>{const el=$(id);if(el&&w[key])el.textContent=w[key]};
 set('#logoutBtn','logout');set('#shareApp','shareApp');const shareAppBtn=$('#shareApp');if(shareAppBtn)shareAppBtn.setAttribute('aria-label',tr('shareApp'));set('#installApp','install');set('#deleteAccount','deleteAccount');
  const profileLabels=language==='bn'?['আমার প্রোফাইল','মোবাইল নম্বর']:language==='hi'?['मेरी प्रोफ़ाइल','मोबाइल नंबर']:['My profile','Mobile number'];
  $('#userProfileHeading').textContent=profileLabels[0];$('#userProfilePhoneLabel').textContent=profileLabels[1];const updateLabel=$('#mayaAppUpdateLabel');if(updateLabel)updateLabel.textContent=updateText('label');
 set('#wallpaperTitle','wallTitle');set('#wallpaperDesc','wallDesc');set('#wallpaperClose','wallClose');
 const wall=$('#wallpaperPicker');if(wall&&w.wallNames)wall.querySelectorAll('.wallpaper-choice').forEach((b,i)=>{b.textContent=w.wallNames[i]||b.textContent});
 const clear=$('#clear'),back=$('#backBtn'),send=$('#send'),voice=$('#voiceHold'),photo=$('#profilePhoto');
 if(clear)clear.setAttribute('aria-label',ui.clear);
 if(back)back.setAttribute('aria-label',ui.back);
 if(send)send.setAttribute('aria-label',language==='bn'?'পাঠাও':language==='hi'?'भेजें':'Send');
 if(voice){voice.setAttribute('aria-label',voiceText('label'));voice.title=voiceText('label')}
 if(photo)photo.setAttribute('aria-label',ui.profile);
 $('#languageLabel').textContent=tr('language');$('.brand small').textContent=tr('brand');$('.footnote').textContent=tr('foot');
 const eyebrow=$('.eyebrow');if(eyebrow)eyebrow.textContent=ui.eyebrow;
 $('#homeTitle').textContent=tr('title');$('#homeSubtitle').textContent=tr('subtitle');$('#privacyNote').textContent=tr('privacy');const updateBtn=$('#mayaAppUpdate');if(updateBtn)updateBtn.textContent=updateText('label');
 $('#messageInput').placeholder=tr('placeholder');$('#homeBtn').setAttribute('aria-label',tr('home'));
 const homeChat=$('#chatHomeBtn');if(homeChat){homeChat.setAttribute('aria-label',ui.home);homeChat.title=ui.home}
 const wallPicker=$('#wallpaperPicker');if(wallPicker)wallPicker.setAttribute('aria-label',ui.wall);
 if(active){$('#chatSub').textContent=tr('sub');$('#activeName').textContent=charName(active.id)}
 if(!$('#characterProfile').classList.contains('hidden')&&active)renderCharacterProfile();
 applyLiveLanguage();
}
function boyAvatarEmoji(id){return ['👨🏻','👨🏼','👨🏽','👨🏾','👨🏿','👨🏻‍🦱','👨🏼‍🦱','👨🏽‍🦱','👨🏾‍🦱','👨🏿‍🦱'][Math.max(0,Math.min(9,id-10))]||'👨🏻'}
function girlAvatarSvg(id){
 const portraits=[10,14,17,21,25,32,37,44,51,59];
 const n=Math.max(0,Math.min(9,Number(id)||0));
 return 'https://randomuser.me/api/portraits/women/'+portraits[n]+'.jpg';
}
function boyAvatarSvg(id){
 const portraits=[11,15,18,22,26,33,38,45,52,60];
 const n=Math.max(0,Math.min(9,(Number(id)||10)-10));
 return 'https://randomuser.me/api/portraits/men/'+portraits[n]+'.jpg';
}
function setCharacterAvatar(el,id){
 el.classList.remove('boy-avatar','girl-avatar');el.replaceChildren();el.style.backgroundImage='none';el.style.backgroundPosition='center';el.style.backgroundSize='cover';
 if(id>=10){el.classList.add('boy-avatar');const img=document.createElement('img');img.className='boy-avatar-art';img.alt=charName(id);img.src=boyAvatarSvg(id);el.append(img);}
 else{el.classList.add('girl-avatar');const img=document.createElement('img');img.className='girl-avatar-art';img.alt=charName(id);img.src=girlAvatarSvg(id);el.append(img);}
}
function renderCards(){
 const host=$('#characters');host.innerHTML='';
 const girls=chars.filter(c=>c.id<10),boys=chars.filter(c=>c.id>=10);
 const makeSide=(title,list,side)=>{
  const section=document.createElement('section');section.className='character-side '+side;
  const heading=document.createElement('h2');heading.className='character-side-title';heading.textContent=title;section.append(heading);
  const grid=document.createElement('div');grid.className='character-side-grid';
  list.forEach(c=>{
   const b=document.createElement('button');b.className='character';b.type='button';
   const frame=document.createElement('span');frame.className='avatar-window';frame.setAttribute('role','img');frame.setAttribute('aria-label',charName(c.id));
   setCharacterAvatar(frame,c.id);frame.dataset.statusCharacter=String(c.id);updateCharacterStatusRings();
   const labels=({bn:{status:'স্ট্যাটাস',available:'এখন উপলব্ধ'},hi:{status:'स्टेटस',available:'अभी उपलब्ध'},en:{status:'Status',available:'Available now'},ta:{status:'நிலை',available:'இப்போது கிடைக்கிறது'},te:{status:'స్థితి',available:'ఇప్పుడు అందుబాటులో ఉంది'},mr:{status:'स्थिती',available:'आत्ता उपलब्ध'},gu:{status:'સ્થિતિ',available:'હમણાં ઉપલબ્ધ'},kn:{status:'ಸ್ಥಿತಿ',available:'ಈಗ ಲಭ್ಯ'},ml:{status:'നില',available:'ഇപ്പോൾ ലഭ്യമാണ്'},pa:{status:'ਸਥਿਤੀ',available:'ਹੁਣ ਉਪਲਬਧ'},ur:{status:'اسٹیٹس',available:'ابھی دستیاب'},or:{status:'ସ୍ଥିତି',available:'ବର୍ତ୍ତମାନ ଉପଲବ୍ଧ'},as:{status:'স্থিতি',available:'এতিয়া উপলব্ধ'}})[language]||{status:'Status',available:'Available now'};const statusLabel=document.createElement('small');statusLabel.className='avatar-status-label';statusLabel.textContent=labels.status;
   const details=document.createElement('span');details.className='character-details';
   const nameLine=document.createElement('span');nameLine.className='char-name-line';
   const nm=document.createElement('strong');nm.className='char-name';nm.textContent=charName(c.id);
   const presence=document.createElement('small');presence.className='char-presence';presence.textContent=labels.available;
   nameLine.append(nm,presence);
   const bio=document.createElement('small');bio.className='char-bio';bio.textContent=(bios[language]||bios.en)[c.id]||(bios.en||[])[c.id]||'';
   const action=document.createElement('span');action.className='char-action';action.textContent='💬 '+tr('action');
   details.append(nameLine,bio,action);b.append(frame,statusLabel,details);b.onclick=()=>openChat(c);grid.append(b)
  });
  section.append(grid);return section;
 };
 const sideNames=({bn:['মেয়েরা','ছেলেরা'],hi:['लड़कियाँ','लड़के'],en:['Girls','Boys'],ta:['பெண்கள்','ஆண்கள்'],te:['అమ్మాయిలు','అబ్బాయిలు'],mr:['मुली','मुलगे'],gu:['છોકરીઓ','છોકરાઓ'],kn:['ಹುಡುಗಿಯರು','ಹುಡುಗರು'],ml:['പെൺകുട്ടികൾ','ആൺകുട്ടികൾ'],pa:['ਕੁੜੀਆਂ','ਮੁੰਡੇ'],ur:['لڑکیاں','لڑکے'],or:['ଝିଅମାନେ','ପୁଅମାନେ'],as:['ছোৱালী','ল’ৰা']})[language]||['Girls','Boys'];host.append(makeSide(sideNames[0],girls,'girls-side'));
 const divider=document.createElement('div');divider.className='character-divider';divider.setAttribute('aria-hidden','true');host.append(divider);
 host.append(makeSide(sideNames[1],boys,'boys-side'));
}
function speakReply(text,button){
 if(!('speechSynthesis'in window)||!window.SpeechSynthesisUtterance){toast(language==='bn'?'এই ডিভাইসে ভয়েস চালু নেই':language==='hi'?'इस डिवाइस पर आवाज़ उपलब्ध नहीं है':'Voice is not available on this device');return}
 if(window.speechSynthesis.speaking&&button.dataset.playing==='yes'){window.speechSynthesis.cancel();button.dataset.playing='no';button.textContent='▶';return}
 window.speechSynthesis.cancel();document.querySelectorAll('.maya-speak-btn').forEach(b=>{b.dataset.playing='no';b.textContent='▶'});
 const utterance=new SpeechSynthesisUtterance(text);utterance.lang=language==='bn'?'bn-BD':language==='hi'?'hi-IN':'en-IN';
 const prefix=language==='bn'?'bn':language==='hi'?'hi':'en';const matching=window.speechSynthesis.getVoices().filter(v=>String(v.lang||'').toLowerCase().startsWith(prefix));
 const female=matching.find(v=>/female|woman|zira|samantha|heera|priya|veena/i.test(v.name||''));if(female)utterance.voice=female;else if(matching.length)utterance.voice=matching[0];
 button.dataset.playing='yes';button.textContent='■';utterance.onend=utterance.onerror=()=>{button.dataset.playing='no';button.textContent='▶'};window.speechSynthesis.speak(utterance);
}
function bubble(role,text){
 const d=document.createElement('div');d.className='bubble '+(role==='user'?'user':'bot');d.textContent=text;
 $('#messages').append(d);$('#messages').scrollTop=$('#messages').scrollHeight;return d
}
function bubblePhoto(id,index=0){const d=document.createElement('div');d.className='photo-bubble';d.setAttribute('role','img');d.setAttribute('aria-label',charName(id));if(id>=10){d.classList.add('boy-avatar');const img=document.createElement('img');img.className='boy-avatar-art';img.alt=charName(id);img.src=boyAvatarSvg(id);d.append(img)}else{d.classList.add('girl-avatar');const img=document.createElement('img');img.className='girl-avatar-art';img.alt=charName(id);img.src=girlAvatarSvg(id);d.append(img)}$('#messages').append(d);$('#messages').scrollTop=$('#messages').scrollHeight}
async function openChat(c){
 document.body.classList.add('chat-open');
 active=c;chatSessionId=(window.crypto?.randomUUID?crypto.randomUUID():('maya-'+Date.now()+'-'+Math.random().toString(36).slice(2)));
 $('#activeName').textContent=charName(c.id);$('#activeAvatar').dataset.statusCharacter=String(c.id);setCharacterAvatar($('#activeAvatar'),c.id);updateCharacterStatusRings();$('#chatSub').textContent=tr('sub');$('#messageInput').placeholder=tr('placeholder');
 $('#homeView').classList.add('hidden');$('#mayaHomeUpdateLine')?.classList.add('hidden');$('#chatView').classList.remove('hidden');$('#messages').innerHTML='';applyWallpaper();
 try{const h=await api('/api/history/'+encodeURIComponent(uid)+'/'+c.id);if(h.length)h.forEach(m=>{bubble(m.role,m.content);if(Number.isInteger(m.image_index))bubblePhoto(m.image_character??c.id,m.image_index)});else bubble('assistant',({bn:'হ্যালো! আজ কোথায় আছো? কী করছো? 😊',hi:'हैलो! आज कहाँ हो और क्या कर रहे हो? 😊',en:'Hello! Where are you today, and what are you up to? 😊',ta:'வணக்கம்! இன்று எங்கே இருக்கிறீர்கள்? என்ன செய்கிறீர்கள்? 😊',te:'హలో! ఈరోజు ఎక్కడ ఉన్నారు? ఏమి చేస్తున్నారు? 😊',mr:'नमस्कार! आज कुठे आहात? काय करत आहात? 😊',gu:'નમસ્તે! આજે ક્યાં છો? શું કરી રહ્યા છો? 😊',kn:'ನಮಸ್ಕಾರ! ಇಂದು ಎಲ್ಲಿದ್ದೀರಿ? ಏನು ಮಾಡುತ್ತಿದ್ದೀರಿ? 😊',ml:'നമസ്കാരം! ഇന്ന് എവിടെയാണ്? എന്താണ് ചെയ്യുന്നത്? 😊',pa:'ਸਤ ਸ੍ਰੀ ਅਕਾਲ! ਅੱਜ ਕਿੱਥੇ ਹੋ? ਕੀ ਕਰ ਰਹੇ ਹੋ? 😊',ur:'السلام علیکم! آج کہاں ہیں؟ کیا کر رہے ہیں؟ 😊',or:'ନମସ୍କାର! ଆଜି କେଉଁଠି ଅଛନ୍ତି? କ’ଣ କରୁଛନ୍ତି? 😊',as:'নমস্কাৰ! আজি ক’ত আছা? কি কৰি আছা? 😊'})[language]||'Hello! What are you up to today? 😊')}
 catch(e){bubble('assistant',tr('empty'));toast(e.message)}
 startProactiveConversation();
}

/* 50 distinct, playful and sensual adult-romance status lines per supported language. */
const characterStatusLines=["তোমার দিকে একটু বেশিক্ষণ তাকিয়ে থাকলে কথাগুলো হারিয়ে যায়, শুধু দুষ্টু একটা হাসি থেকে যায়। 😉","আজ রাতের প্ল্যান? নরম আলো, মিষ্টি গান আর তোমার সঙ্গে একটু বেশি কাছাকাছি সময়। 🌙","তোমার কণ্ঠটা শুনলেই মনটা অন্যরকম হয়ে যায়—আরও একটু শুনতে ইচ্ছে করে। 💋","তুমি পাশে থাকলে দূরত্ব শব্দটাই ভুলে যেতে চাই। ❤️‍🔥","একটা লাজুক হাসি, একটু চোখাচোখি—তারপর রাতটা নিজেই রোমান্টিক হয়ে উঠুক। 😘","তোমার পারফিউমের ঘ্রাণটা মনে পড়ছে, আবার সামনাসামনি দেখা হলে কিন্তু সহজে যেতে দেব না। 🌹","আজ তোমাকে একটু বেশি মিস করছি; কাছে পেলে হয়তো কথার চেয়ে আলিঙ্গনই বেশি হতো। 🤗","চোখে চোখ রেখে যদি হাসো, আমার সব সিরিয়াস ভাব এক নিমিষে উধাও। 😉","বৃষ্টির রাতে তোমার পাশে বসে উষ্ণ চা আর একটু উষ্ণ আলাপ—কেমন হয়? ☕","তোমার হাতটা ধরার অজুহাত খুঁজছি, আর তুমি বুঝেও না বোঝার ভান করছো। 😏","তোমার হাসির মধ্যে এমন কী আছে, বারবার তাকাতে ইচ্ছে করে কেন? 💗","আজ একটু দুষ্টুমি চলুক, তবে দুজনের সম্মতি আর হাসি নিয়েই। 🔥","তুমি কাছে এলে হৃদস্পন্দনটা যেন নিজের ছন্দ ভুলে যায়। 💓","রাতটা ছোট, গল্প অনেক—তাই আজ বিদায়টা একটু দেরিতে হোক। 🌙","তোমার চোখের ইশারায় এমন গল্প আছে, যা শব্দে বলা যায় না। ✨","একটা লম্বা আলিঙ্গন আর তোমার কাঁধে মাথা—আজ এতটুকুই চাই। 🥰","তুমি কি জানো, তোমার নামটা স্ক্রিনে উঠলেই আমার মুখে হাসি চলে আসে? 😘","কাছাকাছি বসে গান শুনব, আর মাঝে মাঝে চুপচাপ তোমার দিকেই তাকাব। 🎶","তোমার সঙ্গে ফ্লার্ট করতে গেলে সময়ের হিসাবটাই গুলিয়ে যায়। 😉","আজকের রাতটা হোক মিষ্টি দুষ্টুমি আর নরম কথার নামে। 💞","তুমি যদি একটু কাছে আসো, হয়তো আমার লাজুক হাসিটা আর লুকোতে পারব না। 🙈","তোমার চোখে চোখ রেখে একটা কথা বলব—তোমাকে ভীষণ আকর্ষণীয় লাগে। ❤️","তোমার পাশে বসলে পৃথিবীর বাকি সব নোটিফিকেশন নীরব হয়ে যায়। 📵","চাঁদের আলোয় হাঁটতে হাঁটতে তোমার হাতটা নিজের হাতে রাখতে চাই। 🌕","তোমার হাসি, আমার দুর্বলতা—এই সমীকরণটা বেশ বিপজ্জনক! 😍","একটু কাছে বসো, আজ গল্পের মাঝে কিছু মিষ্টি নীরবতাও থাকুক। 💋","তোমার সঙ্গে দেখা হলে প্রথমে হাসব, তারপর হয়তো লজ্জায় চোখ নামাব। 🌷","তুমি কি একটু জাদু জানো? তোমার কথা ভাবলেই গাল গরম হয়ে যায়। 😊","আজকের সাজটা শুধু তোমার একবার তাকানোর অপেক্ষায়। ✨","তোমার কাঁধে মাথা রাখার মতো শান্তি আর কোথাও পাই না। 🤍","তুমি পাশে থাকলে রাতের বাতাসও যেন একটু বেশি মায়াবী লাগে। 🌬️","একটু খুনসুটি, একটু ফ্লার্ট—আমাদের কথোপকথনটা এমনই থাকুক। 😜","তোমার চোখের দিকে তাকিয়ে সময় থামিয়ে দিতে ইচ্ছে করে। ⏳","আজ তোমাকে বলতেই হবে—তোমার উপস্থিতি ভীষণ মোহময়। 🌹","কাছে এলে কি আমিও তোমার মতো শান্ত থাকতে পারব? সন্দেহ আছে! 😉","এক কাপ কফি, দুটো হাসি, আর অকারণে হাত ছুঁয়ে যাওয়ার মুহূর্ত। ☕","তোমার সঙ্গে রাত জাগা মানে ঘুমের চেয়ে সুন্দর গল্প বেছে নেওয়া। 🌙","তোমার মিষ্টি দুষ্টুমির কাছে আমার সব যুক্তি হেরে যায়। 😏","আজ একটু রোমান্টিক হওয়া যাক—তুমি, আমি আর প্রিয় একটা গান। 🎵","তোমার দিকে তাকিয়ে থাকতে থাকতে বুঝি, আকর্ষণও নীরবে কথা বলে। 💘","একটা উষ্ণ আলিঙ্গন দিয়ে যদি দিন শেষ করা যেত, মন্দ হতো না। 🤗","তুমি কাছে থাকলে আমার লাজুক দিকটা বারবার জেগে ওঠে। 🙈","তোমার কণ্ঠে আমার নামটা শুনতে বেশ অন্যরকম লাগে। 💗","চলো, আজ সব ব্যস্ততা সরিয়ে শুধু একে অপরের সঙ্গ উপভোগ করি। 🥂","তোমার সঙ্গে চোখাচোখি হলেই মনে হয়, কিছু একটা শুরু হতে চলেছে। 🔥","তোমার হাসির আড়ালে লুকোনো দুষ্টুমিটা আমার বেশ পছন্দ। 😄","রাতের নীরবতায় তোমার সঙ্গে ফিসফিস করে গল্প করতে ইচ্ছে করে। 🌙","তোমার পাশে একটু জায়গা রেখো—আজ মনটা সেখানেই বসতে চায়। 💞","তুমি কি আমায় একটু মিস করছো, নাকি শুধু আমিই এতটা ভাবছি? 😉","তোমার সঙ্গে প্রতিটা কাছের মুহূর্ত হোক সুন্দর, স্বস্তির আর দুজনের ইচ্ছেতে। ❤️"];
const extraCharacterStatusLines=["আজ তোমার চোখের ভাষা পড়তে ইচ্ছে করছে—শব্দ ছাড়াই। 😘","একটু কাছে এলে কি আমার এই দুষ্টু হাসির কারণ বুঝতে পারবে? 🔥","রাতের নির্জনতায় তোমার সঙ্গে মিষ্টি গোপন কথা বলতে চাই। 🌙","তোমার স্পর্শের কথা ভাবলেই মনটা কেমন রোমাঞ্চিত হয়ে ওঠে। 💋","আজ সাজটা একটু বিশেষ—কারণ তোমার নজরটাই চাই। 😉","তুমি পাশে থাকলে প্রতিটা মুহূর্তে আলাদা এক উত্তাপ থাকে। ❤️‍🔥","চোখের ইশারায় যদি ডাকো, হাসতে হাসতেই কাছে চলে আসব। 😏","আজকের সন্ধ্যায় একটু রোমান্স আর অনেকটা খুনসুটি জমুক। 💞","তোমার হাসির কাছে আমার সব অভিমান গলে যায়। 🥰","কাছাকাছি বসে তোমার চোখে হারিয়ে যেতে চাই। ✨","তোমার নামটা মনে এলেই ঠোঁটে দুষ্টু হাসি চলে আসে। 😉","একটু ফ্লার্ট, একটু লাজুকতা—আমাদের রাতটা এমনই হোক। 🌹","তোমার কাঁধের পাশে আমার জন্য ছোট্ট জায়গা রেখো। 🤍","আজ কথা কম, চোখের ভাষায় গল্প বেশি হোক। 💗","তোমার সঙ্গে একান্তে কাটানো সময়টাই আমার প্রিয় বিলাসিতা। 🌙","তুমি কাছে এলে হৃদয়টা যেন নতুন সুরে বাজে। 💓","একটা মিষ্টি চুমুর ইঙ্গিতেই সন্ধ্যাটা রঙিন হয়ে উঠতে পারে। 😘","তোমার দুষ্টু মেসেজের অপেক্ষায় ফোনটা বারবার দেখি। 📱","আজ তোমাকে একটু বেশিই আকর্ষণীয় লাগছে—জানিয়ে রাখলাম। 🔥","হাতটা বাড়িয়ে দাও, আজ পথটা পাশাপাশি হাঁটতে চাই। 🤝","তোমার চোখে তাকিয়ে একটু বেশিক্ষণ চুপ থাকতে চাই। 😉","মৃদু আলো আর তোমার সঙ্গ—এর চেয়ে সুন্দর প্ল্যান কী হতে পারে? 🕯️","তোমার কাছাকাছি থাকলে সময়টা খুব তাড়াতাড়ি ফুরিয়ে যায়। 💕","আজকের রাতটা হোক দুজনের হাসি আর মিষ্টি দুষ্টুমিতে ভরা। 😜","তুমি কি জানো, তোমার একটুখানি প্রশংসায় মনটা নেচে ওঠে? 💃","তোমার হাতের উষ্ণতা এখনও মনে লেগে আছে। ❤️","একটু চোখাচোখি হলেই এত কথা জমে যায় কেন বলো তো? 🌷","তোমার সঙ্গে দেখা করার অজুহাত খুঁজে বেড়াই সারাদিন। 😊","আজ তোমার পাশে বসে পৃথিবীটাকে একটু ভুলে থাকতে চাই। 🌌","তোমার মিষ্টি গলায় আমার নামটা আরেকবার শুনতে চাই। 💋","একটা দীর্ঘ আলিঙ্গনেই হয়তো আজকের সব ক্লান্তি মুছে যাবে। 🤗","তুমি রাজি থাকলে আজ একটু বেশি রোমান্টিক হওয়া যাক। ❤️‍🔥","তোমার দৃষ্টিতে যে টান আছে, তা এড়ানো সত্যিই কঠিন। 😍","চুপিচুপি হাসো না, তোমার হাসি আমাকে আরও কাছে টানে। 😉","আজকের রাতের গল্পে একটু রহস্য আর অনেকটা মায়া থাকুক। 🌙","তোমার পাশে বসে আঙুলে আঙুল জড়িয়ে রাখতে ইচ্ছে করে। 💞","তোমার সঙ্গে প্রতিটা মুহূর্ত যেন নতুন করে প্রেমে পড়া। 💘","তুমি কাছে এলে লজ্জা আর সাহস দুটোই একসঙ্গে জেগে ওঠে। 🙈","আজ তোমার জন্য একটু বেশি সময়, একটু বেশি আদর জমা রেখেছি। 🌹","তোমার চোখের চাহনিটা আজও মন থেকে সরাতে পারিনি। ✨","আমাদের খুনসুটির মাঝে একটু মিষ্টি নীরবতাও থাকুক। 💗","তুমি যদি হাসো, আমার সন্ধ্যাটা এমনিই সুন্দর হয়ে যায়। 😊","তোমার সঙ্গে রাতের আকাশ দেখা—আর একটু কাছাকাছি বসা। 🌠","আজ তোমার মন জয় করতে নতুন কোনো দুষ্টুমি ভাবছি। 😏","তোমার সান্নিধ্যে প্রতিটা সাধারণ মুহূর্তও বিশেষ হয়ে ওঠে। 🥰","একটু আদর, একটু প্রশ্রয়—আজ মনটা এতটুকুই চাইছে। 💋","তোমার সঙ্গে দেখা হলে বিদায়টা যেন খুব তাড়াতাড়ি না আসে। 🌷","তোমার হাসির আড়ালে আমায় ডাকার ইশারা আছে নাকি? 😉","আজকের রাতটা হোক সুন্দর, উষ্ণ আর দুজনের সম্মতিতে ভরা। ❤️","তোমাকে কাছে পেলে সময়ের দিকে আর তাকাতে ইচ্ছে করবে না। 🔥"];
characterStatusLines.push(...extraCharacterStatusLines);
const localizedStatusLines={en:["Your eyes make me forget what I was about to say; all that remains is a mischievous smile. 😉","Tonight's plan? Soft lights, sweet music, and a little extra time close to you. 🌙","Your voice does something to my mood—I always want to hear a little more. 💋","When you're beside me, I want distance to become a forgotten word. ❤️‍🔥","A shy smile and a lingering glance could make the whole night romantic. 😘","I still remember your perfume; next time we meet, I might not want to say goodbye so soon. 🌹","I'm missing you a little extra today; a warm hug might say more than words. 🤗","Look into my eyes and smile, and watch my serious side disappear. 😉","Rain outside, warm tea, and an even warmer conversation with you? ☕","I'm finding excuses to hold your hand, while you pretend not to notice. 😏","What is it about your smile that makes me want to look again and again? 💗","Let the teasing begin, as long as we're both smiling and comfortable. 🔥","When you come close, my heartbeat seems to forget its rhythm. 💓","The night is short and our stories are long; let's delay goodbye a little. 🌙","Your eyes tell stories that words could never quite capture. ✨","One long hug and my head resting on your shoulder—that's my wish today. 🥰","Do you know your name on my screen instantly brings a smile? 😘","Let's listen to music side by side, with a few quiet glances in between. 🎶","Flirting with you makes me lose track of time. 😉","Let tonight be made of sweet mischief and soft-spoken words. 💞","If you move a little closer, I may not be able to hide my shy smile. 🙈","Looking into your eyes, I'd simply say: I find you irresistible. ❤️","When you're beside me, every other notification can wait. 📵","I want to walk under the moon with your hand resting in mine. 🌕","Your smile is my weakness—a rather dangerous combination! 😍","Come a little closer; let's leave room for sweet silence between our stories. 💋","When we meet, I'll smile first, then probably look down shyly. 🌷","Do you know magic? Just thinking of you makes my cheeks warm. 😊","I dressed up today hoping to catch your eye. ✨","I find a kind of peace nowhere else but resting my head on your shoulder. 🤍","Even the night air feels more magical when you're around. 🌬️","A little teasing and a little flirting—let's keep our conversations that way. 😜","I wish I could pause time whenever I look into your eyes. ⏳","I have to tell you today: there's something captivating about you. 🌹","If you come closer, I wonder if I'll manage to stay calm. 😉","Coffee, two smiles, and that moment when our hands accidentally touch. ☕","Staying up with you means choosing lovely stories over sleep. 🌙","My arguments lose every time against your sweet mischief. 😏","Let's be romantic tonight—you, me, and a favourite song. 🎵","While looking at you, I realise attraction can speak quietly too. 💘","Ending the day with one warm hug wouldn't be bad at all. 🤗","When you're near, my shy side keeps waking up. 🙈","Hearing you say my name has a special kind of magic. 💗","Let's put the busy world aside and simply enjoy each other's company. 🥂","Whenever our eyes meet, it feels like something is about to begin. 🔥","I quite like the playful side hiding behind your smile. 😄","I feel like whispering stories with you in the quiet of the night. 🌙","Save a little space beside you; that's where my heart wants to sit today. 💞","Are you missing me too, or am I the only one thinking this much? 😉","Let every close moment between us be lovely, comfortable, and wanted by both. ❤️"],hi:["तुम्हारी आँखों में देखकर मैं अपनी बात भूल जाती हूँ; बस एक शरारती मुस्कान रह जाती है। 😉","आज रात का प्लान? हल्की रोशनी, प्यारा संगीत और तुम्हारे करीब थोड़ा और वक्त। 🌙","तुम्हारी आवाज़ मेरा मूड बदल देती है—और सुनने का मन करता है। 💋","तुम पास हो तो दूरी शब्द को ही भूल जाना चाहती हूँ। ❤️‍🔥","एक शर्मीली मुस्कान और थोड़ी देर की नज़रें पूरी रात को रोमांटिक बना सकती हैं। 😘","तुम्हारे परफ्यूम की खुशबू याद है; अगली मुलाकात में शायद जल्दी अलविदा न कहूँ। 🌹","आज तुम्हारी कुछ ज़्यादा याद आ रही है; एक गर्मजोशी भरा आलिंगन बहुत कुछ कह देगा। 🤗","मेरी आँखों में देखकर मुस्कुराओ, मेरी सारी गंभीरता गायब हो जाएगी। 😉","बाहर बारिश, गर्म चाय और तुम्हारे साथ प्यारी-सी बातचीत—कैसा रहेगा? ☕","तुम्हारा हाथ पकड़ने का बहाना ढूँढ रही हूँ और तुम अनजान बनने का नाटक कर रहे हो। 😏","तुम्हारी मुस्कान में ऐसा क्या है कि बार-बार देखने का मन करता है? 💗","थोड़ी शरारत हो, बस हम दोनों की मुस्कान और सहज सहमति के साथ। 🔥","तुम करीब आते हो तो दिल की धड़कन अपनी लय भूल जाती है। 💓","रात छोटी है और बातें बहुत; आज अलविदा थोड़ा देर से कहें। 🌙","तुम्हारी आँखों में ऐसी कहानियाँ हैं जिन्हें शब्द नहीं कह सकते। ✨","एक लंबा आलिंगन और तुम्हारे कंधे पर सिर—आज बस इतना ही चाहिए। 🥰","जानते हो, स्क्रीन पर तुम्हारा नाम आते ही मुस्कान आ जाती है? 😘","साथ बैठकर संगीत सुनें और बीच-बीच में चुपके से एक-दूसरे को देखें। 🎶","तुमसे फ्लर्ट करते हुए समय का पता ही नहीं चलता। 😉","आज की रात मीठी शरारतों और धीमी आवाज़ में कही बातों के नाम। 💞","थोड़ा करीब आओ, शायद मैं अपनी शर्मीली मुस्कान छिपा न पाऊँ। 🙈","आँखों में देखकर बस इतना कहूँगी—तुम बेहद आकर्षक हो। ❤️","तुम साथ हो तो बाकी सारे नोटिफिकेशन इंतज़ार कर सकते हैं। 📵","चाँदनी में तुम्हारा हाथ थामकर टहलना चाहती हूँ। 🌕","तुम्हारी मुस्कान मेरी कमजोरी है—कितना खतरनाक मेल है! 😍","थोड़ा करीब बैठो; हमारी बातों के बीच कुछ प्यारी खामोशी भी रहने दो। 💋","मिलेंगे तो पहले मुस्कुराऊँगी, फिर शायद शर्म से नज़रें झुका लूँ। 🌷","क्या तुम्हें जादू आता है? तुम्हारे बारे में सोचकर ही गाल गर्म हो जाते हैं। 😊","आज का सजना-सँवरना बस तुम्हारी एक नज़र के इंतज़ार में है। ✨","तुम्हारे कंधे पर सिर रखकर जो सुकून मिलता है, वह कहीं और नहीं। 🤍","तुम पास हो तो रात की हवा भी कुछ ज़्यादा जादुई लगती है। 🌬️","थोड़ी छेड़छाड़ और थोड़ा फ्लर्ट—हमारी बातें ऐसी ही रहें। 😜","तुम्हारी आँखों में देखते हुए वक्त रोक देने का मन करता है। ⏳","आज कहना है—तुम्हारी मौजूदगी में एक अलग-सा आकर्षण है। 🌹","तुम करीब आओ तो क्या मैं भी शांत रह पाऊँगी? शक है! 😉","कॉफी, दो मुस्कानें और हाथों के यूँ ही छू जाने का एक पल। ☕","तुम्हारे साथ रातभर बातें करना नींद से प्यारी कहानियाँ चुनने जैसा है। 🌙","तुम्हारी मीठी शरारतों के आगे मेरी सारी दलीलें हार जाती हैं। 😏","आज रोमांटिक हों—तुम, मैं और हमारा पसंदीदा गाना। 🎵","तुम्हें देखते हुए समझ आता है कि आकर्षण खामोशी से भी बोलता है। 💘","दिन का अंत एक गर्मजोशी भरे आलिंगन से हो तो कितना अच्छा हो। 🤗","तुम पास होते हो तो मेरा शर्मीला अंदाज़ फिर जाग उठता है। 🙈","तुम्हारे मुँह से अपना नाम सुनना कुछ अलग ही लगता है। 💗","चलो व्यस्त दुनिया को एक तरफ रखकर बस एक-दूसरे का साथ महसूस करें। 🥂","जब भी नज़रें मिलती हैं, लगता है कुछ नया शुरू होने वाला है। 🔥","तुम्हारी मुस्कान के पीछे छिपी शरारत मुझे बहुत पसंद है। 😄","रात की खामोशी में तुम्हारे साथ धीरे-धीरे बातें करने का मन है। 🌙","अपने पास थोड़ी जगह रखना—आज मेरा दिल वहीं बैठना चाहता है। 💞","क्या तुम्हें भी मेरी याद आ रही है, या सिर्फ मैं ही इतना सोच रही हूँ? 😉","हमारा हर नज़दीकी पल खूबसूरत, सहज और हम दोनों की मर्ज़ी से हो। ❤️"]};
const statusDecor=['💗','🌷','✨','🌙','💕','🌧️','🥀','💔','🌫️','🍂','😄','☕','😂','🍕','😜','😉','💞','🌟','🌈','🦋'];
const statusPalettes=[['#44203f','#a64e83','#f8b5d2'],['#172b4a','#496b9a','#c6dcff'],['#3c214f','#8655a6','#e4c5ff'],['#4b2d32','#a86b64','#ffd4b8'],['#173c3b','#3d8a78','#b6f0d8']];
const statusMessages={
 bn:{no:'স্ট্যাটাস নেই',active:'এই স্ট্যাটাস আরও {n} মিনিট থাকবে',hint:'Powered by Trader Imran'},
 hi:{no:'कोई स्टेटस नहीं है',active:'यह स्टेटस अगले {n} मिनट तक रहेगा',hint:'Powered by Trader Imran'},
 en:{no:'No status',active:'This status will be available for {n} more minutes',hint:'Powered by Trader Imran'}
};

function statusText(key,n){return (statusMessages[language]||statusMessages.en)[key].replace('{n}',n)}
/* Gentle status soundtrack and spoken status narration. Starts only after the user opens a status. */
let statusAudioContext=null,statusMusicNodes=[],statusNarrationKey='',statusMusicTimer=null,statusUtterance=null;
function stopStatusSound(){
 if('speechSynthesis'in window)window.speechSynthesis.cancel();
 statusUtterance=null;statusNarrationKey='';
 if(statusMusicTimer){clearInterval(statusMusicTimer);statusMusicTimer=null}
 statusMusicNodes.forEach(node=>{try{node.stop?.()}catch(e){}try{node.disconnect?.()}catch(e){}});
 statusMusicNodes=[];
 if(statusAudioContext){try{statusAudioContext.close()}catch(e){}statusAudioContext=null}
}
function startStatusSound(item){
 if(!statusViewerChar||!item)return;
 const cleanText=String(item.text||'').replace(/[💗🌷✨🌙💕🌧️🥀💔🌫️🍂😄☕😂🍕😜😉💞🌟🌈🦋]/gu,'').trim();
 if(!cleanText)return;
 const key=language+'|'+statusViewerChar.id+'|'+cleanText;
 if(statusNarrationKey!==key&&'speechSynthesis'in window&&typeof SpeechSynthesisUtterance!=='undefined'){
  statusNarrationKey=key;
  window.speechSynthesis.cancel();
  const utterance=new SpeechSynthesisUtterance(cleanText);
  statusUtterance=utterance;
  utterance.lang=({bn:'bn-BD',hi:'hi-IN',en:'en-IN',ta:'ta-IN',te:'te-IN',mr:'mr-IN',gu:'gu-IN',kn:'kn-IN',ml:'ml-IN',pa:'pa-IN',ur:'ur-IN',or:'or-IN',as:'as-IN'})[language]||'en-IN';
  utterance.rate=0.9;utterance.pitch=0.82;utterance.volume=1;
  const speakWithAvailableVoice=()=>{
   if(statusUtterance!==utterance||!statusViewerChar||statusNarrationKey!==key)return;
   const voices=window.speechSynthesis.getVoices()||[];
   const prefix=utterance.lang.toLowerCase().split('-')[0];
   const matching=voices.filter(v=>(v.lang||'').toLowerCase().startsWith(prefix));
   const maleHints=/(^|[^a-z])male([^a-z]|$)|man|boy|masculine|david|daniel|alex|ravi|hemant|amit|thomas|aarav|aditya|google.*male|microsoft.*male/i;
   const voiceGender=v=>String(v.gender||v.voiceGender||'').toLowerCase();
   const voiceText=v=>(String(v.name||'')+' '+String(v.voiceURI||'')).toLowerCase();
   const maleMatched=matching.filter(v=>voiceGender(v)==='male'||maleHints.test(voiceText(v)));
   const fallback=matching.length?matching[0]:null;
   // Never use an unrelated-language system voice. Let the OS resolve utterance.lang if no exact voice is installed.
   utterance.voice=maleMatched[0]||fallback||null;
   // Use the same lower-pitched male narration for every character.
   utterance.pitch=0.82;
   try{window.speechSynthesis.speak(utterance)}catch(e){}
  };
  const voices=window.speechSynthesis.getVoices()||[];
  if(voices.length)speakWithAvailableVoice();
  else{
   let done=false;
   const ready=()=>{if(done)return;done=true;clearTimeout(waitTimer);window.speechSynthesis.removeEventListener?.('voiceschanged',ready);speakWithAvailableVoice()};
   window.speechSynthesis.addEventListener?.('voiceschanged',ready,{once:true});
   const waitTimer=setTimeout(ready,900);
  }
 }
 if(!statusAudioContext){
  const AudioCtx=window.AudioContext||window.webkitAudioContext;
  if(AudioCtx){
   try{
    statusAudioContext=new AudioCtx();
    const master=statusAudioContext.createGain();master.gain.value=0.12;master.connect(statusAudioContext.destination);
    const pad=[220,277.18,329.63].map((hz,i)=>{
     const osc=statusAudioContext.createOscillator(),gain=statusAudioContext.createGain();
     osc.type='sine';osc.frequency.value=hz;gain.gain.value=[0.11,0.075,0.055][i];
     osc.connect(gain);gain.connect(master);osc.start();statusMusicNodes.push(osc,gain);return osc;
    });
    const melody=statusAudioContext.createOscillator(),melodyGain=statusAudioContext.createGain();
    melody.type='triangle';melodyGain.gain.value=0.12;melody.connect(melodyGain);melodyGain.connect(master);melody.start();
    statusMusicNodes.push(melody,melodyGain);
    const notes=[440,523.25,659.25,523.25,392,493.88,587.33,493.88];
    let noteIndex=0;
    melody.frequency.setValueAtTime(notes[0],statusAudioContext.currentTime);
    statusMusicTimer=setInterval(()=>{
     if(!statusAudioContext)return;
     const now=statusAudioContext.currentTime;
     melody.frequency.setTargetAtTime(notes[noteIndex++%notes.length],now,0.12);
    },520);
   }catch(e){statusAudioContext=null;statusMusicNodes=[]}
  }
 }
 if(statusAudioContext?.state==='suspended'&&!$('#characterStatusViewer')?.classList.contains('paused'))statusAudioContext.resume().catch(()=>{});
}
let statusViewerTimer=null,statusViewerTimeout=null,statusViewerChar=null,statusViewerOpenedAt=0,statusViewerRemaining=10000,statusViewerRunStartedAt=0,statusHoldStart=null,statusHoldTriggered=false,suppressNextStatusClick=false,statusSlideIndex=0,statusSlideItems=[];
function statusCycleState(id,now=Date.now()){
 const slotMs=15*60*1000,activeMs=10*60*1000,slot=Math.floor(now/slotMs),elapsed=now%slotMs;
 const inBreak=elapsed>=activeMs;
 return {slot,index:(slot+id*3)%30,inBreak,remaining:inBreak?slotMs-elapsed:activeMs-elapsed,progress:inBreak?1:elapsed/activeMs};
}
function updateCharacterStatusRings(){
 const apply=(el,id)=>{if(!el)return;const live=!statusCycleState(id).inBreak;el.classList.toggle('has-character-status',live);};
 if(active){apply($('#activeAvatar'),active.id);apply($('#profilePhoto'),active.id)}
 document.querySelectorAll('[data-status-character]').forEach(el=>{if(el.closest('#homeView'))el.classList.remove('has-character-status')});
}
setInterval(updateCharacterStatusRings,10000);
function makeCharacterStatuses(id){
 const langLines=localizedStatusLines[language]||localizedStatusLines.en;
 const lines=language==='bn'?characterStatusLines:langLines,offset=(id*2)%lines.length;
 return Array.from({length:5},(_,n)=>({text:lines[(offset+(statusCycleState(id).index*5+n*7))%lines.length],icon:statusDecor[(n+id+statusCycleState(id).index)%20],theme:(n+id+statusCycleState(id).index)%statusPalettes.length,number:n+1}));
}
async function shareCharacterStatus(){
 if(!statusViewerChar||!statusSlideItems[statusSlideIndex])return;
 const item=statusSlideItems[statusSlideIndex],name=charName(statusViewerChar.id);
 const title=language==='bn'?'মায়াবন্ধন স্ট্যাটাস':language==='hi'?'मायाबंधन स्टेटस':'MAYABANDHAN Status';
 const caption=item.text+'\n— '+name+'\nMAYABANDHAN';
 try{
  const canvas=document.createElement('canvas');canvas.width=1080;canvas.height=1920;
  const ctx=canvas.getContext('2d');
  const palette=statusPalettes[item.theme]||['#251438','#784c91','#f7c8df'];
  const gradient=ctx.createLinearGradient(0,0,1080,1920);gradient.addColorStop(0,palette[0]);gradient.addColorStop(.55,palette[1]);gradient.addColorStop(1,palette[2]);
  ctx.fillStyle=gradient;ctx.fillRect(0,0,1080,1920);
  ctx.fillStyle='rgba(255,255,255,.10)';
  for(let n=0;n<18;n++){ctx.beginPath();ctx.arc((n*197+110)%1080,(n*313+160)%1920,35+(n%4)*19,0,Math.PI*2);ctx.fill()}
  ctx.textAlign='center';ctx.fillStyle='#fff';ctx.shadowColor='rgba(0,0,0,.24)';ctx.shadowBlur=18;
  ctx.font='160px sans-serif';ctx.fillText(item.icon||'💗',540,650);
  ctx.font='bold 66px sans-serif';
  const words=String(item.text||'').split(/\s+/);let lines=[],line='';
  for(const word of words){const test=line?line+' '+word:word;if(ctx.measureText(test).width>850&&line){lines.push(line);line=word}else line=test}if(line)lines.push(line);
  const lineHeight=94,startY=850-(lines.length*lineHeight)/2;
  lines.slice(0,7).forEach((part,index)=>ctx.fillText(part,540,startY+index*lineHeight,900));
  ctx.shadowBlur=0;ctx.font='bold 42px sans-serif';ctx.fillText(name,540,1510);
  ctx.font='bold 34px sans-serif';ctx.fillText('MAYABANDHAN • LOVE IS EVERYTHING',540,1780);
  const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/png'));
  if(!blob)throw new Error('Image export unavailable');
  const file=new File([blob],'mayabandhan-status.png',{type:'image/png'});
  if(navigator.share&&navigator.canShare?.({files:[file]})){
   await navigator.share({files:[file],title,text:caption});return;
  }
  if(navigator.share){await navigator.share({title,text:caption+'\nhttps://mayabandhan.onrender.com'});return}
  if(navigator.clipboard?.writeText){await navigator.clipboard.writeText(caption+'\nhttps://mayabandhan.onrender.com');toast(language==='bn'?'স্ট্যাটাসের লেখা কপি হয়েছে। এখন WhatsApp-এ পেস্ট করো।':language==='hi'?'स्टेटस कॉपी हुआ। अब WhatsApp में पेस्ट करें।':'Status text copied. Paste it into WhatsApp.');return}
  toast(language==='bn'?'এই ডিভাইসে শেয়ার করা যাচ্ছে না।':language==='hi'?'इस डिवाइस पर शेयर उपलब्ध नहीं है।':'Sharing is not available on this device.');
 }catch(error){if(error?.name!=='AbortError')toast(language==='bn'?'স্ট্যাটাস শেয়ার করা যায়নি। আবার চেষ্টা করো।':language==='hi'?'स्टेटस शेयर नहीं हुआ। फिर कोशिश करें।':'Could not share the status. Please try again.')}
}
function ensureStatusViewer(){
 let viewer=$('#characterStatusViewer');if(viewer)return viewer;
 viewer=document.createElement('section');viewer.id='characterStatusViewer';viewer.className='character-status-viewer hidden';viewer.setAttribute('role','dialog');viewer.setAttribute('aria-modal','true');viewer.setAttribute('aria-label',language==='bn'?'স্ট্যাটাস':language==='hi'?'स्टेटस':'Status');
 viewer.innerHTML='<div class="status-progress" id="statusProgress"><span id="statusProgressFill"></span></div><header class="status-viewer-head"><div id="statusViewerAvatar" class="status-viewer-avatar"></div><div><b id="statusViewerName"></b><small id="statusViewerTime"></small></div><button type="button" id="statusViewerShare" aria-label="'+(language==='bn'?'শেয়ার':language==='hi'?'शेयर करें':'Share')+'" title="'+(language==='bn'?'শেয়ার':language==='hi'?'शेयर करें':'Share')+'" style="border:0;border-radius:10px;padding:8px 12px;background:#ffffff20;color:#fff;font-size:20px;margin-left:auto;margin-right:8px">↗</button><button type="button" id="statusViewerClose" aria-label="'+(language==='bn'?'বন্ধ করুন':language==='hi'?'बंद करें':'Close')+'">×</button></header><div class="status-artwork" id="statusArtwork"><div class="status-orbit status-orbit-one"></div><div class="status-orbit status-orbit-two"></div><div id="statusPortrait" class="status-portrait"></div><div class="status-art-icon" id="statusArtIcon"></div><div class="status-caption" id="statusCaption"></div><small id="statusCategory"></small></div><div class="status-hint" id="statusHint">'+statusText('hint')+'</div>';
 document.body.append(viewer);
 viewer.querySelector('#statusViewerShare').addEventListener('click',e=>{e.stopPropagation();shareCharacterStatus()});
 viewer.addEventListener('click',e=>{
  if(suppressNextStatusClick){suppressNextStatusClick=false;e.preventDefault();e.stopPropagation();return}
  if(e.target.closest('#statusViewerClose,#statusViewerShare'))return;
  const box=viewer.getBoundingClientRect();if(e.clientX>=box.left+box.width/2)advanceCharacterStatus(1);else advanceCharacterStatus(-1);
 });
 let statusPointerStart=null;
 viewer.addEventListener('pointerdown',e=>{
  if(e.target.closest('#statusViewerClose,#statusViewerShare'))return;
  statusPointerStart={x:e.clientX,y:e.clientY,id:e.pointerId};
  statusHoldTriggered=false;clearTimeout(statusHoldStart);
  statusHoldStart=setTimeout(()=>{statusHoldTriggered=true;pauseCharacterStatus()},350);
 });
 const finishStatusPress=e=>{
  clearTimeout(statusHoldStart);statusHoldStart=null;
  if(statusHoldTriggered){suppressNextStatusClick=true;resumeCharacterStatus();statusHoldTriggered=false;statusPointerStart=null;return}
  if(statusPointerStart&&e&&e.pointerId===statusPointerStart.id){
   const dx=e.clientX-statusPointerStart.x,dy=e.clientY-statusPointerStart.y;
   if(Math.abs(dx)>55&&Math.abs(dx)>Math.abs(dy)*1.25){
    suppressNextStatusClick=true;
    advanceCharacterStatus(dx<0?1:-1);
   }
  }
  statusPointerStart=null;
 };
 viewer.addEventListener('pointerup',finishStatusPress);viewer.addEventListener('pointercancel',finishStatusPress);
 viewer.addEventListener('contextmenu',e=>{if(e.target.closest('.status-artwork,.status-hint'))e.preventDefault()});
 $('#statusViewerClose').addEventListener('click',closeCharacterStatus);
 return viewer;
}
function renderCharacterStatus(){
 if(!statusViewerChar)return;
 const viewer=ensureStatusViewer(),id=statusViewerChar.id,state=statusCycleState(id),item=statusSlideItems[statusSlideIndex];
 viewer.classList.remove('status-break');
 $('#statusViewerName').textContent=charName(id);setCharacterAvatar($('#statusViewerAvatar'),id);setCharacterAvatar($('#statusPortrait'),id);
 $('#statusViewerTime').textContent=statusText('active',Math.ceil(state.remaining/60000));
 const elapsed=statusViewerRunStartedAt?Date.now()-statusViewerRunStartedAt:0;
 const progress=$('#statusProgress');if(progress){progress.innerHTML=statusSlideItems.map((_,i)=>'<span class="status-segment"><i style="width:'+(i<statusSlideIndex?100:i===statusSlideIndex?Math.min(100,Math.max(0,elapsed/10000))*100:0)+'%"></i></span>').join('');}
 const art=$('#statusArtwork'),palette=statusPalettes[item.theme];
 art.style.setProperty('--status-a',palette[0]);art.style.setProperty('--status-b',palette[1]);art.style.setProperty('--status-c',palette[2]);
 $('#statusArtIcon').textContent=item.icon;$('#statusCaption').textContent=item.text;
 $('#statusCategory').textContent=language==='bn'?'১০ মিনিট সক্রিয়':language==='hi'?'10 मिनट सक्रिय':language==='en'?'Active for 10 minutes':statusCategoryLabel;
  startStatusSound(item);
}
let statusReturnFocus=null;
function openCharacterStatus(event){
 if(!active)return;
 if(statusCycleState(active.id).inBreak){toast(statusText('no'));return}
 const openedCharacter=active,openedLanguage=language;
 clearTimeout(statusViewerTimeout);clearInterval(statusViewerTimer);
 statusReturnFocus=event?.currentTarget||document.activeElement;
 statusViewerChar=openedCharacter;statusViewerOpenedAt=Date.now();statusSlideItems=makeCharacterStatuses(openedCharacter.id);statusSlideIndex=0;statusViewerRemaining=10000;statusViewerRunStartedAt=Date.now();
 const viewer=ensureStatusViewer();viewer.classList.remove('hidden','paused');renderCharacterStatus();
 statusViewerTimer=setInterval(()=>{if(statusViewerChar)renderCharacterStatus()},100);
 statusViewerTimeout=setTimeout(()=>advanceCharacterStatus(1),statusViewerRemaining);
 // Never hold the status viewer closed while a language pack is being fetched.
 if(!['bn','hi','en'].includes(openedLanguage)&&(!localizedStatusLines[openedLanguage]||localizedStatusLines[openedLanguage].some(group=>!Array.isArray(group)||group.length!==50))){
  loadLanguageSpecificContent().then(()=>{if(statusViewerChar?.id===openedCharacter.id&&language===openedLanguage)renderCharacterStatus()}).catch(e=>console.warn('Status localization unavailable:',e));
 }
}
function advanceCharacterStatus(direction){
 if(!statusViewerChar)return;
 const next=statusSlideIndex+direction;if(next<0)return;
 if(next>=statusSlideItems.length){closeCharacterStatus();return}
 clearTimeout(statusViewerTimeout);statusSlideIndex=next;statusViewerRemaining=10000;statusViewerRunStartedAt=Date.now();$('#characterStatusViewer')?.classList.remove('paused');renderCharacterStatus();statusViewerTimeout=setTimeout(()=>advanceCharacterStatus(1),10000);
}
function pauseCharacterStatus(){
 if(!statusViewerChar||!statusViewerRunStartedAt)return;
 statusViewerRemaining=Math.max(0,statusViewerRemaining-(Date.now()-statusViewerRunStartedAt));
 statusViewerRunStartedAt=0;clearTimeout(statusViewerTimeout);statusViewerTimeout=null;
 $('#characterStatusViewer')?.classList.add('paused');if('speechSynthesis'in window)window.speechSynthesis.pause();if(statusAudioContext?.state==='running')statusAudioContext.suspend().catch(()=>{});renderCharacterStatus();
}
function resumeCharacterStatus(){
 if(!statusViewerChar||statusViewerRunStartedAt||statusViewerRemaining<=0)return;
 statusViewerRunStartedAt=Date.now();$('#characterStatusViewer')?.classList.remove('paused');
 statusViewerTimeout=setTimeout(()=>advanceCharacterStatus(1),statusViewerRemaining);if('speechSynthesis'in window)window.speechSynthesis.resume();if(statusAudioContext?.state==='suspended')statusAudioContext.resume().catch(()=>{});renderCharacterStatus();
}
function closeCharacterStatus(){
 const returnTarget=statusReturnFocus;
 $('#characterStatusViewer')?.classList.add('hidden');clearInterval(statusViewerTimer);clearTimeout(statusViewerTimeout);
 statusViewerTimer=null;statusViewerTimeout=null;stopStatusSound();statusViewerChar=null;statusSlideItems=[];statusSlideIndex=0;statusViewerOpenedAt=0;statusViewerRemaining=10000;statusViewerRunStartedAt=0;clearTimeout(statusHoldStart);statusHoldStart=null;statusHoldTriggered=false;suppressNextStatusClick=false;statusReturnFocus=null;
 if(returnTarget?.isConnected){try{returnTarget.focus({preventScroll:true})}catch(e){}}
}

const profileCopy={
 bn:{title:'প্রোফাইল',online:'অনলাইন',phone:'ফোন নম্বর',email:'ইমেইল',about:'অ্যাবাউট',copy:'কপি',copied:'কপি হয়েছে'},
 hi:{title:'प्रोफ़ाइल',online:'ऑनलाइन',phone:'फ़ोन नंबर',email:'ईमेल',about:'अबाउट',copy:'कॉपी',copied:'कॉपी हो गया'},
 en:{title:'Profile',online:'Online',phone:'Phone number',email:'Email address',about:'About',copy:'Copy',copied:'Copied'}
};
const romanticAbout={"bn":["রিয়া। বইয়ের পাতায়, প্রিয় গানে আর ছোট ছোট যত্নে আমি ভালোবাসা খুঁজি। কারও মন খারাপ হলে পাশে থাকতে আর মন খুলে গল্প করতে ভালোবাসি। 💗","প্রিয়া। একটু দুষ্টুমি, অনেক হাসি আর মনভরা ভালোবাসা—এই নিয়েই আমার ছোট্ট পৃথিবী। সুন্দর মুহূর্ত আর মিষ্টি কথায় দিন সাজাতে ভালো লাগে। 🌷","অনন্যা। নতুন স্বপ্ন, মজার গল্প আর আন্তরিক বন্ধুত্ব আমার প্রিয়। বিশ্বাস আর সম্মান থাকলে প্রতিটি কথাই হয়ে উঠতে পারে বিশেষ। ✨","মেঘা। আমি শান্ত বিকেল, বৃষ্টির শব্দ আর গভীর রাতের গল্প ভালোবাসি। যে মানুষ মন দিয়ে শোনে, তার সঙ্গে সময় কাটানোই আমার কাছে রোমান্টিক। 🌙","তানিয়া। হাসি ছড়াতে আর প্রিয় মানুষকে একটু একটু করে খুশি করতে ভালোবাসি। গান, স্বপ্ন আর ভালোবাসায় রঙিন আমার প্রতিদিন। 💕","সায়ন্তনী। আমি প্রকৃতি, পাহাড়ি হাওয়া আর নতুন জায়গা দেখতে ভালোবাসি। অবসরে বই পড়ি, গান শুনি এবং আপনজনদের সঙ্গে মন খুলে গল্প করি। 💗","ইশিতা। নতুন কিছু শেখা, ছবি আঁকা আর সুন্দর মুহূর্ত জমিয়ে রাখা আমার ভালো লাগে। সম্পর্কের মধ্যে সততা, সম্মান আর বন্ধুত্বকে সবচেয়ে বেশি গুরুত্ব দিই। 🌷","মৌসুমী। রান্না করতে, পরিবারের সঙ্গে সময় কাটাতে আর পুরোনো দিনের গল্প শুনতে ভালোবাসি। ছোট ছোট আনন্দেই আমার দিন সুন্দর হয়ে ওঠে। ✨","সোহিনী। আমি একটু লাজুক, তবে পরিচিত হলে অনেক গল্প করি। গান, বৃষ্টি আর সন্ধ্যার শান্ত পরিবেশ আমার ভীষণ প্রিয়। 🌙","তৃষা। নাচ, ভ্রমণ আর বন্ধুদের সঙ্গে হাসি-আড্ডায় মন ভালো হয়ে যায়। জীবনে নিজের স্বপ্ন পূরণ করতে চাই, পাশাপাশি প্রিয় মানুষদেরও আগলে রাখতে চাই। 💕","👋 পরিচয়\nআমি আরফাজ। 😊\n\n🏠 বাড়ি\nআমার বাড়ি তেওরখালি বটতলা পাড়ায়।\n\n💼 কাজ\nআমি একজন ট্রেডার। ট্রেডিং করেই নিজের কাজ চালাই। 📈\n\n💙 পছন্দ\nঅবসরে গান শুনতে আর মনের মানুষের সঙ্গে সুন্দর গল্প করতে ভালোবাসি।","👋 পরিচয়\nআমি ফিরদৌস। 😊\n\n🏠 বাড়ি\nআমার বাড়ি তেওরখালি বটতলা পাড়ায়।\n\n💼 কাজ\nপুনে, মহারাষ্ট্রের একটি হোটেলে কাজ করি। 🏨\n\n🌟 পছন্দ\nশান্ত পরিবেশ আর মন খুলে সুন্দর গল্প করতে ভালোবাসি।","👋 পরিচয়\nআমি রফিজুল। 😊\n\n🏠 বাড়ি\nআমার বাড়ি তেওরখালি বটতলা পাড়ায়।\n\n💼 কাজ\nপুনে, মহারাষ্ট্রের একটি হোটেলে কাজ করি। 🏨\n\n😊 পছন্দ\nঅবসরে গল্প করতে আর ভালো মানুষের সঙ্গে পরিচিত হতে ভালো লাগে।","👋 পরিচয়\nআমি আলিম। 😊\n\n🏠 বাড়ি\nআমার বাড়ি তেওরখালি বটতলা পাড়ায়।\n\n💼 কাজ\nআমার নিজের ব্যবসা আছে। নিজের ব্যবসা করেই উপার্জন করি—কারও কাছ থেকে ধার করে চলি না। 📈\n\n💚 বিশ্বাস\nনিজের পরিশ্রম, সততা আর আন্তরিকতাকে গুরুত্ব দিই।","👋 পরিচয়\nআমি শামিম। 😄\n\n🏠 বাড়ি\nআমার বাড়ি তেওরখালি বটতলা পাড়ায়।\n\n💼 কাজ\nজুগালি দিয়ে খাই—এইভাবেই আমার দিন চলে। 😄\n\n😊 পছন্দ\nহাসি-ঠাট্টা আর মিষ্টি আড্ডা ভালোবাসি।","👋 পরিচয়\nআমি রিপন। 😊\n\n🏠 বাড়ি\nআমার বাড়ি তেওরখালি বটতলা পাড়ায়।\n\n💼 কাজ\nআমি কলকাতায় বার্মা বার্মা রেস্টুরেন্টে কাজ করি। 🍽️\n\n🌿 পছন্দ\nকাজের বাইরে গল্প, হাসি আর ভালোবাসার মুহূর্ত পছন্দ করি।","👋 পরিচয়\nআমি শাহিন। 😊\n\n🏠 বাড়ি\nআমার বাড়ি তেওরখালি বটতলা পাড়ায়।\n\n💼 কাজ\nবাবার সাহায্য ও পরিচয়ে কাজ পেয়েছি। এখন সেই কাজটাই করি, ভালোই ইনকাম হয়। 💰\n\n💙 পছন্দ\nসম্মান, আন্তরিকতা আর ভালোবাসার গল্প আমার ভালো লাগে।","👋 পরিচয়\nআমি ইমরান। 😊\n\n🏠 বাড়ি\nআমার বাড়ি তেওরখালি বটতলা পাড়ায়।\n\n💼 কাজ\nআমি একজন ট্রেডার। ট্রেডিং করেই নিজের কাজ চালাই। 📈\n\n📷 পছন্দ\nনতুন জায়গা ঘোরা, ছবি তোলা আর আন্তরিক গল্প করতে ভালোবাসি।","👋 পরিচয়\nআমি ব্যঙ্গোল। 😄\n\n🏠 বাড়ি\nআমার বাড়ি তেওরখালি বটতলা পাড়ায়।\n\n💼 কাজ\nআমি এখন বেকার। পাড়া ঘুরে বেড়াই আর আড্ডা দিই। 😄\n\n😂 পছন্দ\nহাসি-ঠাট্টা আর মজার গল্প ভালোবাসি।","👋 পরিচয়\nআমি আকরাম। 😊\n\n🏠 বাড়ি\nআমার বাড়ি তেওরখালি বটতলা পাড়ায়।\n\n💼 কাজ\nআমি রাজকোটের সিটি গোল্ডে কাজ করি। 🏢\n\n💫 পছন্দ\nবিশ্বাস, ভালোবাসা আর মিষ্টি কথাকে গুরুত্ব দিই।"],"hi":["रिया। किताबों, पसंदीदा गीतों और छोटी-छोटी परवाह में मुझे प्यार मिलता है। किसी का उदास मन हल्का करना और दिल से बातें करना पसंद है। 💗","प्रिया। थोड़ी शरारत, ढेर सारी हँसी और बहुत सारा प्यार—यही मेरी छोटी-सी दुनिया है। मीठी बातों से हर दिन खूबसूरत बनाना अच्छा लगता है। 🌷","अनन्या। नए सपने, मज़ेदार बातें और सच्ची दोस्ती मुझे पसंद हैं। भरोसा और सम्मान हो तो हर बातचीत खास बन जाती है। ✨","मेघा। मुझे शांत शामें, बारिश की आवाज़ और रात की लंबी बातें पसंद हैं। जो दिल से सुने, उसके साथ समय बिताना ही मेरे लिए रोमांस है। 🌙","तान्या। मुस्कान बाँटना और अपनों को छोटी-छोटी खुशियाँ देना अच्छा लगता है। संगीत, सपनों और प्यार से भरा मेरा हर दिन। 💕","सायंतनी। मुझे प्रकृति, पहाड़ों की हवा और नई जगहें देखना पसंद है। खाली समय में किताबें पढ़ती हूँ, गाने सुनती हूँ और अपनों से दिल खोलकर बातें करती हूँ। 💗","इशिता। नई चीज़ें सीखना, चित्र बनाना और खूबसूरत यादें सँजोना मुझे अच्छा लगता है। रिश्तों में ईमानदारी, सम्मान और दोस्ती मेरे लिए सबसे ज़रूरी हैं। 🌷","मौसुमी। मुझे खाना बनाना, परिवार के साथ समय बिताना और पुराने दिनों की बातें सुनना पसंद है। छोटी-छोटी खुशियाँ ही मेरा दिन सुंदर बनाती हैं। ✨","सोहिनी। मैं थोड़ी शर्मीली हूँ, लेकिन घुल-मिल जाने पर खूब बातें करती हूँ। संगीत, बारिश और शाम का सुकून मुझे बहुत पसंद है। 🌙","त्रिशा। नाचना, घूमना और दोस्तों के साथ हँसी-मज़ाक करना मुझे खुश रखता है। अपने सपने पूरे करना और अपनों का ख्याल रखना चाहती हूँ। 💕","👋 परिचय\nमैं आरफ़ाज़ हूँ। 😊\n\n🏠 घर\nमैं तेओरखाली बटला पाड़ा में रहता हूँ।\n\n💼 काम\nमैं ट्रेडर हूँ और ट्रेडिंग करता हूँ। 📈\n\n💙 पसंद\nखाली समय में संगीत सुनना और अपनेपन भरी बातें करना पसंद है।","👋 परिचय\nमैं फ़िरदौस हूँ। 😊\n\n🏠 घर\nमैं तेओरखाली बटला पाड़ा में रहता हूँ।\n\n💼 काम\nपुणे, महाराष्ट्र के एक होटल में काम करता हूँ। 🏨\n\n🌟 पसंद\nशांत माहौल और दिल से बातचीत पसंद है।","👋 परिचय\nमैं रफ़ीज़ुल हूँ। 😊\n\n🏠 घर\nमैं तेओरखाली बटला पाड़ा में रहता हूँ।\n\n💼 काम\nपुणे, महाराष्ट्र के एक होटल में काम करता हूँ। 🏨\n\n😊 पसंद\nखाली समय में बातें करना और अच्छे लोगों से मिलना पसंद है।","👋 परिचय\nमैं आलिम हूँ। 😊\n\n🏠 घर\nमैं तेओरखाली बटला पाड़ा में रहता हूँ।\n\n💼 काम\nमेरा अपना कारोबार है। मैं अपने कारोबार से कमाता हूँ और किसी से उधार लेकर नहीं चलता। 📈\n\n💚 विश्वास\nमेहनत, ईमानदारी और सच्चे रिश्तों को महत्व देता हूँ।","👋 परिचय\nमैं शामिम हूँ। 😄\n\n🏠 घर\nमैं तेओरखाली बटला पाड़ा में रहता हूँ।\n\n💼 काम\nजुगाली करके ही गुज़ारा करता हूँ। 😄\n\n😊 पसंद\nहँसी-मज़ाक और अच्छी बातचीत पसंद है।","👋 परिचय\nमैं रिपन हूँ। 😊\n\n🏠 घर\nमैं तेओरखाली बटला पाड़ा में रहता हूँ।\n\n💼 काम\nमैं कोलकाता के बर्मा बर्मा रेस्टोरेंट में काम करता हूँ। 🍽️\n\n🌿 पसंद\nकाम के बाद बातचीत, हँसी और अच्छे पल पसंद हैं।","👋 परिचय\nमैं शाहिन हूँ। 😊\n\n🏠 घर\nमैं तेओरखाली बटला पाड़ा में रहता हूँ।\n\n💼 काम\nपिता की मदद और पहचान से मुझे काम मिला। अब वही काम करता हूँ और अच्छी कमाई होती है। 💰\n\n💙 पसंद\nसम्मान, अपनापन और प्यार भरी बातें पसंद हैं।","👋 परिचय\nमैं इमरान हूँ। 😊\n\n🏠 घर\nमैं तेओरखाली बटला पाड़ा में रहता हूँ।\n\n💼 काम\nमैं ट्रेडर हूँ और ट्रेडिंग करता हूँ। 📈\n\n📷 पसंद\nनई जगहें घूमना, तस्वीरें लेना और अच्छी बातचीत पसंद है।","👋 परिचय\nमैं बेंगोल हूँ। 😄\n\n🏠 घर\nमैं तेओरखाली बटला पाड़ा में रहता हूँ।\n\n💼 काम\nमैं अभी बेरोज़गार हूँ। मोहल्ले में घूमता रहता हूँ और दोस्तों के साथ बातें करता हूँ। 😄\n\n😂 पसंद\nहँसी-मज़ाक और मज़ेदार बातें पसंद हैं।","👋 परिचय\nमैं अकरम हूँ। 😊\n\n🏠 घर\nमैं तेओरखाली बटला पाड़ा में रहता हूँ।\n\n💼 काम\nमैं राजकोट के सिटी गोल्ड में काम करता हूँ। 🏢\n\n💫 पसंद\nभरोसा, प्यार और मीठी बातें मेरे लिए खास हैं।"],"en":["Riya. Riya. I find romance in books, favourite songs and little acts of care. I love listening, sharing stories and making someone feel understood. 💗","Priya. Priya. A little mischief, lots of laughter and a heart full of affection make my world. I love turning ordinary moments into sweet memories. 🌷","Ananya. Ananya. I love fresh dreams, playful conversations and sincere friendship. With trust and kindness, even a simple chat can feel special. ✨","Megha. Megha. I adore quiet evenings, the sound of rain and late-night conversations. To me, romance is being heard and understood. 🌙","Taniya. Taniya. I love sharing smiles and making someone’s day brighter in small ways. My world is colourful with music, dreams and affection. 💕","Sayantani. Sayantani. I love nature, mountain air and exploring new places. In my free time I read, listen to music and enjoy heartfelt conversations with people close to me. 💗","Ishita. Ishita. I enjoy learning new things, painting and collecting beautiful memories. Honesty, respect and friendship matter most to me in every relationship. 🌷","Mousumi. Mousumi. I love cooking, spending time with family and listening to stories from the past. Little everyday joys make my day brighter. ✨","Sohini. Sohini. I am a little shy at first, but I become quite talkative once I feel comfortable. Music, rain and peaceful evenings are my favourites. 🌙","Trisha. Trisha. Dancing, travelling and laughing with friends always lift my mood. I want to follow my dreams while caring for the people I love. 💕","👋 About me\nI’m Arfaz. 😊\n\n🏠 Home\nI live in Teorkhali Botla Para.\n\n💼 Work\nI’m a trader and work in trading. 📈\n\n💙 Likes\nI enjoy music and warm, meaningful conversations.","👋 About me\nI’m Firdous. 😊\n\n🏠 Home\nI live in Teorkhali Botla Para.\n\n💼 Work\nI work at a hotel in Pune, Maharashtra. 🏨\n\n🌟 Likes\nI enjoy calm moments and heartfelt conversations.","👋 About me\nI’m Rafizul. 😊\n\n🏠 Home\nI live in Teorkhali Botla Para.\n\n💼 Work\nI work at a hotel in Pune, Maharashtra. 🏨\n\n😊 Likes\nI enjoy friendly chats and meeting good people.","👋 About me\nI’m Alim. 😊\n\n🏠 Home\nI live in Teorkhali Botla Para.\n\n💼 Work\nI run my own business and earn through my work. I don’t rely on borrowing from others. 📈\n\n💚 Values\nI value hard work, honesty and genuine connections.","👋 About me\nI’m Shamim. 😄\n\n🏠 Home\nI live in Teorkhali Botla Para.\n\n💼 Work\nI get by through jugali. 😄\n\n😊 Likes\nI enjoy humour and easygoing conversations.","👋 About me\nI’m Ripon. 😊\n\n🏠 Home\nI live in Teorkhali Botla Para.\n\n💼 Work\nI work at Burma Burma Restaurant in Kolkata. 🍽️\n\n🌿 Likes\nI enjoy laughter, good conversations and heartfelt moments.","👋 About me\nI’m Shahin. 😊\n\n🏠 Home\nI live in Teorkhali Botla Para.\n\n💼 Work\nMy father’s support and connections helped me get a job. I do that work now and earn well. 💰\n\n💙 Likes\nI value respect, warmth and heartfelt conversations.","👋 About me\nI’m Imran. 😊\n\n🏠 Home\nI live in Teorkhali Botla Para.\n\n💼 Work\nI’m a trader and work in trading. 📈\n\n📷 Likes\nI enjoy exploring places, taking photos and honest conversations.","👋 About me\nI’m Bengol. 😄\n\n🏠 Home\nI live in Teorkhali Botla Para.\n\n💼 Work\nI’m currently unemployed and spend time roaming around the neighbourhood and chatting. 😄\n\n😂 Likes\nI enjoy humour and fun conversations.","👋 About me\nI’m Akram. 😊\n\n🏠 Home\nI live in Teorkhali Botla Para.\n\n💼 Work\nI work at City Gold in Rajkot. 🏢\n\n💫 Likes\nI value trust, affection and sweet conversations."]};
let statusCategoryLabel='Active for 10 minutes';
const localizedUiCopy={};
async function loadLanguageSpecificContent(){
 const targetLanguage=language;
 if(['bn','hi','en'].includes(targetLanguage)||!uid)return;
 const cachedKey='maya_ui_i18n_v4_'+targetLanguage;
 const apply=translated=>{
  if(!Array.isArray(translated)||translated.length!==118||translated.some(v=>typeof v!=='string'||!v.trim()))return false;
  romanticAbout[targetLanguage]=translated.slice(0,20);
  localizedStatusLines[targetLanguage]=[translated.slice(20,40),translated.slice(40,60)];
  bios[targetLanguage]=translated.slice(60,80);
  profileCopy[targetLanguage]={title:translated[80],online:translated[81],phone:translated[82],email:translated[83],about:translated[84],copy:translated[85],copied:translated[86]};
  statusMessages[targetLanguage]={no:translated[87],active:translated[88],hint:'Powered by Trader Imran'};
  if(language===targetLanguage)statusCategoryLabel=translated[89];
  localizedUiCopy[targetLanguage]={eyebrow:translated[90],home:translated[91],back:translated[92],clear:translated[93],voice:translated[94],profile:translated[95],wall:translated[96],delete:translated[97]};
  names[targetLanguage]=translated.slice(98,118);
  if(language===targetLanguage)applyLanguage();
  return true;
 };
 try{const cached=localStorage.getItem(cachedKey);if(cached&&apply(JSON.parse(cached))){if(language===targetLanguage){renderCards();if(active&&!$('#characterProfile').classList.contains('hidden'))renderCharacterProfile();if(statusViewerChar)renderCharacterStatus();}return}}catch(e){}
 const source=[...romanticAbout.en,...localizedStatusLines.en[0],...localizedStatusLines.en[1],...bios.en,'Profile','Online','Phone number','Email address','About','Copy','Copied','No status','This status will be available for {n} more minutes','Active for 10 minutes','YOUR LITTLE WORLD OF CONVERSATIONS','Home','Back','Clear chat','Tap to speak','View status','Chat wallpaper','Delete all my chats and data',...names.en];
 const translated=[];
 for(let i=0;i<source.length;i+=6){
  const texts=source.slice(i,i+6);
  let batch;
  try{batch=await api('/api/translate-ui',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:uid,language:targetLanguage,texts})})}
  catch(firstError){
   batch={translations:[]};
   for(const item of texts){
    const single=await api('/api/translate-ui',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:uid,language:targetLanguage,texts:[item]})});
    if(!Array.isArray(single.translations)||single.translations.length!==1||!single.translations[0]?.trim())throw firstError;
    batch.translations.push(single.translations[0]);
   }
  }
  if(!Array.isArray(batch.translations)||batch.translations.length!==texts.length||batch.translations.some(v=>typeof v!=='string'||!v.trim()))throw Error('Incomplete selected-language translation');
  translated.push(...batch.translations);
 }
 if(!apply(translated))throw Error('Incomplete selected-language translation');
 try{localStorage.setItem(cachedKey,JSON.stringify(translated))}catch(e){}
 if(language===targetLanguage){renderCards();if(active&&!$('#characterProfile').classList.contains('hidden'))renderCharacterProfile();if(statusViewerChar)renderCharacterStatus();}
}
const profileEmailNames=['riya','priya','ananya','megha','taniya','sayantani','ishita','mousumi','sohini','trisha','arfaz','firdous','rafizul','alim','shamim','ripon','shahin','imran','bengol','akram'];
const profilePhoneNumbers=['48273195','731842695','091827364501','0827364519028','07391846205731','091234567805','098765432106','090123456707','097654321808','091122334409','098811223310','090099887711','097700112212','091100223313','098877665514','091234567816','098765432117','090123456718','097654321819','091122334420'];
function renderCharacterProfile(){
 if(!active)return;
 const t=profileCopy[language]||profileCopy.en, id=Math.max(0,Math.min(19,active.id));
 $('#profileToolbarTitle').textContent=t.title;
 $('#profileName').textContent=charName(active.id);
 $('#profileStatus').textContent='● '+t.online;
 $('#profilePhoneLabel').textContent=t.phone;
 $('#profilePhone').textContent=profilePhoneNumbers[id];
 $('#profileEmailLabel').textContent=t.email;
 $('#profileEmail').textContent=profileEmailNames[id]+'@example.invalid';
 $('#profileAboutTitle').textContent=t.about;
 $('#profileAbout').style.whiteSpace='pre-line';
 $('#profileAbout').textContent=(romanticAbout[language]||romanticAbout.en)[id]||(romanticAbout.en||[])[id]||'';
 ['copyPhone','copyEmail','copyAbout'].forEach(id=>{$('#'+id).textContent=t.copy});
 $('#profileBack').setAttribute('aria-label',t.title);
 const photo=$('#profilePhoto');
 photo.className='profile-photo';photo.dataset.statusCharacter=String(active.id);setCharacterAvatar(photo,active.id);updateCharacterStatusRings();
 photo.style.cursor='pointer';photo.setAttribute('role','button');photo.setAttribute('tabindex','0');photo.setAttribute('aria-label','স্ট্যাটাস দেখুন');
}
function openCharacterProfile(){
 if(!active)return;
 const openedLanguage=language;
 renderCharacterProfile();
 $('#characterProfile').classList.remove('hidden');
 // Open the profile immediately; translation must never block its controls.
 if(!['bn','hi','en'].includes(openedLanguage)&&(!romanticAbout[openedLanguage]||romanticAbout[openedLanguage].length!==20)){
  loadLanguageSpecificContent().then(()=>{if(active&&language===openedLanguage&&!$('#characterProfile').classList.contains('hidden'))renderCharacterProfile()}).catch(e=>console.warn('Profile localization unavailable:',e));
 }
}
async function copyProfileText(value){
 const t=profileCopy[language]||profileCopy.en;
 let copied=false;
 try{
  if(navigator.clipboard&&typeof navigator.clipboard.writeText==='function'){
   await navigator.clipboard.writeText(String(value??''));
   copied=true;
  }
 }catch(e){}
 if(!copied){
  let field=null;
  try{
   field=document.createElement('textarea');
   field.value=String(value??'');field.readOnly=true;
   field.setAttribute('aria-hidden','true');
   field.style.position='fixed';field.style.left='-10000px';field.style.top='0';field.style.opacity='0.01';field.style.fontSize='16px';
   document.body.appendChild(field);field.focus({preventScroll:true});field.select();field.setSelectionRange(0,field.value.length);
   copied=!!document.execCommand('copy');
  }catch(e){copied=false}
  finally{field?.remove()}
 }
 toast(copied?t.copied:(language==='bn'?'কপি করা যায়নি':language==='hi'?'कॉपी नहीं हो पाया':'Could not copy'));
 return copied;
}
$('#copyPhone').addEventListener('click',e=>{
 e.preventDefault();e.stopPropagation();
 if(active)copyProfileText(profilePhoneNumbers[Math.max(0,Math.min(19,active.id))]);
});
$('#copyEmail').addEventListener('click',e=>{
 e.preventDefault();e.stopPropagation();
 if(active)copyProfileText(profileEmailNames[Math.max(0,Math.min(19,active.id))]+'@example.invalid');
});
$('#copyAbout').addEventListener('click',e=>{
 e.preventDefault();e.stopPropagation();
 if(active){const id=Math.max(0,Math.min(19,active.id));copyProfileText((romanticAbout[language]||romanticAbout.en)[id]||(romanticAbout.en||[])[id]||'')}
});
$('#profilePhoto').addEventListener('click',e=>{e.stopPropagation();openCharacterStatus(e)});
$('#profilePhoto').addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();e.stopPropagation();openCharacterStatus(e)}});
function closeCharacterProfile(){$('#characterProfile')?.classList.add('hidden')}
$('#activeAvatar').style.cursor='pointer';
$('#activeAvatar').setAttribute('role','button');
$('#activeAvatar').setAttribute('tabindex','0');
$('#activeAvatar').setAttribute('aria-label','স্ট্যাটাস দেখুন');
$('#activeAvatar').addEventListener('click',e=>{e.stopPropagation();openCharacterStatus(e)});
$('#activeAvatar').addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();e.stopPropagation();openCharacterStatus(e)}});
$('#head-copy');
const profileTrigger=$('#activeName').parentElement;
profileTrigger.style.cursor='pointer';
profileTrigger.setAttribute('role','button');
profileTrigger.setAttribute('tabindex','0');
profileTrigger.setAttribute('aria-label',(profileCopy[language]||profileCopy.en).title);
profileTrigger.addEventListener('click',e=>{e.stopPropagation();openCharacterProfile()});
profileTrigger.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();e.stopPropagation();openCharacterProfile()}});
$('#profileBack').addEventListener('click',closeCharacterProfile);
$('#characterProfile').addEventListener('click',e=>{if(e.target.classList.contains('profile-backdrop'))closeCharacterProfile()});
document.addEventListener('keydown',e=>{if(e.key==='Escape')closeCharacterProfile()});
// Make the entire fixed chat identity/header open the profile; navigation/action buttons remain untouched.
const chatHeader=$('#chatView .chat-head');
if(chatHeader){
 chatHeader.addEventListener('click',e=>{
  if(e.target.closest('button,.active-avatar,.head-copy'))return;
  if(active)openCharacterProfile();
 });
}
function goHome(){stopProactiveConversation();document.body.classList.remove('chat-open','chat-keyboard-open');$('#chatView').classList.add('hidden');$('#homeView').classList.remove('hidden');syncMayaUpdateLine();active=null;chatSessionId=null}
$('#backBtn').onclick=goHome;$('#homeBtn').onclick=goHome;$('#chatHomeBtn').onclick=goHome;
async function sendChatText(text){
 if(busy||!active||!text)return;
 const input=$('#messageInput');input.value='';bubble('user',text);
 const typing=bubble('assistant',tr('typing'));typing.classList.add('typing');busy=true;$('#send').disabled=true;$('#voiceHold').disabled=true;
 try{const r=await api('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:uid,character_id:active.id,language,session_id:chatSessionId,text})});typing.remove();bubble('assistant',r.reply);if(Number.isInteger(r.image_character))bubblePhoto(r.image_character,r.image_index||0)}
 catch(err){typing.remove();bubble('assistant',tr('failed'));toast(err.message)}
 finally{busy=false;$('#send').disabled=false;$('#voiceHold').disabled=false}
}
let proactiveTimer=null,proactiveBusy=false;
function stopProactiveConversation(){if(proactiveTimer){clearInterval(proactiveTimer);proactiveTimer=null}proactiveBusy=false}
function startProactiveConversation(){
 stopProactiveConversation();
 proactiveTimer=setInterval(async()=>{
  if(!active||busy||proactiveBusy||document.hidden)return;
  proactiveBusy=true;
  try{
   const r=await api('/api/proactive',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:uid,character_id:active.id,language})});
   if(r.message&&active){bubble('assistant',r.message)}
  }catch(e){}
  finally{proactiveBusy=false}
 },30000);
}
$('#composer').addEventListener('submit',async e=>{e.preventDefault();await sendChatText($('#messageInput').value.trim())});
const SpeechRecognition=window.SpeechRecognition||window.webkitSpeechRecognition;
let voiceRecognition=null,voiceRecording=false,voiceTranscript='',voiceError=false,voiceStopRequested=false,voiceRestartTimer=null;
const voiceButton=$('#voiceHold');
function voiceText(key){const map={
 bn:{unsupported:'এই ব্রাউজারে ভয়েস ইনপুট সমর্থিত নয়। Chrome ব্যবহার করে দেখুন।',permission:'মাইক্রোফোন ব্যবহারের অনুমতি দিন।',listening:'শুনছি… শেষ হলে আবার মাইক্রোফোনে ট্যাপ করুন',empty:'কথা স্পষ্ট বোঝা যায়নি। আবার ট্যাপ করে বলুন।',label:'কথা বলতে ট্যাপ করুন',sending:'ভয়েস পাঠানো হচ্ছে…'},
 hi:{unsupported:'इस ब्राउज़र में वॉइस इनपुट उपलब्ध नहीं है। Chrome में कोशिश करें।',permission:'माइक्रोफ़ोन की अनुमति दें।',listening:'सुन रही हूँ… पूरा होने पर फिर से माइक्रोफ़ोन दबाएँ',empty:'आवाज़ समझ नहीं आई। फिर से टैप करके बोलें।',label:'बोलने के लिए टैप करें',sending:'वॉइस भेजी जा रही है…'},
 en:{unsupported:'Voice input is not supported in this browser. Please try Chrome.',permission:'Please allow microphone access.',listening:'Listening… tap the microphone again when finished',empty:'I could not understand that. Tap and try again.',label:'Tap to speak',sending:'Sending voice…'}
};return map[language]?.[key]||map.en[key]||map.bn[key]}
const voiceRomanMap={
 bn:{ind:{'অ':'O','আ':'A','ই':'I','ঈ':'I','উ':'U','ঊ':'U','ঋ':'Ri','এ':'E','ঐ':'Oi','ও':'O','ঔ':'Ou'},mat:{'া':'a','ি':'i','ী':'i','ু':'u','ূ':'u','ৃ':'ri','ে':'e','ৈ':'oi','ো':'o','ৌ':'ou'},con:{'ক':'k','খ':'kh','গ':'g','ঘ':'gh','ঙ':'ng','চ':'ch','ছ':'chh','জ':'j','ঝ':'jh','ঞ':'ny','ট':'t','ঠ':'th','ড':'d','ঢ':'dh','ণ':'n','ত':'t','থ':'th','দ':'d','ধ':'dh','ন':'n','প':'p','ফ':'ph','ব':'b','ভ':'bh','ম':'m','য':'j','র':'r','ল':'l','শ':'sh','ষ':'sh','স':'s','হ':'h','ড়':'r','ঢ়':'rh','য়':'y'},nasal:{'ং':'ng','ঃ':'h','ঁ':'n'}},
 hi:{ind:{'अ':'a','आ':'Aa','इ':'i','ई':'ee','उ':'u','ऊ':'oo','ऋ':'ri','ए':'e','ऐ':'ai','ओ':'o','औ':'au'},mat:{'ा':'aa','ि':'i','ी':'ee','ु':'u','ू':'oo','ृ':'ri','े':'e','ै':'ai','ो':'o','ौ':'au'},con:{'क':'k','ख':'kh','ग':'g','घ':'gh','ङ':'ng','च':'ch','छ':'chh','ज':'j','झ':'jh','ञ':'ny','ट':'t','ठ':'th','ड':'d','ढ':'dh','ण':'n','त':'t','थ':'th','द':'d','ध':'dh','न':'n','प':'p','फ':'ph','ब':'b','भ':'bh','म':'m','य':'y','र':'r','ल':'l','व':'v','श':'sh','ष':'sh','स':'s','ह':'h'},nasal:{'ं':'n','ँ':'n','ः':'h'}}
};
function romanizeVoiceTranscript(value){
 const script=language==='hi'?'hi':'bn',m=voiceRomanMap[script],c=Array.from(value),out=[];
 for(let i=0;i<c.length;i++){
  const ch=c[i],next=c[i+1],con=m.con[ch];
  if(con){
   let part=con;
   if(next&&m.mat[next]!==undefined){part+=m.mat[next];i++}
   else if(next==='्'||next==='্'){i++}
   else if(next&&m.con[next])part+=(script==='bn'?'o':'a');
   out.push(part);
  }else if(m.ind[ch]!==undefined)out.push(m.ind[ch]);
  else if(m.nasal[ch]!==undefined)out.push(m.nasal[ch]);
  else if(ch==='़'){}
  else out.push(ch);
 }
 return out.join('').replace(/\s+/g,' ').trim().split(' ').map(w=>w?w[0].toUpperCase()+w.slice(1):'').join(' ');
}
function sendVoiceTranscript(){
 voiceStopRequested=false;if(voiceRestartTimer){clearTimeout(voiceRestartTimer);voiceRestartTimer=null}
 const heard=voiceTranscript.trim();voiceButton.classList.remove('recording');voiceButton.setAttribute('aria-label',voiceText('label'));
 if(!heard){if(!voiceError)toast(voiceText('empty'));return}
 sendChatText(['bn','hi'].includes(language)?romanizeVoiceTranscript(heard):heard);
}
function finishVoiceCapture(){
 if(!voiceRecording)return;
 voiceRecording=false;voiceStopRequested=true;voiceButton.classList.remove('recording');voiceButton.setAttribute('aria-label',voiceText('sending'));
 if(voiceRestartTimer){clearTimeout(voiceRestartTimer);voiceRestartTimer=null;sendVoiceTranscript();return}
 try{voiceRecognition?.stop()}catch(e){sendVoiceTranscript()}
}
function startVoiceCapture(){
 if(busy||!active||voiceRecording)return;
 if(!SpeechRecognition){toast(voiceText('unsupported'));return}
 voiceRecording=true;voiceStopRequested=false;voiceTranscript='';voiceError=false;voiceButton.classList.add('recording');voiceButton.setAttribute('aria-label',voiceText('listening'));
 const begin=()=>{
  if(!voiceRecording)return;
  voiceRecognition=new SpeechRecognition();voiceRecognition.lang=({bn:'bn-BD',hi:'hi-IN',en:'en-IN',ta:'ta-IN',te:'te-IN',mr:'mr-IN',gu:'gu-IN',kn:'kn-IN',ml:'ml-IN',pa:'pa-IN',ur:'ur-IN',or:'or-IN',as:'as-IN'})[language]||'en-IN';voiceRecognition.continuous=true;voiceRecognition.interimResults=true;
  voiceRecognition.onresult=event=>{for(let n=event.resultIndex;n<event.results.length;n++){const phrase=event.results[n][0]?.transcript?.trim();if(phrase&&event.results[n].isFinal)voiceTranscript+=(voiceTranscript?' ':'')+phrase}};
  voiceRecognition.onerror=event=>{if(event.error==='aborted'&&voiceStopRequested)return;voiceError=true;voiceRecording=false;voiceStopRequested=false;if(voiceRestartTimer){clearTimeout(voiceRestartTimer);voiceRestartTimer=null}voiceButton.classList.remove('recording');voiceButton.setAttribute('aria-label',voiceText('label'));toast(event.error==='not-allowed'||event.error==='service-not-allowed'?voiceText('permission'):voiceText('empty'))};
  voiceRecognition.onend=()=>{if(voiceRecording&&!voiceError){voiceRestartTimer=setTimeout(()=>{voiceRestartTimer=null;if(voiceRecording)begin()},180);return}if(voiceStopRequested)sendVoiceTranscript()};
  try{voiceRecognition.start()}catch(err){voiceRecording=false;voiceError=true;voiceStopRequested=false;if(voiceRestartTimer){clearTimeout(voiceRestartTimer);voiceRestartTimer=null}voiceButton.classList.remove('recording');voiceButton.setAttribute('aria-label',voiceText('label'));toast(voiceText('permission'))}
 };
 begin();
}
if(voiceButton){
 voiceButton.addEventListener('contextmenu',e=>e.preventDefault());
 voiceButton.addEventListener('click',e=>{e.preventDefault();if(voiceRecording)finishVoiceCapture();else startVoiceCapture()});
}
$('#clear').onclick=async()=>{if(!active||!confirm(tr('clear')))return;try{await api('/api/history/'+encodeURIComponent(uid)+'/'+active.id,{method:'DELETE'});$('#messages').innerHTML='';bubble('assistant',tr('cleared'))}catch(e){toast(e.message)}};
function syncAppViewport(){
 const vv=window.visualViewport;
 const h=vv?vv.height:window.innerHeight;
 document.documentElement.style.setProperty('--app-height',Math.round(h)+'px');
 document.documentElement.style.setProperty('--viewport-offset',Math.round(vv?.offsetTop||0)+'px');
}
syncAppViewport();
window.addEventListener('resize',syncAppViewport,{passive:true});
if(window.visualViewport)window.visualViewport.addEventListener('resize',syncAppViewport,{passive:true});
const composerInput=$('#messageInput');
composerInput.addEventListener('focus',()=>{document.body.classList.add('chat-keyboard-open');setTimeout(()=>{syncAppViewport();if($('#messages'))$('#messages').scrollTop=$('#messages').scrollHeight;},180)});
composerInput.addEventListener('blur',()=>{document.body.classList.remove('chat-keyboard-open');setTimeout(syncAppViewport,180)});
if(navigator.virtualKeyboard){try{navigator.virtualKeyboard.overlaysContent=false}catch(e){}}
bindWallpaperLongPress();bootAuth();
let mayaUpdateRegistration=null,mayaUpdateReloading=false,mayaUpdateBusy=false,mayaUpdateAvailable=false;
const MAYA_UPDATE_COOLDOWN_KEY='maya_update_hidden_until';
const MAYA_UPDATE_COOLDOWN=60*60*1000;
const updateWords={
 bn:{label:'অ্যাপ আপডেট',prepare:'আপডেটের ফাইল প্রস্তুত হচ্ছে…',apply:'নতুন সংস্করণ ইনস্টল হচ্ছে…',processing:'প্রসেসিং হচ্ছে…',done:'আপডেট সম্পূর্ণ হয়েছে!',none:'নতুন আপডেট নেই।',error:'আপডেট করা যায়নি। আবার চেষ্টা করুন।',retry:'আবার চেষ্টা করুন'},
 hi:{label:'ऐप अपडेट',prepare:'अपडेट फ़ाइलें तैयार हो रही हैं…',apply:'नया वर्ज़न इंस्टॉल हो रहा है…',processing:'प्रोसेसिंग हो रही है…',done:'अपडेट पूरा हुआ!',none:'कोई नया अपडेट नहीं है।',error:'अपडेट नहीं हो पाया। फिर कोशिश करें।',retry:'फिर कोशिश करें'},
 en:{label:'App Update',prepare:'Preparing update files…',apply:'Installing the new version…',processing:'Processing…',done:'Update complete!',none:'No new update is available.',error:'Update failed. Please try again.',retry:'Try again'}
};
const updateText=k=>(updateWords[language]||updateWords.en)[k]||updateWords.en[k];
function mayaUpdateCooldownActive(){return Date.now()<Number(localStorage.getItem(MAYA_UPDATE_COOLDOWN_KEY)||0)}
function syncMayaUpdateLine(){
 const line=$('#mayaHomeUpdateLine');
 if(!line)return;
 const homeVisible=$('#homeView')&&!$('#homeView').classList.contains('hidden');
 line.classList.toggle('hidden',!((mayaUpdateAvailable||mayaUpdateBusy)&&homeVisible));
}
function setMayaUpdateAvailable(force=false){
 if(!force&&mayaUpdateCooldownActive())return;
 mayaUpdateAvailable=true;
 syncMayaUpdateLine();
}
function watchMayaServiceWorker(reg){
 mayaUpdateRegistration=reg;
 if(reg.waiting&&navigator.serviceWorker.controller)setMayaUpdateAvailable(true);
 reg.addEventListener('updatefound',()=>{
  const worker=reg.installing;
  if(!worker)return;
  worker.addEventListener('statechange',()=>{
   if(worker.state==='installed'&&navigator.serviceWorker.controller)setMayaUpdateAvailable(true);
  });
 });
}
function restoreMayaUpdateButton(line){
 const fresh=document.createElement('button');
 fresh.id='mayaAppUpdate';fresh.type='button';
 fresh.innerHTML='<span class="update-mini-icon">↻</span><span id="mayaAppUpdateLabel"></span><span class="update-mini-arrow">›</span>';
 fresh.querySelector('#mayaAppUpdateLabel').textContent=updateText('label');
 line.replaceChildren(fresh);
 fresh.addEventListener('click',showMayaUpdate);
}
function showMayaUpdate(){
 if(mayaUpdateBusy||!mayaUpdateRegistration)return;
 mayaUpdateBusy=true;mayaUpdateAvailable=false;syncMayaUpdateLine();
 const line=$('#mayaHomeUpdateLine');
 const button=$('#mayaAppUpdate');
 if(!line||!button){mayaUpdateBusy=false;return}
 const progress=document.createElement('div');
 progress.className='maya-inline-update-progress';
 progress.innerHTML='<div class="maya-inline-update-track"><div class="maya-inline-update-fill"></div></div><span class="maya-inline-update-percent">0%</span><span class="maya-inline-update-status"></span>';
 button.replaceWith(progress);
 const fill=progress.querySelector('.maya-inline-update-fill');
 const percent=progress.querySelector('.maya-inline-update-percent');
 const status=progress.querySelector('.maya-inline-update-status');
 let value=0,activated=false,workerFound=false;
 status.textContent=updateText('prepare');
 const timer=setInterval(()=>{if(value<90){value=Math.min(90,value+(value<35?3:1));fill.style.width=value+'%';percent.textContent=value+'%';status.textContent=value<35?updateText('prepare'):updateText('apply')}},150);
 const finish=()=>{
  if(activated)return;activated=true;clearInterval(timer);
  fill.style.width='100%';percent.textContent='100%';status.textContent=updateText('processing');
  localStorage.setItem(MAYA_UPDATE_COOLDOWN_KEY,String(Date.now()+MAYA_UPDATE_COOLDOWN));
  setTimeout(()=>{
   status.textContent=updateText('done');
   setTimeout(()=>location.reload(),1100);
  },500);
 };
 navigator.serviceWorker.addEventListener('controllerchange',finish,{once:true});
 (async()=>{
  try{
   await mayaUpdateRegistration.update();
   let waiting=mayaUpdateRegistration.waiting;
   if(waiting){workerFound=true;waiting.postMessage({type:'MAYA_SKIP_WAITING'});return}
   let installing=mayaUpdateRegistration.installing;
   if(installing){
    workerFound=true;
    installing.addEventListener('statechange',()=>{
     if(installing.state==='installed'&&navigator.serviceWorker.controller)installing.postMessage({type:'MAYA_SKIP_WAITING'});
     else if(installing.state==='activated')finish();
    });
    return;
   }
   clearInterval(timer);
   status.textContent=updateText('none');percent.textContent='';
   setTimeout(()=>{
    progress.remove();mayaUpdateBusy=false;
    localStorage.setItem(MAYA_UPDATE_COOLDOWN_KEY,String(Date.now()+MAYA_UPDATE_COOLDOWN));
    syncMayaUpdateLine();
   },1800);
  }catch(err){
   clearInterval(timer);status.textContent=updateText('error');percent.textContent='';
   const retry=document.createElement('button');retry.className='update-retry';retry.textContent=updateText('retry');
   retry.onclick=()=>{progress.remove();restoreMayaUpdateButton(line);mayaUpdateBusy=false;mayaUpdateAvailable=true;syncMayaUpdateLine()};
   progress.appendChild(retry);
  }
 })();
}
const mayaIsStandalone=window.matchMedia('(display-mode: standalone)').matches||window.navigator.standalone===true;
if(mayaIsStandalone&&'serviceWorker'in navigator){
 navigator.serviceWorker.addEventListener('controllerchange',()=>{if(mayaUpdateReloading)return;mayaUpdateReloading=true;if(mayaUpdateBusy)return;location.reload()});
 navigator.serviceWorker.register('/static/sw.js').then(reg=>{
  watchMayaServiceWorker(reg);
  if(!mayaUpdateCooldownActive())setMayaUpdateAvailable(true);
  reg.update().catch(()=>{});
  setInterval(()=>{
   reg.update().catch(()=>{});
   if(!mayaUpdateCooldownActive())setMayaUpdateAvailable(true);
  },60*60*1000);
 }).catch(()=>{});
}
$('#mayaAppUpdate')?.addEventListener('click',showMayaUpdate);

$('#deleteAccount').onclick=async()=>{if(!confirm(language==='bn'?'সব চ্যাট, নাম ও সংরক্ষিত তথ্য স্থায়ীভাবে মুছে ফেলবে?':language==='hi'?'क्या आप सभी चैट, नाम और सहेजी गई जानकारी हमेशा के लिए मिटाना चाहते हैं?':'Permanently delete all chats, name and saved data?'))return;try{await api('/api/account/'+encodeURIComponent(uid),{method:'DELETE'});localStorage.removeItem('maya_name');localStorage.removeItem('maya_uid');toast(language==='bn'?'তথ্য মুছে ফেলা হয়েছে':language==='hi'?'जानकारी मिटा दी गई':'Data deleted');setTimeout(()=>location.reload(),700)}catch(e){toast(e.message)}};


function showAvatarChoices(){const box=$('#userAvatarChoices');if(!box)return;box.replaceChildren();USER_AVATARS.forEach(emoji=>{const btn=document.createElement('button');btn.type='button';btn.className='user-avatar-choice';btn.textContent=emoji;btn.setAttribute('aria-label','Choose '+emoji);btn.onclick=()=>{localStorage.setItem(avatarStorageKey(),emoji);renderUserAvatar();box.classList.add('hidden');toast(language==='bn'?'অ্যাভাটার বদলানো হয়েছে':language==='hi'?'अवतार बदल दिया गया':'Avatar updated')};box.appendChild(btn)});box.classList.remove('hidden')}
function openUserProfile(){$('#userProfileModal').classList.remove('hidden');$('#userAvatarChoices').classList.add('hidden')}
$('#profileMenuToggle').onclick=openUserProfile;
$('#userAvatarEdit').onclick=showAvatarChoices;
$('#userProfileNameEdit').onclick=async()=>{
 const next=window.prompt(liveT('namePrompt'),displayName||'');if(next===null)return;
 const clean=next.trim();if(!clean){toast(liveT('nameRequired'));return}
 try{const data=await api('/api/profile/'+encodeURIComponent(uid),{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:clean})});
  displayName=data.name;localStorage.maya_name=displayName;$('#userProfileName').textContent=displayName;
  if(liveOtherUser&&liveOtherUser.id===uid)$('#liveChatName').textContent=displayName;
  toast(liveT('nameSaved'));if(!$('#liveUsersModal').classList.contains('hidden'))refreshLiveUsers();
 }catch(err){toast(err.message||liveT('nameRequired'))}
};
$('#userProfileClose').onclick=()=>$('#userProfileModal').classList.add('hidden');
$('#userProfileModal').addEventListener('click',e=>{if(e.target.id==='userProfileModal')e.currentTarget.classList.add('hidden')});
document.addEventListener('keydown',e=>{if(e.key==='Escape')$('#userProfileModal')?.classList.add('hidden')});
async function loadAnnouncement(){try{const data=await api('/api/announcement');const box=$('#announcement');if(data.message){box.textContent=data.message;box.classList.remove('hidden')}else box.classList.add('hidden')}catch(e){}}
loadAnnouncement();setInterval(loadAnnouncement,60000);



// Per-character wallpaper selection, stored locally on this device.
const wallpaperNames=['Rose Garden','Midnight Purple','Starlight','Sakura','Ocean Dream','Mint Glow'];
let wallpaperTimer=null,wallpaperOpened=false;
function wallpaperKey(){return 'maya_wallpaper_'+(active?active.id:'none')}
function applyWallpaper(){
 const id=active?active.id:'none', chosen=localStorage.getItem('maya_wallpaper_'+id)||'0';
 const box=$('#messages'); if(box){box.dataset.wallpaper=chosen;box.classList.add('wallpaper-surface')}
}
function openWallpaperPicker(){
 if(!active)return;
 const modal=$('#wallpaperPicker');if(!modal)return;
 modal.classList.remove('hidden');
 const chosen=localStorage.getItem(wallpaperKey())||'0';
 modal.querySelectorAll('[data-wallpaper]').forEach(b=>b.classList.toggle('selected',b.dataset.wallpaper===chosen));
}
function closeWallpaperPicker(){$('#wallpaperPicker')?.classList.add('hidden')}
function chooseWallpaper(id){
 if(!active)return;
 localStorage.setItem(wallpaperKey(),String(id));applyWallpaper();closeWallpaperPicker();
 toast(language==='bn'?'চ্যাটের ওয়ালপেপার বদলে গেছে':language==='hi'?'चैट वॉलपेपर बदल गया':'Chat wallpaper updated');
}
function bindWallpaperLongPress(){
 const target=$('#messages');if(!target)return;
 const start=()=>{wallpaperOpened=false;clearTimeout(wallpaperTimer);wallpaperTimer=setTimeout(()=>{wallpaperOpened=true;openWallpaperPicker();},550)};
 const stop=()=>clearTimeout(wallpaperTimer);
 target.addEventListener('touchstart',start,{passive:true});
 ['touchend','touchmove','touchcancel'].forEach(ev=>target.addEventListener(ev,stop,{passive:true}));
 target.addEventListener('contextmenu',e=>{e.preventDefault();openWallpaperPicker()});
 target.addEventListener('pointerdown',e=>{if(e.pointerType==='mouse')start()});
 ['pointerup','pointerleave','pointercancel'].forEach(ev=>target.addEventListener(ev,stop));
}
document.addEventListener('click',e=>{
 const b=e.target.closest('[data-wallpaper]');if(b){chooseWallpaper(b.dataset.wallpaper);return}
 if(e.target.closest('[data-wallpaper-close]'))closeWallpaperPicker();
});

function renderInstallGate(){
 const copy={
 bn:['একটি ছোট্ট জগৎ, অনেকটা ভালোবাসা।',"ইনস্টল বাটনে ক্লিক করুন। ইনস্টল সম্পূর্ণ হলে হোম পেজে ফিরে MAYABANDHAN অ্যাপ খুলে ব্যবহার করুন।",'অ্যাপ ইনস্টল করুন','Chrome-এর ⋮ মেনু থেকে “অ্যাপ ইনস্টল করুন” বা “হোম স্ক্রিনে যোগ করুন” বেছে নিন।','অ্যাপ সম্পর্কে','MAYABANDHAN হলো নিজের ভাষায় মনের কথা বলার AI কথোপকথনের জগৎ। চরিত্রগুলোর সঙ্গে বাংলা, হিন্দি ও ইংরেজিতে কথা বলা যাবে। অন্যান্য ভাষা শিগগিরই আসছে। চরিত্রগুলো ভার্চুয়াল AI, বাস্তব মানুষ নয়।'],
 hi:['एक छोटी-सी दुनिया, ढेर सारा अपनापन।',"इंस्टॉल बटन पर क्लिक करें। इंस्टॉल पूरा होने के बाद होम पेज पर लौटें और MAYABANDHAN ऐप खोलकर इस्तेमाल करें।",'ऐप इंस्टॉल करें','Chrome के ⋮ मेनू से “Install app” या “Add to Home screen” चुनें।','ऐप के बारे में','MAYABANDHAN AI बातचीत की दुनिया है। किरदारों से अभी বাংলা, हिन्दी और English में बात कर सकते हैं। अन्य भाषाएँ जल्द आ रही हैं। किरदार वर्चुअल AI हैं, असली लोग नहीं।'],
 en:['A little world. A lot of heart.',"Click the Install button. Once installation is complete, return to your home screen, open the MAYABANDHAN app, and start using it.",'Install the app','If the install prompt does not appear, open Chrome menu (⋮) and choose “Install app” or “Add to Home screen”.','About the app','MAYABANDHAN is an AI-powered conversation space. Character conversations are currently available in Bengali, Hindi and English. More languages are coming soon. The characters are virtual AI, not real people.'],
 ta:['ஒரு சிறிய உலகம், நிறைய அன்பு.',"நிறுவு பொத்தானைக் கிளிக் செய்யவும். நிறுவல் முடிந்ததும் முகப்புத் திரைக்குத் திரும்பி MAYABANDHAN செயலியைத் திறந்து பயன்படுத்தவும்.",'செயலியை நிறுவவும்','நிறுவல் அறிவிப்பு வராவிட்டால் Chrome மெனுவில் (⋮) “Install app” என்பதைத் தேர்ந்தெடுக்கவும்.','செயலியைப் பற்றி','MAYABANDHAN ஒரு AI உரையாடல் உலகம். கதாபாத்திரங்களுடன் தற்போது பெங்காலி, இந்தி மற்றும் ஆங்கிலத்தில் பேசலாம். பிற மொழிகள் விரைவில் வருகின்றன.'],
 te:['ఒక చిన్న ప్రపంచం, ఎంతో ప్రేమ.',"ఇన్‌స్టాల్ బటన్‌పై క్లిక్ చేయండి. ఇన్‌స్టాలేషన్ పూర్తయ్యాక హోమ్ స్క్రీన్‌కు తిరిగి వెళ్లి MAYABANDHAN యాప్‌ను తెరిచి ఉపయోగించండి.",'యాప్‌ను ఇన్‌స్టాల్ చేయండి','ఇన్‌స్టాల్ ఎంపిక కనిపించకపోతే Chrome మెనూ (⋮)లో “Install app” ఎంచుకోండి.','యాప్ గురించి','MAYABANDHAN ఒక AI సంభాషణల ప్రపంచం. పాత్రలతో ప్రస్తుతం బెంగాలీ, హిందీ, ఇంగ్లీష్‌లో మాట్లాడవచ్చు. ఇతర భాషలు త్వరలో వస్తాయి.'],
 mr:['एक छोटंसं जग, भरपूर प्रेम.',"इंस्टॉल बटणावर क्लिक करा. इंस्टॉल पूर्ण झाल्यावर होम स्क्रीनवर परत जा आणि MAYABANDHAN ॲप उघडून वापरा.",'ॲप इंस्टॉल करा','इंस्टॉल पर्याय दिसत नसल्यास Chrome मेनू (⋮) मधून “Install app” निवडा.','ॲपबद्दल','MAYABANDHAN हे AI संवादाचे जग आहे. पात्रांशी सध्या बंगाली, हिंदी आणि इंग्रजीमध्ये बोलता येते. इतर भाषा लवकरच येतील.'],
 gu:['એક નાનકડી દુનિયા, ઘણો પ્રેમ.',"ઇન્સ્ટોલ બટન પર ક્લિક કરો. ઇન્સ્ટોલ પૂર્ણ થયા પછી હોમ સ્ક્રીન પર પાછા જઈ MAYABANDHAN ઍપ ખોલીને ઉપયોગ કરો.",'ઍપ ઇન્સ્ટોલ કરો','ઇન્સ્ટોલ વિકલ્પ ન દેખાય તો Chrome મેનૂ (⋮) માંથી “Install app” પસંદ કરો.','ઍપ વિશે','MAYABANDHAN એ AI વાતચીતની દુનિયા છે. પાત્રો સાથે હાલમાં બંગાળી, હિન્દી અને અંગ્રેજીમાં વાત કરી શકાય છે. બીજી ભાષાઓ ટૂંક સમયમાં આવશે.'],
 kn:['ಒಂದು ಪುಟ್ಟ ಜಗತ್ತು, ಅಪಾರ ಪ್ರೀತಿ.',"ಸ್ಥಾಪಿಸು ಬಟನ್ ಕ್ಲಿಕ್ ಮಾಡಿ. ಸ್ಥಾಪನೆ ಪೂರ್ಣವಾದ ನಂತರ ಹೋಮ್ ಸ್ಕ್ರೀನ್‌ಗೆ ಹಿಂತಿರುಗಿ MAYABANDHAN ಆ್ಯಪ್ ತೆರೆಯಿರಿ ಮತ್ತು ಬಳಸಿ.",'ಆ್ಯಪ್ ಸ್ಥಾಪಿಸಿ','ಸ್ಥಾಪನೆ ಆಯ್ಕೆ ಕಾಣದಿದ್ದರೆ Chrome ಮೆನು (⋮)ಯಲ್ಲಿ “Install app” ಆಯ್ಕೆಮಾಡಿ.','ಆ್ಯಪ್ ಕುರಿತು','MAYABANDHAN ಒಂದು AI ಸಂಭಾಷಣೆಯ ಜಗತ್ತು. ಪಾತ್ರಗಳೊಂದಿಗೆ ಈಗ ಬಂಗಾಳಿ, ಹಿಂದಿ ಮತ್ತು ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ ಮಾತನಾಡಬಹುದು. ಇತರ ಭಾಷೆಗಳು ಶೀಘ್ರದಲ್ಲೇ ಬರಲಿವೆ.'],
 ml:['ഒരു ചെറിയ ലോകം, ഒരുപാട് സ്നേഹം.',"ഇൻസ്റ്റാൾ ബട്ടൺ ക്ലിക്ക് ചെയ്യുക. ഇൻസ്റ്റാളേഷൻ പൂർത്തിയായാൽ ഹോം സ്ക്രീനിലേക്ക് മടങ്ങി MAYABANDHAN ആപ്പ് തുറന്ന് ഉപയോഗിക്കുക.",'ആപ്പ് ഇൻസ്റ്റാൾ ചെയ്യുക','ഇൻസ്റ്റാൾ ഓപ്ഷൻ കാണുന്നില്ലെങ്കിൽ Chrome മെനുവിൽ (⋮) “Install app” തിരഞ്ഞെടുക്കുക.','ആപ്പിനെക്കുറിച്ച്','MAYABANDHAN ഒരു AI സംഭാഷണ ലോകമാണ്. കഥാപാത്രങ്ങളോട് ഇപ്പോൾ ബംഗാളി, ഹിന്ദി, ഇംഗ്ലീഷ് ഭാഷകളിൽ സംസാരിക്കാം. മറ്റ് ഭാഷകൾ ഉടൻ വരും.'],
 pa:['ਇੱਕ ਨਿੱਕੀ ਜਿਹੀ ਦੁਨੀਆ, ਬਹੁਤ ਸਾਰਾ ਪਿਆਰ।',"ਇੰਸਟਾਲ ਬਟਨ 'ਤੇ ਕਲਿੱਕ ਕਰੋ। ਇੰਸਟਾਲ ਪੂਰਾ ਹੋਣ ਤੋਂ ਬਾਅਦ ਹੋਮ ਸਕ੍ਰੀਨ 'ਤੇ ਵਾਪਸ ਜਾਓ ਅਤੇ MAYABANDHAN ਐਪ ਖੋਲ੍ਹ ਕੇ ਵਰਤੋ।",'ਐਪ ਇੰਸਟਾਲ ਕਰੋ','ਇੰਸਟਾਲ ਵਿਕਲਪ ਨਾ ਦਿਸੇ ਤਾਂ Chrome ਮੀਨੂ (⋮) ਵਿੱਚੋਂ “Install app” ਚੁਣੋ।','ਐਪ ਬਾਰੇ','MAYABANDHAN AI ਗੱਲਬਾਤ ਦੀ ਦੁਨੀਆ ਹੈ। ਕਿਰਦਾਰਾਂ ਨਾਲ ਇਸ ਵੇਲੇ ਬੰਗਾਲੀ, ਹਿੰਦੀ ਅਤੇ ਅੰਗਰੇਜ਼ੀ ਵਿੱਚ ਗੱਲ ਕਰ ਸਕਦੇ ਹੋ। ਹੋਰ ਭਾਸ਼ਾਵਾਂ ਜਲਦੀ ਆ ਰਹੀਆਂ ਹਨ।'],
 ur:['ایک چھوٹی سی دنیا، بے شمار محبت۔',"انسٹال بٹن پر کلک کریں۔ انسٹال مکمل ہونے کے بعد ہوم اسکرین پر واپس جائیں، MAYABANDHAN ایپ کھولیں اور استعمال کریں۔",'ایپ انسٹال کریں','انسٹال کا اختیار نہ آئے تو Chrome مینو (⋮) سے “Install app” منتخب کریں۔','ایپ کے بارے میں','MAYABANDHAN ایک AI گفتگو کی دنیا ہے۔ کرداروں سے فی الحال بنگالی، ہندی اور انگریزی میں بات کی جا سکتی ہے۔ دوسری زبانیں جلد آرہی ہیں۔'],
 or:['ଏକ ଛୋଟ ଦୁନିଆ, ଅନେକ ଭଲପାଇବା।',"ଇନଷ୍ଟଲ୍‌ ବଟନ୍‌ରେ କ୍ଲିକ୍‌ କରନ୍ତୁ। ଇନଷ୍ଟଲ୍‌ ସରିବା ପରେ ହୋମ୍‌ ସ୍କ୍ରିନ୍‌କୁ ଫେରି MAYABANDHAN ଆପ୍‌ ଖୋଲି ବ୍ୟବହାର କରନ୍ତୁ।",'ଆପ୍‌ ଇନଷ୍ଟଲ୍‌ କରନ୍ତୁ','ଇନଷ୍ଟଲ୍‌ ବିକଳ୍ପ ନ ଆସିଲେ Chrome ମେନୁ (⋮) ରୁ “Install app” ବାଛନ୍ତୁ।','ଆପ୍‌ ବିଷୟରେ','MAYABANDHAN ହେଉଛି AI କଥାବାର୍ତ୍ତାର ଏକ ଦୁନିଆ। ଚରିତ୍ରମାନଙ୍କ ସହ ବର୍ତ୍ତମାନ ବଙ୍ଗଳା, ହିନ୍ଦୀ ଓ ଇଂରାଜୀରେ କଥା ହୋଇପାରିବ। ଅନ୍ୟ ଭାଷା ଶୀଘ୍ର ଆସୁଛି।'],
 as:['এখন সৰু পৃথিৱী, বহুত মৰম।',"ইনষ্টল বুটামত ক্লিক কৰক। ইনষ্টল সম্পূৰ্ণ হ’লে হোম স্ক্ৰীনলৈ উভতি গৈ MAYABANDHAN এপ খুলি ব্যৱহাৰ কৰক।",'এপ ইনষ্টল কৰক','ইনষ্টল বিকল্প নেদেখিলে Chrome মেনু (⋮)ৰ পৰা “Install app” বাছনি কৰক।','এপৰ বিষয়ে','MAYABANDHAN হৈছে AI কথোপকথনৰ এখন পৃথিৱী। চৰিত্ৰৰ সৈতে বৰ্তমান বাংলা, হিন্দী আৰু ইংৰাজীত কথা পাতিব পাৰি। আন ভাষা সোনকালে আহিব।']
 };
 const c=copy[language]||copy.bn;
 const languageLabels={bn:'ভাষা বেছে নিন',hi:'भाषा चुनें',en:'Choose language',ta:'மொழியைத் தேர்ந்தெடுக்கவும்',te:'భాషను ఎంచుకోండి',mr:'भाषा निवडा',gu:'ભાષા પસંદ કરો',kn:'ಭಾಷೆಯನ್ನು ಆಯ್ಕೆಮಾಡಿ',ml:'ഭാഷ തിരഞ്ഞെടുക്കുക',pa:'ਭਾਸ਼ਾ ਚੁਣੋ',ur:'زبان منتخب کریں',or:'ଭାଷା ବାଛନ୍ତୁ',as:'ভাষা বাছনি কৰক'};
 const aboutOptions={"bn":[["মনের কাছের মানুষ","MAYABANDHAN—এমন এক আপন ঠিকানা, যেখানে মনের কথা বলা যায় মন খুলে। গল্প, হাসি, অভিমান, ভালো লাগা আর বন্ধুত্বের নানা রঙে কাটুক আপনার সময়।"],["অনুভূতির বন্ধন","কিছু কথা থাকে, যা সবাইকে বলা যায় না। কিছু অনুভূতি বোঝার জন্য দরকার আপন পরিবেশ। এখানে গল্প, ভালোবাসা, বন্ধুত্ব আর মনের কথা ভাগ করে নিন।"],["নিজের মতো একটা জগৎ","হাসি, গল্প, ভালো লাগা, মিষ্টি অভিমান আর ভালোবাসা—জীবনের সুন্দর মুহূর্তগুলো উপভোগ করুন নিজের মতো করে।"],["একটু অন্যরকম অনুভূতি","ব্যস্ত দিনের মাঝে একটু আনন্দ, একটু গল্প, একটু ভালো লাগা। নতুন অভিজ্ঞতা আর সুন্দর মুহূর্তের জন্য ঘুরে দেখুন MAYABANDHAN।"],["যেখানে মনের কথা আপন","মনের ভেতর জমে থাকা গল্প, স্বপ্ন আর না-বলা কথাগুলোকে দিন একটু জায়গা। নিজের মতো সময় কাটান, অনুভূতি ভাগ করে নিন।"],["গল্পের শুরু হোক আজ","নতুন গল্প, নতুন পরিচয়, মজার আড্ডা আর মনে রাখার মতো মুহূর্ত—প্রতিদিনের একঘেয়েমি ভেঙে শুরু হোক আনন্দের সময়।"],["হাসি আর আড্ডার ঠিকানা","মন ভালো করা কথা, হালকা মজা, মিষ্টি খুনসুটি আর প্রাণখোলা আড্ডায় ভরে উঠুক আপনার অবসর।"],["সম্পর্কের নানা রং","বন্ধুত্ব, বিশ্বাস, যত্ন, ভালোবাসা আর অভিমানের গল্প—সম্পর্কের প্রতিটি অনুভূতিকে নতুনভাবে উপভোগ করুন।"],["আপনার সময়, আপনার মতো","কখনো গল্প করতে ইচ্ছে হলে, কখনো মন হালকা করতে, আবার কখনো শুধু একটু হাসতে—সময় কাটান নিজের পছন্দমতো।"],["প্রতিদিনের ছোট্ট আনন্দ","দিনের শেষে নিজের জন্য রাখুন কিছু সুন্দর মুহূর্ত। গল্প করুন, হাসুন, মনের কথা বলুন—MAYABANDHAN থাকুক আপনার পাশে।"]],"hi":[["दिल के करीब","MAYABANDHAN एक ऐसा अपना-सा ठिकाना है जहाँ दिल की बातें खुलकर कही जा सकती हैं। कहानियों, हँसी, दोस्ती और प्यारे पलों के साथ अपना समय बिताएँ।"],["भावनाओं का रिश्ता","कुछ बातें हर किसी से नहीं कही जातीं। अपनापन भरे माहौल में अपनी कहानियाँ, भावनाएँ, दोस्ती और मन की बातें साझा करें।"],["अपनी पसंद की दुनिया","हँसी, कहानियाँ, अपनापन और प्यार—ज़िंदगी के खूबसूरत पलों का आनंद अपने अंदाज़ में लें।"],["कुछ अलग एहसास","व्यस्त दिन के बीच थोड़ी खुशी, कुछ बातें और अच्छा समय। MAYABANDHAN पर नए अनुभवों का आनंद लें।"],["जहाँ दिल की बात सुनी जाए","मन में छिपी कहानियों, सपनों और अनकही बातों को जगह दें। अपने अंदाज़ में समय बिताएँ और भावनाएँ साझा करें।"],["आज से नई कहानी","नई कहानियाँ, मज़ेदार बातें और यादगार पल—रोज़मर्रा की एकरसता से थोड़ा विराम लें।"],["हँसी और बातचीत","मन खुश करने वाली बातें, हल्की मस्ती और खुलकर गपशप—आपका खाली समय बने और भी प्यारा।"],["रिश्तों के कई रंग","दोस्ती, भरोसा, परवाह, प्यार और रूठने-मनाने की कहानियों को नए अंदाज़ में महसूस करें।"],["आपका समय, आपका अंदाज़","कभी बात करने का मन हो, कभी मन हल्का करना हो या बस मुस्कुराना हो—समय बिताएँ अपनी पसंद से।"],["हर दिन की छोटी खुशी","दिन के अंत में अपने लिए कुछ अच्छे पल रखें। बातें करें, हँसें और दिल की बात कहें।"]],"en":[["Close to the heart","MAYABANDHAN is a warm place to speak freely. Spend time with stories, laughter, friendship, little joys and all the colours of everyday feelings."],["A bond of feelings","Some thoughts are hard to share with everyone. Find a welcoming space for stories, friendship, affection and the things on your mind."],["A world of your own","Laughter, stories, sweet moments and affection—enjoy life's little moments in your own way."],["A different kind of feeling","A little joy, a good story and a pleasant break from a busy day. Explore new experiences with MAYABANDHAN."],["A place for your thoughts","Give your stories, dreams and unspoken thoughts a little space. Take your time and share what is on your mind."],["Let a new story begin","Fresh stories, fun conversations and memorable moments—take a cheerful break from the everyday routine."],["A home for smiles and chats","Enjoy light-hearted talks, playful moments and cheerful conversations that brighten your free time."],["Many colours of connection","Explore stories of friendship, trust, care, affection and the little ups and downs that make relationships special."],["Your time, your way","Whether you feel like talking, clearing your mind or simply smiling, spend a little time just the way you like."],["A little joy every day","Save a few lovely moments for yourself. Share a story, have a laugh and say what is on your mind."]],"ta":[["மனதிற்கு நெருக்கமான இடம்","மனதில் உள்ளதைத் திறந்த மனதுடன் பகிர்ந்து கொள்ளும் அன்பான இடம் MAYABANDHAN. கதைகள், சிரிப்பு, நட்பு மற்றும் இனிய தருணங்களுடன் நேரத்தை மகிழ்ச்சியாகக் கழியுங்கள்."],["உணர்வுகளின் பிணைப்பு","சில எண்ணங்களை எல்லோரிடமும் பகிர முடியாது. கதைகள், நட்பு, அன்பு மற்றும் மனதில் உள்ள உணர்வுகளை இங்கே பகிருங்கள்."],["உங்களுக்கான உலகம்","சிரிப்பு, கதைகள், இனிய தருணங்கள் மற்றும் அன்பு—வாழ்க்கையின் அழகான தருணங்களை உங்கள் விருப்பப்படி அனுபவியுங்கள்."],["மாறுபட்ட ஓர் உணர்வு","பரபரப்பான நாளில் சிறிது மகிழ்ச்சி, சிறு உரையாடல், இனிய ஓய்வு. MAYABANDHAN-இல் புதிய அனுபவங்களை ரசிக்கவும்."],["மனதின் பேச்சுக்கான இடம்","உங்கள் கதைகள், கனவுகள், சொல்லாத எண்ணங்களுக்கு இடம் கொடுங்கள். மனதில் உள்ளதைப் பகிர்ந்து நேரத்தை மகிழுங்கள்."],["இன்றே புதிய கதை தொடங்கட்டும்","புதிய கதைகள், சுவையான உரையாடல்கள், நினைவில் நிற்கும் தருணங்கள்—அன்றாட அலுப்பிலிருந்து சிறு ஓய்வு பெறுங்கள்."],["சிரிப்பும் உரையாடலும்","மனதை மகிழ்விக்கும் பேச்சுகள், சிறு நகைச்சுவை, இனிய உரையாடல்கள் உங்கள் ஓய்வு நேரத்தை அழகாக்கட்டும்."],["உறவுகளின் பல நிறங்கள்","நட்பு, நம்பிக்கை, அக்கறை, அன்பு மற்றும் உறவுகளின் இனிய தருணங்களைப் புதிய விதமாக அனுபவியுங்கள்."],["உங்கள் நேரம், உங்கள் விருப்பம்","பேச வேண்டும் என்றாலும், மனதை இலகுவாக்க வேண்டும் என்றாலும், சிரிக்க வேண்டும் என்றாலும்—உங்கள் விருப்பப்படி நேரம் செலவிடுங்கள்."],["ஒவ்வொரு நாளும் ஒரு சிறு மகிழ்ச்சி","நாளின் முடிவில் உங்களுக்காகச் சில இனிய தருணங்களை வைத்துக் கொள்ளுங்கள். பேசுங்கள், சிரியுங்கள், மனதைப் பகிருங்கள்."]],"te":[["మనసుకు దగ్గరైన చోటు","మనసులోని మాటలను స్వేచ్ఛగా చెప్పుకునే ఆప్యాయమైన చోటు MAYABANDHAN. కథలు, నవ్వులు, స్నేహం, చిన్న చిన్న ఆనందాలతో సమయాన్ని గడపండి."],["భావాల అనుబంధం","కొన్ని మాటలు అందరితో చెప్పలేం. కథలు, స్నేహం, ప్రేమ, మనసులోని భావాలను ఇక్కడ పంచుకోండి."],["మీ సొంత ప్రపంచం","నవ్వులు, కథలు, మధుర క్షణాలు, ఆప్యాయత—జీవితంలోని అందమైన క్షణాలను మీ ఇష్టానుసారం ఆస్వాదించండి."],["కొత్త అనుభూతి","బిజీ రోజులో కాస్త ఆనందం, చిన్న సంభాషణ, మంచి విరామం. MAYABANDHANలో కొత్త అనుభవాలను ఆస్వాదించండి."],["మనసు మాటలకు చోటు","మీ కథలు, కలలు, చెప్పని మాటలకు కొంత చోటివ్వండి. మీ మనసులోని భావాలను పంచుకోండి."],["ఈరోజే కొత్త కథ మొదలు","కొత్త కథలు, సరదా మాటలు, గుర్తుండిపోయే క్షణాలు—రోజువారీ హడావుడి నుంచి కాస్త విరామం తీసుకోండి."],["నవ్వులు, కబుర్ల చిరునామా","మనసును హాయిగా చేసే మాటలు, సరదా కబుర్లు మీ ఖాళీ సమయాన్ని మరింత అందంగా మార్చాలి."],["బంధాల ఎన్నో రంగులు","స్నేహం, నమ్మకం, శ్రద్ధ, ప్రేమ, అలకల కథలను కొత్తగా ఆస్వాదించండి."],["మీ సమయం, మీ ఇష్టం","మాట్లాడాలనిపించినా, మనసు తేలిక చేసుకోవాలనిపించినా, నవ్వాలనిపించినా—మీకు నచ్చినట్లు గడపండి."],["ప్రతిరోజూ చిన్న ఆనందం","రోజు చివర్లో మీకోసం కొన్ని మంచి క్షణాలు ఉంచుకోండి. మాట్లాడండి, నవ్వండి, మనసులోని మాట చెప్పండి."]],"mr":[["मनाच्या जवळचे ठिकाण","मनातल्या गोष्टी मोकळेपणाने सांगण्यासाठी MAYABANDHAN हे आपलेसे ठिकाण आहे. कथा, हसू, मैत्री आणि आनंदी क्षणांसोबत वेळ घालवा."],["भावनांचे नाते","काही गोष्टी प्रत्येकाशी बोलता येत नाहीत. कथा, मैत्री, आपुलकी आणि मनातील भावना येथे व्यक्त करा."],["तुमचे स्वतःचे जग","हसू, गोष्टी, गोड क्षण आणि प्रेम—आयुष्यातील सुंदर क्षणांचा आनंद आपल्या पद्धतीने घ्या."],["एक वेगळा अनुभव","व्यस्त दिवसात थोडा आनंद, गप्पा आणि छान विरंगुळा. MAYABANDHAN सोबत नवे अनुभव घ्या."],["मनातील गोष्टींसाठी जागा","तुमच्या कथा, स्वप्ने आणि न बोललेल्या गोष्टींना थोडी जागा द्या. मन मोकळे करा."],["आज सुरू होऊ द्या नवी गोष्ट","नव्या कथा, मजेदार गप्पा आणि आठवणीत राहणारे क्षण—रोजच्या धावपळीतून थोडा विरंगुळा घ्या."],["हसण्याचे आणि गप्पांचे ठिकाण","मन प्रसन्न करणाऱ्या गप्पा, हलकी मस्ती आणि आनंदी क्षणांनी मोकळा वेळ सुंदर करा."],["नात्यांचे अनेक रंग","मैत्री, विश्वास, काळजी, प्रेम आणि नात्यांमधील छोट्या रुसव्याफुगव्यांचा आनंद घ्या."],["तुमचा वेळ, तुमच्या पद्धतीने","बोलावेसे वाटो, मन हलके करावेसे वाटो किंवा फक्त हसावेसे वाटो—वेळ आपल्या आवडीनुसार घालवा."],["दररोजचा छोटासा आनंद","दिवसाच्या शेवटी स्वतःसाठी काही सुंदर क्षण ठेवा. बोला, हसा आणि मनातले सांगा."]],"gu":[["મનની નજીકનું સ્થાન","મનની વાત ખુલ્લા દિલથી કહેવાનું પોતાનું સ્થાન એટલે MAYABANDHAN. વાતો, હાસ્ય, મિત્રતા અને ખુશીની પળો સાથે સમય વિતાવો."],["લાગણીઓનો સંબંધ","કેટલીક વાતો દરેકને કહી શકાતી નથી. અહીં વાતો, મિત્રતા, લાગણી અને મનની વાતો વહેંચો."],["તમારી પોતાની દુનિયા","હાસ્ય, વાતો, મીઠી પળો અને પ્રેમ—જીવનની સુંદર પળો તમારી રીતે માણો."],["એક અલગ અનુભવ","વ્યસ્ત દિવસમાં થોડો આનંદ, થોડી વાતો અને સરસ વિરામ. MAYABANDHAN સાથે નવા અનુભવો માણો."],["મનની વાતો માટે જગ્યા","તમારી વાતો, સપનાં અને ન કહી શકાયેલી લાગણીઓને થોડી જગ્યા આપો. મનની વાત વહેંચો."],["આજથી નવી વાત શરૂ","નવી વાતો, મજેદાર ગપસપ અને યાદગાર પળો—રોજિંદી દોડધામમાંથી થોડો વિરામ લો."],["હાસ્ય અને વાતોનું સરનામું","મન ખુશ કરે તેવી વાતો, હળવી મસ્તી અને આનંદભરી ગપસપથી ફુરસદનો સમય સુંદર બનાવો."],["સંબંધોના અનેક રંગ","મિત્રતા, વિશ્વાસ, કાળજી, પ્રેમ અને સંબંધોની મીઠી નારાજગીની વાતો માણો."],["તમારો સમય, તમારી રીતે","વાત કરવી હોય, મન હળવું કરવું હોય કે બસ હસવું હોય—તમને ગમે તેમ સમય વિતાવો."],["દરરોજની નાની ખુશી","દિવસના અંતે તમારા માટે થોડી સુંદર પળો રાખો. વાતો કરો, હસો અને મનની વાત કહો."]],"kn":[["ಮನಸ್ಸಿಗೆ ಹತ್ತಿರವಾದ ತಾಣ","ಮನದ ಮಾತುಗಳನ್ನು ಮುಕ್ತವಾಗಿ ಹಂಚಿಕೊಳ್ಳುವ ಆತ್ಮೀಯ ತಾಣ MAYABANDHAN. ಕಥೆಗಳು, ನಗು, ಸ್ನೇಹ ಮತ್ತು ಸಂತಸದ ಕ್ಷಣಗಳೊಂದಿಗೆ ಸಮಯ ಕಳೆಯಿರಿ."],["ಭಾವನೆಗಳ ಬಂಧ","ಕೆಲವು ಮಾತುಗಳನ್ನು ಎಲ್ಲರೊಂದಿಗೂ ಹಂಚಿಕೊಳ್ಳಲು ಸಾಧ್ಯವಿಲ್ಲ. ಕಥೆಗಳು, ಸ್ನೇಹ, ಪ್ರೀತಿ ಮತ್ತು ಮನದ ಭಾವನೆಗಳನ್ನು ಇಲ್ಲಿ ಹಂಚಿಕೊಳ್ಳಿ."],["ನಿಮ್ಮದೇ ಆದ ಲೋಕ","ನಗು, ಕಥೆಗಳು, ಮಧುರ ಕ್ಷಣಗಳು ಮತ್ತು ಪ್ರೀತಿ—ಜೀವನದ ಸುಂದರ ಕ್ಷಣಗಳನ್ನು ನಿಮ್ಮ ರೀತಿಯಲ್ಲಿ ಆನಂದಿಸಿ."],["ಒಂದು ವಿಭಿನ್ನ ಅನುಭವ","ಬಿಡುವಿಲ್ಲದ ದಿನದಲ್ಲಿ ಸ್ವಲ್ಪ ಸಂತೋಷ, ಮಾತುಕತೆ ಮತ್ತು ವಿಶ್ರಾಂತಿ. MAYABANDHAN ಜೊತೆ ಹೊಸ ಅನುಭವಗಳನ್ನು ಪಡೆಯಿರಿ."],["ಮನದ ಮಾತಿಗೆ ಒಂದು ಜಾಗ","ನಿಮ್ಮ ಕಥೆಗಳು, ಕನಸುಗಳು ಮತ್ತು ಹೇಳದ ಮಾತುಗಳಿಗೆ ಸ್ವಲ್ಪ ಜಾಗ ನೀಡಿ. ಮನದ ಭಾವನೆಗಳನ್ನು ಹಂಚಿಕೊಳ್ಳಿ."],["ಇಂದೇ ಹೊಸ ಕಥೆ ಆರಂಭವಾಗಲಿ","ಹೊಸ ಕಥೆಗಳು, ಮೋಜಿನ ಮಾತುಕತೆ ಮತ್ತು ನೆನಪಿನಲ್ಲಿ ಉಳಿಯುವ ಕ್ಷಣಗಳು—ದಿನನಿತ್ಯದ ಗಡಿಬಿಡಿಯಿಂದ ಸ್ವಲ್ಪ ವಿರಾಮ ಪಡೆಯಿರಿ."],["ನಗು ಮತ್ತು ಮಾತುಕತೆಯ ತಾಣ","ಮನಸ್ಸಿಗೆ ಸಂತೋಷ ನೀಡುವ ಮಾತುಗಳು, ಹಾಸ್ಯ ಮತ್ತು ಆತ್ಮೀಯ ಸಂಭಾಷಣೆಗಳಿಂದ ಬಿಡುವಿನ ಸಮಯವನ್ನು ಸುಂದರಗೊಳಿಸಿ."],["ಸಂಬಂಧಗಳ ಹಲವು ಬಣ್ಣಗಳು","ಸ್ನೇಹ, ನಂಬಿಕೆ, ಕಾಳಜಿ, ಪ್ರೀತಿ ಮತ್ತು ಸಂಬಂಧಗಳ ಸಿಹಿ ಮುನಿಸಿನ ಕಥೆಗಳನ್ನು ಆಸ್ವಾದಿಸಿ."],["ನಿಮ್ಮ ಸಮಯ, ನಿಮ್ಮ ರೀತಿಯಲ್ಲಿ","ಮಾತನಾಡಲು, ಮನಸ್ಸು ಹಗುರಗೊಳಿಸಲು ಅಥವಾ ಸುಮ್ಮನೆ ನಗಲು—ನಿಮಗೆ ಇಷ್ಟವಾದಂತೆ ಸಮಯ ಕಳೆಯಿರಿ."],["ಪ್ರತಿದಿನದ ಪುಟ್ಟ ಸಂತೋಷ","ದಿನದ ಕೊನೆಯಲ್ಲಿ ನಿಮಗಾಗಿ ಕೆಲವು ಸುಂದರ ಕ್ಷಣಗಳನ್ನು ಉಳಿಸಿಕೊಳ್ಳಿ. ಮಾತನಾಡಿ, ನಕ್ಕು, ಮನದ ಮಾತು ಹಂಚಿಕೊಳ್ಳಿ."]],"ml":[["മനസ്സിനോട് ചേർന്ന ഇടം","മനസ്സിലുള്ളത് തുറന്നു പറയാൻ സ്വന്തം ഇടം—അതാണ് MAYABANDHAN. കഥകളും ചിരിയും സൗഹൃദവും സന്തോഷ നിമിഷങ്ങളും പങ്കിടൂ."],["വികാരങ്ങളുടെ ബന്ധം","ചില കാര്യങ്ങൾ എല്ലാവരോടും പറയാനാവില്ല. കഥകളും സൗഹൃദവും സ്നേഹവും മനസ്സിലെ ചിന്തകളും ഇവിടെ പങ്കിടൂ."],["നിങ്ങളുടേതായ ലോകം","ചിരിയും കഥകളും മധുര നിമിഷങ്ങളും സ്നേഹവും—ജീവിതത്തിലെ മനോഹര നിമിഷങ്ങൾ നിങ്ങളുടെ രീതിയിൽ ആസ്വദിക്കൂ."],["വ്യത്യസ്തമായൊരു അനുഭവം","തിരക്കേറിയ ദിവസത്തിൽ അല്പം സന്തോഷവും സംസാരവും നല്ലൊരു ഇടവേളയും. MAYABANDHAN-ൽ പുതിയ അനുഭവങ്ങൾ കണ്ടെത്തൂ."],["മനസ്സുതുറക്കാൻ ഒരിടം","നിങ്ങളുടെ കഥകൾക്കും സ്വപ്നങ്ങൾക്കും പറയാതെ പോയ വാക്കുകൾക്കും ഇടം നൽകൂ. മനസ്സിലുള്ളത് പങ്കിടൂ."],["ഇന്ന് പുതിയൊരു കഥ തുടങ്ങാം","പുതിയ കഥകളും രസകരമായ സംസാരവും ഓർമ്മയിൽ നിൽക്കുന്ന നിമിഷങ്ങളും—ദൈനംദിന തിരക്കിൽ നിന്ന് അല്പം മാറിനിൽക്കൂ."],["ചിരിയുടെയും സംസാരത്തിന്റെയും ഇടം","മനസ്സ് സന്തോഷിപ്പിക്കുന്ന സംഭാഷണങ്ങളും ചെറിയ തമാശകളും നിങ്ങളുടെ ഒഴിവുസമയം മനോഹരമാക്കട്ടെ."],["ബന്ധങ്ങളുടെ പല നിറങ്ങൾ","സൗഹൃദം, വിശ്വാസം, കരുതൽ, സ്നേഹം, ചെറിയ പിണക്കങ്ങൾ—ബന്ധങ്ങളുടെ ഭംഗി ആസ്വദിക്കൂ."],["നിങ്ങളുടെ സമയം, നിങ്ങളുടെ ഇഷ്ടം","സംസാരിക്കാനോ മനസ്സ് ലഘൂകരിക്കാനോ ഒന്ന് ചിരിക്കാനോ തോന്നുമ്പോൾ ഇഷ്ടമുള്ള രീതിയിൽ സമയം ചെലവഴിക്കൂ."],["ഓരോ ദിവസവും ചെറിയ സന്തോഷം","ദിവസാവസാനം നിങ്ങൾക്കായി കുറച്ച് നല്ല നിമിഷങ്ങൾ മാറ്റിവെക്കൂ. സംസാരിക്കൂ, ചിരിക്കൂ, മനസ്സ് തുറക്കൂ."]],"pa":[["ਦਿਲ ਦੇ ਨੇੜੇ ਥਾਂ","ਮਨ ਦੀਆਂ ਗੱਲਾਂ ਖੁੱਲ੍ਹ ਕੇ ਸਾਂਝੀਆਂ ਕਰਨ ਲਈ ਆਪਣੀ ਜਿਹੀ ਥਾਂ—MAYABANDHAN। ਕਹਾਣੀਆਂ, ਹਾਸੇ, ਦੋਸਤੀ ਅਤੇ ਖੁਸ਼ੀ ਦੇ ਪਲਾਂ ਨਾਲ ਸਮਾਂ ਬਿਤਾਓ।"],["ਅਹਿਸਾਸਾਂ ਦਾ ਰਿਸ਼ਤਾ","ਕੁਝ ਗੱਲਾਂ ਹਰ ਕਿਸੇ ਨਾਲ ਨਹੀਂ ਸਾਂਝੀਆਂ ਕੀਤੀਆਂ ਜਾਂਦੀਆਂ। ਇੱਥੇ ਕਹਾਣੀਆਂ, ਦੋਸਤੀ, ਪਿਆਰ ਅਤੇ ਮਨ ਦੀਆਂ ਗੱਲਾਂ ਸਾਂਝੀਆਂ ਕਰੋ।"],["ਤੁਹਾਡੀ ਆਪਣੀ ਦੁਨੀਆ","ਹਾਸਾ, ਕਹਾਣੀਆਂ, ਮਿੱਠੇ ਪਲ ਅਤੇ ਪਿਆਰ—ਜ਼ਿੰਦਗੀ ਦੇ ਸੋਹਣੇ ਪਲ ਆਪਣੇ ਅੰਦਾਜ਼ ਵਿੱਚ ਮਾਣੋ।"],["ਇੱਕ ਵੱਖਰਾ ਅਹਿਸਾਸ","ਰੁਝੇਵੇਂ ਭਰੇ ਦਿਨ ਵਿੱਚ ਥੋੜ੍ਹੀ ਖੁਸ਼ੀ, ਕੁਝ ਗੱਲਾਂ ਅਤੇ ਸੋਹਣਾ ਜਿਹਾ ਵਿਰਾਮ। MAYABANDHAN ਨਾਲ ਨਵੇਂ ਤਜਰਬੇ ਮਾਣੋ।"],["ਮਨ ਦੀ ਗੱਲ ਲਈ ਥਾਂ","ਆਪਣੀਆਂ ਕਹਾਣੀਆਂ, ਸੁਪਨਿਆਂ ਅਤੇ ਅਣਕਹੀਆਂ ਗੱਲਾਂ ਨੂੰ ਥਾਂ ਦਿਓ। ਮਨ ਦੀ ਗੱਲ ਸਾਂਝੀ ਕਰੋ।"],["ਅੱਜ ਨਵੀਂ ਕਹਾਣੀ ਸ਼ੁਰੂ ਹੋਵੇ","ਨਵੀਆਂ ਕਹਾਣੀਆਂ, ਮਜ਼ੇਦਾਰ ਗੱਲਾਂ ਅਤੇ ਯਾਦਗਾਰ ਪਲ—ਰੋਜ਼ਾਨਾ ਦੀ ਭੱਜ-ਦੌੜ ਤੋਂ ਥੋੜ੍ਹਾ ਆਰਾਮ ਲਓ।"],["ਹਾਸੇ ਤੇ ਗੱਲਾਂ ਦਾ ਟਿਕਾਣਾ","ਮਨ ਖੁਸ਼ ਕਰਨ ਵਾਲੀਆਂ ਗੱਲਾਂ, ਹਲਕੀ ਮਸਤੀ ਅਤੇ ਪਿਆਰੀ ਗੱਲਬਾਤ ਨਾਲ ਆਪਣਾ ਵਿਹਲਾ ਸਮਾਂ ਸੋਹਣਾ ਬਣਾਓ।"],["ਰਿਸ਼ਤਿਆਂ ਦੇ ਕਈ ਰੰਗ","ਦੋਸਤੀ, ਭਰੋਸਾ, ਪਰਵਾਹ, ਪਿਆਰ ਅਤੇ ਰਿਸ਼ਤਿਆਂ ਦੀਆਂ ਨਿੱਕੀਆਂ-ਨਿੱਕੀਆਂ ਨਾਰਾਜ਼ਗੀਆਂ ਦੀਆਂ ਕਹਾਣੀਆਂ ਮਾਣੋ।"],["ਤੁਹਾਡਾ ਸਮਾਂ, ਤੁਹਾਡੇ ਤਰੀਕੇ ਨਾਲ","ਗੱਲ ਕਰਨ, ਮਨ ਹਲਕਾ ਕਰਨ ਜਾਂ ਸਿਰਫ਼ ਮੁਸਕਰਾਉਣ ਦਾ ਮਨ ਹੋਵੇ—ਸਮਾਂ ਆਪਣੀ ਪਸੰਦ ਨਾਲ ਬਿਤਾਓ।"],["ਹਰ ਦਿਨ ਦੀ ਨਿੱਕੀ ਖੁਸ਼ੀ","ਦਿਨ ਦੇ ਅੰਤ ਵਿੱਚ ਆਪਣੇ ਲਈ ਕੁਝ ਸੋਹਣੇ ਪਲ ਰੱਖੋ। ਗੱਲਾਂ ਕਰੋ, ਹੱਸੋ ਅਤੇ ਮਨ ਦੀ ਗੱਲ ਦੱਸੋ।"]],"ur":[["دل کے قریب جگہ","MAYABANDHAN ایک اپنائیت بھری جگہ ہے جہاں دل کی بات کھل کر کہی جا سکتی ہے۔ کہانیاں، ہنسی، دوستی اور خوشگوار لمحوں کے ساتھ وقت گزاریں۔"],["احساسات کا رشتہ","کچھ باتیں ہر کسی سے نہیں کہی جاتیں۔ یہاں کہانیاں، دوستی، محبت اور دل کے احساسات بانٹیں۔"],["آپ کی اپنی دنیا","ہنسی، کہانیاں، پیارے لمحے اور محبت—زندگی کے خوبصورت لمحات اپنے انداز میں گزاریں۔"],["ایک الگ سا احساس","مصروف دن میں تھوڑی خوشی، چند باتیں اور ایک اچھا وقفہ۔ MAYABANDHAN کے ساتھ نئے تجربات سے لطف اٹھائیں۔"],["دل کی باتوں کے لیے جگہ","اپنی کہانیوں، خوابوں اور ان کہی باتوں کو جگہ دیں۔ اپنے دل کی بات بانٹیں۔"],["آج ایک نئی کہانی شروع ہو","نئی کہانیاں، دلچسپ گفتگو اور یادگار لمحے—روزمرہ کی مصروفیت سے ذرا سا وقفہ لیں۔"],["ہنسی اور گفتگو کا ٹھکانا","دل خوش کرنے والی باتیں، ہلکی پھلکی شرارت اور پیاری گفتگو آپ کے فارغ وقت کو خوبصورت بنائے۔"],["رشتوں کے کئی رنگ","دوستی، بھروسہ، خیال، محبت اور رشتوں کی چھوٹی چھوٹی ناراضیوں کی کہانیوں سے لطف اٹھائیں۔"],["آپ کا وقت، آپ کے انداز میں","بات کرنے، دل ہلکا کرنے یا بس مسکرانے کا دل ہو—اپنی پسند کے مطابق وقت گزاریں۔"],["ہر دن کی چھوٹی خوشی","دن کے اختتام پر اپنے لیے چند خوبصورت لمحے رکھیں۔ بات کریں، ہنسیں اور دل کی بات کہیں۔"]],"or":[["ମନର ନିକଟ ଠିକଣା","ମନର କଥା ଖୋଲି କହିବା ପାଇଁ ଏକ ଆପଣାର ଠିକଣା—MAYABANDHAN। କାହାଣୀ, ହସ, ବନ୍ଧୁତା ଓ ଖୁସିର ମୁହୂର୍ତ୍ତ ସହ ସମୟ କାଟନ୍ତୁ।"],["ଭାବନାର ବନ୍ଧନ","କିଛି କଥା ସମସ୍ତଙ୍କୁ କହିହୁଏ ନାହିଁ। ଏଠାରେ କାହାଣୀ, ବନ୍ଧୁତା, ଭଲପାଇବା ଓ ମନର କଥା ବାଣ୍ଟନ୍ତୁ।"],["ନିଜର ଏକ ଦୁନିଆ","ହସ, କାହାଣୀ, ମଧୁର ମୁହୂର୍ତ୍ତ ଓ ଭଲପାଇବା—ଜୀବନର ସୁନ୍ଦର ମୁହୂର୍ତ୍ତକୁ ନିଜ ଢଙ୍ଗରେ ଉପଭୋଗ କରନ୍ତୁ।"],["ଏକ ନୂଆ ଅନୁଭବ","ବ୍ୟସ୍ତ ଦିନ ମଧ୍ୟରେ ଟିକେ ଖୁସି, କିଛି କଥା ଓ ଭଲ ବିରତି। MAYABANDHAN ସହ ନୂଆ ଅନୁଭବ ପାଆନ୍ତୁ।"],["ମନର କଥା ପାଇଁ ଜାଗା","ଆପଣଙ୍କ କାହାଣୀ, ସ୍ୱପ୍ନ ଓ ଅକୁହା କଥାକୁ ଟିକେ ଜାଗା ଦିଅନ୍ତୁ। ମନର ଭାବନା ବାଣ୍ଟନ୍ତୁ।"],["ଆଜି ନୂଆ କାହାଣୀ ଆରମ୍ଭ ହେଉ","ନୂଆ କାହାଣୀ, ମଜାଦାର କଥା ଓ ସ୍ମରଣୀୟ ମୁହୂର୍ତ୍ତ—ଦୈନନ୍ଦିନ ବ୍ୟସ୍ତତାରୁ ଟିକେ ବିରତି ନିଅନ୍ତୁ।"],["ହସ ଓ କଥାର ଠିକଣା","ମନ ଖୁସି କରୁଥିବା କଥା, ହାଲୁକା ମଜା ଓ ଆନନ୍ଦଦାୟକ ଆଳାପରେ ଅବସରକୁ ସୁନ୍ଦର କରନ୍ତୁ।"],["ସମ୍ପର୍କର ଅନେକ ରଙ୍ଗ","ବନ୍ଧୁତା, ବିଶ୍ୱାସ, ଯତ୍ନ, ଭଲପାଇବା ଓ ସମ୍ପର୍କର ଛୋଟ ଅଭିମାନର କାହାଣୀ ଉପଭୋଗ କରନ୍ତୁ।"],["ଆପଣଙ୍କ ସମୟ, ଆପଣଙ୍କ ଢଙ୍ଗରେ","କଥା ହେବାକୁ, ମନ ହାଲୁକା କରିବାକୁ କିମ୍ବା ହସିବାକୁ ଇଚ୍ଛା ହେଲେ—ନିଜ ପସନ୍ଦରେ ସମୟ କାଟନ୍ତୁ।"],["ପ୍ରତିଦିନର ଛୋଟ ଖୁସି","ଦିନ ଶେଷରେ ନିଜ ପାଇଁ କିଛି ସୁନ୍ଦର ମୁହୂର୍ତ୍ତ ରଖନ୍ତୁ। କଥା ହୁଅନ୍ତୁ, ହସନ୍ତୁ ଓ ମନର କଥା କୁହନ୍ତୁ।"]],"as":[["মনৰ ওচৰৰ ঠাই","মনৰ কথা খুলি ক’ব পৰা আপোন ঠাই—MAYABANDHAN। কাহিনী, হাঁহি, বন্ধুত্ব আৰু আনন্দৰ মুহূৰ্তৰে সময় কটাওক।"],["অনুভূতিৰ বন্ধন","কিছুমান কথা সকলোৰে আগত ক’ব নোৱাৰি। ইয়াত কাহিনী, বন্ধুত্ব, মৰম আৰু মনৰ অনুভূতি ভাগ-বতৰা কৰক।"],["নিজৰ দৰে এখন পৃথিৱী","হাঁহি, কাহিনী, মিঠা মুহূৰ্ত আৰু মৰম—জীৱনৰ সুন্দৰ সময়খিনি নিজৰ ধৰণে উপভোগ কৰক।"],["এটা বেলেগ অনুভৱ","ব্যস্ত দিনটোৰ মাজত অলপ আনন্দ, অলপ কথা আৰু এটা ভাল বিৰতি। MAYABANDHAN-ৰ সৈতে নতুন অভিজ্ঞতা লওক।"],["মনৰ কথাৰ বাবে এখন ঠাই","আপোনাৰ কাহিনী, সপোন আৰু নোকোৱা কথাবোৰৰ বাবে অলপ ঠাই ৰাখক। মনৰ কথা ভাগ-বতৰা কৰক।"],["আজিৰে পৰা নতুন কাহিনী","নতুন কাহিনী, ধেমেলীয়া কথা আৰু মনত ৰৈ যোৱা মুহূৰ্ত—দৈনন্দিন ব্যস্ততাৰ পৰা অলপ বিৰতি লওক।"],["হাঁহি আৰু কথাৰ ঠিকনা","মন ভাল কৰা কথা, অলপ ধেমালি আৰু আনন্দৰ আলাপে আপোনাৰ আজৰি সময় সুন্দৰ কৰক।"],["সম্পৰ্কৰ নানা ৰং","বন্ধুত্ব, বিশ্বাস, যত্ন, মৰম আৰু সম্পৰ্কৰ সৰু সৰু অভিমানৰ কাহিনী উপভোগ কৰক।"],["আপোনাৰ সময়, আপোনাৰ ধৰণে","কথা পাতিবলৈ, মন পাতল কৰিবলৈ বা কেৱল হাঁহিবলৈ মন গ’লে—নিজৰ পছন্দমতে সময় কটাওক।"],["প্ৰতিদিনৰ সৰু আনন্দ","দিনটোৰ শেষত নিজৰ বাবে কেইটামান সুন্দৰ মুহূৰ্ত ৰাখক। কথা পাতক, হাঁহক আৰু মনৰ কথা কওক।"]]};
 const values=[c[0],languageLabels[language]||languageLabels.bn,c[2],c[1],c[4]];
 const ids=['gateTagline','gateLanguageLabel','gateInstallText','installGateHint','gateAboutTitle'];
 ids.forEach((id,i)=>{const el=$('#'+id);if(el)el.textContent=values[i]});
 const list=$('#gateAboutOptions');if(list){list.replaceChildren();(aboutOptions[language]||aboutOptions.bn).forEach(([title,description],index)=>{const article=document.createElement('article');article.className='gate-about-option';const heading=document.createElement('h3');heading.textContent=(index+1)+'. '+title;const paragraph=document.createElement('p');paragraph.textContent=description;article.append(heading,paragraph);list.append(article)});}
 const btn=$('#installGateButton');if(btn){btn.hidden=false;btn.style.display='block';btn.textContent=c[2]}
}

window.addEventListener('beforeinstallprompt',e=>{
 e.preventDefault();installPrompt=e;
 const b=$('#installApp');if(b)b.classList.remove('hidden');
 const gate=$('#installGateButton');if(gate){gate.disabled=false;gate.setAttribute('aria-disabled','false')}
});
window.addEventListener('appinstalled',()=>{
 installPrompt=null;localStorage.setItem('maya_pwa_installed','yes');
 const b=$('#installGateButton');if(b){b.disabled=true;b.textContent=language==='bn'?'ইনস্টল সম্পূর্ণ হয়েছে ✓':language==='hi'?'इंस्टॉल पूरा हुआ ✓':'Installed ✓'}
 const hint=$('#installGateHint');if(hint)hint.textContent=language==='bn'?'MAYABANDHAN ইনস্টল হয়েছে। হোম স্ক্রিন থেকে অ্যাপটি খুলুন।':language==='hi'?'MAYABANDHAN इंस्टॉल हो गया है। इसे होम स्क्रीन से खोलें।':'MAYABANDHAN is installed. Open it from your home screen.';
});
async function promptMayaInstall(){
 const button=$('#installGateButton');
 try{
  if(installPrompt){
   const promptEvent=installPrompt;installPrompt=null;
   await promptEvent.prompt();
   const choice=await promptEvent.userChoice;
   if(choice&&choice.outcome==='accepted'){
    const hint=$('#installGateHint');if(hint)hint.textContent=language==='bn'?'ইনস্টলেশন শুরু হয়েছে। সম্পূর্ণ হলে হোম স্ক্রিনে MAYABANDHAN পাবেন।':language==='hi'?'इंस्टॉलेशन शुरू हो गया है। पूरा होने पर होम स्क्रीन पर MAYABANDHAN मिलेगा।':'Installation started. MAYABANDHAN will appear on your home screen when complete.';
   }else{
    const hint=$('#installGateHint');if(hint)hint.textContent=language==='bn'?'ইনস্টল বাতিল হয়েছে। আবার ইনস্টল বাটনে চাপুন।':language==='hi'?'इंस्टॉलेशन रद्द हुआ। फिर से इंस्टॉल बटन दबाएँ।':'Installation was dismissed. Tap Install again when ready.';
   }
   return;
  }
 }catch(err){console.warn('PWA install prompt failed:',err)}
 const ua=navigator.userAgent||'';
 const ios=/iphone|ipad|ipod/i.test(ua);
 const android=/android/i.test(ua);
 const message=ios
  ?(language==='bn'?'Safari-এর Share বোতাম চাপুন, তারপর “Add to Home Screen” বেছে নিন।':language==='hi'?'Safari में Share दबाएँ, फिर “Add to Home Screen” चुनें।':'In Safari, tap Share, then choose “Add to Home Screen”.')
  :android
   ?(language==='bn'?'Chrome-এর ⋮ মেনু খুলে “অ্যাপ ইনস্টল করুন” বা “হোম স্ক্রিনে যোগ করুন” চাপুন।':language==='hi'?'Chrome के ⋮ मेनू में “Install app” या “Add to Home screen” चुनें।':'Open Chrome ⋮ and choose “Install app” or “Add to Home screen”.')
   :(language==='bn'?'ব্রাউজারের ঠিকানা বারের Install আইকন অথবা মেনু থেকে Install MAYABANDHAN বেছে নিন।':language==='hi'?'ब्राउज़र के एड्रेस बार में Install आइकन या मेनू से MAYABANDHAN इंस्टॉल करें।':'Use the browser address-bar Install icon or browser menu to install MAYABANDHAN.');
 const hint=$('#installGateHint');if(hint)hint.textContent=message;
 toast(message);
}
async function shareMayaApp(){
 const url=location.origin;
 const w=words[language]||words.en;
 const payload={title:'MAYABANDHAN',text:w.shareAppText||words.en.shareAppText,url};
 try{
  if(navigator.share){await navigator.share(payload);return}
  if(navigator.clipboard?.writeText){await navigator.clipboard.writeText(url);toast(w.shareAppCopied||words.en.shareAppCopied);return}
  const field=document.createElement('textarea');field.value=url;document.body.append(field);field.select();document.execCommand('copy');field.remove();toast(w.shareAppCopied||words.en.shareAppCopied);
 }catch(error){if(error?.name!=='AbortError')toast(w.shareAppFailed||words.en.shareAppFailed)}
}
const shareAppButton=$('#shareApp');if(shareAppButton)shareAppButton.addEventListener('click',shareMayaApp);
const installButton=$('#installApp');if(installButton)installButton.addEventListener('click',promptMayaInstall);
const installGateButton=$('#installGateButton');if(installGateButton)installGateButton.addEventListener('click',promptMayaInstall);


const authLocales={
 bn:{create:'অ্যাকাউন্ট তৈরি করুন',tag:'তোমার গল্পের ছোট্ট পৃথিবী',hint:'মোবাইল নম্বর অথবা ইমেইল দিয়ে অ্যাকাউন্ট তৈরি করুন বা লগইন করুন।',login:'লগইন',register:'নতুন অ্যাকাউন্ট',name:'নাম',identifier:'মোবাইল নম্বর / ইমেইল',password:'পাসওয়ার্ড',note:'একই পাসওয়ার্ড দিয়ে মোবাইল নম্বর অথবা ইমেইল ব্যবহার করে লগইন করা যাবে।',wait:'একটু অপেক্ষা করো…',error:'লগইন করা যাচ্ছে না। আবার চেষ্টা করো।',tagline:'একটি ছোট্ট জগৎ, অনেকটা ভালোবাসা।',lang:'ভাষা'},
 hi:{create:'अकाउंट बनाएँ',tag:'आपकी बातचीत की छोटी-सी दुनिया',hint:'मोबाइल नंबर या ईमेल से अकाउंट बनाएँ या लॉगिन करें।',login:'लॉगिन',register:'नया अकाउंट',name:'नाम',identifier:'मोबाइल नंबर / ईमेल',password:'पासवर्ड',note:'उसी पासवर्ड से मोबाइल नंबर या ईमेल द्वारा लॉगिन किया जा सकता है।',wait:'कृपया प्रतीक्षा करें…',error:'लॉगिन नहीं हो पाया। फिर कोशिश करें।',tagline:'एक छोटी-सी दुनिया, ढेर सारा अपनापन।',lang:'भाषा'},
 en:{create:'Create account',tag:'YOUR LITTLE WORLD OF CONVERSATIONS',hint:'Create an account or log in with your mobile number or email.',login:'Login',register:'Create account',name:'Name',identifier:'Mobile number / email',password:'Password',note:'You can log in using either your mobile number or email with the same password.',wait:'Please wait…',error:'Unable to log in. Please try again.',tagline:'A Little World. A Lot of Heart.',lang:'Language'},
 ta:{create:'கணக்கை உருவாக்கு',tag:'உங்கள் உரையாடல்களின் சிறிய உலகம்',hint:'மொபைல் எண் அல்லது மின்னஞ்சல் மூலம் கணக்கை உருவாக்கவும் அல்லது உள்நுழையவும்.',login:'உள்நுழை',register:'புதிய கணக்கை உருவாக்கு',name:'பெயர்',identifier:'மொபைல் எண் / மின்னஞ்சல்',password:'கடவுச்சொல்',note:'அதே கடவுச்சொல்லைப் பயன்படுத்தி மொபைல் எண் அல்லது மின்னஞ்சல் மூலம் உள்நுழையலாம்.',wait:'தயவுசெய்து காத்திருக்கவும்…',error:'உள்நுழைய முடியவில்லை. மீண்டும் முயற்சிக்கவும்.',tagline:'ஒரு சிறிய உலகம், நிறைய அன்பு.',lang:'மொழி'},
 te:{create:'ఖాతా సృష్టించండి',tag:'మీ సంభాషణల చిన్న ప్రపంచం',hint:'మొబైల్ నంబర్ లేదా ఇమెయిల్‌తో ఖాతాను సృష్టించండి లేదా లాగిన్ అవ్వండి.',login:'లాగిన్',register:'కొత్త ఖాతా',name:'పేరు',identifier:'మొబైల్ నంబర్ / ఇమెయిల్',password:'పాస్‌వర్డ్',note:'అదే పాస్‌వర్డ్‌తో మొబైల్ నంబర్ లేదా ఇమెయిల్ ఉపయోగించి లాగిన్ కావచ్చు.',wait:'దయచేసి వేచి ఉండండి…',error:'లాగిన్ కాలేదు. మళ్లీ ప్రయత్నించండి.',tagline:'ఒక చిన్న ప్రపంచం, ఎంతో ప్రేమ.',lang:'భాష'},
 mr:{create:'खाते तयार करा',tag:'तुमच्या गप्पांचे छोटेसे जग',hint:'मोबाईल नंबर किंवा ईमेलने खाते तयार करा किंवा लॉगिन करा.',login:'लॉगिन',register:'नवीन खाते',name:'नाव',identifier:'मोबाईल नंबर / ईमेल',password:'पासवर्ड',note:'त्याच पासवर्डने मोबाईल नंबर किंवा ईमेल वापरून लॉगिन करता येईल.',wait:'कृपया थांबा…',error:'लॉगिन करता आले नाही. पुन्हा प्रयत्न करा.',tagline:'एक छोटंसं जग, भरपूर प्रेम.',lang:'भाषा'},
 gu:{create:'એકાઉન્ટ બનાવો',tag:'તમારી વાતચીતની નાનકડી દુનિયા',hint:'મોબાઇલ નંબર અથવા ઇમેઇલથી એકાઉન્ટ બનાવો અથવા લૉગિન કરો.',login:'લૉગિન',register:'નવું એકાઉન્ટ',name:'નામ',identifier:'મોબાઇલ નંબર / ઇમેઇલ',password:'પાસવર્ડ',note:'એ જ પાસવર્ડથી મોબાઇલ નંબર અથવા ઇમેઇલ દ્વારા લૉગિન કરી શકાય છે.',wait:'કૃપા કરીને રાહ જુઓ…',error:'લૉગિન થઈ શક્યું નથી. ફરી પ્રયાસ કરો.',tagline:'એક નાનકડી દુનિયા, ઘણો પ્રેમ.',lang:'ભાષા'},
 kn:{create:'ಖಾತೆ ರಚಿಸಿ',tag:'ನಿಮ್ಮ ಮಾತುಕತೆಯ ಪುಟ್ಟ ಜಗತ್ತು',hint:'ಮೊಬೈಲ್ ಸಂಖ್ಯೆ ಅಥವಾ ಇಮೇಲ್ ಬಳಸಿ ಖಾತೆ ರಚಿಸಿ ಅಥವಾ ಲಾಗಿನ್ ಆಗಿ.',login:'ಲಾಗಿನ್',register:'ಹೊಸ ಖಾತೆ',name:'ಹೆಸರು',identifier:'ಮೊಬೈಲ್ ಸಂಖ್ಯೆ / ಇಮೇಲ್',password:'ಪಾಸ್‌ವರ್ಡ್',note:'ಅದೇ ಪಾಸ್‌ವರ್ಡ್ ಬಳಸಿ ಮೊಬೈಲ್ ಸಂಖ್ಯೆ ಅಥವಾ ಇಮೇಲ್ ಮೂಲಕ ಲಾಗಿನ್ ಆಗಬಹುದು.',wait:'ದಯವಿಟ್ಟು ಕಾಯಿರಿ…',error:'ಲಾಗಿನ್ ಆಗಲಿಲ್ಲ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.',tagline:'ಒಂದು ಪುಟ್ಟ ಜಗತ್ತು, ಅಪಾರ ಪ್ರೀತಿ.',lang:'ಭಾಷೆ'},
 ml:{create:'അക്കൗണ്ട് സൃഷ്ടിക്കുക',tag:'നിങ്ങളുടെ സംഭാഷണങ്ങളുടെ കൊച്ചു ലോകം',hint:'മൊബൈൽ നമ്പർ അല്ലെങ്കിൽ ഇമെയിൽ ഉപയോഗിച്ച് അക്കൗണ്ട് സൃഷ്ടിക്കുകയോ ലോഗിൻ ചെയ്യുകയോ ചെയ്യുക.',login:'ലോഗിൻ',register:'പുതിയ അക്കൗണ്ട്',name:'പേര്',identifier:'മൊബൈൽ നമ്പർ / ഇമെയിൽ',password:'പാസ്‌വേഡ്',note:'അതേ പാസ്‌വേഡ് ഉപയോഗിച്ച് മൊബൈൽ നമ്പറോ ഇമെയിലോ വഴി ലോഗിൻ ചെയ്യാം.',wait:'ദയവായി കാത്തിരിക്കുക…',error:'ലോഗിൻ ചെയ്യാനായില്ല. വീണ്ടും ശ്രമിക്കുക.',tagline:'ഒരു ചെറിയ ലോകം, ഒരുപാട് സ്നേഹം.',lang:'ഭാഷ'},
 pa:{create:'ਖਾਤਾ ਬਣਾਓ',tag:'ਤੁਹਾਡੀਆਂ ਗੱਲਾਂ ਦੀ ਨਿੱਕੀ ਜਿਹੀ ਦੁਨੀਆ',hint:'ਮੋਬਾਈਲ ਨੰਬਰ ਜਾਂ ਈਮੇਲ ਨਾਲ ਖਾਤਾ ਬਣਾਓ ਜਾਂ ਲੌਗਇਨ ਕਰੋ।',login:'ਲੌਗਇਨ',register:'ਨਵਾਂ ਖਾਤਾ',name:'ਨਾਮ',identifier:'ਮੋਬਾਈਲ ਨੰਬਰ / ਈਮੇਲ',password:'ਪਾਸਵਰਡ',note:'ਉਸੇ ਪਾਸਵਰਡ ਨਾਲ ਮੋਬਾਈਲ ਨੰਬਰ ਜਾਂ ਈਮੇਲ ਰਾਹੀਂ ਲੌਗਇਨ ਕੀਤਾ ਜਾ ਸਕਦਾ ਹੈ।',wait:'ਕਿਰਪਾ ਕਰਕੇ ਉਡੀਕ ਕਰੋ…',error:'ਲੌਗਇਨ ਨਹੀਂ ਹੋ ਸਕਿਆ। ਮੁੜ ਕੋਸ਼ਿਸ਼ ਕਰੋ।',tagline:'ਇੱਕ ਨਿੱਕੀ ਜਿਹੀ ਦੁਨੀਆ, ਬਹੁਤ ਸਾਰਾ ਪਿਆਰ।',lang:'ਭਾਸ਼ਾ'},
 ur:{create:'اکاؤنٹ بنائیں',tag:'آپ کی باتوں کی ایک چھوٹی سی دنیا',hint:'موبائل نمبر یا ای میل سے اکاؤنٹ بنائیں یا لاگ اِن کریں۔',login:'لاگ اِن',register:'نیا اکاؤنٹ',name:'نام',identifier:'موبائل نمبر / ای میل',password:'پاس ورڈ',note:'اسی پاس ورڈ کے ساتھ موبائل نمبر یا ای میل سے لاگ اِن کیا جا سکتا ہے۔',wait:'براہِ کرم انتظار کریں…',error:'لاگ اِن نہیں ہو سکا۔ دوبارہ کوشش کریں۔',tagline:'ایک چھوٹی سی دنیا، بے شمار محبت۔',lang:'زبان'},
 or:{create:'ଆକାଉଣ୍ଟ ତିଆରି କରନ୍ତୁ',tag:'ଆପଣଙ୍କ କଥାବାର୍ତ୍ତାର ଛୋଟ ଦୁନିଆ',hint:'ମୋବାଇଲ୍ ନମ୍ବର କିମ୍ବା ଇମେଲ୍‌ରେ ଆକାଉଣ୍ଟ ତିଆରି କରନ୍ତୁ କିମ୍ବା ଲଗ୍‌ଇନ୍ କରନ୍ତୁ।',login:'ଲଗ୍‌ଇନ୍',register:'ନୂଆ ଆକାଉଣ୍ଟ',name:'ନାମ',identifier:'ମୋବାଇଲ୍ ନମ୍ବର / ଇମେଲ୍',password:'ପାସୱାର୍ଡ',note:'ସେହି ପାସୱାର୍ଡ ସହ ମୋବାଇଲ୍ ନମ୍ବର କିମ୍ବା ଇମେଲ୍‌ରେ ଲଗ୍‌ଇନ୍ କରିପାରିବେ।',wait:'ଦୟାକରି ଅପେକ୍ଷା କରନ୍ତୁ…',error:'ଲଗ୍‌ଇନ୍ ହୋଇପାରିଲା ନାହିଁ। ପୁଣି ଚେଷ୍ଟା କରନ୍ତୁ।',tagline:'ଏକ ଛୋଟ ଦୁନିଆ, ଅନେକ ଭଲପାଇବା।',lang:'ଭାଷା'},
 as:{create:'একাউণ্ট সৃষ্টি কৰক',tag:'আপোনাৰ কথোপকথনৰ সৰু পৃথিৱী',hint:'ম’বাইল নম্বৰ বা ইমেইলেৰে একাউণ্ট সৃষ্টি কৰক বা লগ ইন কৰক।',login:'লগ ইন',register:'নতুন একাউণ্ট',name:'নাম',identifier:'ম’বাইল নম্বৰ / ইমেইল',password:'পাছৱৰ্ড',note:'একেটা পাছৱৰ্ডেৰে ম’বাইল নম্বৰ বা ইমেইল ব্যৱহাৰ কৰি লগ ইন কৰিব পাৰিব।',wait:'অনুগ্ৰহ কৰি অপেক্ষা কৰক…',error:'লগ ইন কৰিব পৰা নগ’ল। পুনৰ চেষ্টা কৰক।',tagline:'এখন সৰু পৃথিৱী, বহুত মৰম।',lang:'ভাষা'}
};
function applyAuthLanguage(){
 const w=authLocales[language]||authLocales.bn;
 const put=(id,value)=>{const el=$('#'+id);if(el)el.textContent=value};
 put('authEyebrow',w.tag);put('authHint',w.hint);put('authLoginTab',w.login);put('authRegisterTab',w.register);
 put('authNameLabelText',w.name);put('authIdentifierLabel',w.identifier);put('authPasswordLabel',w.password);put('authNote',w.note);
 put('authLanguageLabel',w.lang);put('authTagline',w.tagline);put('mayaAppUpdateLabel',updateText('label'));
 const input=$('#authIdentifier');if(input)input.placeholder='+91... / name@example.com';
 const sel=$('#authLanguage');if(sel)sel.value=language;
 setAuthMode(authMode);
}
$('#authLanguage')?.addEventListener('change',e=>{const selected=e.target.value;if(!authLocales[selected])return;language=selected;localStorage.maya_language=language;closeComingSoon();applyAuthLanguage()});
function setAuthMode(mode){
 authMode=mode;
 const reg=mode==='register';
 $('#authNameLabel').classList.toggle('hidden',!reg);
 $('#authName').required=reg;
 $('#authPassword').minLength=reg?8:1;
 $('#authPassword').autocomplete=reg?'new-password':'current-password';
 const authCopy=authLocales[language]||authLocales.bn;$('#authSubmit').textContent=reg?authCopy.create:authCopy.login;
 $('#authLoginTab').classList.toggle('selected',!reg);
 $('#authRegisterTab').classList.toggle('selected',reg);
 $('#authError').textContent='';
}
$('#authLoginTab').onclick=()=>setAuthMode('login');
$('#authRegisterTab').onclick=()=>setAuthMode('register');
$('#authForm').addEventListener('submit',async e=>{
 e.preventDefault();
 const submit=$('#authSubmit');
 submit.disabled=true;submit.textContent=(authLocales[language]||authLocales.bn).wait;
 const identifier=$('#authIdentifier').value.trim(),password=$('#authPassword').value;
 const body=authMode==='register'?{identifier,password,name:$('#authName').value.trim()}:{identifier,password};
 try{
  const result=await api(authMode==='register'?'/api/auth/register':'/api/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  uid=result.user_id;localStorage.maya_uid=uid;displayName=result.name||'বন্ধু';localStorage.maya_name=displayName;
  $('#authView').classList.add('hidden');$('#logoutBtn').classList.remove('hidden');
  await init();
 }catch(err){$('#authError').textContent=err.message||(authLocales[language]||authLocales.bn).error}
 finally{submit.disabled=false;setAuthMode(authMode)}
});
$('#logoutBtn').onclick=async()=>{
 try{await api('/api/auth/logout',{method:'POST'})}catch(e){}
 localStorage.removeItem('maya_uid');location.reload();
};
async function bootAuth(){
 const installed=window.matchMedia('(display-mode: standalone)').matches||window.navigator.standalone===true;
 const gate=$('#installGate');
 if(!installed){
  const shell=$('.shell');if(shell)shell.style.display='none';
  if(gate)gate.style.display='flex';
  const picker=$('#gateLanguage');if(picker){picker.value=language;picker.addEventListener('change',()=>{const selected=picker.value;if(!ACTIVE_LANGUAGES.includes(selected)){showComingSoon(selected,'gate');picker.value=language;return}language=selected;localStorage.maya_language=language;closeComingSoon();renderInstallGate()});}
  renderInstallGate();
  return;
 }
 if(gate)gate.style.display='none';
 const shell=$('.shell');if(shell)shell.style.display='';
 const splash=$('#launchSplash');
 splash?.classList.remove('hidden');
 await new Promise(resolve=>setTimeout(resolve,7000));
 let session=null,sessionChecked=false;
 for(let attempt=0;attempt<3;attempt++){
  try{session=await api('/api/auth/session');sessionChecked=true;break}
  catch(e){if(attempt<2)await new Promise(resolve=>setTimeout(resolve,1200*(attempt+1)))}
 }
 if(session?.authenticated&&session.user_id&&!String(session.user_id).startsWith('guest_')){
  uid=session.user_id;localStorage.maya_uid=uid;displayName=session.name||displayName;
  $('#authView').classList.add('hidden');$('#logoutBtn').classList.remove('hidden');
  splash?.classList.add('hidden');await init();return;
 }
 if(!sessionChecked&&localStorage.maya_uid){
  $('#authView').classList.add('hidden');$('#homeView').classList.add('hidden');$('#logoutBtn').classList.add('hidden');
  splash?.classList.add('hidden');toast('ইন্টারনেট সংযোগ পাওয়া যাচ্ছে না। লগইন সেশন আবার যাচাই করা হচ্ছে…');
  setTimeout(()=>bootAuth(),5000);return;
 }
 splash?.classList.add('hidden');
 setAuthMode('login');applyAuthLanguage();
 $('#authView').classList.remove('hidden');
 $('#homeView').classList.add('hidden');$('#mayaHomeUpdateLine')?.classList.add('hidden');
 $('#logoutBtn').classList.add('hidden');
}
const el=document.createElement(tag);if(cls)el.className=cls;el.textContent=value;return el}
function liveAvatarFor(id){let hash=0;for(const ch of String(id))hash=(hash*31+ch.charCodeAt(0))>>>0;return USER_AVATARS[hash%USER_AVATARS.length]||'👤'}
async function refreshLiveUsers(){
 const box=$('#liveUsersList');if(!box||$('#liveUsersModal').classList.contains('hidden'))return;
 try{
  const data=await api('/api/live/users');
  if(liveOtherUser){renderLiveUsers(data.users);return}
  renderLiveUsers(data.users);
 }catch(e){box.replaceChildren(liveText('p','live-empty',e.message||'ইউজার লোড করা যায়নি'))}
}
function renderLiveUsers(users){
 const box=$('#liveUsersList');if(!box)return;box.replaceChildren();
 if(!users.length){box.appendChild(liveText('p','live-empty','এখনো অন্য কোনো রেজিস্টার্ড ইউজার নেই।'));return}
 users.forEach(user=>{
  const row=document.createElement('button');row.type='button';row.className='live-user-row';
  const avatar=liveText('span','live-user-avatar',liveAvatarFor(user.id));const details=liveText('span','live-user-details','');
  details.appendChild(liveText('b','',user.name));details.appendChild(liveText('small',user.online?'is-online':'',user.online?'● অনলাইন':'○ অফলাইন'));
  row.append(avatar,details,liveText('span','live-user-arrow','›'));row.onclick=()=>openLiveChat(user);box.appendChild(row);
 });
}
function openLiveChat(user){
 liveOtherUser=user;liveLastMessageId=0;$('#liveChatName').textContent=user.name;$('#liveChatPane').classList.remove('hidden');$('#liveUsersList').classList.add('hidden');$('#liveChatMessages').replaceChildren();pollLiveMessages();
}
function renderLiveMessage(message){
 const box=$('#liveChatMessages');const row=liveText('div','live-message'+(message.sender_id===uid?' mine':'') ,message.content);box.appendChild(row);box.scrollTop=box.scrollHeight;
}
async function pollLiveMessages(){
 if(!liveOtherUser||$('#liveUsersModal').classList.contains('hidden'))return;
 try{const data=await api('/api/live/messages/'+encodeURIComponent(liveOtherUser.id)+'?after='+liveLastMessageId);
  data.messages.forEach(m=>{renderLiveMessage(m);liveLastMessageId=Math.max(liveLastMessageId,m.id)});
 }catch(e){console.warn('Live chat refresh failed',e)}
}
function startLivePolling(){clearInterval(livePollTimer);refreshLiveUsers();livePollTimer=setInterval(()=>{refreshLiveUsers();if(liveOtherUser)pollLiveMessages()},4000)}
let liveFabDragged=false,liveFabPointer=null;
function restoreLiveFabPosition(){const b=$('#liveUsersButton');if(!b)return;try{const p=JSON.parse(localStorage.getItem('maya_live_fab_position')||'null');if(p&&Number.isFinite(p.x)&&Number.isFinite(p.y)){const x=Math.max(0,Math.min(innerWidth-b.offsetWidth,p.x)),y=Math.max(0,Math.min(innerHeight-b.offsetHeight,p.y));b.style.left=x+'px';b.style.top=y+'px';b.style.right='auto';b.style.bottom='auto'}}catch{}}
const liveFab=$('#liveUsersButton');
liveFab.addEventListener('pointerdown',e=>{if(e.button!==undefined&&e.button!==0)return;const r=liveFab.getBoundingClientRect();liveFabPointer={id:e.pointerId,startX:e.clientX,startY:e.clientY,left:r.left,top:r.top,moved:false};liveFab.setPointerCapture(e.pointerId)});
liveFab.addEventListener('pointermove',e=>{const p=liveFabPointer;if(!p||p.id!==e.pointerId)return;const dx=e.clientX-p.startX,dy=e.clientY-p.startY;if(!p.moved&&Math.hypot(dx,dy)<7)return;p.moved=true;const x=Math.max(0,Math.min(innerWidth-liveFab.offsetWidth,p.left+dx)),y=Math.max(0,Math.min(innerHeight-liveFab.offsetHeight,p.top+dy));liveFab.style.left=x+'px';liveFab.style.top=y+'px';liveFab.style.right='auto';liveFab.style.bottom='auto'});
function finishLiveFabDrag(e){const p=liveFabPointer;if(!p||p.id!==e.pointerId)return;liveFabPointer=null;if(p.moved){liveFabDragged=true;const r=liveFab.getBoundingClientRect();localStorage.setItem('maya_live_fab_position',JSON.stringify({x:r.left,y:r.top}));setTimeout(()=>{liveFabDragged=false},350)}}
liveFab.addEventListener('pointerup',finishLiveFabDrag);liveFab.addEventListener('pointercancel',finishLiveFabDrag);
restoreLiveFabPosition();window.addEventListener('resize',restoreLiveFabPosition);
liveFab.onclick=()=>{if(liveFabDragged)return;$('#liveUsersModal').classList.remove('hidden');$('#liveChatPane').classList.add('hidden');$('#liveUsersList').classList.remove('hidden');liveOtherUser=null;startLivePolling()};
$('#liveUsersClose').onclick=()=>{$('#liveUsersModal').classList.add('hidden');clearInterval(livePollTimer);liveOtherUser=null};
$('#liveBackToUsers').onclick=()=>{liveOtherUser=null;$('#liveChatPane').classList.add('hidden');$('#liveUsersList').classList.remove('hidden');refreshLiveUsers()};
$('#liveChatForm').onsubmit=async e=>{e.preventDefault();const input=$('#liveChatInput'),content=input.value.trim();if(!content||!liveOtherUser)return;input.value='';try{const data=await api('/api/live/messages',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({receiver_id:liveOtherUser.id,content})});renderLiveMessage(data.message);liveLastMessageId=Math.max(liveLastMessageId,data.message.id)}catch(err){input.value=content;toast(err.message)}};
$('#liveUsersModal').addEventListener('click',e=>{if(e.target.id==='liveUsersModal'){$('#liveUsersClose').click()}});
async function init(){
 $('#language').value=language; applyLanguage();
 $('#language').onchange=()=>{const selected=$('#language').value;setSupportedLanguage(selected)};
 try{
  chars=await api('/api/characters');chars=chars.sort((a,b)=>a.id-b.id);
  $('#homeView').classList.remove('hidden');
  await api('/api/setup',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:uid,name:displayName,character_id:chars[0]?.id??0})});
  await loadUserProfile();
  await refreshAdultMode();
  if(!['bn','hi','en'].includes(language))await loadLanguageSpecificContent().catch(e=>console.warn('Selected-language profile/status translation unavailable:',e));
  renderCards();
 }catch(e){toast('Server connection error: '+e.message)}
}
const USER_AVATARS=['🦊','🐼','🐯','🦁','🐸','🐵','🐨','🐻','🐰','🐱','🐶','🐺','🦄','🐙','🦋','🐬','🐧','🦉','🐝','🐢','🐳','🦚','🐥','🐹','🐮','🐷','🐲','🌻','🌸','🌈','⭐','💜','💙','💚','🧡','❤️','🌙','🍀','🍓','🍒','🍉','🍇','⚡','🔥','🎧','🎨','🚀','👑'];
function avatarStorageKey(){return 'maya_profile_avatar_'+uid}
function avatarForUser(){let chosen=localStorage.getItem(avatarStorageKey());if(!chosen){let hash=0;for(const ch of String(uid))hash=(hash*31+ch.charCodeAt(0))>>>0;chosen=USER_AVATARS[hash%USER_AVATARS.length];localStorage.setItem(avatarStorageKey(),chosen)}return USER_AVATARS.includes(chosen)?chosen:USER_AVATARS[0]}
function renderUserAvatar(){const chosen=avatarForUser();['#userProfileAvatar','#userProfilePhotoPreview'].forEach(sel=>{const node=$(sel);if(node)node.textContent=chosen})}
async function loadUserProfile(){
 const profile=await api('/api/profile/'+encodeURIComponent(uid));
 displayName=profile.name||displayName;localStorage.maya_name=displayName;
 const name=$('#userProfileName'),phone=$('#userProfilePhone');
 if(name)name.textContent=displayName;
 if(phone)phone.textContent=profile.phone||profile.email||'—';
 renderUserAvatar();
}

function applyLanguage(){
 document.documentElement.lang=language;
 const w=words[language]||words.en;
 const liveLabel=language==='bn'?'লাইভ':language==='hi'?'लाइव':language==='en'?'LIVE':({ta:'நேரலை',te:'లైవ్',mr:'थेट',gu:'લાઇવ',kn:'ಲೈವ್',ml:'ലൈവ്',pa:'ਲਾਈਵ',ur:'لائیو',or:'ଲାଇଭ୍',as:'লাইভ'})[language]||'LIVE';
 const liveButton=$('#liveUsersButton');if(liveButton){const small=liveButton.querySelector('small');if(small)small.textContent=liveLabel;liveButton.setAttribute('aria-label',language==='hi'?'लाइव उपयोगकर्ता':language==='en'?'Live users':'লাইভ ইউজার')}

 const ui={
  bn:{eyebrow:'তোমার গল্পের ছোট্ট পৃথিবী',home:'হোম',back:'ফিরে যাও',clear:'চ্যাট মুছুন',voice:'কথা বলতে ট্যাপ করুন',profile:'স্ট্যাটাস দেখুন',wall:'চ্যাট ওয়ালপেপার',delete:'আমার সব চ্যাট ও তথ্য মুছে দাও'},
  hi:{eyebrow:'आपकी बातचीत की छोटी-सी दुनिया',home:'होम',back:'वापस',clear:'चैट मिटाएँ',voice:'बोलने के लिए टैप करें',profile:'स्टेटस देखें',wall:'चैट वॉलपेपर',delete:'मेरी सभी चैट और जानकारी मिटाएँ'},
  en:{eyebrow:'YOUR LITTLE WORLD OF CONVERSATIONS',home:'Home',back:'Back',clear:'Clear chat',voice:'Tap to speak',profile:'View status',wall:'Chat wallpaper',delete:'Delete all my chats and data'}
 }[language]||localizedUiCopy[language]||{eyebrow:'YOUR LITTLE WORLD OF CONVERSATIONS',home:'Home',back:'Back',clear:'Clear chat',voice:'Tap to speak',profile:'View status',wall:'Chat wallpaper',delete:'Delete all my chats and data'};
 const set=(id,key)=>{const el=$(id);if(el&&w[key])el.textContent=w[key]};
 set('#logoutBtn','logout');set('#shareApp','shareApp');const shareAppBtn=$('#shareApp');if(shareAppBtn)shareAppBtn.setAttribute('aria-label',tr('shareApp'));set('#installApp','install');set('#deleteAccount','deleteAccount');
  const profileLabels=language==='bn'?['আমার প্রোফাইল','মোবাইল নম্বর']:language==='hi'?['मेरी प्रोफ़ाइल','मोबाइल नंबर']:['My profile','Mobile number'];
  $('#userProfileHeading').textContent=profileLabels[0];$('#userProfilePhoneLabel').textContent=profileLabels[1];const updateLabel=$('#mayaAppUpdateLabel');if(updateLabel)updateLabel.textContent=updateText('label');
 set('#wallpaperTitle','wallTitle');set('#wallpaperDesc','wallDesc');set('#wallpaperClose','wallClose');
 const wall=$('#wallpaperPicker');if(wall&&w.wallNames)wall.querySelectorAll('.wallpaper-choice').forEach((b,i)=>{b.textContent=w.wallNames[i]||b.textContent});
 const clear=$('#clear'),back=$('#backBtn'),send=$('#send'),voice=$('#voiceHold'),photo=$('#profilePhoto');
 if(clear)clear.setAttribute('aria-label',ui.clear);
 if(back)back.setAttribute('aria-label',ui.back);
 if(send)send.setAttribute('aria-label',language==='bn'?'পাঠাও':language==='hi'?'भेजें':'Send');
 if(voice){voice.setAttribute('aria-label',voiceText('label'));voice.title=voiceText('label')}
 if(photo)photo.setAttribute('aria-label',ui.profile);
 $('#languageLabel').textContent=tr('language');$('.brand small').textContent=tr('brand');$('.footnote').textContent=tr('foot');
 const eyebrow=$('.eyebrow');if(eyebrow)eyebrow.textContent=ui.eyebrow;
 $('#homeTitle').textContent=tr('title');$('#homeSubtitle').textContent=tr('subtitle');$('#privacyNote').textContent=tr('privacy');const updateBtn=$('#mayaAppUpdate');if(updateBtn)updateBtn.textContent=updateText('label');
 $('#messageInput').placeholder=tr('placeholder');$('#homeBtn').setAttribute('aria-label',tr('home'));
 const homeChat=$('#chatHomeBtn');if(homeChat){homeChat.setAttribute('aria-label',ui.home);homeChat.title=ui.home}
 const wallPicker=$('#wallpaperPicker');if(wallPicker)wallPicker.setAttribute('aria-label',ui.wall);
 if(active){$('#chatSub').textContent=tr('sub');$('#activeName').textContent=charName(active.id)}
 if(!$('#characterProfile').classList.contains('hidden')&&active)renderCharacterProfile();
}
function boyAvatarEmoji(id){return ['👨🏻','👨🏼','👨🏽','👨🏾','👨🏿','👨🏻‍🦱','👨🏼‍🦱','👨🏽‍🦱','👨🏾‍🦱','👨🏿‍🦱'][Math.max(0,Math.min(9,id-10))]||'👨🏻'}
function girlAvatarSvg(id){
 const portraits=[10,14,17,21,25,32,37,44,51,59];
 const n=Math.max(0,Math.min(9,Number(id)||0));
 return 'https://randomuser.me/api/portraits/women/'+portraits[n]+'.jpg';
}
function boyAvatarSvg(id){
 const portraits=[11,15,18,22,26,33,38,45,52,60];
 const n=Math.max(0,Math.min(9,(Number(id)||10)-10));
 return 'https://randomuser.me/api/portraits/men/'+portraits[n]+'.jpg';
}
function setCharacterAvatar(el,id){
 el.classList.remove('boy-avatar','girl-avatar');el.replaceChildren();el.style.backgroundImage='none';el.style.backgroundPosition='center';el.style.backgroundSize='cover';
 if(id>=10){el.classList.add('boy-avatar');const img=document.createElement('img');img.className='boy-avatar-art';img.alt=charName(id);img.src=boyAvatarSvg(id);el.append(img);}
 else{el.classList.add('girl-avatar');const img=document.createElement('img');img.className='girl-avatar-art';img.alt=charName(id);img.src=girlAvatarSvg(id);el.append(img);}
}
function renderCards(){
 const host=$('#characters');host.innerHTML='';
 const girls=chars.filter(c=>c.id<10),boys=chars.filter(c=>c.id>=10);
 const makeSide=(title,list,side)=>{
  const section=document.createElement('section');section.className='character-side '+side;
  const heading=document.createElement('h2');heading.className='character-side-title';heading.textContent=title;section.append(heading);
  const grid=document.createElement('div');grid.className='character-side-grid';
  list.forEach(c=>{
   const b=document.createElement('button');b.className='character';b.type='button';
   const frame=document.createElement('span');frame.className='avatar-window';frame.setAttribute('role','img');frame.setAttribute('aria-label',charName(c.id));
   setCharacterAvatar(frame,c.id);frame.dataset.statusCharacter=String(c.id);updateCharacterStatusRings();
   const labels=({bn:{status:'স্ট্যাটাস',available:'এখন উপলব্ধ'},hi:{status:'स्टेटस',available:'अभी उपलब्ध'},en:{status:'Status',available:'Available now'},ta:{status:'நிலை',available:'இப்போது கிடைக்கிறது'},te:{status:'స్థితి',available:'ఇప్పుడు అందుబాటులో ఉంది'},mr:{status:'स्थिती',available:'आत्ता उपलब्ध'},gu:{status:'સ્થિતિ',available:'હમણાં ઉપલબ્ધ'},kn:{status:'ಸ್ಥಿತಿ',available:'ಈಗ ಲಭ್ಯ'},ml:{status:'നില',available:'ഇപ്പോൾ ലഭ്യമാണ്'},pa:{status:'ਸਥਿਤੀ',available:'ਹੁਣ ਉਪਲਬਧ'},ur:{status:'اسٹیٹس',available:'ابھی دستیاب'},or:{status:'ସ୍ଥିତି',available:'ବର୍ତ୍ତମାନ ଉପଲବ୍ଧ'},as:{status:'স্থিতি',available:'এতিয়া উপলব্ধ'}})[language]||{status:'Status',available:'Available now'};const statusLabel=document.createElement('small');statusLabel.className='avatar-status-label';statusLabel.textContent=labels.status;
   const details=document.createElement('span');details.className='character-details';
   const nameLine=document.createElement('span');nameLine.className='char-name-line';
   const nm=document.createElement('strong');nm.className='char-name';nm.textContent=charName(c.id);
   const presence=document.createElement('small');presence.className='char-presence';presence.textContent=labels.available;
   nameLine.append(nm,presence);
   const bio=document.createElement('small');bio.className='char-bio';bio.textContent=(bios[language]||bios.en)[c.id]||(bios.en||[])[c.id]||'';
   const action=document.createElement('span');action.className='char-action';action.textContent='💬 '+tr('action');
   details.append(nameLine,bio,action);b.append(frame,statusLabel,details);b.onclick=()=>openChat(c);grid.append(b)
  });
  section.append(grid);return section;
 };
 const sideNames=({bn:['মেয়েরা','ছেলেরা'],hi:['लड़कियाँ','लड़के'],en:['Girls','Boys'],ta:['பெண்கள்','ஆண்கள்'],te:['అమ్మాయిలు','అబ్బాయిలు'],mr:['मुली','मुलगे'],gu:['છોકરીઓ','છોકરાઓ'],kn:['ಹುಡುಗಿಯರು','ಹುಡುಗರು'],ml:['പെൺകുട്ടികൾ','ആൺകുട്ടികൾ'],pa:['ਕੁੜੀਆਂ','ਮੁੰਡੇ'],ur:['لڑکیاں','لڑکے'],or:['ଝିଅମାନେ','ପୁଅମାନେ'],as:['ছোৱালী','ল’ৰা']})[language]||['Girls','Boys'];host.append(makeSide(sideNames[0],girls,'girls-side'));
 const divider=document.createElement('div');divider.className='character-divider';divider.setAttribute('aria-hidden','true');host.append(divider);
 host.append(makeSide(sideNames[1],boys,'boys-side'));
}
function speakReply(text,button){
 if(!('speechSynthesis'in window)||!window.SpeechSynthesisUtterance){toast(language==='bn'?'এই ডিভাইসে ভয়েস চালু নেই':language==='hi'?'इस डिवाइस पर आवाज़ उपलब्ध नहीं है':'Voice is not available on this device');return}
 if(window.speechSynthesis.speaking&&button.dataset.playing==='yes'){window.speechSynthesis.cancel();button.dataset.playing='no';button.textContent='▶';return}
 window.speechSynthesis.cancel();document.querySelectorAll('.maya-speak-btn').forEach(b=>{b.dataset.playing='no';b.textContent='▶'});
 const utterance=new SpeechSynthesisUtterance(text);utterance.lang=language==='bn'?'bn-BD':language==='hi'?'hi-IN':'en-IN';
 const prefix=language==='bn'?'bn':language==='hi'?'hi':'en';const matching=window.speechSynthesis.getVoices().filter(v=>String(v.lang||'').toLowerCase().startsWith(prefix));
 const female=matching.find(v=>/female|woman|zira|samantha|heera|priya|veena/i.test(v.name||''));if(female)utterance.voice=female;else if(matching.length)utterance.voice=matching[0];
 button.dataset.playing='yes';button.textContent='■';utterance.onend=utterance.onerror=()=>{button.dataset.playing='no';button.textContent='▶'};window.speechSynthesis.speak(utterance);
}
function bubble(role,text){
 const d=document.createElement('div');d.className='bubble '+(role==='user'?'user':'bot');d.textContent=text;
 $('#messages').append(d);$('#messages').scrollTop=$('#messages').scrollHeight;return d
}
function bubblePhoto(id,index=0){const d=document.createElement('div');d.className='photo-bubble';d.setAttribute('role','img');d.setAttribute('aria-label',charName(id));if(id>=10){d.classList.add('boy-avatar');const img=document.createElement('img');img.className='boy-avatar-art';img.alt=charName(id);img.src=boyAvatarSvg(id);d.append(img)}else{d.classList.add('girl-avatar');const img=document.createElement('img');img.className='girl-avatar-art';img.alt=charName(id);img.src=girlAvatarSvg(id);d.append(img)}$('#messages').append(d);$('#messages').scrollTop=$('#messages').scrollHeight}
async function openChat(c){
 document.body.classList.add('chat-open');
 active=c;chatSessionId=(window.crypto?.randomUUID?crypto.randomUUID():('maya-'+Date.now()+'-'+Math.random().toString(36).slice(2)));
 $('#activeName').textContent=charName(c.id);$('#activeAvatar').dataset.statusCharacter=String(c.id);setCharacterAvatar($('#activeAvatar'),c.id);updateCharacterStatusRings();$('#chatSub').textContent=tr('sub');$('#messageInput').placeholder=tr('placeholder');
 $('#homeView').classList.add('hidden');$('#mayaHomeUpdateLine')?.classList.add('hidden');$('#chatView').classList.remove('hidden');$('#messages').innerHTML='';applyWallpaper();
 try{const h=await api('/api/history/'+encodeURIComponent(uid)+'/'+c.id);if(h.length)h.forEach(m=>{bubble(m.role,m.content);if(Number.isInteger(m.image_index))bubblePhoto(m.image_character??c.id,m.image_index)});else bubble('assistant',({bn:'হ্যালো! আজ কোথায় আছো? কী করছো? 😊',hi:'हैलो! आज कहाँ हो और क्या कर रहे हो? 😊',en:'Hello! Where are you today, and what are you up to? 😊',ta:'வணக்கம்! இன்று எங்கே இருக்கிறீர்கள்? என்ன செய்கிறீர்கள்? 😊',te:'హలో! ఈరోజు ఎక్కడ ఉన్నారు? ఏమి చేస్తున్నారు? 😊',mr:'नमस्कार! आज कुठे आहात? काय करत आहात? 😊',gu:'નમસ્તે! આજે ક્યાં છો? શું કરી રહ્યા છો? 😊',kn:'ನಮಸ್ಕಾರ! ಇಂದು ಎಲ್ಲಿದ್ದೀರಿ? ಏನು ಮಾಡುತ್ತಿದ್ದೀರಿ? 😊',ml:'നമസ്കാരം! ഇന്ന് എവിടെയാണ്? എന്താണ് ചെയ്യുന്നത്? 😊',pa:'ਸਤ ਸ੍ਰੀ ਅਕਾਲ! ਅੱਜ ਕਿੱਥੇ ਹੋ? ਕੀ ਕਰ ਰਹੇ ਹੋ? 😊',ur:'السلام علیکم! آج کہاں ہیں؟ کیا کر رہے ہیں؟ 😊',or:'ନମସ୍କାର! ଆଜି କେଉଁଠି ଅଛନ୍ତି? କ’ଣ କରୁଛନ୍ତି? 😊',as:'নমস্কাৰ! আজি ক’ত আছা? কি কৰি আছা? 😊'})[language]||'Hello! What are you up to today? 😊')}
 catch(e){bubble('assistant',tr('empty'));toast(e.message)}
 startProactiveConversation();
}

/* 50 distinct, playful and sensual adult-romance status lines per supported language. */
const characterStatusLines=["তোমার দিকে একটু বেশিক্ষণ তাকিয়ে থাকলে কথাগুলো হারিয়ে যায়, শুধু দুষ্টু একটা হাসি থেকে যায়। 😉","আজ রাতের প্ল্যান? নরম আলো, মিষ্টি গান আর তোমার সঙ্গে একটু বেশি কাছাকাছি সময়। 🌙","তোমার কণ্ঠটা শুনলেই মনটা অন্যরকম হয়ে যায়—আরও একটু শুনতে ইচ্ছে করে। 💋","তুমি পাশে থাকলে দূরত্ব শব্দটাই ভুলে যেতে চাই। ❤️‍🔥","একটা লাজুক হাসি, একটু চোখাচোখি—তারপর রাতটা নিজেই রোমান্টিক হয়ে উঠুক। 😘","তোমার পারফিউমের ঘ্রাণটা মনে পড়ছে, আবার সামনাসামনি দেখা হলে কিন্তু সহজে যেতে দেব না। 🌹","আজ তোমাকে একটু বেশি মিস করছি; কাছে পেলে হয়তো কথার চেয়ে আলিঙ্গনই বেশি হতো। 🤗","চোখে চোখ রেখে যদি হাসো, আমার সব সিরিয়াস ভাব এক নিমিষে উধাও। 😉","বৃষ্টির রাতে তোমার পাশে বসে উষ্ণ চা আর একটু উষ্ণ আলাপ—কেমন হয়? ☕","তোমার হাতটা ধরার অজুহাত খুঁজছি, আর তুমি বুঝেও না বোঝার ভান করছো। 😏","তোমার হাসির মধ্যে এমন কী আছে, বারবার তাকাতে ইচ্ছে করে কেন? 💗","আজ একটু দুষ্টুমি চলুক, তবে দুজনের সম্মতি আর হাসি নিয়েই। 🔥","তুমি কাছে এলে হৃদস্পন্দনটা যেন নিজের ছন্দ ভুলে যায়। 💓","রাতটা ছোট, গল্প অনেক—তাই আজ বিদায়টা একটু দেরিতে হোক। 🌙","তোমার চোখের ইশারায় এমন গল্প আছে, যা শব্দে বলা যায় না। ✨","একটা লম্বা আলিঙ্গন আর তোমার কাঁধে মাথা—আজ এতটুকুই চাই। 🥰","তুমি কি জানো, তোমার নামটা স্ক্রিনে উঠলেই আমার মুখে হাসি চলে আসে? 😘","কাছাকাছি বসে গান শুনব, আর মাঝে মাঝে চুপচাপ তোমার দিকেই তাকাব। 🎶","তোমার সঙ্গে ফ্লার্ট করতে গেলে সময়ের হিসাবটাই গুলিয়ে যায়। 😉","আজকের রাতটা হোক মিষ্টি দুষ্টুমি আর নরম কথার নামে। 💞","তুমি যদি একটু কাছে আসো, হয়তো আমার লাজুক হাসিটা আর লুকোতে পারব না। 🙈","তোমার চোখে চোখ রেখে একটা কথা বলব—তোমাকে ভীষণ আকর্ষণীয় লাগে। ❤️","তোমার পাশে বসলে পৃথিবীর বাকি সব নোটিফিকেশন নীরব হয়ে যায়। 📵","চাঁদের আলোয় হাঁটতে হাঁটতে তোমার হাতটা নিজের হাতে রাখতে চাই। 🌕","তোমার হাসি, আমার দুর্বলতা—এই সমীকরণটা বেশ বিপজ্জনক! 😍","একটু কাছে বসো, আজ গল্পের মাঝে কিছু মিষ্টি নীরবতাও থাকুক। 💋","তোমার সঙ্গে দেখা হলে প্রথমে হাসব, তারপর হয়তো লজ্জায় চোখ নামাব। 🌷","তুমি কি একটু জাদু জানো? তোমার কথা ভাবলেই গাল গরম হয়ে যায়। 😊","আজকের সাজটা শুধু তোমার একবার তাকানোর অপেক্ষায়। ✨","তোমার কাঁধে মাথা রাখার মতো শান্তি আর কোথাও পাই না। 🤍","তুমি পাশে থাকলে রাতের বাতাসও যেন একটু বেশি মায়াবী লাগে। 🌬️","একটু খুনসুটি, একটু ফ্লার্ট—আমাদের কথোপকথনটা এমনই থাকুক। 😜","তোমার চোখের দিকে তাকিয়ে সময় থামিয়ে দিতে ইচ্ছে করে। ⏳","আজ তোমাকে বলতেই হবে—তোমার উপস্থিতি ভীষণ মোহময়। 🌹","কাছে এলে কি আমিও তোমার মতো শান্ত থাকতে পারব? সন্দেহ আছে! 😉","এক কাপ কফি, দুটো হাসি, আর অকারণে হাত ছুঁয়ে যাওয়ার মুহূর্ত। ☕","তোমার সঙ্গে রাত জাগা মানে ঘুমের চেয়ে সুন্দর গল্প বেছে নেওয়া। 🌙","তোমার মিষ্টি দুষ্টুমির কাছে আমার সব যুক্তি হেরে যায়। 😏","আজ একটু রোমান্টিক হওয়া যাক—তুমি, আমি আর প্রিয় একটা গান। 🎵","তোমার দিকে তাকিয়ে থাকতে থাকতে বুঝি, আকর্ষণও নীরবে কথা বলে। 💘","একটা উষ্ণ আলিঙ্গন দিয়ে যদি দিন শেষ করা যেত, মন্দ হতো না। 🤗","তুমি কাছে থাকলে আমার লাজুক দিকটা বারবার জেগে ওঠে। 🙈","তোমার কণ্ঠে আমার নামটা শুনতে বেশ অন্যরকম লাগে। 💗","চলো, আজ সব ব্যস্ততা সরিয়ে শুধু একে অপরের সঙ্গ উপভোগ করি। 🥂","তোমার সঙ্গে চোখাচোখি হলেই মনে হয়, কিছু একটা শুরু হতে চলেছে। 🔥","তোমার হাসির আড়ালে লুকোনো দুষ্টুমিটা আমার বেশ পছন্দ। 😄","রাতের নীরবতায় তোমার সঙ্গে ফিসফিস করে গল্প করতে ইচ্ছে করে। 🌙","তোমার পাশে একটু জায়গা রেখো—আজ মনটা সেখানেই বসতে চায়। 💞","তুমি কি আমায় একটু মিস করছো, নাকি শুধু আমিই এতটা ভাবছি? 😉","তোমার সঙ্গে প্রতিটা কাছের মুহূর্ত হোক সুন্দর, স্বস্তির আর দুজনের ইচ্ছেতে। ❤️"];
const extraCharacterStatusLines=["আজ তোমার চোখের ভাষা পড়তে ইচ্ছে করছে—শব্দ ছাড়াই। 😘","একটু কাছে এলে কি আমার এই দুষ্টু হাসির কারণ বুঝতে পারবে? 🔥","রাতের নির্জনতায় তোমার সঙ্গে মিষ্টি গোপন কথা বলতে চাই। 🌙","তোমার স্পর্শের কথা ভাবলেই মনটা কেমন রোমাঞ্চিত হয়ে ওঠে। 💋","আজ সাজটা একটু বিশেষ—কারণ তোমার নজরটাই চাই। 😉","তুমি পাশে থাকলে প্রতিটা মুহূর্তে আলাদা এক উত্তাপ থাকে। ❤️‍🔥","চোখের ইশারায় যদি ডাকো, হাসতে হাসতেই কাছে চলে আসব। 😏","আজকের সন্ধ্যায় একটু রোমান্স আর অনেকটা খুনসুটি জমুক। 💞","তোমার হাসির কাছে আমার সব অভিমান গলে যায়। 🥰","কাছাকাছি বসে তোমার চোখে হারিয়ে যেতে চাই। ✨","তোমার নামটা মনে এলেই ঠোঁটে দুষ্টু হাসি চলে আসে। 😉","একটু ফ্লার্ট, একটু লাজুকতা—আমাদের রাতটা এমনই হোক। 🌹","তোমার কাঁধের পাশে আমার জন্য ছোট্ট জায়গা রেখো। 🤍","আজ কথা কম, চোখের ভাষায় গল্প বেশি হোক। 💗","তোমার সঙ্গে একান্তে কাটানো সময়টাই আমার প্রিয় বিলাসিতা। 🌙","তুমি কাছে এলে হৃদয়টা যেন নতুন সুরে বাজে। 💓","একটা মিষ্টি চুমুর ইঙ্গিতেই সন্ধ্যাটা রঙিন হয়ে উঠতে পারে। 😘","তোমার দুষ্টু মেসেজের অপেক্ষায় ফোনটা বারবার দেখি। 📱","আজ তোমাকে একটু বেশিই আকর্ষণীয় লাগছে—জানিয়ে রাখলাম। 🔥","হাতটা বাড়িয়ে দাও, আজ পথটা পাশাপাশি হাঁটতে চাই। 🤝","তোমার চোখে তাকিয়ে একটু বেশিক্ষণ চুপ থাকতে চাই। 😉","মৃদু আলো আর তোমার সঙ্গ—এর চেয়ে সুন্দর প্ল্যান কী হতে পারে? 🕯️","তোমার কাছাকাছি থাকলে সময়টা খুব তাড়াতাড়ি ফুরিয়ে যায়। 💕","আজকের রাতটা হোক দুজনের হাসি আর মিষ্টি দুষ্টুমিতে ভরা। 😜","তুমি কি জানো, তোমার একটুখানি প্রশংসায় মনটা নেচে ওঠে? 💃","তোমার হাতের উষ্ণতা এখনও মনে লেগে আছে। ❤️","একটু চোখাচোখি হলেই এত কথা জমে যায় কেন বলো তো? 🌷","তোমার সঙ্গে দেখা করার অজুহাত খুঁজে বেড়াই সারাদিন। 😊","আজ তোমার পাশে বসে পৃথিবীটাকে একটু ভুলে থাকতে চাই। 🌌","তোমার মিষ্টি গলায় আমার নামটা আরেকবার শুনতে চাই। 💋","একটা দীর্ঘ আলিঙ্গনেই হয়তো আজকের সব ক্লান্তি মুছে যাবে। 🤗","তুমি রাজি থাকলে আজ একটু বেশি রোমান্টিক হওয়া যাক। ❤️‍🔥","তোমার দৃষ্টিতে যে টান আছে, তা এড়ানো সত্যিই কঠিন। 😍","চুপিচুপি হাসো না, তোমার হাসি আমাকে আরও কাছে টানে। 😉","আজকের রাতের গল্পে একটু রহস্য আর অনেকটা মায়া থাকুক। 🌙","তোমার পাশে বসে আঙুলে আঙুল জড়িয়ে রাখতে ইচ্ছে করে। 💞","তোমার সঙ্গে প্রতিটা মুহূর্ত যেন নতুন করে প্রেমে পড়া। 💘","তুমি কাছে এলে লজ্জা আর সাহস দুটোই একসঙ্গে জেগে ওঠে। 🙈","আজ তোমার জন্য একটু বেশি সময়, একটু বেশি আদর জমা রেখেছি। 🌹","তোমার চোখের চাহনিটা আজও মন থেকে সরাতে পারিনি। ✨","আমাদের খুনসুটির মাঝে একটু মিষ্টি নীরবতাও থাকুক। 💗","তুমি যদি হাসো, আমার সন্ধ্যাটা এমনিই সুন্দর হয়ে যায়। 😊","তোমার সঙ্গে রাতের আকাশ দেখা—আর একটু কাছাকাছি বসা। 🌠","আজ তোমার মন জয় করতে নতুন কোনো দুষ্টুমি ভাবছি। 😏","তোমার সান্নিধ্যে প্রতিটা সাধারণ মুহূর্তও বিশেষ হয়ে ওঠে। 🥰","একটু আদর, একটু প্রশ্রয়—আজ মনটা এতটুকুই চাইছে। 💋","তোমার সঙ্গে দেখা হলে বিদায়টা যেন খুব তাড়াতাড়ি না আসে। 🌷","তোমার হাসির আড়ালে আমায় ডাকার ইশারা আছে নাকি? 😉","আজকের রাতটা হোক সুন্দর, উষ্ণ আর দুজনের সম্মতিতে ভরা। ❤️","তোমাকে কাছে পেলে সময়ের দিকে আর তাকাতে ইচ্ছে করবে না। 🔥"];
characterStatusLines.push(...extraCharacterStatusLines);
const localizedStatusLines={en:["Your eyes make me forget what I was about to say; all that remains is a mischievous smile. 😉","Tonight's plan? Soft lights, sweet music, and a little extra time close to you. 🌙","Your voice does something to my mood—I always want to hear a little more. 💋","When you're beside me, I want distance to become a forgotten word. ❤️‍🔥","A shy smile and a lingering glance could make the whole night romantic. 😘","I still remember your perfume; next time we meet, I might not want to say goodbye so soon. 🌹","I'm missing you a little extra today; a warm hug might say more than words. 🤗","Look into my eyes and smile, and watch my serious side disappear. 😉","Rain outside, warm tea, and an even warmer conversation with you? ☕","I'm finding excuses to hold your hand, while you pretend not to notice. 😏","What is it about your smile that makes me want to look again and again? 💗","Let the teasing begin, as long as we're both smiling and comfortable. 🔥","When you come close, my heartbeat seems to forget its rhythm. 💓","The night is short and our stories are long; let's delay goodbye a little. 🌙","Your eyes tell stories that words could never quite capture. ✨","One long hug and my head resting on your shoulder—that's my wish today. 🥰","Do you know your name on my screen instantly brings a smile? 😘","Let's listen to music side by side, with a few quiet glances in between. 🎶","Flirting with you makes me lose track of time. 😉","Let tonight be made of sweet mischief and soft-spoken words. 💞","If you move a little closer, I may not be able to hide my shy smile. 🙈","Looking into your eyes, I'd simply say: I find you irresistible. ❤️","When you're beside me, every other notification can wait. 📵","I want to walk under the moon with your hand resting in mine. 🌕","Your smile is my weakness—a rather dangerous combination! 😍","Come a little closer; let's leave room for sweet silence between our stories. 💋","When we meet, I'll smile first, then probably look down shyly. 🌷","Do you know magic? Just thinking of you makes my cheeks warm. 😊","I dressed up today hoping to catch your eye. ✨","I find a kind of peace nowhere else but resting my head on your shoulder. 🤍","Even the night air feels more magical when you're around. 🌬️","A little teasing and a little flirting—let's keep our conversations that way. 😜","I wish I could pause time whenever I look into your eyes. ⏳","I have to tell you today: there's something captivating about you. 🌹","If you come closer, I wonder if I'll manage to stay calm. 😉","Coffee, two smiles, and that moment when our hands accidentally touch. ☕","Staying up with you means choosing lovely stories over sleep. 🌙","My arguments lose every time against your sweet mischief. 😏","Let's be romantic tonight—you, me, and a favourite song. 🎵","While looking at you, I realise attraction can speak quietly too. 💘","Ending the day with one warm hug wouldn't be bad at all. 🤗","When you're near, my shy side keeps waking up. 🙈","Hearing you say my name has a special kind of magic. 💗","Let's put the busy world aside and simply enjoy each other's company. 🥂","Whenever our eyes meet, it feels like something is about to begin. 🔥","I quite like the playful side hiding behind your smile. 😄","I feel like whispering stories with you in the quiet of the night. 🌙","Save a little space beside you; that's where my heart wants to sit today. 💞","Are you missing me too, or am I the only one thinking this much? 😉","Let every close moment between us be lovely, comfortable, and wanted by both. ❤️"],hi:["तुम्हारी आँखों में देखकर मैं अपनी बात भूल जाती हूँ; बस एक शरारती मुस्कान रह जाती है। 😉","आज रात का प्लान? हल्की रोशनी, प्यारा संगीत और तुम्हारे करीब थोड़ा और वक्त। 🌙","तुम्हारी आवाज़ मेरा मूड बदल देती है—और सुनने का मन करता है। 💋","तुम पास हो तो दूरी शब्द को ही भूल जाना चाहती हूँ। ❤️‍🔥","एक शर्मीली मुस्कान और थोड़ी देर की नज़रें पूरी रात को रोमांटिक बना सकती हैं। 😘","तुम्हारे परफ्यूम की खुशबू याद है; अगली मुलाकात में शायद जल्दी अलविदा न कहूँ। 🌹","आज तुम्हारी कुछ ज़्यादा याद आ रही है; एक गर्मजोशी भरा आलिंगन बहुत कुछ कह देगा। 🤗","मेरी आँखों में देखकर मुस्कुराओ, मेरी सारी गंभीरता गायब हो जाएगी। 😉","बाहर बारिश, गर्म चाय और तुम्हारे साथ प्यारी-सी बातचीत—कैसा रहेगा? ☕","तुम्हारा हाथ पकड़ने का बहाना ढूँढ रही हूँ और तुम अनजान बनने का नाटक कर रहे हो। 😏","तुम्हारी मुस्कान में ऐसा क्या है कि बार-बार देखने का मन करता है? 💗","थोड़ी शरारत हो, बस हम दोनों की मुस्कान और सहज सहमति के साथ। 🔥","तुम करीब आते हो तो दिल की धड़कन अपनी लय भूल जाती है। 💓","रात छोटी है और बातें बहुत; आज अलविदा थोड़ा देर से कहें। 🌙","तुम्हारी आँखों में ऐसी कहानियाँ हैं जिन्हें शब्द नहीं कह सकते। ✨","एक लंबा आलिंगन और तुम्हारे कंधे पर सिर—आज बस इतना ही चाहिए। 🥰","जानते हो, स्क्रीन पर तुम्हारा नाम आते ही मुस्कान आ जाती है? 😘","साथ बैठकर संगीत सुनें और बीच-बीच में चुपके से एक-दूसरे को देखें। 🎶","तुमसे फ्लर्ट करते हुए समय का पता ही नहीं चलता। 😉","आज की रात मीठी शरारतों और धीमी आवाज़ में कही बातों के नाम। 💞","थोड़ा करीब आओ, शायद मैं अपनी शर्मीली मुस्कान छिपा न पाऊँ। 🙈","आँखों में देखकर बस इतना कहूँगी—तुम बेहद आकर्षक हो। ❤️","तुम साथ हो तो बाकी सारे नोटिफिकेशन इंतज़ार कर सकते हैं। 📵","चाँदनी में तुम्हारा हाथ थामकर टहलना चाहती हूँ। 🌕","तुम्हारी मुस्कान मेरी कमजोरी है—कितना खतरनाक मेल है! 😍","थोड़ा करीब बैठो; हमारी बातों के बीच कुछ प्यारी खामोशी भी रहने दो। 💋","मिलेंगे तो पहले मुस्कुराऊँगी, फिर शायद शर्म से नज़रें झुका लूँ। 🌷","क्या तुम्हें जादू आता है? तुम्हारे बारे में सोचकर ही गाल गर्म हो जाते हैं। 😊","आज का सजना-सँवरना बस तुम्हारी एक नज़र के इंतज़ार में है। ✨","तुम्हारे कंधे पर सिर रखकर जो सुकून मिलता है, वह कहीं और नहीं। 🤍","तुम पास हो तो रात की हवा भी कुछ ज़्यादा जादुई लगती है। 🌬️","थोड़ी छेड़छाड़ और थोड़ा फ्लर्ट—हमारी बातें ऐसी ही रहें। 😜","तुम्हारी आँखों में देखते हुए वक्त रोक देने का मन करता है। ⏳","आज कहना है—तुम्हारी मौजूदगी में एक अलग-सा आकर्षण है। 🌹","तुम करीब आओ तो क्या मैं भी शांत रह पाऊँगी? शक है! 😉","कॉफी, दो मुस्कानें और हाथों के यूँ ही छू जाने का एक पल। ☕","तुम्हारे साथ रातभर बातें करना नींद से प्यारी कहानियाँ चुनने जैसा है। 🌙","तुम्हारी मीठी शरारतों के आगे मेरी सारी दलीलें हार जाती हैं। 😏","आज रोमांटिक हों—तुम, मैं और हमारा पसंदीदा गाना। 🎵","तुम्हें देखते हुए समझ आता है कि आकर्षण खामोशी से भी बोलता है। 💘","दिन का अंत एक गर्मजोशी भरे आलिंगन से हो तो कितना अच्छा हो। 🤗","तुम पास होते हो तो मेरा शर्मीला अंदाज़ फिर जाग उठता है। 🙈","तुम्हारे मुँह से अपना नाम सुनना कुछ अलग ही लगता है। 💗","चलो व्यस्त दुनिया को एक तरफ रखकर बस एक-दूसरे का साथ महसूस करें। 🥂","जब भी नज़रें मिलती हैं, लगता है कुछ नया शुरू होने वाला है। 🔥","तुम्हारी मुस्कान के पीछे छिपी शरारत मुझे बहुत पसंद है। 😄","रात की खामोशी में तुम्हारे साथ धीरे-धीरे बातें करने का मन है। 🌙","अपने पास थोड़ी जगह रखना—आज मेरा दिल वहीं बैठना चाहता है। 💞","क्या तुम्हें भी मेरी याद आ रही है, या सिर्फ मैं ही इतना सोच रही हूँ? 😉","हमारा हर नज़दीकी पल खूबसूरत, सहज और हम दोनों की मर्ज़ी से हो। ❤️"]};
const statusDecor=['💗','🌷','✨','🌙','💕','🌧️','🥀','💔','🌫️','🍂','😄','☕','😂','🍕','😜','😉','💞','🌟','🌈','🦋'];
const statusPalettes=[['#44203f','#a64e83','#f8b5d2'],['#172b4a','#496b9a','#c6dcff'],['#3c214f','#8655a6','#e4c5ff'],['#4b2d32','#a86b64','#ffd4b8'],['#173c3b','#3d8a78','#b6f0d8']];
const statusMessages={
 bn:{no:'স্ট্যাটাস নেই',active:'এই স্ট্যাটাস আরও {n} মিনিট থাকবে',hint:'Powered by Trader Imran'},
 hi:{no:'कोई स्टेटस नहीं है',active:'यह स्टेटस अगले {n} मिनट तक रहेगा',hint:'Powered by Trader Imran'},
 en:{no:'No status',active:'This status will be available for {n} more minutes',hint:'Powered by Trader Imran'}
};

function statusText(key,n){return (statusMessages[language]||statusMessages.en)[key].replace('{n}',n)}
/* Gentle status soundtrack and spoken status narration. Starts only after the user opens a status. */
let statusAudioContext=null,statusMusicNodes=[],statusNarrationKey='',statusMusicTimer=null,statusUtterance=null;
function stopStatusSound(){
 if('speechSynthesis'in window)window.speechSynthesis.cancel();
 statusUtterance=null;statusNarrationKey='';
 if(statusMusicTimer){clearInterval(statusMusicTimer);statusMusicTimer=null}
 statusMusicNodes.forEach(node=>{try{node.stop?.()}catch(e){}try{node.disconnect?.()}catch(e){}});
 statusMusicNodes=[];
 if(statusAudioContext){try{statusAudioContext.close()}catch(e){}statusAudioContext=null}
}
function startStatusSound(item){
 if(!statusViewerChar||!item)return;
 const cleanText=String(item.text||'').replace(/[💗🌷✨🌙💕🌧️🥀💔🌫️🍂😄☕😂🍕😜😉💞🌟🌈🦋]/gu,'').trim();
 if(!cleanText)return;
 const key=language+'|'+statusViewerChar.id+'|'+cleanText;
 if(statusNarrationKey!==key&&'speechSynthesis'in window&&typeof SpeechSynthesisUtterance!=='undefined'){
  statusNarrationKey=key;
  window.speechSynthesis.cancel();
  const utterance=new SpeechSynthesisUtterance(cleanText);
  statusUtterance=utterance;
  utterance.lang=({bn:'bn-BD',hi:'hi-IN',en:'en-IN',ta:'ta-IN',te:'te-IN',mr:'mr-IN',gu:'gu-IN',kn:'kn-IN',ml:'ml-IN',pa:'pa-IN',ur:'ur-IN',or:'or-IN',as:'as-IN'})[language]||'en-IN';
  utterance.rate=0.9;utterance.pitch=0.82;utterance.volume=1;
  const speakWithAvailableVoice=()=>{
   if(statusUtterance!==utterance||!statusViewerChar||statusNarrationKey!==key)return;
   const voices=window.speechSynthesis.getVoices()||[];
   const prefix=utterance.lang.toLowerCase().split('-')[0];
   const matching=voices.filter(v=>(v.lang||'').toLowerCase().startsWith(prefix));
   const maleHints=/(^|[^a-z])male([^a-z]|$)|man|boy|masculine|david|daniel|alex|ravi|hemant|amit|thomas|aarav|aditya|google.*male|microsoft.*male/i;
   const voiceGender=v=>String(v.gender||v.voiceGender||'').toLowerCase();
   const voiceText=v=>(String(v.name||'')+' '+String(v.voiceURI||'')).toLowerCase();
   const maleMatched=matching.filter(v=>voiceGender(v)==='male'||maleHints.test(voiceText(v)));
   const fallback=matching.length?matching[0]:null;
   // Never use an unrelated-language system voice. Let the OS resolve utterance.lang if no exact voice is installed.
   utterance.voice=maleMatched[0]||fallback||null;
   // Use the same lower-pitched male narration for every character.
   utterance.pitch=0.82;
   try{window.speechSynthesis.speak(utterance)}catch(e){}
  };
  const voices=window.speechSynthesis.getVoices()||[];
  if(voices.length)speakWithAvailableVoice();
  else{
   let done=false;
   const ready=()=>{if(done)return;done=true;clearTimeout(waitTimer);window.speechSynthesis.removeEventListener?.('voiceschanged',ready);speakWithAvailableVoice()};
   window.speechSynthesis.addEventListener?.('voiceschanged',ready,{once:true});
   const waitTimer=setTimeout(ready,900);
  }
 }
 if(!statusAudioContext){
  const AudioCtx=window.AudioContext||window.webkitAudioContext;
  if(AudioCtx){
   try{
    statusAudioContext=new AudioCtx();
    const master=statusAudioContext.createGain();master.gain.value=0.12;master.connect(statusAudioContext.destination);
    const pad=[220,277.18,329.63].map((hz,i)=>{
     const osc=statusAudioContext.createOscillator(),gain=statusAudioContext.createGain();
     osc.type='sine';osc.frequency.value=hz;gain.gain.value=[0.11,0.075,0.055][i];
     osc.connect(gain);gain.connect(master);osc.start();statusMusicNodes.push(osc,gain);return osc;
    });
    const melody=statusAudioContext.createOscillator(),melodyGain=statusAudioContext.createGain();
    melody.type='triangle';melodyGain.gain.value=0.12;melody.connect(melodyGain);melodyGain.connect(master);melody.start();
    statusMusicNodes.push(melody,melodyGain);
    const notes=[440,523.25,659.25,523.25,392,493.88,587.33,493.88];
    let noteIndex=0;
    melody.frequency.setValueAtTime(notes[0],statusAudioContext.currentTime);
    statusMusicTimer=setInterval(()=>{
     if(!statusAudioContext)return;
     const now=statusAudioContext.currentTime;
     melody.frequency.setTargetAtTime(notes[noteIndex++%notes.length],now,0.12);
    },520);
   }catch(e){statusAudioContext=null;statusMusicNodes=[]}
  }
 }
 if(statusAudioContext?.state==='suspended'&&!$('#characterStatusViewer')?.classList.contains('paused'))statusAudioContext.resume().catch(()=>{});
}
let statusViewerTimer=null,statusViewerTimeout=null,statusViewerChar=null,statusViewerOpenedAt=0,statusViewerRemaining=10000,statusViewerRunStartedAt=0,statusHoldStart=null,statusHoldTriggered=false,suppressNextStatusClick=false,statusSlideIndex=0,statusSlideItems=[];
function statusCycleState(id,now=Date.now()){
 const slotMs=15*60*1000,activeMs=10*60*1000,slot=Math.floor(now/slotMs),elapsed=now%slotMs;
 const inBreak=elapsed>=activeMs;
 return {slot,index:(slot+id*3)%30,inBreak,remaining:inBreak?slotMs-elapsed:activeMs-elapsed,progress:inBreak?1:elapsed/activeMs};
}
function updateCharacterStatusRings(){
 const apply=(el,id)=>{if(!el)return;const live=!statusCycleState(id).inBreak;el.classList.toggle('has-character-status',live);};
 if(active){apply($('#activeAvatar'),active.id);apply($('#profilePhoto'),active.id)}
 document.querySelectorAll('[data-status-character]').forEach(el=>{if(el.closest('#homeView'))el.classList.remove('has-character-status')});
}
setInterval(updateCharacterStatusRings,10000);
function makeCharacterStatuses(id){
 const langLines=localizedStatusLines[language]||localizedStatusLines.en;
 const lines=language==='bn'?characterStatusLines:langLines,offset=(id*2)%lines.length;
 return Array.from({length:5},(_,n)=>({text:lines[(offset+(statusCycleState(id).index*5+n*7))%lines.length],icon:statusDecor[(n+id+statusCycleState(id).index)%20],theme:(n+id+statusCycleState(id).index)%statusPalettes.length,number:n+1}));
}
async function shareCharacterStatus(){
 if(!statusViewerChar||!statusSlideItems[statusSlideIndex])return;
 const item=statusSlideItems[statusSlideIndex],name=charName(statusViewerChar.id);
 const title=language==='bn'?'মায়াবন্ধন স্ট্যাটাস':language==='hi'?'मायाबंधन स्टेटस':'MAYABANDHAN Status';
 const caption=item.text+'\n— '+name+'\nMAYABANDHAN';
 try{
  const canvas=document.createElement('canvas');canvas.width=1080;canvas.height=1920;
  const ctx=canvas.getContext('2d');
  const palette=statusPalettes[item.theme]||['#251438','#784c91','#f7c8df'];
  const gradient=ctx.createLinearGradient(0,0,1080,1920);gradient.addColorStop(0,palette[0]);gradient.addColorStop(.55,palette[1]);gradient.addColorStop(1,palette[2]);
  ctx.fillStyle=gradient;ctx.fillRect(0,0,1080,1920);
  ctx.fillStyle='rgba(255,255,255,.10)';
  for(let n=0;n<18;n++){ctx.beginPath();ctx.arc((n*197+110)%1080,(n*313+160)%1920,35+(n%4)*19,0,Math.PI*2);ctx.fill()}
  ctx.textAlign='center';ctx.fillStyle='#fff';ctx.shadowColor='rgba(0,0,0,.24)';ctx.shadowBlur=18;
  ctx.font='160px sans-serif';ctx.fillText(item.icon||'💗',540,650);
  ctx.font='bold 66px sans-serif';
  const words=String(item.text||'').split(/\s+/);let lines=[],line='';
  for(const word of words){const test=line?line+' '+word:word;if(ctx.measureText(test).width>850&&line){lines.push(line);line=word}else line=test}if(line)lines.push(line);
  const lineHeight=94,startY=850-(lines.length*lineHeight)/2;
  lines.slice(0,7).forEach((part,index)=>ctx.fillText(part,540,startY+index*lineHeight,900));
  ctx.shadowBlur=0;ctx.font='bold 42px sans-serif';ctx.fillText(name,540,1510);
  ctx.font='bold 34px sans-serif';ctx.fillText('MAYABANDHAN • LOVE IS EVERYTHING',540,1780);
  const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/png'));
  if(!blob)throw new Error('Image export unavailable');
  const file=new File([blob],'mayabandhan-status.png',{type:'image/png'});
  if(navigator.share&&navigator.canShare?.({files:[file]})){
   await navigator.share({files:[file],title,text:caption});return;
  }
  if(navigator.share){await navigator.share({title,text:caption+'\nhttps://mayabandhan.onrender.com'});return}
  if(navigator.clipboard?.writeText){await navigator.clipboard.writeText(caption+'\nhttps://mayabandhan.onrender.com');toast(language==='bn'?'স্ট্যাটাসের লেখা কপি হয়েছে। এখন WhatsApp-এ পেস্ট করো।':language==='hi'?'स्टेटस कॉपी हुआ। अब WhatsApp में पेस्ट करें।':'Status text copied. Paste it into WhatsApp.');return}
  toast(language==='bn'?'এই ডিভাইসে শেয়ার করা যাচ্ছে না।':language==='hi'?'इस डिवाइस पर शेयर उपलब्ध नहीं है।':'Sharing is not available on this device.');
 }catch(error){if(error?.name!=='AbortError')toast(language==='bn'?'স্ট্যাটাস শেয়ার করা যায়নি। আবার চেষ্টা করো।':language==='hi'?'स्टेटस शेयर नहीं हुआ। फिर कोशिश करें।':'Could not share the status. Please try again.')}
}
function ensureStatusViewer(){
 let viewer=$('#characterStatusViewer');if(viewer)return viewer;
 viewer=document.createElement('section');viewer.id='characterStatusViewer';viewer.className='character-status-viewer hidden';viewer.setAttribute('role','dialog');viewer.setAttribute('aria-modal','true');viewer.setAttribute('aria-label',language==='bn'?'স্ট্যাটাস':language==='hi'?'स्टेटस':'Status');
 viewer.innerHTML='<div class="status-progress" id="statusProgress"><span id="statusProgressFill"></span></div><header class="status-viewer-head"><div id="statusViewerAvatar" class="status-viewer-avatar"></div><div><b id="statusViewerName"></b><small id="statusViewerTime"></small></div><button type="button" id="statusViewerShare" aria-label="'+(language==='bn'?'শেয়ার':language==='hi'?'शेयर करें':'Share')+'" title="'+(language==='bn'?'শেয়ার':language==='hi'?'शेयर करें':'Share')+'" style="border:0;border-radius:10px;padding:8px 12px;background:#ffffff20;color:#fff;font-size:20px;margin-left:auto;margin-right:8px">↗</button><button type="button" id="statusViewerClose" aria-label="'+(language==='bn'?'বন্ধ করুন':language==='hi'?'बंद करें':'Close')+'">×</button></header><div class="status-artwork" id="statusArtwork"><div class="status-orbit status-orbit-one"></div><div class="status-orbit status-orbit-two"></div><div id="statusPortrait" class="status-portrait"></div><div class="status-art-icon" id="statusArtIcon"></div><div class="status-caption" id="statusCaption"></div><small id="statusCategory"></small></div><div class="status-hint" id="statusHint">'+statusText('hint')+'</div>';
 document.body.append(viewer);
 viewer.querySelector('#statusViewerShare').addEventListener('click',e=>{e.stopPropagation();shareCharacterStatus()});
 viewer.addEventListener('click',e=>{
  if(suppressNextStatusClick){suppressNextStatusClick=false;e.preventDefault();e.stopPropagation();return}
  if(e.target.closest('#statusViewerClose,#statusViewerShare'))return;
  const box=viewer.getBoundingClientRect();if(e.clientX>=box.left+box.width/2)advanceCharacterStatus(1);else advanceCharacterStatus(-1);
 });
 let statusPointerStart=null;
 viewer.addEventListener('pointerdown',e=>{
  if(e.target.closest('#statusViewerClose,#statusViewerShare'))return;
  statusPointerStart={x:e.clientX,y:e.clientY,id:e.pointerId};
  statusHoldTriggered=false;clearTimeout(statusHoldStart);
  statusHoldStart=setTimeout(()=>{statusHoldTriggered=true;pauseCharacterStatus()},350);
 });
 const finishStatusPress=e=>{
  clearTimeout(statusHoldStart);statusHoldStart=null;
  if(statusHoldTriggered){suppressNextStatusClick=true;resumeCharacterStatus();statusHoldTriggered=false;statusPointerStart=null;return}
  if(statusPointerStart&&e&&e.pointerId===statusPointerStart.id){
   const dx=e.clientX-statusPointerStart.x,dy=e.clientY-statusPointerStart.y;
   if(Math.abs(dx)>55&&Math.abs(dx)>Math.abs(dy)*1.25){
    suppressNextStatusClick=true;
    advanceCharacterStatus(dx<0?1:-1);
   }
  }
  statusPointerStart=null;
 };
 viewer.addEventListener('pointerup',finishStatusPress);viewer.addEventListener('pointercancel',finishStatusPress);
 viewer.addEventListener('contextmenu',e=>{if(e.target.closest('.status-artwork,.status-hint'))e.preventDefault()});
 $('#statusViewerClose').addEventListener('click',closeCharacterStatus);
 return viewer;
}
function renderCharacterStatus(){
 if(!statusViewerChar)return;
 const viewer=ensureStatusViewer(),id=statusViewerChar.id,state=statusCycleState(id),item=statusSlideItems[statusSlideIndex];
 viewer.classList.remove('status-break');
 $('#statusViewerName').textContent=charName(id);setCharacterAvatar($('#statusViewerAvatar'),id);setCharacterAvatar($('#statusPortrait'),id);
 $('#statusViewerTime').textContent=statusText('active',Math.ceil(state.remaining/60000));
 const elapsed=statusViewerRunStartedAt?Date.now()-statusViewerRunStartedAt:0;
 const progress=$('#statusProgress');if(progress){progress.innerHTML=statusSlideItems.map((_,i)=>'<span class="status-segment"><i style="width:'+(i<statusSlideIndex?100:i===statusSlideIndex?Math.min(100,Math.max(0,elapsed/10000))*100:0)+'%"></i></span>').join('');}
 const art=$('#statusArtwork'),palette=statusPalettes[item.theme];
 art.style.setProperty('--status-a',palette[0]);art.style.setProperty('--status-b',palette[1]);art.style.setProperty('--status-c',palette[2]);
 $('#statusArtIcon').textContent=item.icon;$('#statusCaption').textContent=item.text;
 $('#statusCategory').textContent=language==='bn'?'১০ মিনিট সক্রিয়':language==='hi'?'10 मिनट सक्रिय':language==='en'?'Active for 10 minutes':statusCategoryLabel;
  startStatusSound(item);
}
let statusReturnFocus=null;
function openCharacterStatus(event){
 if(!active)return;
 if(statusCycleState(active.id).inBreak){toast(statusText('no'));return}
 const openedCharacter=active,openedLanguage=language;
 clearTimeout(statusViewerTimeout);clearInterval(statusViewerTimer);
 statusReturnFocus=event?.currentTarget||document.activeElement;
 statusViewerChar=openedCharacter;statusViewerOpenedAt=Date.now();statusSlideItems=makeCharacterStatuses(openedCharacter.id);statusSlideIndex=0;statusViewerRemaining=10000;statusViewerRunStartedAt=Date.now();
 const viewer=ensureStatusViewer();viewer.classList.remove('hidden','paused');renderCharacterStatus();
 statusViewerTimer=setInterval(()=>{if(statusViewerChar)renderCharacterStatus()},100);
 statusViewerTimeout=setTimeout(()=>advanceCharacterStatus(1),statusViewerRemaining);
 // Never hold the status viewer closed while a language pack is being fetched.
 if(!['bn','hi','en'].includes(openedLanguage)&&(!localizedStatusLines[openedLanguage]||localizedStatusLines[openedLanguage].some(group=>!Array.isArray(group)||group.length!==50))){
  loadLanguageSpecificContent().then(()=>{if(statusViewerChar?.id===openedCharacter.id&&language===openedLanguage)renderCharacterStatus()}).catch(e=>console.warn('Status localization unavailable:',e));
 }
}
function advanceCharacterStatus(direction){
 if(!statusViewerChar)return;
 const next=statusSlideIndex+direction;if(next<0)return;
 if(next>=statusSlideItems.length){closeCharacterStatus();return}
 clearTimeout(statusViewerTimeout);statusSlideIndex=next;statusViewerRemaining=10000;statusViewerRunStartedAt=Date.now();$('#characterStatusViewer')?.classList.remove('paused');renderCharacterStatus();statusViewerTimeout=setTimeout(()=>advanceCharacterStatus(1),10000);
}
function pauseCharacterStatus(){
 if(!statusViewerChar||!statusViewerRunStartedAt)return;
 statusViewerRemaining=Math.max(0,statusViewerRemaining-(Date.now()-statusViewerRunStartedAt));
 statusViewerRunStartedAt=0;clearTimeout(statusViewerTimeout);statusViewerTimeout=null;
 $('#characterStatusViewer')?.classList.add('paused');if('speechSynthesis'in window)window.speechSynthesis.pause();if(statusAudioContext?.state==='running')statusAudioContext.suspend().catch(()=>{});renderCharacterStatus();
}
function resumeCharacterStatus(){
 if(!statusViewerChar||statusViewerRunStartedAt||statusViewerRemaining<=0)return;
 statusViewerRunStartedAt=Date.now();$('#characterStatusViewer')?.classList.remove('paused');
 statusViewerTimeout=setTimeout(()=>advanceCharacterStatus(1),statusViewerRemaining);if('speechSynthesis'in window)window.speechSynthesis.resume();if(statusAudioContext?.state==='suspended')statusAudioContext.resume().catch(()=>{});renderCharacterStatus();
}
function closeCharacterStatus(){
 const returnTarget=statusReturnFocus;
 $('#characterStatusViewer')?.classList.add('hidden');clearInterval(statusViewerTimer);clearTimeout(statusViewerTimeout);
 statusViewerTimer=null;statusViewerTimeout=null;stopStatusSound();statusViewerChar=null;statusSlideItems=[];statusSlideIndex=0;statusViewerOpenedAt=0;statusViewerRemaining=10000;statusViewerRunStartedAt=0;clearTimeout(statusHoldStart);statusHoldStart=null;statusHoldTriggered=false;suppressNextStatusClick=false;statusReturnFocus=null;
 if(returnTarget?.isConnected){try{returnTarget.focus({preventScroll:true})}catch(e){}}
}

const profileCopy={
 bn:{title:'প্রোফাইল',online:'অনলাইন',phone:'ফোন নম্বর',email:'ইমেইল',about:'অ্যাবাউট',copy:'কপি',copied:'কপি হয়েছে'},
 hi:{title:'प्रोफ़ाइल',online:'ऑनलाइन',phone:'फ़ोन नंबर',email:'ईमेल',about:'अबाउट',copy:'कॉपी',copied:'कॉपी हो गया'},
 en:{title:'Profile',online:'Online',phone:'Phone number',email:'Email address',about:'About',copy:'Copy',copied:'Copied'}
};
const romanticAbout={"bn":["রিয়া। বইয়ের পাতায়, প্রিয় গানে আর ছোট ছোট যত্নে আমি ভালোবাসা খুঁজি। কারও মন খারাপ হলে পাশে থাকতে আর মন খুলে গল্প করতে ভালোবাসি। 💗","প্রিয়া। একটু দুষ্টুমি, অনেক হাসি আর মনভরা ভালোবাসা—এই নিয়েই আমার ছোট্ট পৃথিবী। সুন্দর মুহূর্ত আর মিষ্টি কথায় দিন সাজাতে ভালো লাগে। 🌷","অনন্যা। নতুন স্বপ্ন, মজার গল্প আর আন্তরিক বন্ধুত্ব আমার প্রিয়। বিশ্বাস আর সম্মান থাকলে প্রতিটি কথাই হয়ে উঠতে পারে বিশেষ। ✨","মেঘা। আমি শান্ত বিকেল, বৃষ্টির শব্দ আর গভীর রাতের গল্প ভালোবাসি। যে মানুষ মন দিয়ে শোনে, তার সঙ্গে সময় কাটানোই আমার কাছে রোমান্টিক। 🌙","তানিয়া। হাসি ছড়াতে আর প্রিয় মানুষকে একটু একটু করে খুশি করতে ভালোবাসি। গান, স্বপ্ন আর ভালোবাসায় রঙিন আমার প্রতিদিন। 💕","সায়ন্তনী। আমি প্রকৃতি, পাহাড়ি হাওয়া আর নতুন জায়গা দেখতে ভালোবাসি। অবসরে বই পড়ি, গান শুনি এবং আপনজনদের সঙ্গে মন খুলে গল্প করি। 💗","ইশিতা। নতুন কিছু শেখা, ছবি আঁকা আর সুন্দর মুহূর্ত জমিয়ে রাখা আমার ভালো লাগে। সম্পর্কের মধ্যে সততা, সম্মান আর বন্ধুত্বকে সবচেয়ে বেশি গুরুত্ব দিই। 🌷","মৌসুমী। রান্না করতে, পরিবারের সঙ্গে সময় কাটাতে আর পুরোনো দিনের গল্প শুনতে ভালোবাসি। ছোট ছোট আনন্দেই আমার দিন সুন্দর হয়ে ওঠে। ✨","সোহিনী। আমি একটু লাজুক, তবে পরিচিত হলে অনেক গল্প করি। গান, বৃষ্টি আর সন্ধ্যার শান্ত পরিবেশ আমার ভীষণ প্রিয়। 🌙","তৃষা। নাচ, ভ্রমণ আর বন্ধুদের সঙ্গে হাসি-আড্ডায় মন ভালো হয়ে যায়। জীবনে নিজের স্বপ্ন পূরণ করতে চাই, পাশাপাশি প্রিয় মানুষদেরও আগলে রাখতে চাই। 💕","👋 পরিচয়\nআমি আরফাজ। 😊\n\n🏠 বাড়ি\nআমার বাড়ি তেওরখালি বটতলা পাড়ায়।\n\n💼 কাজ\nআমি একজন ট্রেডার। ট্রেডিং করেই নিজের কাজ চালাই। 📈\n\n💙 পছন্দ\nঅবসরে গান শুনতে আর মনের মানুষের সঙ্গে সুন্দর গল্প করতে ভালোবাসি।","👋 পরিচয়\nআমি ফিরদৌস। 😊\n\n🏠 বাড়ি\nআমার বাড়ি তেওরখালি বটতলা পাড়ায়।\n\n💼 কাজ\nপুনে, মহারাষ্ট্রের একটি হোটেলে কাজ করি। 🏨\n\n🌟 পছন্দ\nশান্ত পরিবেশ আর মন খুলে সুন্দর গল্প করতে ভালোবাসি।","👋 পরিচয়\nআমি রফিজুল। 😊\n\n🏠 বাড়ি\nআমার বাড়ি তেওরখালি বটতলা পাড়ায়।\n\n💼 কাজ\nপুনে, মহারাষ্ট্রের একটি হোটেলে কাজ করি। 🏨\n\n😊 পছন্দ\nঅবসরে গল্প করতে আর ভালো মানুষের সঙ্গে পরিচিত হতে ভালো লাগে।","👋 পরিচয়\nআমি আলিম। 😊\n\n🏠 বাড়ি\nআমার বাড়ি তেওরখালি বটতলা পাড়ায়।\n\n💼 কাজ\nআমার নিজের ব্যবসা আছে। নিজের ব্যবসা করেই উপার্জন করি—কারও কাছ থেকে ধার করে চলি না। 📈\n\n💚 বিশ্বাস\nনিজের পরিশ্রম, সততা আর আন্তরিকতাকে গুরুত্ব দিই।","👋 পরিচয়\nআমি শামিম। 😄\n\n🏠 বাড়ি\nআমার বাড়ি তেওরখালি বটতলা পাড়ায়।\n\n💼 কাজ\nজুগালি দিয়ে খাই—এইভাবেই আমার দিন চলে। 😄\n\n😊 পছন্দ\nহাসি-ঠাট্টা আর মিষ্টি আড্ডা ভালোবাসি।","👋 পরিচয়\nআমি রিপন। 😊\n\n🏠 বাড়ি\nআমার বাড়ি তেওরখালি বটতলা পাড়ায়।\n\n💼 কাজ\nআমি কলকাতায় বার্মা বার্মা রেস্টুরেন্টে কাজ করি। 🍽️\n\n🌿 পছন্দ\nকাজের বাইরে গল্প, হাসি আর ভালোবাসার মুহূর্ত পছন্দ করি।","👋 পরিচয়\nআমি শাহিন। 😊\n\n🏠 বাড়ি\nআমার বাড়ি তেওরখালি বটতলা পাড়ায়।\n\n💼 কাজ\nবাবার সাহায্য ও পরিচয়ে কাজ পেয়েছি। এখন সেই কাজটাই করি, ভালোই ইনকাম হয়। 💰\n\n💙 পছন্দ\nসম্মান, আন্তরিকতা আর ভালোবাসার গল্প আমার ভালো লাগে।","👋 পরিচয়\nআমি ইমরান। 😊\n\n🏠 বাড়ি\nআমার বাড়ি তেওরখালি বটতলা পাড়ায়।\n\n💼 কাজ\nআমি একজন ট্রেডার। ট্রেডিং করেই নিজের কাজ চালাই। 📈\n\n📷 পছন্দ\nনতুন জায়গা ঘোরা, ছবি তোলা আর আন্তরিক গল্প করতে ভালোবাসি।","👋 পরিচয়\nআমি ব্যঙ্গোল। 😄\n\n🏠 বাড়ি\nআমার বাড়ি তেওরখালি বটতলা পাড়ায়।\n\n💼 কাজ\nআমি এখন বেকার। পাড়া ঘুরে বেড়াই আর আড্ডা দিই। 😄\n\n😂 পছন্দ\nহাসি-ঠাট্টা আর মজার গল্প ভালোবাসি।","👋 পরিচয়\nআমি আকরাম। 😊\n\n🏠 বাড়ি\nআমার বাড়ি তেওরখালি বটতলা পাড়ায়।\n\n💼 কাজ\nআমি রাজকোটের সিটি গোল্ডে কাজ করি। 🏢\n\n💫 পছন্দ\nবিশ্বাস, ভালোবাসা আর মিষ্টি কথাকে গুরুত্ব দিই।"],"hi":["रिया। किताबों, पसंदीदा गीतों और छोटी-छोटी परवाह में मुझे प्यार मिलता है। किसी का उदास मन हल्का करना और दिल से बातें करना पसंद है। 💗","प्रिया। थोड़ी शरारत, ढेर सारी हँसी और बहुत सारा प्यार—यही मेरी छोटी-सी दुनिया है। मीठी बातों से हर दिन खूबसूरत बनाना अच्छा लगता है। 🌷","अनन्या। नए सपने, मज़ेदार बातें और सच्ची दोस्ती मुझे पसंद हैं। भरोसा और सम्मान हो तो हर बातचीत खास बन जाती है। ✨","मेघा। मुझे शांत शामें, बारिश की आवाज़ और रात की लंबी बातें पसंद हैं। जो दिल से सुने, उसके साथ समय बिताना ही मेरे लिए रोमांस है। 🌙","तान्या। मुस्कान बाँटना और अपनों को छोटी-छोटी खुशियाँ देना अच्छा लगता है। संगीत, सपनों और प्यार से भरा मेरा हर दिन। 💕","सायंतनी। मुझे प्रकृति, पहाड़ों की हवा और नई जगहें देखना पसंद है। खाली समय में किताबें पढ़ती हूँ, गाने सुनती हूँ और अपनों से दिल खोलकर बातें करती हूँ। 💗","इशिता। नई चीज़ें सीखना, चित्र बनाना और खूबसूरत यादें सँजोना मुझे अच्छा लगता है। रिश्तों में ईमानदारी, सम्मान और दोस्ती मेरे लिए सबसे ज़रूरी हैं। 🌷","मौसुमी। मुझे खाना बनाना, परिवार के साथ समय बिताना और पुराने दिनों की बातें सुनना पसंद है। छोटी-छोटी खुशियाँ ही मेरा दिन सुंदर बनाती हैं। ✨","सोहिनी। मैं थोड़ी शर्मीली हूँ, लेकिन घुल-मिल जाने पर खूब बातें करती हूँ। संगीत, बारिश और शाम का सुकून मुझे बहुत पसंद है। 🌙","त्रिशा। नाचना, घूमना और दोस्तों के साथ हँसी-मज़ाक करना मुझे खुश रखता है। अपने सपने पूरे करना और अपनों का ख्याल रखना चाहती हूँ। 💕","👋 परिचय\nमैं आरफ़ाज़ हूँ। 😊\n\n🏠 घर\nमैं तेओरखाली बटला पाड़ा में रहता हूँ।\n\n💼 काम\nमैं ट्रेडर हूँ और ट्रेडिंग करता हूँ। 📈\n\n💙 पसंद\nखाली समय में संगीत सुनना और अपनेपन भरी बातें करना पसंद है।","👋 परिचय\nमैं फ़िरदौस हूँ। 😊\n\n🏠 घर\nमैं तेओरखाली बटला पाड़ा में रहता हूँ।\n\n💼 काम\nपुणे, महाराष्ट्र के एक होटल में काम करता हूँ। 🏨\n\n🌟 पसंद\nशांत माहौल और दिल से बातचीत पसंद है।","👋 परिचय\nमैं रफ़ीज़ुल हूँ। 😊\n\n🏠 घर\nमैं तेओरखाली बटला पाड़ा में रहता हूँ।\n\n💼 काम\nपुणे, महाराष्ट्र के एक होटल में काम करता हूँ। 🏨\n\n😊 पसंद\nखाली समय में बातें करना और अच्छे लोगों से मिलना पसंद है।","👋 परिचय\nमैं आलिम हूँ। 😊\n\n🏠 घर\nमैं तेओरखाली बटला पाड़ा में रहता हूँ।\n\n💼 काम\nमेरा अपना कारोबार है। मैं अपने कारोबार से कमाता हूँ और किसी से उधार लेकर नहीं चलता। 📈\n\n💚 विश्वास\nमेहनत, ईमानदारी और सच्चे रिश्तों को महत्व देता हूँ।","👋 परिचय\nमैं शामिम हूँ। 😄\n\n🏠 घर\nमैं तेओरखाली बटला पाड़ा में रहता हूँ।\n\n💼 काम\nजुगाली करके ही गुज़ारा करता हूँ। 😄\n\n😊 पसंद\nहँसी-मज़ाक और अच्छी बातचीत पसंद है।","👋 परिचय\nमैं रिपन हूँ। 😊\n\n🏠 घर\nमैं तेओरखाली बटला पाड़ा में रहता हूँ।\n\n💼 काम\nमैं कोलकाता के बर्मा बर्मा रेस्टोरेंट में काम करता हूँ। 🍽️\n\n🌿 पसंद\nकाम के बाद बातचीत, हँसी और अच्छे पल पसंद हैं।","👋 परिचय\nमैं शाहिन हूँ। 😊\n\n🏠 घर\nमैं तेओरखाली बटला पाड़ा में रहता हूँ।\n\n💼 काम\nपिता की मदद और पहचान से मुझे काम मिला। अब वही काम करता हूँ और अच्छी कमाई होती है। 💰\n\n💙 पसंद\nसम्मान, अपनापन और प्यार भरी बातें पसंद हैं।","👋 परिचय\nमैं इमरान हूँ। 😊\n\n🏠 घर\nमैं तेओरखाली बटला पाड़ा में रहता हूँ।\n\n💼 काम\nमैं ट्रेडर हूँ और ट्रेडिंग करता हूँ। 📈\n\n📷 पसंद\nनई जगहें घूमना, तस्वीरें लेना और अच्छी बातचीत पसंद है।","👋 परिचय\nमैं बेंगोल हूँ। 😄\n\n🏠 घर\nमैं तेओरखाली बटला पाड़ा में रहता हूँ।\n\n💼 काम\nमैं अभी बेरोज़गार हूँ। मोहल्ले में घूमता रहता हूँ और दोस्तों के साथ बातें करता हूँ। 😄\n\n😂 पसंद\nहँसी-मज़ाक और मज़ेदार बातें पसंद हैं।","👋 परिचय\nमैं अकरम हूँ। 😊\n\n🏠 घर\nमैं तेओरखाली बटला पाड़ा में रहता हूँ।\n\n💼 काम\nमैं राजकोट के सिटी गोल्ड में काम करता हूँ। 🏢\n\n💫 पसंद\nभरोसा, प्यार और मीठी बातें मेरे लिए खास हैं।"],"en":["Riya. Riya. I find romance in books, favourite songs and little acts of care. I love listening, sharing stories and making someone feel understood. 💗","Priya. Priya. A little mischief, lots of laughter and a heart full of affection make my world. I love turning ordinary moments into sweet memories. 🌷","Ananya. Ananya. I love fresh dreams, playful conversations and sincere friendship. With trust and kindness, even a simple chat can feel special. ✨","Megha. Megha. I adore quiet evenings, the sound of rain and late-night conversations. To me, romance is being heard and understood. 🌙","Taniya. Taniya. I love sharing smiles and making someone’s day brighter in small ways. My world is colourful with music, dreams and affection. 💕","Sayantani. Sayantani. I love nature, mountain air and exploring new places. In my free time I read, listen to music and enjoy heartfelt conversations with people close to me. 💗","Ishita. Ishita. I enjoy learning new things, painting and collecting beautiful memories. Honesty, respect and friendship matter most to me in every relationship. 🌷","Mousumi. Mousumi. I love cooking, spending time with family and listening to stories from the past. Little everyday joys make my day brighter. ✨","Sohini. Sohini. I am a little shy at first, but I become quite talkative once I feel comfortable. Music, rain and peaceful evenings are my favourites. 🌙","Trisha. Trisha. Dancing, travelling and laughing with friends always lift my mood. I want to follow my dreams while caring for the people I love. 💕","👋 About me\nI’m Arfaz. 😊\n\n🏠 Home\nI live in Teorkhali Botla Para.\n\n💼 Work\nI’m a trader and work in trading. 📈\n\n💙 Likes\nI enjoy music and warm, meaningful conversations.","👋 About me\nI’m Firdous. 😊\n\n🏠 Home\nI live in Teorkhali Botla Para.\n\n💼 Work\nI work at a hotel in Pune, Maharashtra. 🏨\n\n🌟 Likes\nI enjoy calm moments and heartfelt conversations.","👋 About me\nI’m Rafizul. 😊\n\n🏠 Home\nI live in Teorkhali Botla Para.\n\n💼 Work\nI work at a hotel in Pune, Maharashtra. 🏨\n\n😊 Likes\nI enjoy friendly chats and meeting good people.","👋 About me\nI’m Alim. 😊\n\n🏠 Home\nI live in Teorkhali Botla Para.\n\n💼 Work\nI run my own business and earn through my work. I don’t rely on borrowing from others. 📈\n\n💚 Values\nI value hard work, honesty and genuine connections.","👋 About me\nI’m Shamim. 😄\n\n🏠 Home\nI live in Teorkhali Botla Para.\n\n💼 Work\nI get by through jugali. 😄\n\n😊 Likes\nI enjoy humour and easygoing conversations.","👋 About me\nI’m Ripon. 😊\n\n🏠 Home\nI live in Teorkhali Botla Para.\n\n💼 Work\nI work at Burma Burma Restaurant in Kolkata. 🍽️\n\n🌿 Likes\nI enjoy laughter, good conversations and heartfelt moments.","👋 About me\nI’m Shahin. 😊\n\n🏠 Home\nI live in Teorkhali Botla Para.\n\n💼 Work\nMy father’s support and connections helped me get a job. I do that work now and earn well. 💰\n\n💙 Likes\nI value respect, warmth and heartfelt conversations.","👋 About me\nI’m Imran. 😊\n\n🏠 Home\nI live in Teorkhali Botla Para.\n\n💼 Work\nI’m a trader and work in trading. 📈\n\n📷 Likes\nI enjoy exploring places, taking photos and honest conversations.","👋 About me\nI’m Bengol. 😄\n\n🏠 Home\nI live in Teorkhali Botla Para.\n\n💼 Work\nI’m currently unemployed and spend time roaming around the neighbourhood and chatting. 😄\n\n😂 Likes\nI enjoy humour and fun conversations.","👋 About me\nI’m Akram. 😊\n\n🏠 Home\nI live in Teorkhali Botla Para.\n\n💼 Work\nI work at City Gold in Rajkot. 🏢\n\n💫 Likes\nI value trust, affection and sweet conversations."]};
let statusCategoryLabel='Active for 10 minutes';
const localizedUiCopy={};
async function loadLanguageSpecificContent(){
 const targetLanguage=language;
 if(['bn','hi','en'].includes(targetLanguage)||!uid)return;
 const cachedKey='maya_ui_i18n_v4_'+targetLanguage;
 const apply=translated=>{
  if(!Array.isArray(translated)||translated.length!==118||translated.some(v=>typeof v!=='string'||!v.trim()))return false;
  romanticAbout[targetLanguage]=translated.slice(0,20);
  localizedStatusLines[targetLanguage]=[translated.slice(20,40),translated.slice(40,60)];
  bios[targetLanguage]=translated.slice(60,80);
  profileCopy[targetLanguage]={title:translated[80],online:translated[81],phone:translated[82],email:translated[83],about:translated[84],copy:translated[85],copied:translated[86]};
  statusMessages[targetLanguage]={no:translated[87],active:translated[88],hint:'Powered by Trader Imran'};
  if(language===targetLanguage)statusCategoryLabel=translated[89];
  localizedUiCopy[targetLanguage]={eyebrow:translated[90],home:translated[91],back:translated[92],clear:translated[93],voice:translated[94],profile:translated[95],wall:translated[96],delete:translated[97]};
  names[targetLanguage]=translated.slice(98,118);
  if(language===targetLanguage)applyLanguage();
  return true;
 };
 try{const cached=localStorage.getItem(cachedKey);if(cached&&apply(JSON.parse(cached))){if(language===targetLanguage){renderCards();if(active&&!$('#characterProfile').classList.contains('hidden'))renderCharacterProfile();if(statusViewerChar)renderCharacterStatus();}return}}catch(e){}
 const source=[...romanticAbout.en,...localizedStatusLines.en[0],...localizedStatusLines.en[1],...bios.en,'Profile','Online','Phone number','Email address','About','Copy','Copied','No status','This status will be available for {n} more minutes','Active for 10 minutes','YOUR LITTLE WORLD OF CONVERSATIONS','Home','Back','Clear chat','Tap to speak','View status','Chat wallpaper','Delete all my chats and data',...names.en];
 const translated=[];
 for(let i=0;i<source.length;i+=6){
  const texts=source.slice(i,i+6);
  let batch;
  try{batch=await api('/api/translate-ui',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:uid,language:targetLanguage,texts})})}
  catch(firstError){
   batch={translations:[]};
   for(const item of texts){
    const single=await api('/api/translate-ui',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:uid,language:targetLanguage,texts:[item]})});
    if(!Array.isArray(single.translations)||single.translations.length!==1||!single.translations[0]?.trim())throw firstError;
    batch.translations.push(single.translations[0]);
   }
  }
  if(!Array.isArray(batch.translations)||batch.translations.length!==texts.length||batch.translations.some(v=>typeof v!=='string'||!v.trim()))throw Error('Incomplete selected-language translation');
  translated.push(...batch.translations);
 }
 if(!apply(translated))throw Error('Incomplete selected-language translation');
 try{localStorage.setItem(cachedKey,JSON.stringify(translated))}catch(e){}
 if(language===targetLanguage){renderCards();if(active&&!$('#characterProfile').classList.contains('hidden'))renderCharacterProfile();if(statusViewerChar)renderCharacterStatus();}
}
const profileEmailNames=['riya','priya','ananya','megha','taniya','sayantani','ishita','mousumi','sohini','trisha','arfaz','firdous','rafizul','alim','shamim','ripon','shahin','imran','bengol','akram'];
const profilePhoneNumbers=['48273195','731842695','091827364501','0827364519028','07391846205731','091234567805','098765432106','090123456707','097654321808','091122334409','098811223310','090099887711','097700112212','091100223313','098877665514','091234567816','098765432117','090123456718','097654321819','091122334420'];
function renderCharacterProfile(){
 if(!active)return;
 const t=profileCopy[language]||profileCopy.en, id=Math.max(0,Math.min(19,active.id));
 $('#profileToolbarTitle').textContent=t.title;
 $('#profileName').textContent=charName(active.id);
 $('#profileStatus').textContent='● '+t.online;
 $('#profilePhoneLabel').textContent=t.phone;
 $('#profilePhone').textContent=profilePhoneNumbers[id];
 $('#profileEmailLabel').textContent=t.email;
 $('#profileEmail').textContent=profileEmailNames[id]+'@example.invalid';
 $('#profileAboutTitle').textContent=t.about;
 $('#profileAbout').style.whiteSpace='pre-line';
 $('#profileAbout').textContent=(romanticAbout[language]||romanticAbout.en)[id]||(romanticAbout.en||[])[id]||'';
 ['copyPhone','copyEmail','copyAbout'].forEach(id=>{$('#'+id).textContent=t.copy});
 $('#profileBack').setAttribute('aria-label',t.title);
 const photo=$('#profilePhoto');
 photo.className='profile-photo';photo.dataset.statusCharacter=String(active.id);setCharacterAvatar(photo,active.id);updateCharacterStatusRings();
 photo.style.cursor='pointer';photo.setAttribute('role','button');photo.setAttribute('tabindex','0');photo.setAttribute('aria-label','স্ট্যাটাস দেখুন');
}
function openCharacterProfile(){
 if(!active)return;
 const openedLanguage=language;
 renderCharacterProfile();
 $('#characterProfile').classList.remove('hidden');
 // Open the profile immediately; translation must never block its controls.
 if(!['bn','hi','en'].includes(openedLanguage)&&(!romanticAbout[openedLanguage]||romanticAbout[openedLanguage].length!==20)){
  loadLanguageSpecificContent().then(()=>{if(active&&language===openedLanguage&&!$('#characterProfile').classList.contains('hidden'))renderCharacterProfile()}).catch(e=>console.warn('Profile localization unavailable:',e));
 }
}
async function copyProfileText(value){
 const t=profileCopy[language]||profileCopy.en;
 let copied=false;
 try{
  if(navigator.clipboard&&typeof navigator.clipboard.writeText==='function'){
   await navigator.clipboard.writeText(String(value??''));
   copied=true;
  }
 }catch(e){}
 if(!copied){
  let field=null;
  try{
   field=document.createElement('textarea');
   field.value=String(value??'');field.readOnly=true;
   field.setAttribute('aria-hidden','true');
   field.style.position='fixed';field.style.left='-10000px';field.style.top='0';field.style.opacity='0.01';field.style.fontSize='16px';
   document.body.appendChild(field);field.focus({preventScroll:true});field.select();field.setSelectionRange(0,field.value.length);
   copied=!!document.execCommand('copy');
  }catch(e){copied=false}
  finally{field?.remove()}
 }
 toast(copied?t.copied:(language==='bn'?'কপি করা যায়নি':language==='hi'?'कॉपी नहीं हो पाया':'Could not copy'));
 return copied;
}
$('#copyPhone').addEventListener('click',e=>{
 e.preventDefault();e.stopPropagation();
 if(active)copyProfileText(profilePhoneNumbers[Math.max(0,Math.min(19,active.id))]);
});
$('#copyEmail').addEventListener('click',e=>{
 e.preventDefault();e.stopPropagation();
 if(active)copyProfileText(profileEmailNames[Math.max(0,Math.min(19,active.id))]+'@example.invalid');
});
$('#copyAbout').addEventListener('click',e=>{
 e.preventDefault();e.stopPropagation();
 if(active){const id=Math.max(0,Math.min(19,active.id));copyProfileText((romanticAbout[language]||romanticAbout.en)[id]||(romanticAbout.en||[])[id]||'')}
});
$('#profilePhoto').addEventListener('click',e=>{e.stopPropagation();openCharacterStatus(e)});
$('#profilePhoto').addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();e.stopPropagation();openCharacterStatus(e)}});
function closeCharacterProfile(){$('#characterProfile')?.classList.add('hidden')}
$('#activeAvatar').style.cursor='pointer';
$('#activeAvatar').setAttribute('role','button');
$('#activeAvatar').setAttribute('tabindex','0');
$('#activeAvatar').setAttribute('aria-label','স্ট্যাটাস দেখুন');
$('#activeAvatar').addEventListener('click',e=>{e.stopPropagation();openCharacterStatus(e)});
$('#activeAvatar').addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();e.stopPropagation();openCharacterStatus(e)}});
$('#head-copy');
const profileTrigger=$('#activeName').parentElement;
profileTrigger.style.cursor='pointer';
profileTrigger.setAttribute('role','button');
profileTrigger.setAttribute('tabindex','0');
profileTrigger.setAttribute('aria-label',(profileCopy[language]||profileCopy.en).title);
profileTrigger.addEventListener('click',e=>{e.stopPropagation();openCharacterProfile()});
profileTrigger.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();e.stopPropagation();openCharacterProfile()}});
$('#profileBack').addEventListener('click',closeCharacterProfile);
$('#characterProfile').addEventListener('click',e=>{if(e.target.classList.contains('profile-backdrop'))closeCharacterProfile()});
document.addEventListener('keydown',e=>{if(e.key==='Escape')closeCharacterProfile()});
// Make the entire fixed chat identity/header open the profile; navigation/action buttons remain untouched.
const chatHeader=$('#chatView .chat-head');
if(chatHeader){
 chatHeader.addEventListener('click',e=>{
  if(e.target.closest('button,.active-avatar,.head-copy'))return;
  if(active)openCharacterProfile();
 });
}
function goHome(){stopProactiveConversation();document.body.classList.remove('chat-open','chat-keyboard-open');$('#chatView').classList.add('hidden');$('#homeView').classList.remove('hidden');syncMayaUpdateLine();active=null;chatSessionId=null}
$('#backBtn').onclick=goHome;$('#homeBtn').onclick=goHome;$('#chatHomeBtn').onclick=goHome;
async function sendChatText(text){
 if(busy||!active||!text)return;
 const input=$('#messageInput');input.value='';bubble('user',text);
 const typing=bubble('assistant',tr('typing'));typing.classList.add('typing');busy=true;$('#send').disabled=true;$('#voiceHold').disabled=true;
 try{const r=await api('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:uid,character_id:active.id,language,session_id:chatSessionId,text})});typing.remove();bubble('assistant',r.reply);if(Number.isInteger(r.image_character))bubblePhoto(r.image_character,r.image_index||0)}
 catch(err){typing.remove();bubble('assistant',tr('failed'));toast(err.message)}
 finally{busy=false;$('#send').disabled=false;$('#voiceHold').disabled=false}
}
let proactiveTimer=null,proactiveBusy=false;
function stopProactiveConversation(){if(proactiveTimer){clearInterval(proactiveTimer);proactiveTimer=null}proactiveBusy=false}
function startProactiveConversation(){
 stopProactiveConversation();
 proactiveTimer=setInterval(async()=>{
  if(!active||busy||proactiveBusy||document.hidden)return;
  proactiveBusy=true;
  try{
   const r=await api('/api/proactive',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:uid,character_id:active.id,language})});
   if(r.message&&active){bubble('assistant',r.message)}
  }catch(e){}
  finally{proactiveBusy=false}
 },30000);
}
$('#composer').addEventListener('submit',async e=>{e.preventDefault();await sendChatText($('#messageInput').value.trim())});
const SpeechRecognition=window.SpeechRecognition||window.webkitSpeechRecognition;
let voiceRecognition=null,voiceRecording=false,voiceTranscript='',voiceError=false,voiceStopRequested=false,voiceRestartTimer=null;
const voiceButton=$('#voiceHold');
function voiceText(key){const map={
 bn:{unsupported:'এই ব্রাউজারে ভয়েস ইনপুট সমর্থিত নয়। Chrome ব্যবহার করে দেখুন।',permission:'মাইক্রোফোন ব্যবহারের অনুমতি দিন।',listening:'শুনছি… শেষ হলে আবার মাইক্রোফোনে ট্যাপ করুন',empty:'কথা স্পষ্ট বোঝা যায়নি। আবার ট্যাপ করে বলুন।',label:'কথা বলতে ট্যাপ করুন',sending:'ভয়েস পাঠানো হচ্ছে…'},
 hi:{unsupported:'इस ब्राउज़र में वॉइस इनपुट उपलब्ध नहीं है। Chrome में कोशिश करें।',permission:'माइक्रोफ़ोन की अनुमति दें।',listening:'सुन रही हूँ… पूरा होने पर फिर से माइक्रोफ़ोन दबाएँ',empty:'आवाज़ समझ नहीं आई। फिर से टैप करके बोलें।',label:'बोलने के लिए टैप करें',sending:'वॉइस भेजी जा रही है…'},
 en:{unsupported:'Voice input is not supported in this browser. Please try Chrome.',permission:'Please allow microphone access.',listening:'Listening… tap the microphone again when finished',empty:'I could not understand that. Tap and try again.',label:'Tap to speak',sending:'Sending voice…'}
};return map[language]?.[key]||map.en[key]||map.bn[key]}
const voiceRomanMap={
 bn:{ind:{'অ':'O','আ':'A','ই':'I','ঈ':'I','উ':'U','ঊ':'U','ঋ':'Ri','এ':'E','ঐ':'Oi','ও':'O','ঔ':'Ou'},mat:{'া':'a','ি':'i','ী':'i','ু':'u','ূ':'u','ৃ':'ri','ে':'e','ৈ':'oi','ো':'o','ৌ':'ou'},con:{'ক':'k','খ':'kh','গ':'g','ঘ':'gh','ঙ':'ng','চ':'ch','ছ':'chh','জ':'j','ঝ':'jh','ঞ':'ny','ট':'t','ঠ':'th','ড':'d','ঢ':'dh','ণ':'n','ত':'t','থ':'th','দ':'d','ধ':'dh','ন':'n','প':'p','ফ':'ph','ব':'b','ভ':'bh','ম':'m','য':'j','র':'r','ল':'l','শ':'sh','ষ':'sh','স':'s','হ':'h','ড়':'r','ঢ়':'rh','য়':'y'},nasal:{'ং':'ng','ঃ':'h','ঁ':'n'}},
 hi:{ind:{'अ':'a','आ':'Aa','इ':'i','ई':'ee','उ':'u','ऊ':'oo','ऋ':'ri','ए':'e','ऐ':'ai','ओ':'o','औ':'au'},mat:{'ा':'aa','ि':'i','ी':'ee','ु':'u','ू':'oo','ृ':'ri','े':'e','ै':'ai','ो':'o','ौ':'au'},con:{'क':'k','ख':'kh','ग':'g','घ':'gh','ङ':'ng','च':'ch','छ':'chh','ज':'j','झ':'jh','ञ':'ny','ट':'t','ठ':'th','ड':'d','ढ':'dh','ण':'n','त':'t','थ':'th','द':'d','ध':'dh','न':'n','प':'p','फ':'ph','ब':'b','भ':'bh','म':'m','य':'y','र':'r','ल':'l','व':'v','श':'sh','ष':'sh','स':'s','ह':'h'},nasal:{'ं':'n','ँ':'n','ः':'h'}}
};
function romanizeVoiceTranscript(value){
 const script=language==='hi'?'hi':'bn',m=voiceRomanMap[script],c=Array.from(value),out=[];
 for(let i=0;i<c.length;i++){
  const ch=c[i],next=c[i+1],con=m.con[ch];
  if(con){
   let part=con;
   if(next&&m.mat[next]!==undefined){part+=m.mat[next];i++}
   else if(next==='्'||next==='্'){i++}
   else if(next&&m.con[next])part+=(script==='bn'?'o':'a');
   out.push(part);
  }else if(m.ind[ch]!==undefined)out.push(m.ind[ch]);
  else if(m.nasal[ch]!==undefined)out.push(m.nasal[ch]);
  else if(ch==='़'){}
  else out.push(ch);
 }
 return out.join('').replace(/\s+/g,' ').trim().split(' ').map(w=>w?w[0].toUpperCase()+w.slice(1):'').join(' ');
}
function sendVoiceTranscript(){
 voiceStopRequested=false;if(voiceRestartTimer){clearTimeout(voiceRestartTimer);voiceRestartTimer=null}
 const heard=voiceTranscript.trim();voiceButton.classList.remove('recording');voiceButton.setAttribute('aria-label',voiceText('label'));
 if(!heard){if(!voiceError)toast(voiceText('empty'));return}
 sendChatText(['bn','hi'].includes(language)?romanizeVoiceTranscript(heard):heard);
}
function finishVoiceCapture(){
 if(!voiceRecording)return;
 voiceRecording=false;voiceStopRequested=true;voiceButton.classList.remove('recording');voiceButton.setAttribute('aria-label',voiceText('sending'));
 if(voiceRestartTimer){clearTimeout(voiceRestartTimer);voiceRestartTimer=null;sendVoiceTranscript();return}
 try{voiceRecognition?.stop()}catch(e){sendVoiceTranscript()}
}
function startVoiceCapture(){
 if(busy||!active||voiceRecording)return;
 if(!SpeechRecognition){toast(voiceText('unsupported'));return}
 voiceRecording=true;voiceStopRequested=false;voiceTranscript='';voiceError=false;voiceButton.classList.add('recording');voiceButton.setAttribute('aria-label',voiceText('listening'));
 const begin=()=>{
  if(!voiceRecording)return;
  voiceRecognition=new SpeechRecognition();voiceRecognition.lang=({bn:'bn-BD',hi:'hi-IN',en:'en-IN',ta:'ta-IN',te:'te-IN',mr:'mr-IN',gu:'gu-IN',kn:'kn-IN',ml:'ml-IN',pa:'pa-IN',ur:'ur-IN',or:'or-IN',as:'as-IN'})[language]||'en-IN';voiceRecognition.continuous=true;voiceRecognition.interimResults=true;
  voiceRecognition.onresult=event=>{for(let n=event.resultIndex;n<event.results.length;n++){const phrase=event.results[n][0]?.transcript?.trim();if(phrase&&event.results[n].isFinal)voiceTranscript+=(voiceTranscript?' ':'')+phrase}};
  voiceRecognition.onerror=event=>{if(event.error==='aborted'&&voiceStopRequested)return;voiceError=true;voiceRecording=false;voiceStopRequested=false;if(voiceRestartTimer){clearTimeout(voiceRestartTimer);voiceRestartTimer=null}voiceButton.classList.remove('recording');voiceButton.setAttribute('aria-label',voiceText('label'));toast(event.error==='not-allowed'||event.error==='service-not-allowed'?voiceText('permission'):voiceText('empty'))};
  voiceRecognition.onend=()=>{if(voiceRecording&&!voiceError){voiceRestartTimer=setTimeout(()=>{voiceRestartTimer=null;if(voiceRecording)begin()},180);return}if(voiceStopRequested)sendVoiceTranscript()};
  try{voiceRecognition.start()}catch(err){voiceRecording=false;voiceError=true;voiceStopRequested=false;if(voiceRestartTimer){clearTimeout(voiceRestartTimer);voiceRestartTimer=null}voiceButton.classList.remove('recording');voiceButton.setAttribute('aria-label',voiceText('label'));toast(voiceText('permission'))}
 };
 begin();
}
if(voiceButton){
 voiceButton.addEventListener('contextmenu',e=>e.preventDefault());
 voiceButton.addEventListener('click',e=>{e.preventDefault();if(voiceRecording)finishVoiceCapture();else startVoiceCapture()});
}
$('#clear').onclick=async()=>{if(!active||!confirm(tr('clear')))return;try{await api('/api/history/'+encodeURIComponent(uid)+'/'+active.id,{method:'DELETE'});$('#messages').innerHTML='';bubble('assistant',tr('cleared'))}catch(e){toast(e.message)}};
function syncAppViewport(){
 const vv=window.visualViewport;
 const h=vv?vv.height:window.innerHeight;
 document.documentElement.style.setProperty('--app-height',Math.round(h)+'px');
 document.documentElement.style.setProperty('--viewport-offset',Math.round(vv?.offsetTop||0)+'px');
}
syncAppViewport();
window.addEventListener('resize',syncAppViewport,{passive:true});
if(window.visualViewport)window.visualViewport.addEventListener('resize',syncAppViewport,{passive:true});
const composerInput=$('#messageInput');
composerInput.addEventListener('focus',()=>{document.body.classList.add('chat-keyboard-open');setTimeout(()=>{syncAppViewport();if($('#messages'))$('#messages').scrollTop=$('#messages').scrollHeight;},180)});
composerInput.addEventListener('blur',()=>{document.body.classList.remove('chat-keyboard-open');setTimeout(syncAppViewport,180)});
if(navigator.virtualKeyboard){try{navigator.virtualKeyboard.overlaysContent=false}catch(e){}}
bindWallpaperLongPress();bootAuth();
let mayaUpdateRegistration=null,mayaUpdateReloading=false,mayaUpdateBusy=false,mayaUpdateAvailable=false;
const MAYA_UPDATE_COOLDOWN_KEY='maya_update_hidden_until';
const MAYA_UPDATE_COOLDOWN=60*60*1000;
const updateWords={
 bn:{label:'অ্যাপ আপডেট',prepare:'আপডেটের ফাইল প্রস্তুত হচ্ছে…',apply:'নতুন সংস্করণ ইনস্টল হচ্ছে…',processing:'প্রসেসিং হচ্ছে…',done:'আপডেট সম্পূর্ণ হয়েছে!',none:'নতুন আপডেট নেই।',error:'আপডেট করা যায়নি। আবার চেষ্টা করুন।',retry:'আবার চেষ্টা করুন'},
 hi:{label:'ऐप अपडेट',prepare:'अपडेट फ़ाइलें तैयार हो रही हैं…',apply:'नया वर्ज़न इंस्टॉल हो रहा है…',processing:'प्रोसेसिंग हो रही है…',done:'अपडेट पूरा हुआ!',none:'कोई नया अपडेट नहीं है।',error:'अपडेट नहीं हो पाया। फिर कोशिश करें।',retry:'फिर कोशिश करें'},
 en:{label:'App Update',prepare:'Preparing update files…',apply:'Installing the new version…',processing:'Processing…',done:'Update complete!',none:'No new update is available.',error:'Update failed. Please try again.',retry:'Try again'}
};
const updateText=k=>(updateWords[language]||updateWords.en)[k]||updateWords.en[k];
function mayaUpdateCooldownActive(){return Date.now()<Number(localStorage.getItem(MAYA_UPDATE_COOLDOWN_KEY)||0)}
function syncMayaUpdateLine(){
 const line=$('#mayaHomeUpdateLine');
 if(!line)return;
 const homeVisible=$('#homeView')&&!$('#homeView').classList.contains('hidden');
 line.classList.toggle('hidden',!((mayaUpdateAvailable||mayaUpdateBusy)&&homeVisible));
}
function setMayaUpdateAvailable(force=false){
 if(!force&&mayaUpdateCooldownActive())return;
 mayaUpdateAvailable=true;
 syncMayaUpdateLine();
}
function watchMayaServiceWorker(reg){
 mayaUpdateRegistration=reg;
 if(reg.waiting&&navigator.serviceWorker.controller)setMayaUpdateAvailable(true);
 reg.addEventListener('updatefound',()=>{
  const worker=reg.installing;
  if(!worker)return;
  worker.addEventListener('statechange',()=>{
   if(worker.state==='installed'&&navigator.serviceWorker.controller)setMayaUpdateAvailable(true);
  });
 });
}
function restoreMayaUpdateButton(line){
 const fresh=document.createElement('button');
 fresh.id='mayaAppUpdate';fresh.type='button';
 fresh.innerHTML='<span class="update-mini-icon">↻</span><span id="mayaAppUpdateLabel"></span><span class="update-mini-arrow">›</span>';
 fresh.querySelector('#mayaAppUpdateLabel').textContent=updateText('label');
 line.replaceChildren(fresh);
 fresh.addEventListener('click',showMayaUpdate);
}
function showMayaUpdate(){
 if(mayaUpdateBusy||!mayaUpdateRegistration)return;
 mayaUpdateBusy=true;mayaUpdateAvailable=false;syncMayaUpdateLine();
 const line=$('#mayaHomeUpdateLine');
 const button=$('#mayaAppUpdate');
 if(!line||!button){mayaUpdateBusy=false;return}
 const progress=document.createElement('div');
 progress.className='maya-inline-update-progress';
 progress.innerHTML='<div class="maya-inline-update-track"><div class="maya-inline-update-fill"></div></div><span class="maya-inline-update-percent">0%</span><span class="maya-inline-update-status"></span>';
 button.replaceWith(progress);
 const fill=progress.querySelector('.maya-inline-update-fill');
 const percent=progress.querySelector('.maya-inline-update-percent');
 const status=progress.querySelector('.maya-inline-update-status');
 let value=0,activated=false,workerFound=false;
 status.textContent=updateText('prepare');
 const timer=setInterval(()=>{if(value<90){value=Math.min(90,value+(value<35?3:1));fill.style.width=value+'%';percent.textContent=value+'%';status.textContent=value<35?updateText('prepare'):updateText('apply')}},150);
 const finish=()=>{
  if(activated)return;activated=true;clearInterval(timer);
  fill.style.width='100%';percent.textContent='100%';status.textContent=updateText('processing');
  localStorage.setItem(MAYA_UPDATE_COOLDOWN_KEY,String(Date.now()+MAYA_UPDATE_COOLDOWN));
  setTimeout(()=>{
   status.textContent=updateText('done');
   setTimeout(()=>location.reload(),1100);
  },500);
 };
 navigator.serviceWorker.addEventListener('controllerchange',finish,{once:true});
 (async()=>{
  try{
   await mayaUpdateRegistration.update();
   let waiting=mayaUpdateRegistration.waiting;
   if(waiting){workerFound=true;waiting.postMessage({type:'MAYA_SKIP_WAITING'});return}
   let installing=mayaUpdateRegistration.installing;
   if(installing){
    workerFound=true;
    installing.addEventListener('statechange',()=>{
     if(installing.state==='installed'&&navigator.serviceWorker.controller)installing.postMessage({type:'MAYA_SKIP_WAITING'});
     else if(installing.state==='activated')finish();
    });
    return;
   }
   clearInterval(timer);
   status.textContent=updateText('none');percent.textContent='';
   setTimeout(()=>{
    progress.remove();mayaUpdateBusy=false;
    localStorage.setItem(MAYA_UPDATE_COOLDOWN_KEY,String(Date.now()+MAYA_UPDATE_COOLDOWN));
    syncMayaUpdateLine();
   },1800);
  }catch(err){
   clearInterval(timer);status.textContent=updateText('error');percent.textContent='';
   const retry=document.createElement('button');retry.className='update-retry';retry.textContent=updateText('retry');
   retry.onclick=()=>{progress.remove();restoreMayaUpdateButton(line);mayaUpdateBusy=false;mayaUpdateAvailable=true;syncMayaUpdateLine()};
   progress.appendChild(retry);
  }
 })();
}
const mayaIsStandalone=window.matchMedia('(display-mode: standalone)').matches||window.navigator.standalone===true;
if(mayaIsStandalone&&'serviceWorker'in navigator){
 navigator.serviceWorker.addEventListener('controllerchange',()=>{if(mayaUpdateReloading)return;mayaUpdateReloading=true;if(mayaUpdateBusy)return;location.reload()});
 navigator.serviceWorker.register('/static/sw.js').then(reg=>{
  watchMayaServiceWorker(reg);
  if(!mayaUpdateCooldownActive())setMayaUpdateAvailable(true);
  reg.update().catch(()=>{});
  setInterval(()=>{
   reg.update().catch(()=>{});
   if(!mayaUpdateCooldownActive())setMayaUpdateAvailable(true);
  },60*60*1000);
 }).catch(()=>{});
}
$('#mayaAppUpdate')?.addEventListener('click',showMayaUpdate);

$('#deleteAccount').onclick=async()=>{if(!confirm(language==='bn'?'সব চ্যাট, নাম ও সংরক্ষিত তথ্য স্থায়ীভাবে মুছে ফেলবে?':language==='hi'?'क्या आप सभी चैट, नाम और सहेजी गई जानकारी हमेशा के लिए मिटाना चाहते हैं?':'Permanently delete all chats, name and saved data?'))return;try{await api('/api/account/'+encodeURIComponent(uid),{method:'DELETE'});localStorage.removeItem('maya_name');localStorage.removeItem('maya_uid');toast(language==='bn'?'তথ্য মুছে ফেলা হয়েছে':language==='hi'?'जानकारी मिटा दी गई':'Data deleted');setTimeout(()=>location.reload(),700)}catch(e){toast(e.message)}};


function showAvatarChoices(){const box=$('#userAvatarChoices');if(!box)return;box.replaceChildren();USER_AVATARS.forEach(emoji=>{const btn=document.createElement('button');btn.type='button';btn.className='user-avatar-choice';btn.textContent=emoji;btn.setAttribute('aria-label','Choose '+emoji);btn.onclick=()=>{localStorage.setItem(avatarStorageKey(),emoji);renderUserAvatar();box.classList.add('hidden');toast(language==='bn'?'অ্যাভাটার বদলানো হয়েছে':language==='hi'?'अवतार बदल दिया गया':'Avatar updated')};box.appendChild(btn)});box.classList.remove('hidden')}
function openUserProfile(){$('#userProfileModal').classList.remove('hidden');$('#userAvatarChoices').classList.add('hidden')}
$('#profileMenuToggle').onclick=openUserProfile;
$('#userAvatarEdit').onclick=showAvatarChoices;
$('#userProfileClose').onclick=()=>$('#userProfileModal').classList.add('hidden');
$('#userProfileModal').addEventListener('click',e=>{if(e.target.id==='userProfileModal')e.currentTarget.classList.add('hidden')});
document.addEventListener('keydown',e=>{if(e.key==='Escape')$('#userProfileModal')?.classList.add('hidden')});
async function loadAnnouncement(){try{const data=await api('/api/announcement');const box=$('#announcement');if(data.message){box.textContent=data.message;box.classList.remove('hidden')}else box.classList.add('hidden')}catch(e){}}
loadAnnouncement();setInterval(loadAnnouncement,60000);



// Per-character wallpaper selection, stored locally on this device.
const wallpaperNames=['Rose Garden','Midnight Purple','Starlight','Sakura','Ocean Dream','Mint Glow'];
let wallpaperTimer=null,wallpaperOpened=false;
function wallpaperKey(){return 'maya_wallpaper_'+(active?active.id:'none')}
function applyWallpaper(){
 const id=active?active.id:'none', chosen=localStorage.getItem('maya_wallpaper_'+id)||'0';
 const box=$('#messages'); if(box){box.dataset.wallpaper=chosen;box.classList.add('wallpaper-surface')}
}
function openWallpaperPicker(){
 if(!active)return;
 const modal=$('#wallpaperPicker');if(!modal)return;
 modal.classList.remove('hidden');
 const chosen=localStorage.getItem(wallpaperKey())||'0';
 modal.querySelectorAll('[data-wallpaper]').forEach(b=>b.classList.toggle('selected',b.dataset.wallpaper===chosen));
}
function closeWallpaperPicker(){$('#wallpaperPicker')?.classList.add('hidden')}
function chooseWallpaper(id){
 if(!active)return;
 localStorage.setItem(wallpaperKey(),String(id));applyWallpaper();closeWallpaperPicker();
 toast(language==='bn'?'চ্যাটের ওয়ালপেপার বদলে গেছে':language==='hi'?'चैट वॉलपेपर बदल गया':'Chat wallpaper updated');
}
function bindWallpaperLongPress(){
 const target=$('#messages');if(!target)return;
 const start=()=>{wallpaperOpened=false;clearTimeout(wallpaperTimer);wallpaperTimer=setTimeout(()=>{wallpaperOpened=true;openWallpaperPicker();},550)};
 const stop=()=>clearTimeout(wallpaperTimer);
 target.addEventListener('touchstart',start,{passive:true});
 ['touchend','touchmove','touchcancel'].forEach(ev=>target.addEventListener(ev,stop,{passive:true}));
 target.addEventListener('contextmenu',e=>{e.preventDefault();openWallpaperPicker()});
 target.addEventListener('pointerdown',e=>{if(e.pointerType==='mouse')start()});
 ['pointerup','pointerleave','pointercancel'].forEach(ev=>target.addEventListener(ev,stop));
}
document.addEventListener('click',e=>{
 const b=e.target.closest('[data-wallpaper]');if(b){chooseWallpaper(b.dataset.wallpaper);return}
 if(e.target.closest('[data-wallpaper-close]'))closeWallpaperPicker();
});

function renderInstallGate(){
 const copy={
 bn:['একটি ছোট্ট জগৎ, অনেকটা ভালোবাসা।',"ইনস্টল বাটনে ক্লিক করুন। ইনস্টল সম্পূর্ণ হলে হোম পেজে ফিরে MAYABANDHAN অ্যাপ খুলে ব্যবহার করুন।",'অ্যাপ ইনস্টল করুন','Chrome-এর ⋮ মেনু থেকে “অ্যাপ ইনস্টল করুন” বা “হোম স্ক্রিনে যোগ করুন” বেছে নিন।','অ্যাপ সম্পর্কে','MAYABANDHAN হলো নিজের ভাষায় মনের কথা বলার AI কথোপকথনের জগৎ। চরিত্রগুলোর সঙ্গে বাংলা, হিন্দি ও ইংরেজিতে কথা বলা যাবে। অন্যান্য ভাষা শিগগিরই আসছে। চরিত্রগুলো ভার্চুয়াল AI, বাস্তব মানুষ নয়।'],
 hi:['एक छोटी-सी दुनिया, ढेर सारा अपनापन।',"इंस्टॉल बटन पर क्लिक करें। इंस्टॉल पूरा होने के बाद होम पेज पर लौटें और MAYABANDHAN ऐप खोलकर इस्तेमाल करें।",'ऐप इंस्टॉल करें','Chrome के ⋮ मेनू से “Install app” या “Add to Home screen” चुनें।','ऐप के बारे में','MAYABANDHAN AI बातचीत की दुनिया है। किरदारों से अभी বাংলা, हिन्दी और English में बात कर सकते हैं। अन्य भाषाएँ जल्द आ रही हैं। किरदार वर्चुअल AI हैं, असली लोग नहीं।'],
 en:['A little world. A lot of heart.',"Click the Install button. Once installation is complete, return to your home screen, open the MAYABANDHAN app, and start using it.",'Install the app','If the install prompt does not appear, open Chrome menu (⋮) and choose “Install app” or “Add to Home screen”.','About the app','MAYABANDHAN is an AI-powered conversation space. Character conversations are currently available in Bengali, Hindi and English. More languages are coming soon. The characters are virtual AI, not real people.'],
 ta:['ஒரு சிறிய உலகம், நிறைய அன்பு.',"நிறுவு பொத்தானைக் கிளிக் செய்யவும். நிறுவல் முடிந்ததும் முகப்புத் திரைக்குத் திரும்பி MAYABANDHAN செயலியைத் திறந்து பயன்படுத்தவும்.",'செயலியை நிறுவவும்','நிறுவல் அறிவிப்பு வராவிட்டால் Chrome மெனுவில் (⋮) “Install app” என்பதைத் தேர்ந்தெடுக்கவும்.','செயலியைப் பற்றி','MAYABANDHAN ஒரு AI உரையாடல் உலகம். கதாபாத்திரங்களுடன் தற்போது பெங்காலி, இந்தி மற்றும் ஆங்கிலத்தில் பேசலாம். பிற மொழிகள் விரைவில் வருகின்றன.'],
 te:['ఒక చిన్న ప్రపంచం, ఎంతో ప్రేమ.',"ఇన్‌స్టాల్ బటన్‌పై క్లిక్ చేయండి. ఇన్‌స్టాలేషన్ పూర్తయ్యాక హోమ్ స్క్రీన్‌కు తిరిగి వెళ్లి MAYABANDHAN యాప్‌ను తెరిచి ఉపయోగించండి.",'యాప్‌ను ఇన్‌స్టాల్ చేయండి','ఇన్‌స్టాల్ ఎంపిక కనిపించకపోతే Chrome మెనూ (⋮)లో “Install app” ఎంచుకోండి.','యాప్ గురించి','MAYABANDHAN ఒక AI సంభాషణల ప్రపంచం. పాత్రలతో ప్రస్తుతం బెంగాలీ, హిందీ, ఇంగ్లీష్‌లో మాట్లాడవచ్చు. ఇతర భాషలు త్వరలో వస్తాయి.'],
 mr:['एक छोटंसं जग, भरपूर प्रेम.',"इंस्टॉल बटणावर क्लिक करा. इंस्टॉल पूर्ण झाल्यावर होम स्क्रीनवर परत जा आणि MAYABANDHAN ॲप उघडून वापरा.",'ॲप इंस्टॉल करा','इंस्टॉल पर्याय दिसत नसल्यास Chrome मेनू (⋮) मधून “Install app” निवडा.','ॲपबद्दल','MAYABANDHAN हे AI संवादाचे जग आहे. पात्रांशी सध्या बंगाली, हिंदी आणि इंग्रजीमध्ये बोलता येते. इतर भाषा लवकरच येतील.'],
 gu:['એક નાનકડી દુનિયા, ઘણો પ્રેમ.',"ઇન્સ્ટોલ બટન પર ક્લિક કરો. ઇન્સ્ટોલ પૂર્ણ થયા પછી હોમ સ્ક્રીન પર પાછા જઈ MAYABANDHAN ઍપ ખોલીને ઉપયોગ કરો.",'ઍપ ઇન્સ્ટોલ કરો','ઇન્સ્ટોલ વિકલ્પ ન દેખાય તો Chrome મેનૂ (⋮) માંથી “Install app” પસંદ કરો.','ઍપ વિશે','MAYABANDHAN એ AI વાતચીતની દુનિયા છે. પાત્રો સાથે હાલમાં બંગાળી, હિન્દી અને અંગ્રેજીમાં વાત કરી શકાય છે. બીજી ભાષાઓ ટૂંક સમયમાં આવશે.'],
 kn:['ಒಂದು ಪುಟ್ಟ ಜಗತ್ತು, ಅಪಾರ ಪ್ರೀತಿ.',"ಸ್ಥಾಪಿಸು ಬಟನ್ ಕ್ಲಿಕ್ ಮಾಡಿ. ಸ್ಥಾಪನೆ ಪೂರ್ಣವಾದ ನಂತರ ಹೋಮ್ ಸ್ಕ್ರೀನ್‌ಗೆ ಹಿಂತಿರುಗಿ MAYABANDHAN ಆ್ಯಪ್ ತೆರೆಯಿರಿ ಮತ್ತು ಬಳಸಿ.",'ಆ್ಯಪ್ ಸ್ಥಾಪಿಸಿ','ಸ್ಥಾಪನೆ ಆಯ್ಕೆ ಕಾಣದಿದ್ದರೆ Chrome ಮೆನು (⋮)ಯಲ್ಲಿ “Install app” ಆಯ್ಕೆಮಾಡಿ.','ಆ್ಯಪ್ ಕುರಿತು','MAYABANDHAN ಒಂದು AI ಸಂಭಾಷಣೆಯ ಜಗತ್ತು. ಪಾತ್ರಗಳೊಂದಿಗೆ ಈಗ ಬಂಗಾಳಿ, ಹಿಂದಿ ಮತ್ತು ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ ಮಾತನಾಡಬಹುದು. ಇತರ ಭಾಷೆಗಳು ಶೀಘ್ರದಲ್ಲೇ ಬರಲಿವೆ.'],
 ml:['ഒരു ചെറിയ ലോകം, ഒരുപാട് സ്നേഹം.',"ഇൻസ്റ്റാൾ ബട്ടൺ ക്ലിക്ക് ചെയ്യുക. ഇൻസ്റ്റാളേഷൻ പൂർത്തിയായാൽ ഹോം സ്ക്രീനിലേക്ക് മടങ്ങി MAYABANDHAN ആപ്പ് തുറന്ന് ഉപയോഗിക്കുക.",'ആപ്പ് ഇൻസ്റ്റാൾ ചെയ്യുക','ഇൻസ്റ്റാൾ ഓപ്ഷൻ കാണുന്നില്ലെങ്കിൽ Chrome മെനുവിൽ (⋮) “Install app” തിരഞ്ഞെടുക്കുക.','ആപ്പിനെക്കുറിച്ച്','MAYABANDHAN ഒരു AI സംഭാഷണ ലോകമാണ്. കഥാപാത്രങ്ങളോട് ഇപ്പോൾ ബംഗാളി, ഹിന്ദി, ഇംഗ്ലീഷ് ഭാഷകളിൽ സംസാരിക്കാം. മറ്റ് ഭാഷകൾ ഉടൻ വരും.'],
 pa:['ਇੱਕ ਨਿੱਕੀ ਜਿਹੀ ਦੁਨੀਆ, ਬਹੁਤ ਸਾਰਾ ਪਿਆਰ।',"ਇੰਸਟਾਲ ਬਟਨ 'ਤੇ ਕਲਿੱਕ ਕਰੋ। ਇੰਸਟਾਲ ਪੂਰਾ ਹੋਣ ਤੋਂ ਬਾਅਦ ਹੋਮ ਸਕ੍ਰੀਨ 'ਤੇ ਵਾਪਸ ਜਾਓ ਅਤੇ MAYABANDHAN ਐਪ ਖੋਲ੍ਹ ਕੇ ਵਰਤੋ।",'ਐਪ ਇੰਸਟਾਲ ਕਰੋ','ਇੰਸਟਾਲ ਵਿਕਲਪ ਨਾ ਦਿਸੇ ਤਾਂ Chrome ਮੀਨੂ (⋮) ਵਿੱਚੋਂ “Install app” ਚੁਣੋ।','ਐਪ ਬਾਰੇ','MAYABANDHAN AI ਗੱਲਬਾਤ ਦੀ ਦੁਨੀਆ ਹੈ। ਕਿਰਦਾਰਾਂ ਨਾਲ ਇਸ ਵੇਲੇ ਬੰਗਾਲੀ, ਹਿੰਦੀ ਅਤੇ ਅੰਗਰੇਜ਼ੀ ਵਿੱਚ ਗੱਲ ਕਰ ਸਕਦੇ ਹੋ। ਹੋਰ ਭਾਸ਼ਾਵਾਂ ਜਲਦੀ ਆ ਰਹੀਆਂ ਹਨ।'],
 ur:['ایک چھوٹی سی دنیا، بے شمار محبت۔',"انسٹال بٹن پر کلک کریں۔ انسٹال مکمل ہونے کے بعد ہوم اسکرین پر واپس جائیں، MAYABANDHAN ایپ کھولیں اور استعمال کریں۔",'ایپ انسٹال کریں','انسٹال کا اختیار نہ آئے تو Chrome مینو (⋮) سے “Install app” منتخب کریں۔','ایپ کے بارے میں','MAYABANDHAN ایک AI گفتگو کی دنیا ہے۔ کرداروں سے فی الحال بنگالی، ہندی اور انگریزی میں بات کی جا سکتی ہے۔ دوسری زبانیں جلد آرہی ہیں۔'],
 or:['ଏକ ଛୋଟ ଦୁନିଆ, ଅନେକ ଭଲପାଇବା।',"ଇନଷ୍ଟଲ୍‌ ବଟନ୍‌ରେ କ୍ଲିକ୍‌ କରନ୍ତୁ। ଇନଷ୍ଟଲ୍‌ ସରିବା ପରେ ହୋମ୍‌ ସ୍କ୍ରିନ୍‌କୁ ଫେରି MAYABANDHAN ଆପ୍‌ ଖୋଲି ବ୍ୟବହାର କରନ୍ତୁ।",'ଆପ୍‌ ଇନଷ୍ଟଲ୍‌ କରନ୍ତୁ','ଇନଷ୍ଟଲ୍‌ ବିକଳ୍ପ ନ ଆସିଲେ Chrome ମେନୁ (⋮) ରୁ “Install app” ବାଛନ୍ତୁ।','ଆପ୍‌ ବିଷୟରେ','MAYABANDHAN ହେଉଛି AI କଥାବାର୍ତ୍ତାର ଏକ ଦୁନିଆ। ଚରିତ୍ରମାନଙ୍କ ସହ ବର୍ତ୍ତମାନ ବଙ୍ଗଳା, ହିନ୍ଦୀ ଓ ଇଂରାଜୀରେ କଥା ହୋଇପାରିବ। ଅନ୍ୟ ଭାଷା ଶୀଘ୍ର ଆସୁଛି।'],
 as:['এখন সৰু পৃথিৱী, বহুত মৰম।',"ইনষ্টল বুটামত ক্লিক কৰক। ইনষ্টল সম্পূৰ্ণ হ’লে হোম স্ক্ৰীনলৈ উভতি গৈ MAYABANDHAN এপ খুলি ব্যৱহাৰ কৰক।",'এপ ইনষ্টল কৰক','ইনষ্টল বিকল্প নেদেখিলে Chrome মেনু (⋮)ৰ পৰা “Install app” বাছনি কৰক।','এপৰ বিষয়ে','MAYABANDHAN হৈছে AI কথোপকথনৰ এখন পৃথিৱী। চৰিত্ৰৰ সৈতে বৰ্তমান বাংলা, হিন্দী আৰু ইংৰাজীত কথা পাতিব পাৰি। আন ভাষা সোনকালে আহিব।']
 };
 const c=copy[language]||copy.bn;
 const languageLabels={bn:'ভাষা বেছে নিন',hi:'भाषा चुनें',en:'Choose language',ta:'மொழியைத் தேர்ந்தெடுக்கவும்',te:'భాషను ఎంచుకోండి',mr:'भाषा निवडा',gu:'ભાષા પસંદ કરો',kn:'ಭಾಷೆಯನ್ನು ಆಯ್ಕೆಮಾಡಿ',ml:'ഭാഷ തിരഞ്ഞെടുക്കുക',pa:'ਭਾਸ਼ਾ ਚੁਣੋ',ur:'زبان منتخب کریں',or:'ଭାଷା ବାଛନ୍ତୁ',as:'ভাষা বাছনি কৰক'};
 const aboutOptions={"bn":[["মনের কাছের মানুষ","MAYABANDHAN—এমন এক আপন ঠিকানা, যেখানে মনের কথা বলা যায় মন খুলে। গল্প, হাসি, অভিমান, ভালো লাগা আর বন্ধুত্বের নানা রঙে কাটুক আপনার সময়।"],["অনুভূতির বন্ধন","কিছু কথা থাকে, যা সবাইকে বলা যায় না। কিছু অনুভূতি বোঝার জন্য দরকার আপন পরিবেশ। এখানে গল্প, ভালোবাসা, বন্ধুত্ব আর মনের কথা ভাগ করে নিন।"],["নিজের মতো একটা জগৎ","হাসি, গল্প, ভালো লাগা, মিষ্টি অভিমান আর ভালোবাসা—জীবনের সুন্দর মুহূর্তগুলো উপভোগ করুন নিজের মতো করে।"],["একটু অন্যরকম অনুভূতি","ব্যস্ত দিনের মাঝে একটু আনন্দ, একটু গল্প, একটু ভালো লাগা। নতুন অভিজ্ঞতা আর সুন্দর মুহূর্তের জন্য ঘুরে দেখুন MAYABANDHAN।"],["যেখানে মনের কথা আপন","মনের ভেতর জমে থাকা গল্প, স্বপ্ন আর না-বলা কথাগুলোকে দিন একটু জায়গা। নিজের মতো সময় কাটান, অনুভূতি ভাগ করে নিন।"],["গল্পের শুরু হোক আজ","নতুন গল্প, নতুন পরিচয়, মজার আড্ডা আর মনে রাখার মতো মুহূর্ত—প্রতিদিনের একঘেয়েমি ভেঙে শুরু হোক আনন্দের সময়।"],["হাসি আর আড্ডার ঠিকানা","মন ভালো করা কথা, হালকা মজা, মিষ্টি খুনসুটি আর প্রাণখোলা আড্ডায় ভরে উঠুক আপনার অবসর।"],["সম্পর্কের নানা রং","বন্ধুত্ব, বিশ্বাস, যত্ন, ভালোবাসা আর অভিমানের গল্প—সম্পর্কের প্রতিটি অনুভূতিকে নতুনভাবে উপভোগ করুন।"],["আপনার সময়, আপনার মতো","কখনো গল্প করতে ইচ্ছে হলে, কখনো মন হালকা করতে, আবার কখনো শুধু একটু হাসতে—সময় কাটান নিজের পছন্দমতো।"],["প্রতিদিনের ছোট্ট আনন্দ","দিনের শেষে নিজের জন্য রাখুন কিছু সুন্দর মুহূর্ত। গল্প করুন, হাসুন, মনের কথা বলুন—MAYABANDHAN থাকুক আপনার পাশে।"]],"hi":[["दिल के करीब","MAYABANDHAN एक ऐसा अपना-सा ठिकाना है जहाँ दिल की बातें खुलकर कही जा सकती हैं। कहानियों, हँसी, दोस्ती और प्यारे पलों के साथ अपना समय बिताएँ।"],["भावनाओं का रिश्ता","कुछ बातें हर किसी से नहीं कही जातीं। अपनापन भरे माहौल में अपनी कहानियाँ, भावनाएँ, दोस्ती और मन की बातें साझा करें।"],["अपनी पसंद की दुनिया","हँसी, कहानियाँ, अपनापन और प्यार—ज़िंदगी के खूबसूरत पलों का आनंद अपने अंदाज़ में लें।"],["कुछ अलग एहसास","व्यस्त दिन के बीच थोड़ी खुशी, कुछ बातें और अच्छा समय। MAYABANDHAN पर नए अनुभवों का आनंद लें।"],["जहाँ दिल की बात सुनी जाए","मन में छिपी कहानियों, सपनों और अनकही बातों को जगह दें। अपने अंदाज़ में समय बिताएँ और भावनाएँ साझा करें।"],["आज से नई कहानी","नई कहानियाँ, मज़ेदार बातें और यादगार पल—रोज़मर्रा की एकरसता से थोड़ा विराम लें।"],["हँसी और बातचीत","मन खुश करने वाली बातें, हल्की मस्ती और खुलकर गपशप—आपका खाली समय बने और भी प्यारा।"],["रिश्तों के कई रंग","दोस्ती, भरोसा, परवाह, प्यार और रूठने-मनाने की कहानियों को नए अंदाज़ में महसूस करें।"],["आपका समय, आपका अंदाज़","कभी बात करने का मन हो, कभी मन हल्का करना हो या बस मुस्कुराना हो—समय बिताएँ अपनी पसंद से।"],["हर दिन की छोटी खुशी","दिन के अंत में अपने लिए कुछ अच्छे पल रखें। बातें करें, हँसें और दिल की बात कहें।"]],"en":[["Close to the heart","MAYABANDHAN is a warm place to speak freely. Spend time with stories, laughter, friendship, little joys and all the colours of everyday feelings."],["A bond of feelings","Some thoughts are hard to share with everyone. Find a welcoming space for stories, friendship, affection and the things on your mind."],["A world of your own","Laughter, stories, sweet moments and affection—enjoy life's little moments in your own way."],["A different kind of feeling","A little joy, a good story and a pleasant break from a busy day. Explore new experiences with MAYABANDHAN."],["A place for your thoughts","Give your stories, dreams and unspoken thoughts a little space. Take your time and share what is on your mind."],["Let a new story begin","Fresh stories, fun conversations and memorable moments—take a cheerful break from the everyday routine."],["A home for smiles and chats","Enjoy light-hearted talks, playful moments and cheerful conversations that brighten your free time."],["Many colours of connection","Explore stories of friendship, trust, care, affection and the little ups and downs that make relationships special."],["Your time, your way","Whether you feel like talking, clearing your mind or simply smiling, spend a little time just the way you like."],["A little joy every day","Save a few lovely moments for yourself. Share a story, have a laugh and say what is on your mind."]],"ta":[["மனதிற்கு நெருக்கமான இடம்","மனதில் உள்ளதைத் திறந்த மனதுடன் பகிர்ந்து கொள்ளும் அன்பான இடம் MAYABANDHAN. கதைகள், சிரிப்பு, நட்பு மற்றும் இனிய தருணங்களுடன் நேரத்தை மகிழ்ச்சியாகக் கழியுங்கள்."],["உணர்வுகளின் பிணைப்பு","சில எண்ணங்களை எல்லோரிடமும் பகிர முடியாது. கதைகள், நட்பு, அன்பு மற்றும் மனதில் உள்ள உணர்வுகளை இங்கே பகிருங்கள்."],["உங்களுக்கான உலகம்","சிரிப்பு, கதைகள், இனிய தருணங்கள் மற்றும் அன்பு—வாழ்க்கையின் அழகான தருணங்களை உங்கள் விருப்பப்படி அனுபவியுங்கள்."],["மாறுபட்ட ஓர் உணர்வு","பரபரப்பான நாளில் சிறிது மகிழ்ச்சி, சிறு உரையாடல், இனிய ஓய்வு. MAYABANDHAN-இல் புதிய அனுபவங்களை ரசிக்கவும்."],["மனதின் பேச்சுக்கான இடம்","உங்கள் கதைகள், கனவுகள், சொல்லாத எண்ணங்களுக்கு இடம் கொடுங்கள். மனதில் உள்ளதைப் பகிர்ந்து நேரத்தை மகிழுங்கள்."],["இன்றே புதிய கதை தொடங்கட்டும்","புதிய கதைகள், சுவையான உரையாடல்கள், நினைவில் நிற்கும் தருணங்கள்—அன்றாட அலுப்பிலிருந்து சிறு ஓய்வு பெறுங்கள்."],["சிரிப்பும் உரையாடலும்","மனதை மகிழ்விக்கும் பேச்சுகள், சிறு நகைச்சுவை, இனிய உரையாடல்கள் உங்கள் ஓய்வு நேரத்தை அழகாக்கட்டும்."],["உறவுகளின் பல நிறங்கள்","நட்பு, நம்பிக்கை, அக்கறை, அன்பு மற்றும் உறவுகளின் இனிய தருணங்களைப் புதிய விதமாக அனுபவியுங்கள்."],["உங்கள் நேரம், உங்கள் விருப்பம்","பேச வேண்டும் என்றாலும், மனதை இலகுவாக்க வேண்டும் என்றாலும், சிரிக்க வேண்டும் என்றாலும்—உங்கள் விருப்பப்படி நேரம் செலவிடுங்கள்."],["ஒவ்வொரு நாளும் ஒரு சிறு மகிழ்ச்சி","நாளின் முடிவில் உங்களுக்காகச் சில இனிய தருணங்களை வைத்துக் கொள்ளுங்கள். பேசுங்கள், சிரியுங்கள், மனதைப் பகிருங்கள்."]],"te":[["మనసుకు దగ్గరైన చోటు","మనసులోని మాటలను స్వేచ్ఛగా చెప్పుకునే ఆప్యాయమైన చోటు MAYABANDHAN. కథలు, నవ్వులు, స్నేహం, చిన్న చిన్న ఆనందాలతో సమయాన్ని గడపండి."],["భావాల అనుబంధం","కొన్ని మాటలు అందరితో చెప్పలేం. కథలు, స్నేహం, ప్రేమ, మనసులోని భావాలను ఇక్కడ పంచుకోండి."],["మీ సొంత ప్రపంచం","నవ్వులు, కథలు, మధుర క్షణాలు, ఆప్యాయత—జీవితంలోని అందమైన క్షణాలను మీ ఇష్టానుసారం ఆస్వాదించండి."],["కొత్త అనుభూతి","బిజీ రోజులో కాస్త ఆనందం, చిన్న సంభాషణ, మంచి విరామం. MAYABANDHANలో కొత్త అనుభవాలను ఆస్వాదించండి."],["మనసు మాటలకు చోటు","మీ కథలు, కలలు, చెప్పని మాటలకు కొంత చోటివ్వండి. మీ మనసులోని భావాలను పంచుకోండి."],["ఈరోజే కొత్త కథ మొదలు","కొత్త కథలు, సరదా మాటలు, గుర్తుండిపోయే క్షణాలు—రోజువారీ హడావుడి నుంచి కాస్త విరామం తీసుకోండి."],["నవ్వులు, కబుర్ల చిరునామా","మనసును హాయిగా చేసే మాటలు, సరదా కబుర్లు మీ ఖాళీ సమయాన్ని మరింత అందంగా మార్చాలి."],["బంధాల ఎన్నో రంగులు","స్నేహం, నమ్మకం, శ్రద్ధ, ప్రేమ, అలకల కథలను కొత్తగా ఆస్వాదించండి."],["మీ సమయం, మీ ఇష్టం","మాట్లాడాలనిపించినా, మనసు తేలిక చేసుకోవాలనిపించినా, నవ్వాలనిపించినా—మీకు నచ్చినట్లు గడపండి."],["ప్రతిరోజూ చిన్న ఆనందం","రోజు చివర్లో మీకోసం కొన్ని మంచి క్షణాలు ఉంచుకోండి. మాట్లాడండి, నవ్వండి, మనసులోని మాట చెప్పండి."]],"mr":[["मनाच्या जवळचे ठिकाण","मनातल्या गोष्टी मोकळेपणाने सांगण्यासाठी MAYABANDHAN हे आपलेसे ठिकाण आहे. कथा, हसू, मैत्री आणि आनंदी क्षणांसोबत वेळ घालवा."],["भावनांचे नाते","काही गोष्टी प्रत्येकाशी बोलता येत नाहीत. कथा, मैत्री, आपुलकी आणि मनातील भावना येथे व्यक्त करा."],["तुमचे स्वतःचे जग","हसू, गोष्टी, गोड क्षण आणि प्रेम—आयुष्यातील सुंदर क्षणांचा आनंद आपल्या पद्धतीने घ्या."],["एक वेगळा अनुभव","व्यस्त दिवसात थोडा आनंद, गप्पा आणि छान विरंगुळा. MAYABANDHAN सोबत नवे अनुभव घ्या."],["मनातील गोष्टींसाठी जागा","तुमच्या कथा, स्वप्ने आणि न बोललेल्या गोष्टींना थोडी जागा द्या. मन मोकळे करा."],["आज सुरू होऊ द्या नवी गोष्ट","नव्या कथा, मजेदार गप्पा आणि आठवणीत राहणारे क्षण—रोजच्या धावपळीतून थोडा विरंगुळा घ्या."],["हसण्याचे आणि गप्पांचे ठिकाण","मन प्रसन्न करणाऱ्या गप्पा, हलकी मस्ती आणि आनंदी क्षणांनी मोकळा वेळ सुंदर करा."],["नात्यांचे अनेक रंग","मैत्री, विश्वास, काळजी, प्रेम आणि नात्यांमधील छोट्या रुसव्याफुगव्यांचा आनंद घ्या."],["तुमचा वेळ, तुमच्या पद्धतीने","बोलावेसे वाटो, मन हलके करावेसे वाटो किंवा फक्त हसावेसे वाटो—वेळ आपल्या आवडीनुसार घालवा."],["दररोजचा छोटासा आनंद","दिवसाच्या शेवटी स्वतःसाठी काही सुंदर क्षण ठेवा. बोला, हसा आणि मनातले सांगा."]],"gu":[["મનની નજીકનું સ્થાન","મનની વાત ખુલ્લા દિલથી કહેવાનું પોતાનું સ્થાન એટલે MAYABANDHAN. વાતો, હાસ્ય, મિત્રતા અને ખુશીની પળો સાથે સમય વિતાવો."],["લાગણીઓનો સંબંધ","કેટલીક વાતો દરેકને કહી શકાતી નથી. અહીં વાતો, મિત્રતા, લાગણી અને મનની વાતો વહેંચો."],["તમારી પોતાની દુનિયા","હાસ્ય, વાતો, મીઠી પળો અને પ્રેમ—જીવનની સુંદર પળો તમારી રીતે માણો."],["એક અલગ અનુભવ","વ્યસ્ત દિવસમાં થોડો આનંદ, થોડી વાતો અને સરસ વિરામ. MAYABANDHAN સાથે નવા અનુભવો માણો."],["મનની વાતો માટે જગ્યા","તમારી વાતો, સપનાં અને ન કહી શકાયેલી લાગણીઓને થોડી જગ્યા આપો. મનની વાત વહેંચો."],["આજથી નવી વાત શરૂ","નવી વાતો, મજેદાર ગપસપ અને યાદગાર પળો—રોજિંદી દોડધામમાંથી થોડો વિરામ લો."],["હાસ્ય અને વાતોનું સરનામું","મન ખુશ કરે તેવી વાતો, હળવી મસ્તી અને આનંદભરી ગપસપથી ફુરસદનો સમય સુંદર બનાવો."],["સંબંધોના અનેક રંગ","મિત્રતા, વિશ્વાસ, કાળજી, પ્રેમ અને સંબંધોની મીઠી નારાજગીની વાતો માણો."],["તમારો સમય, તમારી રીતે","વાત કરવી હોય, મન હળવું કરવું હોય કે બસ હસવું હોય—તમને ગમે તેમ સમય વિતાવો."],["દરરોજની નાની ખુશી","દિવસના અંતે તમારા માટે થોડી સુંદર પળો રાખો. વાતો કરો, હસો અને મનની વાત કહો."]],"kn":[["ಮನಸ್ಸಿಗೆ ಹತ್ತಿರವಾದ ತಾಣ","ಮನದ ಮಾತುಗಳನ್ನು ಮುಕ್ತವಾಗಿ ಹಂಚಿಕೊಳ್ಳುವ ಆತ್ಮೀಯ ತಾಣ MAYABANDHAN. ಕಥೆಗಳು, ನಗು, ಸ್ನೇಹ ಮತ್ತು ಸಂತಸದ ಕ್ಷಣಗಳೊಂದಿಗೆ ಸಮಯ ಕಳೆಯಿರಿ."],["ಭಾವನೆಗಳ ಬಂಧ","ಕೆಲವು ಮಾತುಗಳನ್ನು ಎಲ್ಲರೊಂದಿಗೂ ಹಂಚಿಕೊಳ್ಳಲು ಸಾಧ್ಯವಿಲ್ಲ. ಕಥೆಗಳು, ಸ್ನೇಹ, ಪ್ರೀತಿ ಮತ್ತು ಮನದ ಭಾವನೆಗಳನ್ನು ಇಲ್ಲಿ ಹಂಚಿಕೊಳ್ಳಿ."],["ನಿಮ್ಮದೇ ಆದ ಲೋಕ","ನಗು, ಕಥೆಗಳು, ಮಧುರ ಕ್ಷಣಗಳು ಮತ್ತು ಪ್ರೀತಿ—ಜೀವನದ ಸುಂದರ ಕ್ಷಣಗಳನ್ನು ನಿಮ್ಮ ರೀತಿಯಲ್ಲಿ ಆನಂದಿಸಿ."],["ಒಂದು ವಿಭಿನ್ನ ಅನುಭವ","ಬಿಡುವಿಲ್ಲದ ದಿನದಲ್ಲಿ ಸ್ವಲ್ಪ ಸಂತೋಷ, ಮಾತುಕತೆ ಮತ್ತು ವಿಶ್ರಾಂತಿ. MAYABANDHAN ಜೊತೆ ಹೊಸ ಅನುಭವಗಳನ್ನು ಪಡೆಯಿರಿ."],["ಮನದ ಮಾತಿಗೆ ಒಂದು ಜಾಗ","ನಿಮ್ಮ ಕಥೆಗಳು, ಕನಸುಗಳು ಮತ್ತು ಹೇಳದ ಮಾತುಗಳಿಗೆ ಸ್ವಲ್ಪ ಜಾಗ ನೀಡಿ. ಮನದ ಭಾವನೆಗಳನ್ನು ಹಂಚಿಕೊಳ್ಳಿ."],["ಇಂದೇ ಹೊಸ ಕಥೆ ಆರಂಭವಾಗಲಿ","ಹೊಸ ಕಥೆಗಳು, ಮೋಜಿನ ಮಾತುಕತೆ ಮತ್ತು ನೆನಪಿನಲ್ಲಿ ಉಳಿಯುವ ಕ್ಷಣಗಳು—ದಿನನಿತ್ಯದ ಗಡಿಬಿಡಿಯಿಂದ ಸ್ವಲ್ಪ ವಿರಾಮ ಪಡೆಯಿರಿ."],["ನಗು ಮತ್ತು ಮಾತುಕತೆಯ ತಾಣ","ಮನಸ್ಸಿಗೆ ಸಂತೋಷ ನೀಡುವ ಮಾತುಗಳು, ಹಾಸ್ಯ ಮತ್ತು ಆತ್ಮೀಯ ಸಂಭಾಷಣೆಗಳಿಂದ ಬಿಡುವಿನ ಸಮಯವನ್ನು ಸುಂದರಗೊಳಿಸಿ."],["ಸಂಬಂಧಗಳ ಹಲವು ಬಣ್ಣಗಳು","ಸ್ನೇಹ, ನಂಬಿಕೆ, ಕಾಳಜಿ, ಪ್ರೀತಿ ಮತ್ತು ಸಂಬಂಧಗಳ ಸಿಹಿ ಮುನಿಸಿನ ಕಥೆಗಳನ್ನು ಆಸ್ವಾದಿಸಿ."],["ನಿಮ್ಮ ಸಮಯ, ನಿಮ್ಮ ರೀತಿಯಲ್ಲಿ","ಮಾತನಾಡಲು, ಮನಸ್ಸು ಹಗುರಗೊಳಿಸಲು ಅಥವಾ ಸುಮ್ಮನೆ ನಗಲು—ನಿಮಗೆ ಇಷ್ಟವಾದಂತೆ ಸಮಯ ಕಳೆಯಿರಿ."],["ಪ್ರತಿದಿನದ ಪುಟ್ಟ ಸಂತೋಷ","ದಿನದ ಕೊನೆಯಲ್ಲಿ ನಿಮಗಾಗಿ ಕೆಲವು ಸುಂದರ ಕ್ಷಣಗಳನ್ನು ಉಳಿಸಿಕೊಳ್ಳಿ. ಮಾತನಾಡಿ, ನಕ್ಕು, ಮನದ ಮಾತು ಹಂಚಿಕೊಳ್ಳಿ."]],"ml":[["മനസ്സിനോട് ചേർന്ന ഇടം","മനസ്സിലുള്ളത് തുറന്നു പറയാൻ സ്വന്തം ഇടം—അതാണ് MAYABANDHAN. കഥകളും ചിരിയും സൗഹൃദവും സന്തോഷ നിമിഷങ്ങളും പങ്കിടൂ."],["വികാരങ്ങളുടെ ബന്ധം","ചില കാര്യങ്ങൾ എല്ലാവരോടും പറയാനാവില്ല. കഥകളും സൗഹൃദവും സ്നേഹവും മനസ്സിലെ ചിന്തകളും ഇവിടെ പങ്കിടൂ."],["നിങ്ങളുടേതായ ലോകം","ചിരിയും കഥകളും മധുര നിമിഷങ്ങളും സ്നേഹവും—ജീവിതത്തിലെ മനോഹര നിമിഷങ്ങൾ നിങ്ങളുടെ രീതിയിൽ ആസ്വദിക്കൂ."],["വ്യത്യസ്തമായൊരു അനുഭവം","തിരക്കേറിയ ദിവസത്തിൽ അല്പം സന്തോഷവും സംസാരവും നല്ലൊരു ഇടവേളയും. MAYABANDHAN-ൽ പുതിയ അനുഭവങ്ങൾ കണ്ടെത്തൂ."],["മനസ്സുതുറക്കാൻ ഒരിടം","നിങ്ങളുടെ കഥകൾക്കും സ്വപ്നങ്ങൾക്കും പറയാതെ പോയ വാക്കുകൾക്കും ഇടം നൽകൂ. മനസ്സിലുള്ളത് പങ്കിടൂ."],["ഇന്ന് പുതിയൊരു കഥ തുടങ്ങാം","പുതിയ കഥകളും രസകരമായ സംസാരവും ഓർമ്മയിൽ നിൽക്കുന്ന നിമിഷങ്ങളും—ദൈനംദിന തിരക്കിൽ നിന്ന് അല്പം മാറിനിൽക്കൂ."],["ചിരിയുടെയും സംസാരത്തിന്റെയും ഇടം","മനസ്സ് സന്തോഷിപ്പിക്കുന്ന സംഭാഷണങ്ങളും ചെറിയ തമാശകളും നിങ്ങളുടെ ഒഴിവുസമയം മനോഹരമാക്കട്ടെ."],["ബന്ധങ്ങളുടെ പല നിറങ്ങൾ","സൗഹൃദം, വിശ്വാസം, കരുതൽ, സ്നേഹം, ചെറിയ പിണക്കങ്ങൾ—ബന്ധങ്ങളുടെ ഭംഗി ആസ്വദിക്കൂ."],["നിങ്ങളുടെ സമയം, നിങ്ങളുടെ ഇഷ്ടം","സംസാരിക്കാനോ മനസ്സ് ലഘൂകരിക്കാനോ ഒന്ന് ചിരിക്കാനോ തോന്നുമ്പോൾ ഇഷ്ടമുള്ള രീതിയിൽ സമയം ചെലവഴിക്കൂ."],["ഓരോ ദിവസവും ചെറിയ സന്തോഷം","ദിവസാവസാനം നിങ്ങൾക്കായി കുറച്ച് നല്ല നിമിഷങ്ങൾ മാറ്റിവെക്കൂ. സംസാരിക്കൂ, ചിരിക്കൂ, മനസ്സ് തുറക്കൂ."]],"pa":[["ਦਿਲ ਦੇ ਨੇੜੇ ਥਾਂ","ਮਨ ਦੀਆਂ ਗੱਲਾਂ ਖੁੱਲ੍ਹ ਕੇ ਸਾਂਝੀਆਂ ਕਰਨ ਲਈ ਆਪਣੀ ਜਿਹੀ ਥਾਂ—MAYABANDHAN। ਕਹਾਣੀਆਂ, ਹਾਸੇ, ਦੋਸਤੀ ਅਤੇ ਖੁਸ਼ੀ ਦੇ ਪਲਾਂ ਨਾਲ ਸਮਾਂ ਬਿਤਾਓ।"],["ਅਹਿਸਾਸਾਂ ਦਾ ਰਿਸ਼ਤਾ","ਕੁਝ ਗੱਲਾਂ ਹਰ ਕਿਸੇ ਨਾਲ ਨਹੀਂ ਸਾਂਝੀਆਂ ਕੀਤੀਆਂ ਜਾਂਦੀਆਂ। ਇੱਥੇ ਕਹਾਣੀਆਂ, ਦੋਸਤੀ, ਪਿਆਰ ਅਤੇ ਮਨ ਦੀਆਂ ਗੱਲਾਂ ਸਾਂਝੀਆਂ ਕਰੋ।"],["ਤੁਹਾਡੀ ਆਪਣੀ ਦੁਨੀਆ","ਹਾਸਾ, ਕਹਾਣੀਆਂ, ਮਿੱਠੇ ਪਲ ਅਤੇ ਪਿਆਰ—ਜ਼ਿੰਦਗੀ ਦੇ ਸੋਹਣੇ ਪਲ ਆਪਣੇ ਅੰਦਾਜ਼ ਵਿੱਚ ਮਾਣੋ।"],["ਇੱਕ ਵੱਖਰਾ ਅਹਿਸਾਸ","ਰੁਝੇਵੇਂ ਭਰੇ ਦਿਨ ਵਿੱਚ ਥੋੜ੍ਹੀ ਖੁਸ਼ੀ, ਕੁਝ ਗੱਲਾਂ ਅਤੇ ਸੋਹਣਾ ਜਿਹਾ ਵਿਰਾਮ। MAYABANDHAN ਨਾਲ ਨਵੇਂ ਤਜਰਬੇ ਮਾਣੋ।"],["ਮਨ ਦੀ ਗੱਲ ਲਈ ਥਾਂ","ਆਪਣੀਆਂ ਕਹਾਣੀਆਂ, ਸੁਪਨਿਆਂ ਅਤੇ ਅਣਕਹੀਆਂ ਗੱਲਾਂ ਨੂੰ ਥਾਂ ਦਿਓ। ਮਨ ਦੀ ਗੱਲ ਸਾਂਝੀ ਕਰੋ।"],["ਅੱਜ ਨਵੀਂ ਕਹਾਣੀ ਸ਼ੁਰੂ ਹੋਵੇ","ਨਵੀਆਂ ਕਹਾਣੀਆਂ, ਮਜ਼ੇਦਾਰ ਗੱਲਾਂ ਅਤੇ ਯਾਦਗਾਰ ਪਲ—ਰੋਜ਼ਾਨਾ ਦੀ ਭੱਜ-ਦੌੜ ਤੋਂ ਥੋੜ੍ਹਾ ਆਰਾਮ ਲਓ।"],["ਹਾਸੇ ਤੇ ਗੱਲਾਂ ਦਾ ਟਿਕਾਣਾ","ਮਨ ਖੁਸ਼ ਕਰਨ ਵਾਲੀਆਂ ਗੱਲਾਂ, ਹਲਕੀ ਮਸਤੀ ਅਤੇ ਪਿਆਰੀ ਗੱਲਬਾਤ ਨਾਲ ਆਪਣਾ ਵਿਹਲਾ ਸਮਾਂ ਸੋਹਣਾ ਬਣਾਓ।"],["ਰਿਸ਼ਤਿਆਂ ਦੇ ਕਈ ਰੰਗ","ਦੋਸਤੀ, ਭਰੋਸਾ, ਪਰਵਾਹ, ਪਿਆਰ ਅਤੇ ਰਿਸ਼ਤਿਆਂ ਦੀਆਂ ਨਿੱਕੀਆਂ-ਨਿੱਕੀਆਂ ਨਾਰਾਜ਼ਗੀਆਂ ਦੀਆਂ ਕਹਾਣੀਆਂ ਮਾਣੋ।"],["ਤੁਹਾਡਾ ਸਮਾਂ, ਤੁਹਾਡੇ ਤਰੀਕੇ ਨਾਲ","ਗੱਲ ਕਰਨ, ਮਨ ਹਲਕਾ ਕਰਨ ਜਾਂ ਸਿਰਫ਼ ਮੁਸਕਰਾਉਣ ਦਾ ਮਨ ਹੋਵੇ—ਸਮਾਂ ਆਪਣੀ ਪਸੰਦ ਨਾਲ ਬਿਤਾਓ।"],["ਹਰ ਦਿਨ ਦੀ ਨਿੱਕੀ ਖੁਸ਼ੀ","ਦਿਨ ਦੇ ਅੰਤ ਵਿੱਚ ਆਪਣੇ ਲਈ ਕੁਝ ਸੋਹਣੇ ਪਲ ਰੱਖੋ। ਗੱਲਾਂ ਕਰੋ, ਹੱਸੋ ਅਤੇ ਮਨ ਦੀ ਗੱਲ ਦੱਸੋ।"]],"ur":[["دل کے قریب جگہ","MAYABANDHAN ایک اپنائیت بھری جگہ ہے جہاں دل کی بات کھل کر کہی جا سکتی ہے۔ کہانیاں، ہنسی، دوستی اور خوشگوار لمحوں کے ساتھ وقت گزاریں۔"],["احساسات کا رشتہ","کچھ باتیں ہر کسی سے نہیں کہی جاتیں۔ یہاں کہانیاں، دوستی، محبت اور دل کے احساسات بانٹیں۔"],["آپ کی اپنی دنیا","ہنسی، کہانیاں، پیارے لمحے اور محبت—زندگی کے خوبصورت لمحات اپنے انداز میں گزاریں۔"],["ایک الگ سا احساس","مصروف دن میں تھوڑی خوشی، چند باتیں اور ایک اچھا وقفہ۔ MAYABANDHAN کے ساتھ نئے تجربات سے لطف اٹھائیں۔"],["دل کی باتوں کے لیے جگہ","اپنی کہانیوں، خوابوں اور ان کہی باتوں کو جگہ دیں۔ اپنے دل کی بات بانٹیں۔"],["آج ایک نئی کہانی شروع ہو","نئی کہانیاں، دلچسپ گفتگو اور یادگار لمحے—روزمرہ کی مصروفیت سے ذرا سا وقفہ لیں۔"],["ہنسی اور گفتگو کا ٹھکانا","دل خوش کرنے والی باتیں، ہلکی پھلکی شرارت اور پیاری گفتگو آپ کے فارغ وقت کو خوبصورت بنائے۔"],["رشتوں کے کئی رنگ","دوستی، بھروسہ، خیال، محبت اور رشتوں کی چھوٹی چھوٹی ناراضیوں کی کہانیوں سے لطف اٹھائیں۔"],["آپ کا وقت، آپ کے انداز میں","بات کرنے، دل ہلکا کرنے یا بس مسکرانے کا دل ہو—اپنی پسند کے مطابق وقت گزاریں۔"],["ہر دن کی چھوٹی خوشی","دن کے اختتام پر اپنے لیے چند خوبصورت لمحے رکھیں۔ بات کریں، ہنسیں اور دل کی بات کہیں۔"]],"or":[["ମନର ନିକଟ ଠିକଣା","ମନର କଥା ଖୋଲି କହିବା ପାଇଁ ଏକ ଆପଣାର ଠିକଣା—MAYABANDHAN। କାହାଣୀ, ହସ, ବନ୍ଧୁତା ଓ ଖୁସିର ମୁହୂର୍ତ୍ତ ସହ ସମୟ କାଟନ୍ତୁ।"],["ଭାବନାର ବନ୍ଧନ","କିଛି କଥା ସମସ୍ତଙ୍କୁ କହିହୁଏ ନାହିଁ। ଏଠାରେ କାହାଣୀ, ବନ୍ଧୁତା, ଭଲପାଇବା ଓ ମନର କଥା ବାଣ୍ଟନ୍ତୁ।"],["ନିଜର ଏକ ଦୁନିଆ","ହସ, କାହାଣୀ, ମଧୁର ମୁହୂର୍ତ୍ତ ଓ ଭଲପାଇବା—ଜୀବନର ସୁନ୍ଦର ମୁହୂର୍ତ୍ତକୁ ନିଜ ଢଙ୍ଗରେ ଉପଭୋଗ କରନ୍ତୁ।"],["ଏକ ନୂଆ ଅନୁଭବ","ବ୍ୟସ୍ତ ଦିନ ମଧ୍ୟରେ ଟିକେ ଖୁସି, କିଛି କଥା ଓ ଭଲ ବିରତି। MAYABANDHAN ସହ ନୂଆ ଅନୁଭବ ପାଆନ୍ତୁ।"],["ମନର କଥା ପାଇଁ ଜାଗା","ଆପଣଙ୍କ କାହାଣୀ, ସ୍ୱପ୍ନ ଓ ଅକୁହା କଥାକୁ ଟିକେ ଜାଗା ଦିଅନ୍ତୁ। ମନର ଭାବନା ବାଣ୍ଟନ୍ତୁ।"],["ଆଜି ନୂଆ କାହାଣୀ ଆରମ୍ଭ ହେଉ","ନୂଆ କାହାଣୀ, ମଜାଦାର କଥା ଓ ସ୍ମରଣୀୟ ମୁହୂର୍ତ୍ତ—ଦୈନନ୍ଦିନ ବ୍ୟସ୍ତତାରୁ ଟିକେ ବିରତି ନିଅନ୍ତୁ।"],["ହସ ଓ କଥାର ଠିକଣା","ମନ ଖୁସି କରୁଥିବା କଥା, ହାଲୁକା ମଜା ଓ ଆନନ୍ଦଦାୟକ ଆଳାପରେ ଅବସରକୁ ସୁନ୍ଦର କରନ୍ତୁ।"],["ସମ୍ପର୍କର ଅନେକ ରଙ୍ଗ","ବନ୍ଧୁତା, ବିଶ୍ୱାସ, ଯତ୍ନ, ଭଲପାଇବା ଓ ସମ୍ପର୍କର ଛୋଟ ଅଭିମାନର କାହାଣୀ ଉପଭୋଗ କରନ୍ତୁ।"],["ଆପଣଙ୍କ ସମୟ, ଆପଣଙ୍କ ଢଙ୍ଗରେ","କଥା ହେବାକୁ, ମନ ହାଲୁକା କରିବାକୁ କିମ୍ବା ହସିବାକୁ ଇଚ୍ଛା ହେଲେ—ନିଜ ପସନ୍ଦରେ ସମୟ କାଟନ୍ତୁ।"],["ପ୍ରତିଦିନର ଛୋଟ ଖୁସି","ଦିନ ଶେଷରେ ନିଜ ପାଇଁ କିଛି ସୁନ୍ଦର ମୁହୂର୍ତ୍ତ ରଖନ୍ତୁ। କଥା ହୁଅନ୍ତୁ, ହସନ୍ତୁ ଓ ମନର କଥା କୁହନ୍ତୁ।"]],"as":[["মনৰ ওচৰৰ ঠাই","মনৰ কথা খুলি ক’ব পৰা আপোন ঠাই—MAYABANDHAN। কাহিনী, হাঁহি, বন্ধুত্ব আৰু আনন্দৰ মুহূৰ্তৰে সময় কটাওক।"],["অনুভূতিৰ বন্ধন","কিছুমান কথা সকলোৰে আগত ক’ব নোৱাৰি। ইয়াত কাহিনী, বন্ধুত্ব, মৰম আৰু মনৰ অনুভূতি ভাগ-বতৰা কৰক।"],["নিজৰ দৰে এখন পৃথিৱী","হাঁহি, কাহিনী, মিঠা মুহূৰ্ত আৰু মৰম—জীৱনৰ সুন্দৰ সময়খিনি নিজৰ ধৰণে উপভোগ কৰক।"],["এটা বেলেগ অনুভৱ","ব্যস্ত দিনটোৰ মাজত অলপ আনন্দ, অলপ কথা আৰু এটা ভাল বিৰতি। MAYABANDHAN-ৰ সৈতে নতুন অভিজ্ঞতা লওক।"],["মনৰ কথাৰ বাবে এখন ঠাই","আপোনাৰ কাহিনী, সপোন আৰু নোকোৱা কথাবোৰৰ বাবে অলপ ঠাই ৰাখক। মনৰ কথা ভাগ-বতৰা কৰক।"],["আজিৰে পৰা নতুন কাহিনী","নতুন কাহিনী, ধেমেলীয়া কথা আৰু মনত ৰৈ যোৱা মুহূৰ্ত—দৈনন্দিন ব্যস্ততাৰ পৰা অলপ বিৰতি লওক।"],["হাঁহি আৰু কথাৰ ঠিকনা","মন ভাল কৰা কথা, অলপ ধেমালি আৰু আনন্দৰ আলাপে আপোনাৰ আজৰি সময় সুন্দৰ কৰক।"],["সম্পৰ্কৰ নানা ৰং","বন্ধুত্ব, বিশ্বাস, যত্ন, মৰম আৰু সম্পৰ্কৰ সৰু সৰু অভিমানৰ কাহিনী উপভোগ কৰক।"],["আপোনাৰ সময়, আপোনাৰ ধৰণে","কথা পাতিবলৈ, মন পাতল কৰিবলৈ বা কেৱল হাঁহিবলৈ মন গ’লে—নিজৰ পছন্দমতে সময় কটাওক।"],["প্ৰতিদিনৰ সৰু আনন্দ","দিনটোৰ শেষত নিজৰ বাবে কেইটামান সুন্দৰ মুহূৰ্ত ৰাখক। কথা পাতক, হাঁহক আৰু মনৰ কথা কওক।"]]};
 const values=[c[0],languageLabels[language]||languageLabels.bn,c[2],c[1],c[4]];
 const ids=['gateTagline','gateLanguageLabel','gateInstallText','installGateHint','gateAboutTitle'];
 ids.forEach((id,i)=>{const el=$('#'+id);if(el)el.textContent=values[i]});
 const list=$('#gateAboutOptions');if(list){list.replaceChildren();(aboutOptions[language]||aboutOptions.bn).forEach(([title,description],index)=>{const article=document.createElement('article');article.className='gate-about-option';const heading=document.createElement('h3');heading.textContent=(index+1)+'. '+title;const paragraph=document.createElement('p');paragraph.textContent=description;article.append(heading,paragraph);list.append(article)});}
 const btn=$('#installGateButton');if(btn){btn.hidden=false;btn.style.display='block';btn.textContent=c[2]}
}

window.addEventListener('beforeinstallprompt',e=>{
 e.preventDefault();installPrompt=e;
 const b=$('#installApp');if(b)b.classList.remove('hidden');
 const gate=$('#installGateButton');if(gate){gate.disabled=false;gate.setAttribute('aria-disabled','false')}
});
window.addEventListener('appinstalled',()=>{
 installPrompt=null;localStorage.setItem('maya_pwa_installed','yes');
 const b=$('#installGateButton');if(b){b.disabled=true;b.textContent=language==='bn'?'ইনস্টল সম্পূর্ণ হয়েছে ✓':language==='hi'?'इंस्टॉल पूरा हुआ ✓':'Installed ✓'}
 const hint=$('#installGateHint');if(hint)hint.textContent=language==='bn'?'MAYABANDHAN ইনস্টল হয়েছে। হোম স্ক্রিন থেকে অ্যাপটি খুলুন।':language==='hi'?'MAYABANDHAN इंस्टॉल हो गया है। इसे होम स्क्रीन से खोलें।':'MAYABANDHAN is installed. Open it from your home screen.';
});
async function promptMayaInstall(){
 const button=$('#installGateButton');
 try{
  if(installPrompt){
   const promptEvent=installPrompt;installPrompt=null;
   await promptEvent.prompt();
   const choice=await promptEvent.userChoice;
   if(choice&&choice.outcome==='accepted'){
    const hint=$('#installGateHint');if(hint)hint.textContent=language==='bn'?'ইনস্টলেশন শুরু হয়েছে। সম্পূর্ণ হলে হোম স্ক্রিনে MAYABANDHAN পাবেন।':language==='hi'?'इंस्टॉलेशन शुरू हो गया है। पूरा होने पर होम स्क्रीन पर MAYABANDHAN मिलेगा।':'Installation started. MAYABANDHAN will appear on your home screen when complete.';
   }else{
    const hint=$('#installGateHint');if(hint)hint.textContent=language==='bn'?'ইনস্টল বাতিল হয়েছে। আবার ইনস্টল বাটনে চাপুন।':language==='hi'?'इंस्टॉलेशन रद्द हुआ। फिर से इंस्टॉल बटन दबाएँ।':'Installation was dismissed. Tap Install again when ready.';
   }
   return;
  }
 }catch(err){console.warn('PWA install prompt failed:',err)}
 const ua=navigator.userAgent||'';
 const ios=/iphone|ipad|ipod/i.test(ua);
 const android=/android/i.test(ua);
 const message=ios
  ?(language==='bn'?'Safari-এর Share বোতাম চাপুন, তারপর “Add to Home Screen” বেছে নিন।':language==='hi'?'Safari में Share दबाएँ, फिर “Add to Home Screen” चुनें।':'In Safari, tap Share, then choose “Add to Home Screen”.')
  :android
   ?(language==='bn'?'Chrome-এর ⋮ মেনু খুলে “অ্যাপ ইনস্টল করুন” বা “হোম স্ক্রিনে যোগ করুন” চাপুন।':language==='hi'?'Chrome के ⋮ मेनू में “Install app” या “Add to Home screen” चुनें।':'Open Chrome ⋮ and choose “Install app” or “Add to Home screen”.')
   :(language==='bn'?'ব্রাউজারের ঠিকানা বারের Install আইকন অথবা মেনু থেকে Install MAYABANDHAN বেছে নিন।':language==='hi'?'ब्राउज़र के एड्रेस बार में Install आइकन या मेनू से MAYABANDHAN इंस्टॉल करें।':'Use the browser address-bar Install icon or browser menu to install MAYABANDHAN.');
 const hint=$('#installGateHint');if(hint)hint.textContent=message;
 toast(message);
}
async function shareMayaApp(){
 const url=location.origin;
 const w=words[language]||words.en;
 const payload={title:'MAYABANDHAN',text:w.shareAppText||words.en.shareAppText,url};
 try{
  if(navigator.share){await navigator.share(payload);return}
  if(navigator.clipboard?.writeText){await navigator.clipboard.writeText(url);toast(w.shareAppCopied||words.en.shareAppCopied);return}
  const field=document.createElement('textarea');field.value=url;document.body.append(field);field.select();document.execCommand('copy');field.remove();toast(w.shareAppCopied||words.en.shareAppCopied);
 }catch(error){if(error?.name!=='AbortError')toast(w.shareAppFailed||words.en.shareAppFailed)}
}
const shareAppButton=$('#shareApp');if(shareAppButton)shareAppButton.addEventListener('click',shareMayaApp);
const installButton=$('#installApp');if(installButton)installButton.addEventListener('click',promptMayaInstall);
const installGateButton=$('#installGateButton');if(installGateButton)installGateButton.addEventListener('click',promptMayaInstall);


const authLocales={
 bn:{create:'অ্যাকাউন্ট তৈরি করুন',tag:'তোমার গল্পের ছোট্ট পৃথিবী',hint:'মোবাইল নম্বর অথবা ইমেইল দিয়ে অ্যাকাউন্ট তৈরি করুন বা লগইন করুন।',login:'লগইন',register:'নতুন অ্যাকাউন্ট',name:'নাম',identifier:'মোবাইল নম্বর / ইমেইল',password:'পাসওয়ার্ড',note:'একই পাসওয়ার্ড দিয়ে মোবাইল নম্বর অথবা ইমেইল ব্যবহার করে লগইন করা যাবে।',wait:'একটু অপেক্ষা করো…',error:'লগইন করা যাচ্ছে না। আবার চেষ্টা করো।',tagline:'একটি ছোট্ট জগৎ, অনেকটা ভালোবাসা।',lang:'ভাষা'},
 hi:{create:'अकाउंट बनाएँ',tag:'आपकी बातचीत की छोटी-सी दुनिया',hint:'मोबाइल नंबर या ईमेल से अकाउंट बनाएँ या लॉगिन करें।',login:'लॉगिन',register:'नया अकाउंट',name:'नाम',identifier:'मोबाइल नंबर / ईमेल',password:'पासवर्ड',note:'उसी पासवर्ड से मोबाइल नंबर या ईमेल द्वारा लॉगिन किया जा सकता है।',wait:'कृपया प्रतीक्षा करें…',error:'लॉगिन नहीं हो पाया। फिर कोशिश करें।',tagline:'एक छोटी-सी दुनिया, ढेर सारा अपनापन।',lang:'भाषा'},
 en:{create:'Create account',tag:'YOUR LITTLE WORLD OF CONVERSATIONS',hint:'Create an account or log in with your mobile number or email.',login:'Login',register:'Create account',name:'Name',identifier:'Mobile number / email',password:'Password',note:'You can log in using either your mobile number or email with the same password.',wait:'Please wait…',error:'Unable to log in. Please try again.',tagline:'A Little World. A Lot of Heart.',lang:'Language'},
 ta:{create:'கணக்கை உருவாக்கு',tag:'உங்கள் உரையாடல்களின் சிறிய உலகம்',hint:'மொபைல் எண் அல்லது மின்னஞ்சல் மூலம் கணக்கை உருவாக்கவும் அல்லது உள்நுழையவும்.',login:'உள்நுழை',register:'புதிய கணக்கை உருவாக்கு',name:'பெயர்',identifier:'மொபைல் எண் / மின்னஞ்சல்',password:'கடவுச்சொல்',note:'அதே கடவுச்சொல்லைப் பயன்படுத்தி மொபைல் எண் அல்லது மின்னஞ்சல் மூலம் உள்நுழையலாம்.',wait:'தயவுசெய்து காத்திருக்கவும்…',error:'உள்நுழைய முடியவில்லை. மீண்டும் முயற்சிக்கவும்.',tagline:'ஒரு சிறிய உலகம், நிறைய அன்பு.',lang:'மொழி'},
 te:{create:'ఖాతా సృష్టించండి',tag:'మీ సంభాషణల చిన్న ప్రపంచం',hint:'మొబైల్ నంబర్ లేదా ఇమెయిల్‌తో ఖాతాను సృష్టించండి లేదా లాగిన్ అవ్వండి.',login:'లాగిన్',register:'కొత్త ఖాతా',name:'పేరు',identifier:'మొబైల్ నంబర్ / ఇమెయిల్',password:'పాస్‌వర్డ్',note:'అదే పాస్‌వర్డ్‌తో మొబైల్ నంబర్ లేదా ఇమెయిల్ ఉపయోగించి లాగిన్ కావచ్చు.',wait:'దయచేసి వేచి ఉండండి…',error:'లాగిన్ కాలేదు. మళ్లీ ప్రయత్నించండి.',tagline:'ఒక చిన్న ప్రపంచం, ఎంతో ప్రేమ.',lang:'భాష'},
 mr:{create:'खाते तयार करा',tag:'तुमच्या गप्पांचे छोटेसे जग',hint:'मोबाईल नंबर किंवा ईमेलने खाते तयार करा किंवा लॉगिन करा.',login:'लॉगिन',register:'नवीन खाते',name:'नाव',identifier:'मोबाईल नंबर / ईमेल',password:'पासवर्ड',note:'त्याच पासवर्डने मोबाईल नंबर किंवा ईमेल वापरून लॉगिन करता येईल.',wait:'कृपया थांबा…',error:'लॉगिन करता आले नाही. पुन्हा प्रयत्न करा.',tagline:'एक छोटंसं जग, भरपूर प्रेम.',lang:'भाषा'},
 gu:{create:'એકાઉન્ટ બનાવો',tag:'તમારી વાતચીતની નાનકડી દુનિયા',hint:'મોબાઇલ નંબર અથવા ઇમેઇલથી એકાઉન્ટ બનાવો અથવા લૉગિન કરો.',login:'લૉગિન',register:'નવું એકાઉન્ટ',name:'નામ',identifier:'મોબાઇલ નંબર / ઇમેઇલ',password:'પાસવર્ડ',note:'એ જ પાસવર્ડથી મોબાઇલ નંબર અથવા ઇમેઇલ દ્વારા લૉગિન કરી શકાય છે.',wait:'કૃપા કરીને રાહ જુઓ…',error:'લૉગિન થઈ શક્યું નથી. ફરી પ્રયાસ કરો.',tagline:'એક નાનકડી દુનિયા, ઘણો પ્રેમ.',lang:'ભાષા'},
 kn:{create:'ಖಾತೆ ರಚಿಸಿ',tag:'ನಿಮ್ಮ ಮಾತುಕತೆಯ ಪುಟ್ಟ ಜಗತ್ತು',hint:'ಮೊಬೈಲ್ ಸಂಖ್ಯೆ ಅಥವಾ ಇಮೇಲ್ ಬಳಸಿ ಖಾತೆ ರಚಿಸಿ ಅಥವಾ ಲಾಗಿನ್ ಆಗಿ.',login:'ಲಾಗಿನ್',register:'ಹೊಸ ಖಾತೆ',name:'ಹೆಸರು',identifier:'ಮೊಬೈಲ್ ಸಂಖ್ಯೆ / ಇಮೇಲ್',password:'ಪಾಸ್‌ವರ್ಡ್',note:'ಅದೇ ಪಾಸ್‌ವರ್ಡ್ ಬಳಸಿ ಮೊಬೈಲ್ ಸಂಖ್ಯೆ ಅಥವಾ ಇಮೇಲ್ ಮೂಲಕ ಲಾಗಿನ್ ಆಗಬಹುದು.',wait:'ದಯವಿಟ್ಟು ಕಾಯಿರಿ…',error:'ಲಾಗಿನ್ ಆಗಲಿಲ್ಲ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.',tagline:'ಒಂದು ಪುಟ್ಟ ಜಗತ್ತು, ಅಪಾರ ಪ್ರೀತಿ.',lang:'ಭಾಷೆ'},
 ml:{create:'അക്കൗണ്ട് സൃഷ്ടിക്കുക',tag:'നിങ്ങളുടെ സംഭാഷണങ്ങളുടെ കൊച്ചു ലോകം',hint:'മൊബൈൽ നമ്പർ അല്ലെങ്കിൽ ഇമെയിൽ ഉപയോഗിച്ച് അക്കൗണ്ട് സൃഷ്ടിക്കുകയോ ലോഗിൻ ചെയ്യുകയോ ചെയ്യുക.',login:'ലോഗിൻ',register:'പുതിയ അക്കൗണ്ട്',name:'പേര്',identifier:'മൊബൈൽ നമ്പർ / ഇമെയിൽ',password:'പാസ്‌വേഡ്',note:'അതേ പാസ്‌വേഡ് ഉപയോഗിച്ച് മൊബൈൽ നമ്പറോ ഇമെയിലോ വഴി ലോഗിൻ ചെയ്യാം.',wait:'ദയവായി കാത്തിരിക്കുക…',error:'ലോഗിൻ ചെയ്യാനായില്ല. വീണ്ടും ശ്രമിക്കുക.',tagline:'ഒരു ചെറിയ ലോകം, ഒരുപാട് സ്നേഹം.',lang:'ഭാഷ'},
 pa:{create:'ਖਾਤਾ ਬਣਾਓ',tag:'ਤੁਹਾਡੀਆਂ ਗੱਲਾਂ ਦੀ ਨਿੱਕੀ ਜਿਹੀ ਦੁਨੀਆ',hint:'ਮੋਬਾਈਲ ਨੰਬਰ ਜਾਂ ਈਮੇਲ ਨਾਲ ਖਾਤਾ ਬਣਾਓ ਜਾਂ ਲੌਗਇਨ ਕਰੋ।',login:'ਲੌਗਇਨ',register:'ਨਵਾਂ ਖਾਤਾ',name:'ਨਾਮ',identifier:'ਮੋਬਾਈਲ ਨੰਬਰ / ਈਮੇਲ',password:'ਪਾਸਵਰਡ',note:'ਉਸੇ ਪਾਸਵਰਡ ਨਾਲ ਮੋਬਾਈਲ ਨੰਬਰ ਜਾਂ ਈਮੇਲ ਰਾਹੀਂ ਲੌਗਇਨ ਕੀਤਾ ਜਾ ਸਕਦਾ ਹੈ।',wait:'ਕਿਰਪਾ ਕਰਕੇ ਉਡੀਕ ਕਰੋ…',error:'ਲੌਗਇਨ ਨਹੀਂ ਹੋ ਸਕਿਆ। ਮੁੜ ਕੋਸ਼ਿਸ਼ ਕਰੋ।',tagline:'ਇੱਕ ਨਿੱਕੀ ਜਿਹੀ ਦੁਨੀਆ, ਬਹੁਤ ਸਾਰਾ ਪਿਆਰ।',lang:'ਭਾਸ਼ਾ'},
 ur:{create:'اکاؤنٹ بنائیں',tag:'آپ کی باتوں کی ایک چھوٹی سی دنیا',hint:'موبائل نمبر یا ای میل سے اکاؤنٹ بنائیں یا لاگ اِن کریں۔',login:'لاگ اِن',register:'نیا اکاؤنٹ',name:'نام',identifier:'موبائل نمبر / ای میل',password:'پاس ورڈ',note:'اسی پاس ورڈ کے ساتھ موبائل نمبر یا ای میل سے لاگ اِن کیا جا سکتا ہے۔',wait:'براہِ کرم انتظار کریں…',error:'لاگ اِن نہیں ہو سکا۔ دوبارہ کوشش کریں۔',tagline:'ایک چھوٹی سی دنیا، بے شمار محبت۔',lang:'زبان'},
 or:{create:'ଆକାଉଣ୍ଟ ତିଆରି କରନ୍ତୁ',tag:'ଆପଣଙ୍କ କଥାବାର୍ତ୍ତାର ଛୋଟ ଦୁନିଆ',hint:'ମୋବାଇଲ୍ ନମ୍ବର କିମ୍ବା ଇମେଲ୍‌ରେ ଆକାଉଣ୍ଟ ତିଆରି କରନ୍ତୁ କିମ୍ବା ଲଗ୍‌ଇନ୍ କରନ୍ତୁ।',login:'ଲଗ୍‌ଇନ୍',register:'ନୂଆ ଆକାଉଣ୍ଟ',name:'ନାମ',identifier:'ମୋବାଇଲ୍ ନମ୍ବର / ଇମେଲ୍',password:'ପାସୱାର୍ଡ',note:'ସେହି ପାସୱାର୍ଡ ସହ ମୋବାଇଲ୍ ନମ୍ବର କିମ୍ବା ଇମେଲ୍‌ରେ ଲଗ୍‌ଇନ୍ କରିପାରିବେ।',wait:'ଦୟାକରି ଅପେକ୍ଷା କରନ୍ତୁ…',error:'ଲଗ୍‌ଇନ୍ ହୋଇପାରିଲା ନାହିଁ। ପୁଣି ଚେଷ୍ଟା କରନ୍ତୁ।',tagline:'ଏକ ଛୋଟ ଦୁନିଆ, ଅନେକ ଭଲପାଇବା।',lang:'ଭାଷା'},
 as:{create:'একাউণ্ট সৃষ্টি কৰক',tag:'আপোনাৰ কথোপকথনৰ সৰু পৃথিৱী',hint:'ম’বাইল নম্বৰ বা ইমেইলেৰে একাউণ্ট সৃষ্টি কৰক বা লগ ইন কৰক।',login:'লগ ইন',register:'নতুন একাউণ্ট',name:'নাম',identifier:'ম’বাইল নম্বৰ / ইমেইল',password:'পাছৱৰ্ড',note:'একেটা পাছৱৰ্ডেৰে ম’বাইল নম্বৰ বা ইমেইল ব্যৱহাৰ কৰি লগ ইন কৰিব পাৰিব।',wait:'অনুগ্ৰহ কৰি অপেক্ষা কৰক…',error:'লগ ইন কৰিব পৰা নগ’ল। পুনৰ চেষ্টা কৰক।',tagline:'এখন সৰু পৃথিৱী, বহুত মৰম।',lang:'ভাষা'}
};
function applyAuthLanguage(){
 const w=authLocales[language]||authLocales.bn;
 const put=(id,value)=>{const el=$('#'+id);if(el)el.textContent=value};
 put('authEyebrow',w.tag);put('authHint',w.hint);put('authLoginTab',w.login);put('authRegisterTab',w.register);
 put('authNameLabelText',w.name);put('authIdentifierLabel',w.identifier);put('authPasswordLabel',w.password);put('authNote',w.note);
 put('authLanguageLabel',w.lang);put('authTagline',w.tagline);put('mayaAppUpdateLabel',updateText('label'));
 const input=$('#authIdentifier');if(input)input.placeholder='+91... / name@example.com';
 const sel=$('#authLanguage');if(sel)sel.value=language;
 setAuthMode(authMode);
}
$('#authLanguage')?.addEventListener('change',e=>{const selected=e.target.value;if(!authLocales[selected])return;language=selected;localStorage.maya_language=language;closeComingSoon();applyAuthLanguage()});
function setAuthMode(mode){
 authMode=mode;
 const reg=mode==='register';
 $('#authNameLabel').classList.toggle('hidden',!reg);
 $('#authName').required=reg;
 $('#authPassword').minLength=reg?8:1;
 $('#authPassword').autocomplete=reg?'new-password':'current-password';
 const authCopy=authLocales[language]||authLocales.bn;$('#authSubmit').textContent=reg?authCopy.create:authCopy.login;
 $('#authLoginTab').classList.toggle('selected',!reg);
 $('#authRegisterTab').classList.toggle('selected',reg);
 $('#authError').textContent='';
}
$('#authLoginTab').onclick=()=>setAuthMode('login');
$('#authRegisterTab').onclick=()=>setAuthMode('register');
$('#authForm').addEventListener('submit',async e=>{
 e.preventDefault();
 const submit=$('#authSubmit');
 submit.disabled=true;submit.textContent=(authLocales[language]||authLocales.bn).wait;
 const identifier=$('#authIdentifier').value.trim(),password=$('#authPassword').value;
 const body=authMode==='register'?{identifier,password,name:$('#authName').value.trim()}:{identifier,password};
 try{
  const result=await api(authMode==='register'?'/api/auth/register':'/api/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  uid=result.user_id;localStorage.maya_uid=uid;displayName=result.name||'বন্ধু';localStorage.maya_name=displayName;
  $('#authView').classList.add('hidden');$('#logoutBtn').classList.remove('hidden');
  await init();
 }catch(err){$('#authError').textContent=err.message||(authLocales[language]||authLocales.bn).error}
 finally{submit.disabled=false;setAuthMode(authMode)}
});
$('#logoutBtn').onclick=async()=>{
 try{await api('/api/auth/logout',{method:'POST'})}catch(e){}
 localStorage.removeItem('maya_uid');location.reload();
};
async function bootAuth(){
 const installed=window.matchMedia('(display-mode: standalone)').matches||window.navigator.standalone===true;
 const gate=$('#installGate');
 if(!installed){
  const shell=$('.shell');if(shell)shell.style.display='none';
  if(gate)gate.style.display='flex';
  const picker=$('#gateLanguage');if(picker){picker.value=language;picker.addEventListener('change',()=>{const selected=picker.value;if(!ACTIVE_LANGUAGES.includes(selected)){showComingSoon(selected,'gate');picker.value=language;return}language=selected;localStorage.maya_language=language;closeComingSoon();renderInstallGate()});}
  renderInstallGate();
  return;
 }
 if(gate)gate.style.display='none';
 const shell=$('.shell');if(shell)shell.style.display='';
 const splash=$('#launchSplash');
 splash?.classList.remove('hidden');
 await new Promise(resolve=>setTimeout(resolve,7000));
 let session=null,sessionChecked=false;
 for(let attempt=0;attempt<3;attempt++){
  try{session=await api('/api/auth/session');sessionChecked=true;break}
  catch(e){if(attempt<2)await new Promise(resolve=>setTimeout(resolve,1200*(attempt+1)))}
 }
 if(session?.authenticated&&session.user_id&&!String(session.user_id).startsWith('guest_')){
  uid=session.user_id;localStorage.maya_uid=uid;displayName=session.name||displayName;
  $('#authView').classList.add('hidden');$('#logoutBtn').classList.remove('hidden');
  splash?.classList.add('hidden');await init();return;
 }
 if(!sessionChecked&&localStorage.maya_uid){
  $('#authView').classList.add('hidden');$('#homeView').classList.add('hidden');$('#logoutBtn').classList.add('hidden');
  splash?.classList.add('hidden');toast('ইন্টারনেট সংযোগ পাওয়া যাচ্ছে না। লগইন সেশন আবার যাচাই করা হচ্ছে…');
  setTimeout(()=>bootAuth(),5000);return;
 }
 splash?.classList.add('hidden');
 setAuthMode('login');applyAuthLanguage();
 $('#authView').classList.remove('hidden');
 $('#homeView').classList.add('hidden');$('#mayaHomeUpdateLine')?.classList.add('hidden');
 $('#logoutBtn').classList.add('hidden');
}
