const $=s=>document.querySelector(s);
let installPrompt=null;
let uid=localStorage.maya_uid||'';
let authMode='login';
const ACTIVE_LANGUAGES=['bn','hi','en','ta','te','mr','gu','kn','ml','pa','ur','or','as'];
const COMING_SOON_LANGUAGES={ta:'Tamil',te:'Telugu',mr:'Marathi',gu:'Gujarati',kn:'Kannada',ml:'Malayalam',pa:'Punjabi',ur:'Urdu',or:'Odia',as:'Assamese'};
let authPageLanguage=localStorage.maya_auth_language||localStorage.maya_gate_language||'bn',gateUiLanguage=localStorage.maya_gate_language||'bn',chars=[],active=null,chatSessionId=null,language=['bn','hi','en'].includes(localStorage.maya_language)?localStorage.maya_language:'bn',busy=false,fullPhotoSprite=true,adultMode=false,displayName=localStorage.maya_name||(language==='bn'?'বন্ধু':language==='hi'?'दोस्त':'friend');

const words={
bn:{authTitle:'Love Is Everything',login:'লগইন',register:'নতুন অ্যাকাউন্ট',authHintRegister:'প্রথমবার ব্যবহার করলে নতুন অ্যাকাউন্ট তৈরি করুন। পরে একই মোবাইল নম্বর/ইমেইল ও পাসওয়ার্ড দিয়ে লগইন করবেন।',authHintLogin:'আগে অ্যাকাউন্ট তৈরি করে থাকলে মোবাইল নম্বর/ইমেইল ও পাসওয়ার্ড দিয়ে লগইন করুন।',authName:'নাম',identifier:'মোবাইল নম্বর / ইমেইল',password:'পাসওয়ার্ড',create:'অ্যাকাউন্ট তৈরি করুন',authNote:'একই পাসওয়ার্ড দিয়ে মোবাইল নম্বর অথবা ইমেইল ব্যবহার করে লগইন করা যাবে।',logout:'লগআউট',shareApp:'অ্যাপ শেয়ার',shareAppText:'MAYABANDHAN অ্যাপটি ব্যবহার করে দেখুন:',shareAppCopied:'অ্যাপের লিংক কপি হয়েছে।',shareAppFailed:'অ্যাপ শেয়ার করা যায়নি। আবার চেষ্টা করুন।',install:'অ্যাপ ইনস্টল',adult:'১৮+ মোড',deleteAccount:'আমার সব চ্যাট ও তথ্য মুছে দাও',wallTitle:'চ্যাটের ওয়ালপেপার',wallDesc:'এই চরিত্রের চ্যাটের জন্য পছন্দের ব্যাকগ্রাউন্ড বেছে নাও।',wallClose:'বন্ধ করো',wallNames:['রোজ গার্ডেন','হার্টবিট','লাভ লেটার','মুনলাইট লাভ','পিঙ্ক রোমান্স','সাকুরা লাভ','ড্রিমি হার্টস','রোজ পেটাল','স্টারলাইট লাভ','ইটারনাল লাভ'],clearLabel:'চ্যাট মুছুন',backLabel:'ফিরে যাও',sendLabel:'পাঠাও',editName:'নাম',title:'কার সঙ্গে গল্প করবে?',subtitle:'তোমার পছন্দের সঙ্গীকে বেছে নাও',action:'চ্যাট শুরু করো',empty:'হ্যালো! আজ তোমার সঙ্গে গল্প করতে ভালো লাগবে। 💗',placeholder:'মনের কথা লিখো…',typing:'লিখছি…',failed:'দুঃখিত, এখন উত্তর দিতে পারছি না। একটু পরে আবার চেষ্টা করো।',clear:'এই চরিত্রের সঙ্গে তোমার পুরো চ্যাট মুছে ফেলবে?',cleared:'চ্যাট মুছে ফেলা হয়েছে। আবার গল্প শুরু করি। 💗',sub:'অনলাইন • তোমার সঙ্গে গল্প করছে',home:'হোম',privacy:'এরা AI-চালিত ভার্চুয়াল চরিত্র, বাস্তব মানুষ নয়।',language:'ভাষা',about:'পরিচয়',confirm:'মুছে ফেলো',brand:'মনের কথা, নিজের ভাষায় 💗',foot:'MAYABANDHAN একটি ভার্চুয়াল সঙ্গী • ব্যক্তিগত তথ্য শেয়ারে সতর্ক থাকো',inshallah:'ইনশাআল্লাহ',about:'পরিচয়'},
hi:{brand:'दिल की बात, अपनी भाषा में 💗',foot:'मायाबंधन एक वर्चुअल साथी है • निजी जानकारी साझा करने में सावधान रहें',language:'भाषा',home:'होम',privacy:'ये AI द्वारा संचालित वर्चुअल किरदार हैं, असली लोग नहीं।',typing:'लिख रही हूँ…',failed:'माफ़ करना, अभी जवाब नहीं दे पा रही। थोड़ी देर बाद कोशिश करें।',cleared:'चैट मिटा दी गई। फिर से बात शुरू करें। 💗',sub:'ऑनलाइन • आपसे बातें कर रही है',placeholder:'अपने दिल की बात लिखो…',action:'चैट शुरू करें',empty:'नमस्ते! आज तुमसे बातें करके अच्छा लगेगा। 💗',clear:'क्या इस किरदार के साथ पूरी चैट मिटानी है?',confirm:'मिटाएँ',inshallah:'इंशाअल्लाह',authTitle:'मायाबंधन',login:'लॉगिन',register:'नया अकाउंट',authHintRegister:'पहली बार उपयोग कर रहे हैं तो नया अकाउंट बनाएँ। बाद में उसी मोबाइल नंबर/ईमेल और पासवर्ड से लॉगिन करें।',authHintLogin:'पहले से अकाउंट है तो मोबाइल नंबर/ईमेल और पासवर्ड से लॉगिन करें।',authName:'नाम',identifier:'मोबाइल नंबर / ईमेल',password:'पासवर्ड',create:'अकाउंट बनाएँ',authNote:'उसी पासवर्ड से मोबाइल नंबर या ईमेल द्वारा लॉगिन किया जा सकता है।',logout:'लॉगआउट',shareApp:'ऐप शेयर करें',shareAppText:'MAYABANDHAN ऐप इस्तेमाल करके देखें:',shareAppCopied:'ऐप लिंक कॉपी हो गया।',shareAppFailed:'ऐप शेयर नहीं हो पाया। फिर कोशिश करें।',install:'ऐप इंस्टॉल',adult:'18+ मोड',deleteAccount:'मेरी सभी चैट और जानकारी मिटाएँ',wallTitle:'चैट वॉलपेपर',wallDesc:'इस किरदार की चैट के लिए बैकग्राउंड चुनें।',wallClose:'बंद करें',wallNames:['रोज़ गार्डन','हार्टबीट','लव लेटर','मूनलाइट लव','पिंक रोमांस','सकुरा लव','ड्रीमी हार्ट्स','रोज़ पेटल','स्टारलाइट लव','इटरनल लव'],clearLabel:'चैट मिटाएँ',backLabel:'वापस',sendLabel:'भेजें',editName:'नाम',title:'किससे बातें करोगे?',subtitle:'अपनी पसंद की साथी चुनें',action:'चैट शुरू करें',empty:'नमस्ते! आज तुमसे बातें करके अच्छा लगेगा। 💗',placeholder:'अपने दिल की बात लिखो…',typing:'लिख रही हूँ…',failed:'माफ़ करना, अभी जवाब नहीं दे पा रही। थोड़ी देर बाद कोशिश करो।',clear:'क्या इस किरदार के साथ पूरी चैट मिटानी है?',cleared:'चैट मिटा दी गई। फिर से बात शुरू करें। 💗',sub:'ऑनलाइन • आपसे बातें कर रही है',home:'होम',privacy:'ये AI वर्चुअल किरदार हैं, असली लोग नहीं।',language:'भाषा',confirm:'मिटाएँ',inshallah:'इंशाअल्लाह',about:'परिचय'},
en:{brand:'Speak your heart, in your language 💗',foot:'Love Is Everything is a virtual companion • Be careful sharing personal information',language:'Language',home:'Home',privacy:'These are AI-powered virtual characters, not real people.',typing:'Typing…',failed:'Sorry, I can’t reply right now. Please try again shortly.',cleared:'Chat cleared. Let’s start again. 💗',sub:'Online • Here to chat with you',placeholder:'Write what’s on your mind…',action:'Start chatting',empty:'Hello! I’m happy to chat with you today. 💗',clear:'Delete the entire chat with this character?',confirm:'Delete',inshallah:'Inshallah',authTitle:'Love Is Everything',login:'Login',register:'Create account',authHintRegister:'Create an account to get started. You can log in later with the same mobile number/email and password.',authHintLogin:'Log in with your mobile number/email and password.',authName:'Name',identifier:'Mobile number / email',password:'Password',create:'Create account',authNote:'You can log in using either your mobile number or email with the same password.',logout:'Log out',shareApp:'Share app',shareAppText:'Try the MAYABANDHAN app:',shareAppCopied:'App link copied.',shareAppFailed:'Could not share the app. Please try again.',install:'Install app',adult:'18+ mode',deleteAccount:'Delete all my chats and data',wallTitle:'Chat wallpaper',wallDesc:'Choose a background for chats with this character.',wallClose:'Close',wallNames:['Rose Garden','Heartbeat','Love Letter','Moonlight Love','Pink Romance','Sakura Love','Dreamy Hearts','Rose Petal','Starlight Love','Eternal Love'],clearLabel:'Clear chat',backLabel:'Back',sendLabel:'Send',editName:'Name',title:'Who would you like to chat with?',subtitle:'Choose your favourite companion',action:'Start chatting',empty:'Hello! I’m happy to chat with you today. 💗',placeholder:'Write what’s on your mind…',typing:'Typing…',failed:'Sorry, I can’t reply right now. Please try again shortly.',clear:'Delete the entire chat with this character?',cleared:'Chat cleared. Let’s start again. 💗',sub:'Online • Here to chat with you',home:'Home',privacy:'These are AI-powered virtual characters, not real people.',language:'Language',confirm:'Delete',about:'About'},
ta:{brand:'உங்கள் மொழியில் மனம் திறந்து பேசுங்கள் 💗',foot:'மாயாபந்தன் ஒரு மெய்நிகர் AI துணை • தனிப்பட்ட தகவல்களைப் பகிரும்போது கவனமாக இருங்கள்',language:'மொழி',home:'முகப்பு',privacy:'இவை AI இயக்கும் மெய்நிகர் கதாபாத்திரங்கள்; உண்மையான மனிதர்கள் அல்ல.',typing:'தட்டச்சு செய்கிறேன்…',failed:'மன்னிக்கவும், இப்போது பதிலளிக்க முடியவில்லை. மீண்டும் முயற்சிக்கவும்.',cleared:'உரையாடல் அழிக்கப்பட்டது. மீண்டும் தொடங்கலாம். 💗',sub:'ஆன்லைன் • உங்களுடன் பேசுகிறது',placeholder:'உங்கள் மனதில் உள்ளதை எழுதுங்கள்…',action:'உரையாடலைத் தொடங்கு',empty:'வணக்கம்! இன்று உங்களுடன் பேசுவதில் மகிழ்ச்சி. 💗',clear:'இந்தக் கதாபாத்திரத்துடனான முழு உரையாடலையும் அழிக்கவா?',confirm:'அழி',login:'உள்நுழை',register:'புதிய கணக்கு',authName:'பெயர்',identifier:'மொபைல் எண் / மின்னஞ்சல்',password:'கடவுச்சொல்',create:'கணக்கை உருவாக்கு',logout:'வெளியேறு',install:'செயலியை நிறுவு',deleteAccount:'எனது உரையாடல்கள் மற்றும் தரவை நீக்கு',wallTitle:'அரட்டை வால்பேப்பர்',wallDesc:'இந்தக் கதாபாத்திரத்திற்கான பின்னணியைத் தேர்ந்தெடுக்கவும்',wallClose:'மூடு',editName:'பெயர்',title:'யாருடன் பேச விரும்புகிறீர்கள்?',subtitle:'உங்களுக்குப் பிடித்த துணையைத் தேர்ந்தெடுக்கவும்'},
te:{brand:'మీ మనసులోని మాటను మీ భాషలో చెప్పండి 💗',foot:'మాయాబంధన్ ఒక వర్చువల్ AI సహచరుడు • వ్యక్తిగత సమాచారాన్ని పంచుకునేటప్పుడు జాగ్రత్తగా ఉండండి',language:'భాష',home:'హోమ్',privacy:'ఇవి AI ఆధారిత వర్చువల్ పాత్రలు; నిజమైన వ్యక్తులు కావు.',typing:'టైప్ చేస్తోంది…',failed:'క్షమించండి, ఇప్పుడు సమాధానం ఇవ్వలేకపోతున్నాను. మళ్లీ ప్రయత్నించండి.',cleared:'చాట్ తొలగించబడింది. మళ్లీ ప్రారంభిద్దాం. 💗',sub:'ఆన్‌లైన్ • మీతో మాట్లాడుతోంది',placeholder:'మీ మనసులోని మాట రాయండి…',action:'చాట్ ప్రారంభించండి',empty:'నమస్కారం! ఈ రోజు మీతో మాట్లాడటం ఆనందంగా ఉంది. 💗',clear:'ఈ పాత్రతో ఉన్న మొత్తం చాట్‌ను తొలగించాలా?',confirm:'తొలగించు',login:'లాగిన్',register:'కొత్త ఖాతా',authName:'పేరు',identifier:'మొబైల్ నంబర్ / ఇమెయిల్',password:'పాస్‌వర్డ్',create:'ఖాతా సృష్టించండి',logout:'లాగ్ అవుట్',install:'యాప్ ఇన్‌స్టాల్',deleteAccount:'నా చాట్‌లు మరియు డేటా తొలగించు',wallTitle:'చాట్ వాల్‌పేపర్',wallDesc:'ఈ పాత్ర చాట్‌కు నేపథ్యాన్ని ఎంచుకోండి',wallClose:'మూసివేయి',editName:'పేరు',title:'ఎవరితో మాట్లాడాలనుకుంటున్నారు?',subtitle:'మీకు నచ్చిన సహచరుడిని ఎంచుకోండి'},
mr:{brand:'तुमच्या मनातील गोष्ट, तुमच्या भाषेत 💗',foot:'मायाबंधन हा AI-आधारित आभासी साथी आहे • वैयक्तिक माहिती शेअर करताना काळजी घ्या',language:'भाषा',home:'मुख्यपृष्ठ',privacy:'ही AI-आधारित आभासी पात्रे आहेत; खरी माणसे नाहीत.',typing:'लिहित आहे…',failed:'माफ करा, आत्ता उत्तर देता येत नाही. पुन्हा प्रयत्न करा.',cleared:'चॅट हटवली. पुन्हा सुरू करूया. 💗',sub:'ऑनलाइन • तुमच्याशी बोलत आहे',placeholder:'मनातले लिहा…',action:'गप्पा सुरू करा',empty:'नमस्कार! आज तुमच्याशी बोलून आनंद होईल. 💗',clear:'या पात्रासोबतची संपूर्ण चॅट हटवायची का?',confirm:'हटवा',login:'लॉगिन',register:'नवीन खाते',authName:'नाव',identifier:'मोबाईल नंबर / ईमेल',password:'पासवर्ड',create:'खाते तयार करा',logout:'लॉगआउट',install:'अॅप इंस्टॉल करा',deleteAccount:'माझ्या सर्व चॅट आणि माहिती हटवा',wallTitle:'चॅट वॉलपेपर',wallDesc:'या पात्राच्या चॅटसाठी पार्श्वभूमी निवडा',wallClose:'बंद करा',editName:'नाव',title:'कोणाशी गप्पा मारायच्या?',subtitle:'तुमचा आवडता साथी निवडा'},
gu:{brand:'તમારા મનની વાત, તમારી ભાષામાં 💗',foot:'માયાબંધન એક વર્ચ્યુઅલ AI સાથી છે • વ્યક્તિગત માહિતી શેર કરતી વખતે સાવચેત રહો',language:'ભાષા',home:'હોમ',privacy:'આ AI દ્વારા સંચાલિત વર્ચ્યુઅલ પાત્રો છે, વાસ્તવિક લોકો નથી.',typing:'લખી રહ્યું છે…',failed:'માફ કરશો, અત્યારે જવાબ આપી શકતો નથી. ફરી પ્રયાસ કરો.',cleared:'ચેટ દૂર થઈ. ફરી શરૂ કરીએ. 💗',sub:'ઓનલાઇન • તમારી સાથે વાત કરે છે',placeholder:'તમારા મનની વાત લખો…',action:'વાતચીત શરૂ કરો',empty:'નમસ્તે! આજે તમારી સાથે વાત કરીને આનંદ થશે. 💗',clear:'આ પાત્ર સાથેની આખી ચેટ કાઢી નાખવી છે?',confirm:'કાઢી નાખો',login:'લૉગિન',register:'નવું ખાતું',authName:'નામ',identifier:'મોબાઇલ નંબર / ઇમેઇલ',password:'પાસવર્ડ',create:'ખાતું બનાવો',logout:'લૉગઆઉટ',install:'ઍપ ઇન્સ્ટોલ કરો',deleteAccount:'મારી બધી ચેટ અને માહિતી કાઢી નાખો',wallTitle:'ચેટ વૉલપેપર',wallDesc:'આ પાત્રની ચેટ માટે પૃષ્ઠભૂમિ પસંદ કરો',wallClose:'બંધ કરો',editName:'નામ',title:'કોની સાથે વાત કરશો?',subtitle:'તમારા મનપસંદ સાથીને પસંદ કરો'},
kn:{brand:'ನಿಮ್ಮ ಮನದ ಮಾತು, ನಿಮ್ಮ ಭಾಷೆಯಲ್ಲಿ 💗',foot:'ಮಾಯಾಬಂಧನ್ ಒಂದು ವರ್ಚುವಲ್ AI ಸಂಗಾತಿ • ವೈಯಕ್ತಿಕ ಮಾಹಿತಿಯನ್ನು ಹಂಚುವಾಗ ಎಚ್ಚರಿಕೆ ವಹಿಸಿ',language:'ಭಾಷೆ',home:'ಮುಖಪುಟ',privacy:'ಇವು AI ಚಾಲಿತ ವರ್ಚುವಲ್ ಪಾತ್ರಗಳು; ನಿಜವಾದ ವ್ಯಕ್ತಿಗಳಲ್ಲ.',typing:'ಟೈಪ್ ಮಾಡುತ್ತಿದೆ…',failed:'ಕ್ಷಮಿಸಿ, ಈಗ ಉತ್ತರಿಸಲು ಸಾಧ್ಯವಾಗುತ್ತಿಲ್ಲ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.',cleared:'ಚಾಟ್ ಅಳಿಸಲಾಗಿದೆ. ಮತ್ತೆ ಆರಂಭಿಸೋಣ. 💗',sub:'ಆನ್‌ಲೈನ್ • ನಿಮ್ಮೊಂದಿಗೆ ಮಾತನಾಡುತ್ತಿದೆ',placeholder:'ನಿಮ್ಮ ಮನದ ಮಾತು ಬರೆಯಿರಿ…',action:'ಚಾಟ್ ಪ್ರಾರಂಭಿಸಿ',empty:'ನಮಸ್ಕಾರ! ಇಂದು ನಿಮ್ಮೊಂದಿಗೆ ಮಾತನಾಡಲು ಸಂತೋಷವಾಗುತ್ತದೆ. 💗',clear:'ಈ ಪಾತ್ರದೊಂದಿಗೆ ಇರುವ ಸಂಪೂರ್ಣ ಚಾಟ್ ಅಳಿಸಬೇಕೇ?',confirm:'ಅಳಿಸಿ',login:'ಲಾಗಿನ್',register:'ಹೊಸ ಖಾತೆ',authName:'ಹೆಸರು',identifier:'ಮೊಬೈಲ್ ಸಂಖ್ಯೆ / ಇಮೇಲ್',password:'ಪಾಸ್‌ವರ್ಡ್',create:'ಖಾತೆ ರಚಿಸಿ',logout:'ಲಾಗ್ ಔಟ್',install:'ಆ್ಯಪ್ ಸ್ಥಾಪಿಸಿ',deleteAccount:'ನನ್ನ ಎಲ್ಲಾ ಚಾಟ್ ಮತ್ತು ಮಾಹಿತಿಯನ್ನು ಅಳಿಸಿ',wallTitle:'ಚಾಟ್ ವಾಲ್‌ಪೇಪರ್',wallDesc:'ಈ ಪಾತ್ರದ ಚಾಟ್‌ಗೆ ಹಿನ್ನೆಲೆ ಆಯ್ಕೆಮಾಡಿ',wallClose:'ಮುಚ್ಚಿ',editName:'ಹೆಸರು',title:'ಯಾರೊಂದಿಗೆ ಮಾತನಾಡಲು ಬಯಸುತ್ತೀರಿ?',subtitle:'ನಿಮ್ಮ ಮೆಚ್ಚಿನ ಸಂಗಾತಿಯನ್ನು ಆಯ್ಕೆಮಾಡಿ'},
ml:{brand:'നിങ്ങളുടെ മനസ്സ്, നിങ്ങളുടെ ഭാഷയിൽ 💗',foot:'മായാബന്ധൻ ഒരു വെർച്വൽ AI കൂട്ടുകാരനാണ് • സ്വകാര്യ വിവരങ്ങൾ പങ്കിടുമ്പോൾ ശ്രദ്ധിക്കുക',language:'ഭാഷ',home:'ഹോം',privacy:'ഇവ AI നിയന്ത്രിക്കുന്ന വെർച്വൽ കഥാപാത്രങ്ങളാണ്; യഥാർത്ഥ ആളുകളല്ല.',typing:'ടൈപ്പ് ചെയ്യുന്നു…',failed:'ക്ഷമിക്കണം, ഇപ്പോൾ മറുപടി നൽകാനാകുന്നില്ല. വീണ്ടും ശ്രമിക്കുക.',cleared:'ചാറ്റ് നീക്കം ചെയ്തു. വീണ്ടും തുടങ്ങാം. 💗',sub:'ഓൺലൈൻ • നിങ്ങളോട് സംസാരിക്കുന്നു',placeholder:'മനസ്സിലുള്ളത് എഴുതൂ…',action:'സംസാരം തുടങ്ങുക',empty:'നമസ്കാരം! ഇന്ന് നിങ്ങളോട് സംസാരിക്കാൻ സന്തോഷം. 💗',clear:'ഈ കഥാപാത്രവുമായുള്ള മുഴുവൻ ചാറ്റും നീക്കണോ?',confirm:'നീക്കുക',login:'ലോഗിൻ',register:'പുതിയ അക്കൗണ്ട്',authName:'പേര്',identifier:'മൊബൈൽ നമ്പർ / ഇമെയിൽ',password:'പാസ്‌വേഡ്',create:'അക്കൗണ്ട് സൃഷ്ടിക്കുക',logout:'ലോഗ് ഔട്ട്',install:'ആപ്പ് ഇൻസ്റ്റാൾ ചെയ്യുക',deleteAccount:'എന്റെ എല്ലാ ചാറ്റുകളും വിവരങ്ങളും നീക്കുക',wallTitle:'ചാറ്റ് വാൾപേപ്പർ',wallDesc:'ഈ കഥാപാത്രത്തിന്റെ ചാറ്റിനായി പശ്ചാത്തലം തിരഞ്ഞെടുക്കുക',wallClose:'അടയ്ക്കുക',editName:'പേര്',title:'ആരോടാണ് സംസാരിക്കാൻ ആഗ്രഹിക്കുന്നത്?',subtitle:'ഇഷ്ടപ്പെട്ട കൂട്ടുകാരനെ തിരഞ്ഞെടുക്കൂ'},
pa:{brand:'ਆਪਣੇ ਦਿਲ ਦੀ ਗੱਲ, ਆਪਣੀ ਭਾਸ਼ਾ ਵਿੱਚ 💗',foot:'ਮਾਇਆਬੰਧਨ ਇੱਕ ਵਰਚੁਅਲ AI ਸਾਥੀ ਹੈ • ਨਿੱਜੀ ਜਾਣਕਾਰੀ ਸਾਂਝੀ ਕਰਦੇ ਸਮੇਂ ਸਾਵਧਾਨ ਰਹੋ',language:'ਭਾਸ਼ਾ',home:'ਮੁੱਖ ਪੰਨਾ',privacy:'ਇਹ AI ਨਾਲ ਚੱਲਣ ਵਾਲੇ ਵਰਚੁਅਲ ਕਿਰਦਾਰ ਹਨ, ਅਸਲੀ ਲੋਕ ਨਹੀਂ।',typing:'ਲਿਖ ਰਿਹਾ/ਰਹੀ ਹੈ…',failed:'ਮਾਫ਼ ਕਰਨਾ, ਹੁਣ ਜਵਾਬ ਨਹੀਂ ਦੇ ਸਕਦਾ/ਸਕਦੀ। ਫਿਰ ਕੋਸ਼ਿਸ਼ ਕਰੋ।',cleared:'ਚੈਟ ਮਿਟਾ ਦਿੱਤੀ। ਫਿਰ ਸ਼ੁਰੂ ਕਰੀਏ। 💗',sub:'ਆਨਲਾਈਨ • ਤੁਹਾਡੇ ਨਾਲ ਗੱਲ ਕਰ ਰਿਹਾ/ਰਹੀ ਹੈ',placeholder:'ਆਪਣੇ ਦਿਲ ਦੀ ਗੱਲ ਲਿਖੋ…',action:'ਗੱਲਬਾਤ ਸ਼ੁਰੂ ਕਰੋ',empty:'ਸਤ ਸ੍ਰੀ ਅਕਾਲ! ਅੱਜ ਤੁਹਾਡੇ ਨਾਲ ਗੱਲ ਕਰਕੇ ਖੁਸ਼ੀ ਹੋਵੇਗੀ। 💗',clear:'ਕੀ ਇਸ ਕਿਰਦਾਰ ਨਾਲ ਪੂਰੀ ਚੈਟ ਮਿਟਾਉਣੀ ਹੈ?',confirm:'ਮਿਟਾਓ',login:'ਲਾਗਇਨ',register:'ਨਵਾਂ ਖਾਤਾ',authName:'ਨਾਮ',identifier:'ਮੋਬਾਈਲ ਨੰਬਰ / ਈਮੇਲ',password:'ਪਾਸਵਰਡ',create:'ਖਾਤਾ ਬਣਾਓ',logout:'ਲਾਗ ਆਉਟ',install:'ਐਪ ਇੰਸਟਾਲ ਕਰੋ',deleteAccount:'ਮੇਰੀਆਂ ਸਾਰੀਆਂ ਚੈਟਾਂ ਅਤੇ ਜਾਣਕਾਰੀ ਮਿਟਾਓ',wallTitle:'ਚੈਟ ਵਾਲਪੇਪਰ',wallDesc:'ਇਸ ਕਿਰਦਾਰ ਦੀ ਚੈਟ ਲਈ ਪਿਛੋਕੜ ਚੁਣੋ',wallClose:'ਬੰਦ ਕਰੋ',editName:'ਨਾਮ',title:'ਤੁਸੀਂ ਕਿਸ ਨਾਲ ਗੱਲ ਕਰਨੀ ਚਾਹੁੰਦੇ ਹੋ?',subtitle:'ਆਪਣਾ ਪਸੰਦੀਦਾ ਸਾਥੀ ਚੁਣੋ'},
ur:{brand:'اپنے دل کی بات، اپنی زبان میں 💗',foot:'مایابندھن ایک ورچوئل AI ساتھی ہے • ذاتی معلومات شیئر کرتے وقت احتیاط کریں',language:'زبان',home:'ہوم',privacy:'یہ AI سے چلنے والے ورچوئل کردار ہیں، حقیقی انسان نہیں۔',typing:'لکھ رہی ہوں…',failed:'معاف کیجیے، ابھی جواب نہیں دے پا رہی۔ دوبارہ کوشش کریں۔',cleared:'چیٹ صاف کر دی گئی۔ دوبارہ شروع کرتے ہیں۔ 💗',sub:'آن لائن • آپ سے بات کر رہی ہوں',placeholder:'اپنے دل کی بات لکھیں…',action:'بات چیت شروع کریں',empty:'السلام علیکم! آج آپ سے بات کر کے خوشی ہوگی۔ 💗',clear:'کیا اس کردار کے ساتھ پوری چیٹ حذف کرنی ہے؟',confirm:'حذف کریں',login:'لاگ اِن',register:'نیا اکاؤنٹ',authName:'نام',identifier:'موبائل نمبر / ای میل',password:'پاس ورڈ',create:'اکاؤنٹ بنائیں',logout:'لاگ آؤٹ',install:'ایپ انسٹال کریں',deleteAccount:'میری تمام چیٹس اور معلومات حذف کریں',wallTitle:'چیٹ وال پیپر',wallDesc:'اس کردار کی چیٹ کے لیے پس منظر منتخب کریں',wallClose:'بند کریں',editName:'نام',title:'آپ کس سے بات کرنا چاہیں گے؟',subtitle:'اپنا پسندیدہ ساتھی منتخب کریں'},
or:{brand:'ଆପଣଙ୍କ ମନର କଥା, ନିଜ ଭାଷାରେ 💗',foot:'ମାୟାବନ୍ଧନ ଏକ ଭର୍ଚୁଆଲ୍ AI ସାଥୀ • ବ୍ୟକ୍ତିଗତ ତଥ୍ୟ ସେୟାର କରିବାବେଳେ ସାବଧାନ ରୁହନ୍ତୁ',language:'ଭାଷା',home:'ମୂଳପୃଷ୍ଠା',privacy:'ଏଗୁଡ଼ିକ AI ଦ୍ୱାରା ପରିଚାଳିତ ଭର୍ଚୁଆଲ୍ ଚରିତ୍ର; ପ୍ରକୃତ ମଣିଷ ନୁହେଁ।',typing:'ଲେଖୁଛି…',failed:'ଦୁଃଖିତ, ଏବେ ଉତ୍ତର ଦେଇପାରୁନି। ପୁଣି ଚେଷ୍ଟା କରନ୍ତୁ।',cleared:'ଚାଟ୍ ହଟାଗଲା। ପୁଣି ଆରମ୍ଭ କରିବା। 💗',sub:'ଅନଲାଇନ୍ • ଆପଣଙ୍କ ସହ କଥା ହେଉଛି',placeholder:'ମନର କଥା ଲେଖନ୍ତୁ…',action:'କଥା ଆରମ୍ଭ କରନ୍ତୁ',empty:'ନମସ୍କାର! ଆଜି ଆପଣଙ୍କ ସହ କଥା ହୋଇ ଖୁସି ଲାଗିବ। 💗',clear:'ଏହି ଚରିତ୍ର ସହ ସମସ୍ତ ଚାଟ୍ ହଟାଇବେ କି?',confirm:'ହଟାନ୍ତୁ',login:'ଲଗ୍ଇନ୍',register:'ନୂଆ ଖାତା',authName:'ନାମ',identifier:'ମୋବାଇଲ୍ ନମ୍ବର / ଇମେଲ୍',password:'ପାସୱାର୍ଡ',create:'ଖାତା ତିଆରି କରନ୍ତୁ',logout:'ଲଗ୍ଆଉଟ୍',install:'ଆପ୍ ଇନଷ୍ଟଲ୍ କରନ୍ତୁ',deleteAccount:'ମୋର ସମସ୍ତ ଚାଟ୍ ଓ ତଥ୍ୟ ହଟାନ୍ତୁ',wallTitle:'ଚାଟ୍ ୱାଲପେପର୍',wallDesc:'ଏହି ଚରିତ୍ରର ଚାଟ୍ ପାଇଁ ପୃଷ୍ଠଭୂମି ବାଛନ୍ତୁ',wallClose:'ବନ୍ଦ କରନ୍ତୁ',editName:'ନାମ',title:'ଆପଣ କାହା ସହ କଥା ହେବାକୁ ଚାହାନ୍ତି?',subtitle:'ଆପଣଙ୍କ ପସନ୍ଦର ସାଥୀ ବାଛନ୍ତୁ'},
as:{brand:'মনৰ কথা, নিজৰ ভাষাত 💗',foot:'MAYABANDHAN এটা ভাৰ্চুৱেল AI সংগী • ব্যক্তিগত তথ্য ভাগ-বতৰা কৰোঁতে সাৱধান হওক',language:'ভাষা',home:'মুখ্যপৃষ্ঠা',privacy:'এইবোৰ AI-চালিত ভাৰ্চুৱেল চৰিত্ৰ, বাস্তৱ মানুহ নহয়।',typing:'লিখি আছে…',failed:'ক্ষমা কৰিব, এতিয়া উত্তৰ দিব পৰা নাই। আকৌ চেষ্টা কৰক।',cleared:'চাট মচি পেলোৱা হ’ল। আকৌ আৰম্ভ কৰোঁ। 💗',sub:'অনলাইন • আপোনাৰ সৈতে কথা পাতিছে',placeholder:'মনৰ কথাখিনি লিখক…',action:'কথা আৰম্ভ কৰক',empty:'নমস্কাৰ! আজি আপোনাৰ সৈতে কথা পাতি ভাল লাগিব। 💗',clear:'এই চৰিত্ৰটোৰ সৈতে হোৱা সম্পূৰ্ণ চাট মচি পেলাব নেকি?',confirm:'মচক',login:'লগইন',register:'নতুন একাউণ্ট',authName:'নাম',identifier:'মোবাইল নম্বৰ / ইমেইল',password:'পাছৱৰ্ড',create:'একাউণ্ট সৃষ্টি কৰক',logout:'লগআউট',install:'এপ ইনষ্টল কৰক',deleteAccount:'মোৰ সকলো চাট আৰু তথ্য মচি পেলাওক',wallTitle:'চাট ৱালপেপাৰ',wallDesc:'এই চৰিত্ৰৰ চাটৰ বাবে পটভূমি বাছনি কৰক',wallClose:'বন্ধ কৰক',editName:'নাম',title:'আপুনি কাৰ সৈতে কথা পাতিব বিচাৰে?',subtitle:'আপোনাৰ পছন্দৰ সংগী বাছনি কৰক'}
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
function tr(k){const w=words[language]||words.en;return w[k]??words.en[k]??k}
function typingText(){if(language==='bn')return 'লিখছে…';if(language==='hi')return active&&active.id>=10?'लिख रहा है…':'लिख रही है…';return 'Typing…'}
function friendFallback(){return language==='bn'?'বন্ধু':language==='hi'?'दोस्त':'friend'}
const wrongPasswordMessages={bn:'ভুল পাসওয়ার্ড। আবার চেষ্টা করুন।',hi:'गलत पासवर्ड। फिर से कोशिश करें।',en:'Wrong password. Please try again.',ta:'தவறான கடவுச்சொல். மீண்டும் முயற்சிக்கவும்.',te:'తప్పు పాస్‌వర్డ్. మళ్లీ ప్రయత్నించండి.',mr:'चुकीचा पासवर्ड. पुन्हा प्रयत्न करा.',gu:'ખોટો પાસવર્ડ. ફરી પ્રયાસ કરો.',kn:'ತಪ್ಪಾದ ಪಾಸ್‌ವರ್ಡ್. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.',ml:'തെറ്റായ പാസ്‌വേഡ്. വീണ്ടും ശ്രമിക്കുക.',pa:'ਗਲਤ ਪਾਸਵਰਡ। ਮੁੜ ਕੋਸ਼ਿਸ਼ ਕਰੋ।',ur:'غلط پاس ورڈ۔ دوبارہ کوشش کریں۔',or:'ଭୁଲ ପାସୱାର୍ଡ। ପୁଣି ଚେଷ୍ଟା କରନ୍ତୁ।',as:'ভুল পাছৱৰ্ড। পুনৰ চেষ্টা কৰক।'};
function localizedRequestError(detail,locale=language){
 const value=String(detail||'').trim();
 const pack={
  bn:{exists:'এই নম্বর/ইমেইলে আগে থেকেই অ্যাকাউন্ট আছে। লগইন করুন।',device:'পাসওয়ার্ড রিসেট করতে এই ডিভাইসে আগে ওই অ্যাকাউন্টে লগইন করতে হবে।',deviceMismatch:'নম্বর/ইমেইলটি এই ডিভাইসে আগে লগইন করা অ্যাকাউন্টের সঙ্গে মেলেনি।',limit:'অনেকবার চেষ্টা হয়েছে। ১৫ মিনিট পরে আবার চেষ্টা করুন।',expired:'OTP-এর মেয়াদ শেষ। আবার OTP নিন।',wrongOtp:'ভুল OTP। আবার চেষ্টা করুন।',mismatch:'পাসওয়ার্ড মিলছে না।',verify:'আগে OTP যাচাই করুন।'},
  hi:{exists:'इस नंबर/ईमेल पर पहले से अकाउंट है। लॉगिन करें।',device:'पासवर्ड रीसेट करने के लिए इस डिवाइस पर पहले उस अकाउंट में लॉगिन होना ज़रूरी है।',deviceMismatch:'यह नंबर/ईमेल इस डिवाइस पर पहले लॉगिन किए गए अकाउंट से मेल नहीं खाता।',limit:'बहुत बार कोशिश हुई है। 15 मिनट बाद फिर कोशिश करें।',expired:'OTP की समय-सीमा समाप्त हो गई। नया OTP लें।',wrongOtp:'गलत OTP। फिर कोशिश करें।',mismatch:'पासवर्ड मेल नहीं खाते।',verify:'पहले OTP सत्यापित करें।'},
  en:{exists:'An account already exists for this number/email. Please log in.',device:'To reset the password, you must have logged into this account on this device before.',deviceMismatch:'This number/email does not match the account previously used on this device.',limit:'Too many attempts. Please try again in 15 minutes.',expired:'The OTP has expired. Request a new OTP.',wrongOtp:'Incorrect OTP. Please try again.',mismatch:'Passwords do not match.',verify:'Please verify the OTP first.'},
  ta:{exists:'இந்த எண்/மின்னஞ்சலுக்கு ஏற்கனவே கணக்கு உள்ளது. உள்நுழையவும்.',device:'கடவுச்சொல்லை மீட்டமைக்க, இந்தச் சாதனத்தில் முன்பு அந்தக் கணக்கில் உள்நுழைந்திருக்க வேண்டும்.',deviceMismatch:'இந்த எண்/மின்னஞ்சல் இந்தச் சாதனத்தில் முன்பு பயன்படுத்திய கணக்குடன் பொருந்தவில்லை.',limit:'பலமுறை முயற்சித்துள்ளீர்கள். 15 நிமிடங்களுக்குப் பிறகு முயற்சிக்கவும்.',expired:'OTP காலாவதியானது. புதிய OTP பெறவும்.',wrongOtp:'தவறான OTP. மீண்டும் முயற்சிக்கவும்.',mismatch:'கடவுச்சொற்கள் பொருந்தவில்லை.',verify:'முதலில் OTP சரிபார்க்கவும்.'},
  te:{exists:'ఈ నంబర్/ఇమెయిల్‌కు ఇప్పటికే ఖాతా ఉంది. లాగిన్ అవ్వండి.',device:'పాస్‌వర్డ్ రీసెట్ చేయడానికి ఈ పరికరంలో ఇంతకుముందు ఆ ఖాతాలో లాగిన్ అయి ఉండాలి.',deviceMismatch:'ఈ నంబర్/ఇమెయిల్ ఈ పరికరంలో ఇంతకుముందు ఉపయోగించిన ఖాతాతో సరిపోలలేదు.',limit:'చాలా సార్లు ప్రయత్నించారు. 15 నిమిషాల తర్వాత మళ్లీ ప్రయత్నించండి.',expired:'OTP గడువు ముగిసింది. కొత్త OTP పొందండి.',wrongOtp:'తప్పు OTP. మళ్లీ ప్రయత్నించండి.',mismatch:'పాస్‌వర్డ్‌లు సరిపోలలేదు.',verify:'ముందుగా OTPని ధృవీకరించండి.'},
  mr:{exists:'या नंबर/ईमेलवर आधीच खाते आहे. लॉगिन करा.',device:'पासवर्ड रीसेट करण्यासाठी या डिव्हाइसवर आधी त्या खात्यात लॉगिन केलेले असणे आवश्यक आहे.',deviceMismatch:'हा नंबर/ईमेल या डिव्हाइसवर आधी वापरलेल्या खात्याशी जुळत नाही.',limit:'खूप प्रयत्न झाले. 15 मिनिटांनंतर पुन्हा प्रयत्न करा.',expired:'OTP ची मुदत संपली. नवीन OTP मागवा.',wrongOtp:'चुकीचा OTP. पुन्हा प्रयत्न करा.',mismatch:'पासवर्ड जुळत नाहीत.',verify:'आधी OTP सत्यापित करा.'},
  gu:{exists:'આ નંબર/ઈમેઇલ પર પહેલેથી એકાઉન્ટ છે. લૉગિન કરો.',device:'પાસવર્ડ રીસેટ કરવા માટે આ ડિવાઇસ પર અગાઉ તે એકાઉન્ટમાં લૉગિન કરેલું હોવું જોઈએ.',deviceMismatch:'આ નંબર/ઈમેઇલ આ ડિવાઇસ પર અગાઉ ઉપયોગમાં લીધેલા એકાઉન્ટ સાથે મેળ ખાતો નથી.',limit:'ઘણી વખત પ્રયાસ થયો છે. 15 મિનિટ પછી ફરી પ્રયાસ કરો.',expired:'OTP ની સમયમર્યાદા પૂરી થઈ. નવો OTP મેળવો.',wrongOtp:'ખોટો OTP. ફરી પ્રયાસ કરો.',mismatch:'પાસવર્ડ મેળ ખાતા નથી.',verify:'પહેલા OTP ચકાસો.'},
  kn:{exists:'ಈ ಸಂಖ್ಯೆ/ಇಮೇಲ್‌ಗೆ ಈಗಾಗಲೇ ಖಾತೆ ಇದೆ. ಲಾಗಿನ್ ಮಾಡಿ.',device:'ಪಾಸ್‌ವರ್ಡ್ ಮರುಹೊಂದಿಸಲು ಈ ಸಾಧನದಲ್ಲಿ ಮೊದಲು ಆ ಖಾತೆಗೆ ಲಾಗಿನ್ ಆಗಿರಬೇಕು.',deviceMismatch:'ಈ ಸಂಖ್ಯೆ/ಇಮೇಲ್ ಈ ಸಾಧನದಲ್ಲಿ ಹಿಂದೆ ಬಳಸಿದ ಖಾತೆಗೆ ಹೊಂದಿಕೆಯಾಗುವುದಿಲ್ಲ.',limit:'ಹಲವು ಬಾರಿ ಪ್ರಯತ್ನಿಸಲಾಗಿದೆ. 15 ನಿಮಿಷಗಳ ನಂತರ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.',expired:'OTP ಅವಧಿ ಮುಗಿದಿದೆ. ಹೊಸ OTP ಪಡೆಯಿರಿ.',wrongOtp:'ತಪ್ಪಾದ OTP. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.',mismatch:'ಪಾಸ್‌ವರ್ಡ್‌ಗಳು ಹೊಂದಿಕೆಯಾಗುತ್ತಿಲ್ಲ.',verify:'ಮೊದಲು OTP ಪರಿಶೀಲಿಸಿ.'},
  ml:{exists:'ഈ നമ്പർ/ഇമെയിലിന് ഇതിനകം അക്കൗണ്ട് ഉണ്ട്. ലോഗിൻ ചെയ്യുക.',device:'പാസ്‌വേഡ് പുനഃസജ്ജമാക്കാൻ ഈ ഉപകരണത്തിൽ മുമ്പ് ആ അക്കൗണ്ടിൽ ലോഗിൻ ചെയ്തിരിക്കണം.',deviceMismatch:'ഈ നമ്പർ/ഇമെയിൽ ഈ ഉപകരണത്തിൽ മുമ്പ് ഉപയോഗിച്ച അക്കൗണ്ടുമായി പൊരുത്തപ്പെടുന്നില്ല.',limit:'നിരവധി ശ്രമങ്ങൾ നടത്തി. 15 മിനിറ്റിന് ശേഷം വീണ്ടും ശ്രമിക്കുക.',expired:'OTP കാലഹരണപ്പെട്ടു. പുതിയ OTP നേടുക.',wrongOtp:'തെറ്റായ OTP. വീണ്ടും ശ്രമിക്കുക.',mismatch:'പാസ്‌വേഡുകൾ പൊരുത്തപ്പെടുന്നില്ല.',verify:'ആദ്യം OTP പരിശോധിക്കുക.'},
  pa:{exists:'ਇਸ ਨੰਬਰ/ਈਮੇਲ ਲਈ ਪਹਿਲਾਂ ਹੀ ਖਾਤਾ ਹੈ। ਲੌਗਇਨ ਕਰੋ।',device:'ਪਾਸਵਰਡ ਰੀਸੈੱਟ ਕਰਨ ਲਈ ਇਸ ਡਿਵਾਈਸ ਉੱਤੇ ਪਹਿਲਾਂ ਉਸ ਖਾਤੇ ਵਿੱਚ ਲੌਗਇਨ ਕੀਤਾ ਹੋਣਾ ਚਾਹੀਦਾ ਹੈ।',deviceMismatch:'ਇਹ ਨੰਬਰ/ਈਮੇਲ ਇਸ ਡਿਵਾਈਸ ਉੱਤੇ ਪਹਿਲਾਂ ਵਰਤੇ ਖਾਤੇ ਨਾਲ ਮੇਲ ਨਹੀਂ ਖਾਂਦਾ।',limit:'ਬਹੁਤ ਵਾਰ ਕੋਸ਼ਿਸ਼ ਕੀਤੀ ਗਈ। 15 ਮਿੰਟ ਬਾਅਦ ਮੁੜ ਕੋਸ਼ਿਸ਼ ਕਰੋ।',expired:'OTP ਦੀ ਮਿਆਦ ਖਤਮ ਹੋ ਗਈ। ਨਵਾਂ OTP ਲਵੋ।',wrongOtp:'ਗਲਤ OTP। ਮੁੜ ਕੋਸ਼ਿਸ਼ ਕਰੋ।',mismatch:'ਪਾਸਵਰਡ ਮੇਲ ਨਹੀਂ ਖਾਂਦੇ।',verify:'ਪਹਿਲਾਂ OTP ਦੀ ਪੁਸ਼ਟੀ ਕਰੋ।'},
  ur:{exists:'اس نمبر/ای میل پر پہلے سے اکاؤنٹ موجود ہے۔ لاگ اِن کریں۔',device:'پاس ورڈ ری سیٹ کرنے کے لیے اس ڈیوائس پر پہلے اس اکاؤنٹ میں لاگ اِن ہونا ضروری ہے۔',deviceMismatch:'یہ نمبر/ای میل اس ڈیوائس پر پہلے استعمال کیے گئے اکاؤنٹ سے مطابقت نہیں رکھتا۔',limit:'بہت زیادہ کوششیں ہوئیں۔ 15 منٹ بعد دوبارہ کوشش کریں۔',expired:'OTP کی میعاد ختم ہو گئی۔ نیا OTP حاصل کریں۔',wrongOtp:'غلط OTP۔ دوبارہ کوشش کریں۔',mismatch:'پاس ورڈ مماثل نہیں ہیں۔',verify:'پہلے OTP کی تصدیق کریں۔'},
  or:{exists:'ଏହି ନମ୍ବର/ଇମେଲ୍‌ରେ ପୂର୍ବରୁ ଆକାଉଣ୍ଟ ଅଛି। ଲଗଇନ୍ କରନ୍ତୁ।',device:'ପାସୱାର୍ଡ ପୁନଃସେଟ୍ କରିବାକୁ ଏହି ଡିଭାଇସ୍‌ରେ ପୂର୍ବରୁ ସେହି ଆକାଉଣ୍ଟରେ ଲଗଇନ୍ ହୋଇଥିବା ଆବଶ୍ୟକ।',deviceMismatch:'ଏହି ନମ୍ବର/ଇମେଲ୍ ଏହି ଡିଭାଇସ୍‌ରେ ପୂର୍ବରୁ ବ୍ୟବହୃତ ଆକାଉଣ୍ଟ ସହ ମେଳ ଖାଉନାହିଁ।',limit:'ଅନେକଥର ଚେଷ୍ଟା ହୋଇଛି। 15 ମିନିଟ୍ ପରେ ପୁଣି ଚେଷ୍ଟା କରନ୍ତୁ।',expired:'OTP ର ସମୟ ସମାପ୍ତ। ନୂଆ OTP ନିଅନ୍ତୁ।',wrongOtp:'ଭୁଲ OTP। ପୁଣି ଚେଷ୍ଟା କରନ୍ତୁ।',mismatch:'ପାସୱାର୍ଡ ମେଳ ଖାଉନାହିଁ।',verify:'ପ୍ରଥମେ OTP ଯାଞ୍ଚ କରନ୍ତୁ।'},
  as:{exists:'এই নম্বৰ/ইমেইলত ইতিমধ্যে একাউণ্ট আছে। লগইন কৰক।',device:'পাছৱৰ্ড ৰিছেট কৰিবলৈ এই ডিভাইচত আগতে সেই একাউণ্টত লগইন কৰা থাকিব লাগিব।',deviceMismatch:'এই নম্বৰ/ইমেইল এই ডিভাইচত আগতে ব্যৱহাৰ কৰা একাউণ্টৰ সৈতে মিলা নাই।',limit:'বহুবাৰ চেষ্টা কৰা হৈছে। ১৫ মিনিট পিছত পুনৰ চেষ্টা কৰক।',expired:'OTP-ৰ সময়সীমা শেষ হৈছে। নতুন OTP লওক।',wrongOtp:'ভুল OTP। পুনৰ চেষ্টা কৰক।',mismatch:'পাছৱৰ্ড মিল নাই।',verify:'আগতে OTP পৰীক্ষা কৰক।'}
 };
 const p=pack[locale]||pack.en;
 if(/এই ইমেইল বা মোবাইল নম্বরে অ্যাকাউন্ট আছে|account.*already|already.*account|already registered|duplicate/i.test(value))return p.exists;
 if(/এই ডিভাইসে আগে অ্যাকাউন্টে লগইন করা হয়নি|not logged in to this account before/i.test(value))return p.device;
 if(/ভুল নম্বর\/ইমেইল অথবা এই ডিভাইসে অ্যাকাউন্টটি আগে লগইন করা হয়নি|wrong number\/email|does not match.*device/i.test(value))return p.deviceMismatch;
 if(/অনেকবার চেষ্টা|too many attempts|too many requests/i.test(value))return p.limit;
 if(/OTP মেয়াদ শেষ|otp.*expired|expired.*otp/i.test(value))return p.expired;
 if(/ভুল OTP|wrong otp|incorrect otp/i.test(value))return p.wrongOtp;
 if(/পাসওয়ার্ড মিলছে না|passwords do not match/i.test(value))return p.mismatch;
 if(/আগে OTP যাচাই করুন|verify the OTP first/i.test(value))return p.verify;
 if(/wrong\s*password|incorrect\s*password|invalid\s*password|password is incorrect|ভুল.{0,12}পাসওয়ার্ড|পাসওয়ার্ড.{0,12}ভুল|गलत.{0,12}पासवर्ड|पासवर्ड.{0,12}गलत|தவறான கடவுச்சொல்|తప్పు పాస్‌వర్డ్|चुकीचा पासवर्ड|ખોટો પાસવર્ડ|ತಪ್ಪಾದ ಪಾಸ್‌ವರ್ಡ್|തെറ്റായ പാസ്‌വേഡ്|ਗਲਤ ਪਾਸਵਰਡ|غلط پاس ورڈ|ଭୁଲ ପାସୱାର୍ଡ|ভুল পাছৱৰ্ড/i.test(value))return wrongPasswordMessages[locale]||wrongPasswordMessages.en;
 const bn=/[\u0980-\u09ff]/.test(value),hi=/[\u0900-\u097f]/.test(value),latin=/[A-Za-z]/.test(value);
 if(locale==='bn'&&bn&&!hi)return value;
 if(locale==='hi'&&hi&&!bn)return value;
 if(locale==='en'&&latin&&!bn&&!hi)return value;
 return locale==='bn'?'অনুরোধটি সম্পন্ন করা যায়নি। আবার চেষ্টা করুন।':locale==='hi'?'अनुरोध पूरा नहीं हो सका। कृपया फिर कोशिश करें।':locale==='ta'?'கோரிக்கையை முடிக்க முடியவில்லை. மீண்டும் முயற்சிக்கவும்.':locale==='te'?'అభ్యర్థన పూర్తి కాలేదు. మళ్లీ ప్రయత్నించండి.':locale==='mr'?'विनंती पूर्ण होऊ शकली नाही. कृपया पुन्हा प्रयत्न करा.':locale==='gu'?'વિનંતી પૂર્ણ થઈ શકી નથી. કૃપા કરીને ફરી પ્રયાસ કરો.':locale==='kn'?'ವಿನಂತಿಯನ್ನು ಪೂರ್ಣಗೊಳಿಸಲಾಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.':locale==='ml'?'അഭ്യർത്ഥന പൂർത്തിയാക്കാനായില്ല. വീണ്ടും ശ്രമിക്കുക.':locale==='pa'?'ਬੇਨਤੀ ਪੂਰੀ ਨਹੀਂ ਹੋ ਸਕੀ। ਮੁੜ ਕੋਸ਼ਿਸ਼ ਕਰੋ।':locale==='ur'?'درخواست مکمل نہیں ہو سکی۔ دوبارہ کوشش کریں۔':locale==='or'?'ଅନୁରୋଧ ସମ୍ପୂର୍ଣ୍ଣ ହୋଇପାରିଲା ନାହିଁ। ପୁଣି ଚେଷ୍ଟା କରନ୍ତୁ।':locale==='as'?'অনুৰোধ সম্পূৰ্ণ কৰিব পৰা নগ’ল। পুনৰ চেষ্টা কৰক।':'The request could not be completed. Please try again.';
}
function liveUiText(key){const copy={bn:{loading:'লাইভ চ্যাট লোড হচ্ছে…',loadError:'ইউজারদের তালিকা লোড করা যায়নি। আবার চেষ্টা করুন।',empty:'এখনো অন্য কোনো রেজিস্টার্ড ইউজার নেই।',official:'● অফিসিয়াল অ্যাকাউন্ট',online:'● অনলাইন',offline:'○ অফলাইন',storyAvailable:'● স্টোরি আছে',likedStory:'আপনার স্টোরিতে লাইক দিয়েছেন',commentedStory:'আপনার স্টোরিতে মন্তব্য করেছেন',profile:'প্রোফাইল দেখুন'},hi:{loading:'लाइव चैट लोड हो रही है…',loadError:'यूज़र्स की सूची लोड नहीं हो सकी। फिर कोशिश करें।',empty:'अभी कोई अन्य पंजीकृत यूज़र नहीं है।',official:'● आधिकारिक अकाउंट',online:'● ऑनलाइन',offline:'○ ऑफ़लाइन',storyAvailable:'● स्टोरी उपलब्ध है',likedStory:'ने आपकी स्टोरी पसंद की',commentedStory:'ने आपकी स्टोरी पर टिप्पणी की',profile:'प्रोफ़ाइल देखें'},en:{loading:'Loading Live Chat…',loadError:'Could not load the user list. Please try again.',empty:'There are no other registered users yet.',official:'● Official Account',online:'● Online',offline:'○ Offline',storyAvailable:'● Story available',likedStory:'liked your story',commentedStory:'commented on your story',profile:'View profile'}};const w=words[language]||words.en;const translated={loadError:w.liveLoadError,empty:w.liveEmpty,official:w.liveOfficial,online:w.liveOnline,offline:w.liveOffline,storyAvailable:w.liveStoryAvailable,likedStory:w.liveLikedStory,commentedStory:w.liveCommentedStory};return translated[key]||(copy[language]||copy.en)[key]||copy.en[key]}
function storyUiText(key){const copy={bn:{delete:'আমার স্টোরি মুছুন',close:'বন্ধ করুন',like:'♡ লাইক',liked:'♥ লাইক হয়েছে',comment:'💬 মন্তব্য',share:'↗ শেয়ার',brand:'MAYABANDHAN স্টোরি'},hi:{delete:'मेरी स्टोरी हटाएँ',close:'बंद करें',like:'♡ पसंद',liked:'♥ पसंद किया',comment:'💬 टिप्पणी',share:'↗ शेयर',brand:'MAYABANDHAN स्टोरी'},en:{delete:'Delete my story',close:'Close',like:'♡ Like',liked:'♥ Liked',comment:'💬 Comment',share:'↗ Share',brand:'MAYABANDHAN Story'}};const w=words[language]||words.en;const translated={delete:w.storyDelete,close:w.storyClose,like:w.storyLike,liked:w.storyLiked,comment:w.storyComment,share:w.storyShare,brand:w.storyBrand};return translated[key]||(copy[language]||copy.en)[key]||copy.en[key]}
function applyBrandLanguage(){const t={bn:{brand:'MAYABANDHAN',powered:'Powered by',signature:'স্বপ্ন দেখো বড় · সদয় থাকো · যোগাযোগ রাখো',otpClose:'বাইরে টাচ করলে বন্ধ হবে',install:'MAYABANDHAN ইনস্টলেশন',profile:'প্রোফাইল খুলুন',close:'বন্ধ করুন',changeAvatar:'অ্যাভাটার পরিবর্তন',backUsers:'ইউজারদের তালিকায় ফিরে যান'},hi:{brand:'मायाबंधन',powered:'Powered by',signature:'बड़े सपने देखें · दयालु रहें · जुड़े रहें',otpClose:'बाहर टैप करने पर बंद होगा',install:'MAYABANDHAN इंस्टॉलेशन',profile:'प्रोफ़ाइल खोलें',close:'बंद करें',changeAvatar:'अवतार बदलें',backUsers:'यूज़र्स की सूची पर वापस जाएँ'},en:{brand:'MAYABANDHAN',powered:'Powered by',signature:'Dream Big · Stay Kind · Keep Connecting',otpClose:'Tap outside to close',install:'MAYABANDHAN installation',profile:'Open profile',close:'Close',changeAvatar:'Change avatar',backUsers:'Back to users'}}[language]||{brand:'Love Is Everything',powered:'Powered by',signature:'Dream Big · Stay Kind · Keep Connecting',otpClose:'Tap outside to close',install:'MAYABANDHAN installation',profile:'Open profile',close:'Close',changeAvatar:'Change avatar',backUsers:'Back to users'};document.querySelectorAll('.launch-brand span,.auth-brand span').forEach(el=>el.textContent=t.brand);const comingKicker=$('#comingSoonScreen .install-kicker');if(comingKicker)comingKicker.textContent=t.brand;const headerBrand=$('.brand b');if(headerBrand)headerBrand.textContent='MAYABANDHAN';document.querySelectorAll('.launch-tagline').forEach(el=>el.textContent=language==='bn'?'একটি ছোট্ট জগৎ, অনেকটা ভালোবাসা।':language==='hi'?'एक छोटी-सी दुनिया, ढेर सारा अपनापन।':'A Little World. A Lot of Heart.');document.querySelectorAll('.launch-powered,.auth-powered,.home-powered,.profile-powered,.live-chat-powered,.live-users-powered,.gate-powered,.coming-soon-powered').forEach(el=>{const strong=el.querySelector('strong');if(strong){strong.textContent='Trader Imran';el.replaceChildren(document.createTextNode('Powered by '),strong);}});document.querySelectorAll('.launch-signature,.launch-footer').forEach(el=>el.textContent=t.signature);const comingPowered=$('.coming-soon-powered');if(comingPowered){const strong=comingPowered.querySelector('strong');comingPowered.replaceChildren(document.createTextNode('Powered by '),...(strong?[strong]:[]));}const otp=$('#forgotOtpPopupCard small');if(otp)otp.textContent=t.otpClose;$('#installGate')?.setAttribute('aria-label',t.install);$('#comingSoonScreen')?.setAttribute('aria-label',language==='bn'?'শিগগিরই আসছে':language==='hi'?'जल्द आ रहा है':'Coming soon');$('#aiCompanionsHome')?.setAttribute('aria-label',language==='bn'?'AI সঙ্গী':language==='hi'?'AI साथी':'AI companions');$('#liveUsersModal')?.setAttribute('aria-label',language==='bn'?'লাইভ ইউজার':language==='hi'?'लाइव यूज़र':'Live users');$('#liveUsersClose')?.setAttribute('aria-label',t.close);$('#liveBackToUsers')?.setAttribute('aria-label',t.backUsers);$('#profileMenuToggle')?.setAttribute('aria-label',language==='bn'?'প্রোফাইল মেনু খুলুন':language==='hi'?'प्रोफ़ाइल मेन्यू खोलें':'Open profile menu');$('#userProfileClose')?.setAttribute('aria-label',t.close);$('#userProfilePhotoPreview')?.setAttribute('aria-label',language==='bn'?'প্রোফাইল ছবি':language==='hi'?'प्रोफ़ाइल फ़ोटो':'Profile photo');$('#userAvatarEdit')?.setAttribute('aria-label',t.changeAvatar);$('#characterProfile')?.setAttribute('aria-label',language==='bn'?'প্রোফাইল':language==='hi'?'प्रोफ़ाइल':'Profile');$('#profileBack')?.setAttribute('aria-label',t.close);$('#authLanguage')?.setAttribute('aria-label',(authPageLanguage==='bn'?'ভাষা':authPageLanguage==='hi'?'भाषा':authPageLanguage==='en'?'Language':'Language'));$('#gateLanguage')?.setAttribute('aria-label',language==='bn'?'ভাষা বেছে নিন':language==='hi'?'भाषा चुनें':'Choose language');const pill=$('.coming-soon-pill');if(pill)pill.textContent=language==='bn'?'শিগগিরই আসছে':language==='hi'?'जल्द आ रहा है':'Coming Soon';const statusBrand=$('#statusBranding');if(statusBrand)statusBrand.textContent=t.powered+' Trader Imran';const defaultUserName=$('#userProfileName');if(defaultUserName&&['বন্ধু','दोस्त','friend'].includes(defaultUserName.textContent))defaultUserName.textContent=friendFallback();document.title='MAYABANDHAN | MAYABANDHAN';const description=document.querySelector('meta[name="description"]');if(description)description.content=language==='bn'?'ভালোবাসাই সব — ভার্চুয়াল চরিত্রের সঙ্গে নিজের ভাষায় কথা বলুন।':language==='hi'?'प्यार ही सब कुछ है — वर्चुअल किरदारों से अपनी भाषा में बात करें।':'Love Is Everything — chat with virtual characters in your language.';}
function charName(id){return (names[language]||names.en)[id]||(names.en||[])[id]||' '}
function toast(t){const x=$('#toast');x.textContent=t;x.classList.add('show');setTimeout(()=>x.classList.remove('show'),2400)}
async function refreshAdultMode(){try{const m=await api('/api/mode/'+encodeURIComponent(uid));if(!m.adult_mode){await api('/api/mode/'+encodeURIComponent(uid),{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({adult:true})})}adultMode=true}catch(e){console.warn('Could not enable Adult Plus mode:',e)}}
function saveMayaLoginRecord(identifier,kind='login'){
 const value=String(identifier||'').trim();if(!value)return;
 localStorage.setItem('maya_last_login_identifier',value);
 let records=[];try{records=JSON.parse(localStorage.getItem('maya_login_history')||'[]');if(!Array.isArray(records))records=[]}catch(e){records=[]}
 records.push({identifier:value,kind,at:new Date().toISOString()});
 localStorage.setItem('maya_login_history',JSON.stringify(records));
}
function normalizeRecoveryIdentifier(value){let v=String(value||'').trim();return v.includes('@')?v.toLowerCase():v.replace(/[\\s().-]/g,'')}
function recoveryTokenMap(){try{const v=JSON.parse(localStorage.getItem('maya_recovery_device_tokens')||'{}');return v&&typeof v==='object'?v:{}}catch(e){return {}}}
function saveRecoveryTokenForIdentifier(identifier,token){if(!identifier||!token)return;const key=normalizeRecoveryIdentifier(identifier);if(!key)return;const map=recoveryTokenMap();map[key]=token;localStorage.setItem('maya_recovery_device_tokens',JSON.stringify(map));localStorage.setItem('maya_recovery_device_token',token)}
// Migrate the previously single-account token to the identifier that last logged in on this device.
(function migrateRecoveryToken(){const token=localStorage.getItem('maya_recovery_device_token'),identifier=localStorage.getItem('maya_last_login_identifier');if(token&&identifier){const map=recoveryTokenMap(),key=normalizeRecoveryIdentifier(identifier);if(key&&!map[key]){map[key]=token;localStorage.setItem('maya_recovery_device_tokens',JSON.stringify(map))}}})();
async function api(url,opts){const headers=new Headers((opts||{}).headers||{});const remember=localStorage.getItem('maya_remember_token');if(remember)headers.set('X-Maya-Remember',remember);let recoveryDevice=localStorage.getItem('maya_recovery_device_token');if(url.startsWith('/api/auth/forgot/')){try{const body=JSON.parse((opts||{}).body||'{}'),key=normalizeRecoveryIdentifier(body.identifier),map=recoveryTokenMap();if(key&&map[key])recoveryDevice=map[key]}catch(e){}}if(recoveryDevice)headers.set('X-Maya-Recovery-Device',recoveryDevice);let r;try{r=await fetch(url,{credentials:'same-origin',...(opts||{}),headers})}catch(e){throw Error(localizedRequestError('',url.startsWith('/api/auth/')?authPageLanguage:language))}let j={};try{j=await r.json()}catch{}if(!r.ok){const err=new Error(localizedRequestError(j.detail,url.startsWith('/api/auth/')?authPageLanguage:language));err.status=r.status;err.detail=j.detail;throw err}return j}
function showComingSoon(selected,source='app'){
 const screen=$('#comingSoonScreen');if(!screen)return;
 const languageNames={ta:'Tamil',te:'Telugu',mr:'Marathi',gu:'Gujarati',kn:'Kannada',ml:'Malayalam',pa:'Punjabi',ur:'Urdu',or:'Odia',as:'Assamese'};
 const label=$('#comingSoonLanguage');if(label)label.textContent=languageNames[selected]||COMING_SOON_LANGUAGES[selected]||'This language';
 const heading=$('#comingSoonHeading');if(heading)heading.textContent='Coming Soon';
 const detail=$('#comingSoonDetail');if(detail)detail.textContent='This language is coming soon to MAYABANDHAN. For now, please use Bengali, Hindi, or English.';
 const back=$('#comingSoonBack');if(back)back.textContent='Go back';
 const pill=$('.coming-soon-pill');if(pill)pill.textContent='Coming Soon';
 const powered=$('.coming-soon-powered');if(powered){const strong=powered.querySelector('strong');powered.replaceChildren(document.createTextNode('Powered by '),...(strong?[strong]:[]));}
 screen.setAttribute('aria-label','Coming soon');screen.dataset.source=source;screen.classList.remove('hidden');screen.setAttribute('aria-hidden','false');
}
function closeComingSoon(){
 const screen=$('#comingSoonScreen');if(!screen)return;
 const source=screen.dataset.source||'app';screen.classList.add('hidden');screen.setAttribute('aria-hidden','true');
 const values={'#language':language,'#authLanguage':authPageLanguage,'#gateLanguage':gateUiLanguage};
 Object.entries(values).forEach(([id,value])=>{const el=$(id);if(el)el.value=value});
}
$('#comingSoonBack')?.addEventListener('click',closeComingSoon);
/* Keep unsupported app-language choices on the existing Coming Soon screen.
   Delegate at document level so the header selector is caught even if the
   header is rebuilt after login or its own handlers are rebound. */
document.addEventListener('change',event=>{
 const selector=event.target;
 if(!selector||selector.id!=='language')return;
 const selected=selector.value;
 if(['bn','hi','en'].includes(selected))return;
 event.preventDefault();
 event.stopImmediatePropagation();
 showComingSoon(selected,'app');
 selector.value=language;
},true);

function setSupportedLanguage(selected){
 if(!ACTIVE_LANGUAGES.includes(selected))return;
 if(!['bn','hi','en'].includes(selected)){showComingSoon(selected,'app');$('#language').value=language;$('#authLanguage').value=language;return}
 language=selected;localStorage.maya_language=language;$('#language').value=language;$('#authLanguage').value=language;closeComingSoon();applyLanguage();
 renderCards();window.mountMayaAICompanions?.();if(userStoryItems.length&&userStoryOwner)renderUserStory();if(liveOtherUser)refreshLiveUsers();
 if(active){$('#activeName').textContent=charName(active.id);$('#chatSub').textContent=tr('sub');$('#messageInput').placeholder=tr('placeholder');if(!$('#characterProfile').classList.contains('hidden'))renderCharacterProfile()}
}
// All listed app languages can be selected; translated interface copy is cached per language.

let liveOtherUser=null,liveLastMessageId=0,livePollTimer=null,liveUnreadTimer=null,liveUnreadTotal=0,liveBadgeDismissed=0,liveChatEpoch=0,liveUsersFetchBusy=false,liveMessagesFetchBusy=false,liveChatReturnToOrigin=false,mayaCallReturnToOrigin=false;
function localizedReferralTier(tier){
 const labels={
  'Starter Member':{bn:'স্টার্টার মেম্বার',hi:'स्टार्टर मेंबर'},
  'Light Member':{bn:'লাইট মেম্বার',hi:'लाइट मेंबर'},
  'Superstar Member':{bn:'সুপারস্টার মেম্বার',hi:'सुपरस्टार मेंबर'},
  'Silver':{bn:'সিলভার',hi:'सिल्वर'},'Gold':{bn:'গোল্ড',hi:'गोल्ड'},
  'Diamond':{bn:'ডায়মন্ড',hi:'डायमंड'},'Ultra':{bn:'আল্ট্রা',hi:'अल्ट्रा'},
  'Premium Ultra':{bn:'প্রিমিয়াম আল্ট্রা',hi:'प्रीमियम अल्ट्रा'},
  'Super Ultra':{bn:'সুপার আল্ট্রা',hi:'सुपर अल्ट्रा'}
 };
 return labels[tier]?.[language]||tier;
}
function referralTierKey(tier){return String(tier||'Starter Member').toLowerCase().replace(/[^a-z]+/g,'-').replace(/^-|-$/g,'')||'starter-member'}
const REFERRAL_BADGE_COLORS=['#a8b0bd','#74c8ff','#d58aff','#c0c8d4','#ffd36b','#8edbff','#a88cff','#f0a6dc','#ffcf66'];
const REFERRAL_BADGE_SHAPES=[
 '<path d="M24 8l3.8 9.1 9.8.8-7.5 6.4 2.3 9.5-8.4-5.1-8.4 5.1 2.3-9.5-7.5-6.4 9.8-.8z"/>',
 '<path d="M24 37S9 28 9 18a8 8 0 0 1 15-4 8 8 0 0 1 15 4c0 10-15 19-15 19z"/>',
 '<path d="M24 7l4.5 11.5L41 24l-12.5 5.5L24 41l-4.5-11.5L7 24l12.5-5.5z"/>',
 '<path d="M12 14h24v20H12z M16 10h16v4H16z M16 34h16v4H16z"/><path d="M18 20h12v8H18z" fill="#fff" fill-opacity=".45"/>',
 '<path d="M9 17l9 5 6-12 6 12 9-5-4 21H13z"/>',
 '<path d="M24 6l14 18-14 18L10 24z"/><path d="M24 6v36M10 24h28" fill="none" stroke="#fff" stroke-width="2"/>',
 '<path d="M27 5L13 26h10l-3 17 15-23H25z"/>',
 '<path d="M24 7l5 7 9 2-6 7 1 10-9-4-9 4 1-10-6-7 9-2z"/>',
 '<path d="M24 5l4 12 12 4-12 4-4 13-4-13-12-4 12-4z"/>'
];
function referralTierIcon(tier){
 const names=['Starter Member','Light Member','Superstar Member','Silver','Gold','Diamond','Ultra','Premium Ultra','Super Ultra'];
 const i=Math.max(0,names.indexOf(tier||'Starter Member')),c=REFERRAL_BADGE_COLORS[i],shape=REFERRAL_BADGE_SHAPES[i];
 return '<svg class="maya-tier-mini-icon" viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="9" fill="'+c+'" stroke="#fff" stroke-width="1"/><g transform="translate(2 2) scale(.333)" fill="#271b36" stroke="#fff" stroke-width="1.5" stroke-linejoin="round">'+shape+'</g></svg>';
}
function appendReferralIdentity(container,user,{official=false}={}) {
 if(!container||!user)return;
 if(official){const v=document.createElement('i');v.className='live-verified-badge';v.textContent='✓';v.setAttribute('aria-label','Verified official account');container.appendChild(v);return}
 if(user.admin_verified){const v=document.createElement('i');v.className='live-verified-badge referral-tick admin-blue-tick';v.textContent='✓';v.setAttribute('aria-label','Admin verified');container.appendChild(v);return}
 const referral=!!user.referral_verified,quiz=!!user.quiz_verified;
 if(referral||quiz){const v=document.createElement('i');v.className='live-verified-badge '+(referral&&quiz?'combined-tick':referral?'referral-tick':'quiz-tick');v.textContent='✓';v.setAttribute('aria-label',referral&&quiz?'Referral and Quiz verified':referral?'Referral verified':'Quiz verified');container.appendChild(v);return}
 const tier=String(user.membership_tier||'').trim();
 if(tier&&tier!=='Official'){const tag=document.createElement('span');tag.className='maya-member-badge-inline';tag.innerHTML=referralTierIcon(tier);tag.title=localizedReferralTier(tier);tag.setAttribute('aria-label',localizedReferralTier(tier)+' badge');container.appendChild(tag)}
}
function appendReferralAvatarBadge(avatar,user,{official=false}={}) {
 if(!avatar||!user||official||avatar.querySelector('.maya-referral-avatar-badge'))return;
 const tier=String(user.membership_tier||'').trim();
 if(!tier||tier==='Official')return;
 avatar.classList.add('maya-referral-avatar-wrap');
 const badge=document.createElement('span');
 badge.className='maya-referral-avatar-badge maya-tier-'+referralTierKey(tier);
 badge.innerHTML=referralTierIcon(tier);badge.title=localizedReferralTier(tier);
 badge.setAttribute('aria-label',localizedReferralTier(tier)+' badge');
 avatar.appendChild(badge);
}
window.mayaAppendReferralIdentity=appendReferralIdentity;
function liveText(tag,cls,value){const el=document.createElement(tag);if(cls)el.className=cls;el.textContent=value;return el}
const LIVE_COPY={
 bn:{close:'বন্ধ করুন',back:'ফিরে যান',all:'সব',friends:'বন্ধু',favorites:'প্রিয়',chat:'প্রোফাইল',send:'পাঠান',message:'মেসেজ লিখুন…',favorite:'প্রিয়তে যোগ করুন',unfavorite:'প্রিয় থেকে সরান',addFriend:'বন্ধু যোগ করুন',request:'ফ্রেন্ড রিকোয়েস্ট পাঠান',requestSent:'রিকোয়েস্ট পাঠানো হয়েছে',friend:'বন্ধু',viewFriends:'বন্ধুদের তালিকা দেখুন',cancel:'বাতিল',ok:'ওকে',deleteQuestion:'তুমি কি সত্যিই এই বন্ধুকে ডিলিট করতে চাও?',deleted:'বন্ধুত্ব ডিলিট হয়েছে',noFriends:'এখনও কোনো বন্ধু নেই',noFavorites:'কোনো প্রিয় ইউজার নেই',friendLoading:'বন্ধুদের তালিকা লোড হচ্ছে…',profile:'প্রোফাইল দেখুন',aboutEmpty:'এখনো About লেখা হয়নি',chatWith:'চ্যাট করুন',sent:'পাঠানো হয়েছে',received:'ফ্রেন্ড রিকোয়েস্ট এসেছে',waiting:'অপেক্ষায় আছে',accepted:'✓ তোমরা এখন বন্ধু',declined:'রিকোয়েস্ট গ্রহণ করা হয়নি',expired:'রিকোয়েস্টের সময় শেষ হয়েছে',seen:'দেখেছেন',delivered:'পৌঁছেছে',sentStatus:'পাঠানো হয়েছে',powered:'Trader Imran-এর সৌজন্যে'},
 hi:{close:'बंद करें',back:'वापस जाएँ',all:'सभी',friends:'दोस्त',favorites:'पसंदीदा',chat:'प्रोफ़ाइल',send:'भेजें',message:'संदेश लिखें…',favorite:'पसंदीदा में जोड़ें',unfavorite:'पसंदीदा से हटाएँ',addFriend:'दोस्त जोड़ें',request:'फ्रेंड रिक्वेस्ट भेजें',requestSent:'रिक्वेस्ट भेज दी गई',friend:'दोस्त',viewFriends:'दोस्तों की सूची देखें',cancel:'रद्द करें',ok:'ठीक है',deleteQuestion:'क्या आप सच में इस दोस्त को हटाना चाहते हैं?',deleted:'दोस्ती हटा दी गई',noFriends:'अभी कोई दोस्त नहीं है',noFavorites:'कोई पसंदीदा यूज़र नहीं है',friendLoading:'दोस्तों की सूची लोड हो रही है…',profile:'प्रोफ़ाइल देखें',aboutEmpty:'अभी About जानकारी नहीं है',chatWith:'चैट करें',sent:'भेज दिया गया',received:'फ्रेंड रिक्वेस्ट मिली',waiting:'इंतज़ार में है',accepted:'✓ अब आप दोस्त हैं',declined:'रिक्वेस्ट स्वीकार नहीं की गई',expired:'रिक्वेस्ट की समय-सीमा समाप्त',seen:'देख लिया',delivered:'पहुंचा दिया गया',sentStatus:'भेज दिया गया',powered:'Trader Imran की ओर से'},
 en:{close:'Close',back:'Back',all:'ALL',friends:'FRIEND',favorites:'FAVORITE',chat:'Chat',send:'Send',message:'Write a message…',favorite:'Add to favorites',unfavorite:'Remove from favorites',addFriend:'Add friend',request:'Send friend request',requestSent:'Friend request sent',friend:'Friend',viewFriends:'View friends',cancel:'Cancel',ok:'OK',deleteQuestion:'Do you really want to delete this friend?',deleted:'Friendship deleted',noFriends:'No friends yet',noFavorites:'No favorite users yet',friendLoading:'Loading friends…',profile:'View profile',aboutEmpty:'No About information yet',chatWith:'Chat',sent:'Sent',received:'Friend request received',waiting:'Pending',accepted:'✓ You are now friends',declined:'Friend request declined',expired:'Request expired',seen:'Seen',delivered:'Delivered',sentStatus:'Sent',powered:'Powered by Trader Imran'}
};
function liveL(key){return (LIVE_COPY[language]||LIVE_COPY.en)[key]||LIVE_COPY.en[key]||key}
function applyLiveLanguage(){
 const close=$('#liveUsersClose'),back=$('#liveBackToUsers'),tabs=document.querySelectorAll('[data-live-tab]'),input=$('#liveChatInput'),send=$('#liveChatSend'),fav=$('#liveChatFavorite'),add=$('#liveChatAddFriend'),profileClose=$('#liveUserProfileClose'),profileChat=$('#liveUserProfileOpenChat'),profileAbout=$('#liveUserProfileAbout'),powered=$('.live-chat-powered'),modal=$('#liveUsersModal');
 if(close){close.setAttribute('aria-label',liveL('close'));close.title=liveL('close')}
 if(back){back.setAttribute('aria-label',liveL('back'));back.title=liveL('back')}
 [liveL('all'),liveL('friends'),liveL('favorites')].forEach((v,i)=>{if(tabs[i])tabs[i].textContent=v});
 if(input)input.placeholder=liveL('message');
 if(send)send.setAttribute('aria-label',liveL('send'));
 if(fav)fav.setAttribute('aria-label',fav.classList.contains('active')?liveL('unfavorite'):liveL('favorite'));
 if(add)add.setAttribute('aria-label',liveL('addFriend'));
 if(profileClose)profileClose.setAttribute('aria-label',liveL('close'));
 if(profileChat)profileChat.textContent=liveL('chatWith');
 if(profileAbout&&/এখনো About|अभी About|No About/.test(profileAbout.textContent))profileAbout.textContent=liveL('aboutEmpty');
 if(powered)powered.firstChild.textContent=liveL('powered').replace('Trader Imran','');
 if(modal&&!modal.classList.contains('hidden')){if(window.liveCachedUsers&&!$('#liveChatPane').classList.contains('hidden')){const pane=$('#liveChatPane');pane.classList.add('hidden');renderLiveUsers(window.liveCachedUsers);pane.classList.remove('hidden')}else if(window.liveCachedUsers)renderLiveUsers(window.liveCachedUsers)}
}
let userStoryViewer=null,userStoryTimer=null,userStoryItems=[],userStoryIndex=0,userStoryOwner=null;
let userStoryDuration=10000,userStoryRemaining=10000,userStoryStartedAt=0,userStoryPaused=false,userStoryTapTimer=null,userStoryLastTap=0,userStoryPointerDownAt=0,userStoryDidHold=false,userStoryLikedCurrent=false;
function applyUserStoryLanguage(){if(!userStoryViewer)return;$('#userStoryDelete').setAttribute('aria-label',storyUiText('delete'));$('#userStoryDelete').title=storyUiText('delete');$('#userStoryClose').setAttribute('aria-label',storyUiText('close'));$('#userStoryLike').textContent=storyUiText('like');$('#userStoryComment').textContent=storyUiText('comment');$('#userStoryShare').textContent=storyUiText('share');const brand=$('#userStoryBrand');if(brand)brand.textContent=storyUiText('brand')}
function clearUserStoryPlayback(){clearTimeout(userStoryTimer);userStoryTimer=null;userStoryRemaining=userStoryDuration;userStoryStartedAt=0;userStoryPaused=false}
function startUserStoryPlayback(){
 if(!userStoryViewer||userStoryViewer.classList.contains('hidden')||userStoryPaused)return;
 clearTimeout(userStoryTimer);
 const bar=$('#userStoryProgress')?.children[userStoryIndex]?.firstElementChild;
 if(bar){bar.style.transition='none';bar.style.width=((userStoryDuration-userStoryRemaining)/userStoryDuration*100)+'%';void bar.offsetWidth;bar.style.transition='width '+userStoryRemaining+'ms linear';requestAnimationFrame(()=>{if(!userStoryPaused)bar.style.width='100%'})}
 userStoryStartedAt=Date.now();
 userStoryTimer=setTimeout(()=>{userStoryTimer=null;userStoryRemaining=0;nextUserStory()},userStoryRemaining);
}
function pauseUserStoryPlayback(){
 if(userStoryPaused||!userStoryTimer)return;
 userStoryRemaining=Math.max(0,userStoryRemaining-(Date.now()-userStoryStartedAt));
 clearTimeout(userStoryTimer);userStoryTimer=null;userStoryPaused=true;
 const bar=$('#userStoryProgress')?.children[userStoryIndex]?.firstElementChild;
 if(bar){bar.style.transition='none';bar.style.width=((userStoryDuration-userStoryRemaining)/userStoryDuration*100)+'%'}
}
function resumeUserStoryPlayback(){if(!userStoryPaused)return;userStoryPaused=false;if(userStoryRemaining<=0){nextUserStory();return}startUserStoryPlayback()}
function ensureUserStoryViewer(){if(userStoryViewer){applyUserStoryLanguage();return userStoryViewer;}const v=document.createElement('section');v.id='userStoryViewer';v.className='character-status-viewer user-story-viewer hidden';v.setAttribute('role','dialog');v.setAttribute('aria-modal','true');v.innerHTML='<div class="status-progress" id="userStoryProgress"></div><header class="status-viewer-head"><div id="userStoryAvatar" class="status-viewer-avatar"></div><div><b id="userStoryName"></b><small id="userStoryTime"></small></div><button type="button" id="userStoryDelete" aria-label="Delete my story" title="Delete my story">🗑</button><button type="button" id="userStoryClose" aria-label="Close">×</button></header><div class="status-artwork" id="userStoryArtwork"><span class="status-orbit status-orbit-one"></span><span class="status-orbit status-orbit-two"></span><div class="status-art-icon" id="userStoryIcon"></div><div class="status-caption" id="userStoryCaption"></div><small id="userStoryBrand"></small></div><div class="status-hint" id="userStoryHint"></div>';document.documentElement.appendChild(v);v.style.cssText='position:fixed!important;inset:0!important;z-index:2147483647!important;width:100vw!important;height:100dvh!important;min-height:100dvh!important;';const actions=document.createElement('div');actions.id='userStoryActions';actions.className='user-story-actions';actions.style.cssText='display:flex;flex-wrap:wrap;gap:8px;justify-content:center;padding:12px 14px;background:#1b1028;color:white';actions.innerHTML='<button id="userStoryLike" type="button" style="border:0;border-radius:20px;padding:9px 14px">♡ Like</button><button id="userStoryComment" type="button" style="border:0;border-radius:20px;padding:9px 14px">💬 Comment</button><button id="userStoryShare" type="button" style="border:0;border-radius:20px;padding:9px 14px">↗ Share</button><small id="userStoryLikeCount" style="width:100%;text-align:center"></small><div id="userStoryComments" style="width:100%;font-size:12px;line-height:1.6"></div>';v.appendChild(actions);$('#userStoryLike').onclick=toggleCurrentStoryLike;$('#userStoryComment').onclick=commentCurrentStory;$('#userStoryShare').onclick=shareCurrentStory;$('#userStoryClose').onclick=closeUserStories;$('#userStoryDelete').onclick=deleteCurrentUserStory;v.addEventListener('click',e=>{if(e.target===v)closeUserStories()});v.addEventListener('touchstart',e=>{if(e.changedTouches?.length)v.dataset.touchX=String(e.changedTouches[0].clientX)},{passive:true});v.addEventListener('touchend',e=>{if(!e.changedTouches?.length)return;const start=Number(v.dataset.touchX||0),delta=e.changedTouches[0].clientX-start;if(Math.abs(delta)>45){v.dataset.storySwiping='1';setTimeout(()=>{v.dataset.storySwiping='0'},350);if(delta<0)nextUserStory();else previousUserStory()}},{passive:true});
 const artwork=$('#userStoryArtwork');
 artwork.addEventListener('pointerdown',e=>{if(e.target.closest('button'))return;userStoryPointerDownAt=Date.now();userStoryDidHold=false;pauseUserStoryPlayback();try{artwork.setPointerCapture(e.pointerId)}catch(_){}});
 const releaseStoryPointer=e=>{if(!userStoryPointerDownAt)return;const held=Date.now()-userStoryPointerDownAt;userStoryDidHold=held>180;userStoryPointerDownAt=0;resumeUserStoryPlayback()};
 artwork.addEventListener('pointerup',releaseStoryPointer);artwork.addEventListener('pointercancel',releaseStoryPointer);artwork.addEventListener('lostpointercapture',releaseStoryPointer);
 artwork.addEventListener('click',e=>{if(v.dataset.storySwiping==='1'){v.dataset.storySwiping='0';return}if(userStoryDidHold){userStoryDidHold=false;return}const now=Date.now();if(now-userStoryLastTap<300){clearTimeout(userStoryTapTimer);userStoryTapTimer=null;userStoryLastTap=0;if(userStoryOwner?.id!==uid&&!userStoryLikedCurrent)toggleCurrentStoryLike();return}userStoryLastTap=now;userStoryTapTimer=setTimeout(()=>{userStoryTapTimer=null;userStoryLastTap=0;const r=artwork.getBoundingClientRect(),x=e.clientX-r.left;if(x<r.width*.35){if(userStoryIndex===0)closeUserStories();else previousUserStory()}else if(x>r.width*.65)nextUserStory();},280)});
 userStoryViewer=v;applyUserStoryLanguage();return v}
function renderUserStory(){if(!userStoryItems.length||!userStoryOwner)return;clearUserStoryPlayback();userStoryLikedCurrent=false;const item=userStoryItems[userStoryIndex],v=ensureUserStoryViewer(),palette=statusPalettes[(item.theme||0)%statusPalettes.length];v.classList.remove('hidden');$('#userStoryProgress').innerHTML=userStoryItems.map((_,i)=>'<span class="status-segment"><i style="width:'+(i<userStoryIndex?100:0)+'%"></i></span>').join('');const progress=$('#userStoryProgress').children[userStoryIndex]?.firstElementChild;if(progress){progress.style.transition='none';progress.style.width='0%'}const storyAvatar=$('#userStoryAvatar');setPublicProfileAvatar(storyAvatar,{...userStoryOwner,id:userStoryOwner.id,avatar_url:userStoryOwner.avatar_url||''},{official:userStoryOwner.id==='maya_official_love_everything'});appendReferralAvatarBadge(storyAvatar,userStoryOwner,{official:userStoryOwner.id==='maya_official_love_everything'});const storyName=$('#userStoryName');storyName.replaceChildren(document.createTextNode(userStoryOwner.name));appendReferralIdentity(storyName,userStoryOwner,{official:userStoryOwner.id==='maya_official_love_everything'});$('#userStoryTime').textContent=new Date(item.created*1000).toLocaleString(language==='bn'?'bn-IN':language==='hi'?'hi-IN':'en-IN');$('#userStoryIcon').textContent=item.icon||'💗';$('#userStoryCaption').textContent=item.content;$('#userStoryArtwork').style.setProperty('--status-a',palette[0]);$('#userStoryArtwork').style.setProperty('--status-b',palette[1]);$('#userStoryArtwork').style.setProperty('--status-c',palette[2]);$('#userStoryHint').textContent=(language==='bn'?'স্ট্যাটাস ':language==='hi'?'स्टेटस ':'Story ')+(userStoryIndex+1)+'/'+userStoryItems.length;$('#userStoryDelete').classList.toggle('hidden',userStoryOwner.id!==uid);renderUserStoryActions(item);startUserStoryPlayback()}
async function openUserStories(userId,name,loadedData=null){try{const data=loadedData||await api('/api/live/status/'+encodeURIComponent(userId));const statuses=Array.isArray(data.statuses)?data.statuses:[];if(!statuses.length)return false;userStoryOwner={id:userId,name:data.user?.name||name||friendFallback(),...(data.user||{})};userStoryItems=statuses;userStoryIndex=0;renderUserStory();return true}catch(e){toast(e.message);return false}}
window.openUserStories=openUserStories;
async function openLiveUserDestination(user){if(!user?.id)return;if(user.has_status){$('#liveUserProfileModal')?.classList.add('hidden');await openUserStories(user.id,user.name,user.status_data||null);return}openLiveUserProfile(user)}
window.openLiveUserDestination=openLiveUserDestination

async function renderUserStoryActions(item){
 const actions=$('#userStoryActions');if(!actions)return;
 const own=userStoryOwner?.id===uid;actions.classList.toggle('hidden',own);if(own)return;
 $('#userStoryLike').disabled=$('#userStoryComment').disabled=$('#userStoryShare').disabled=false;
 $('#userStoryLike').textContent=storyUiText('like');$('#userStoryLike').style.background='white';$('#userStoryLikeCount').textContent='';$('#userStoryComments').textContent='';
 try{const data=await api('/api/live/status/item/'+item.id+'/interactions');if(!userStoryItems[userStoryIndex]||userStoryItems[userStoryIndex].id!==item.id)return;
 userStoryLikedCurrent=!!data.liked;$('#userStoryLike').textContent=data.liked?storyUiText('liked'):storyUiText('like');$('#userStoryLike').style.background=data.liked?'#ffd3e8':'white';$('#userStoryLikeCount').textContent='♥ '+data.like_count;
 const comments=$('#userStoryComments');comments.replaceChildren();(data.comments||[]).slice(-3).forEach((c,i)=>{if(i)comments.appendChild(document.createTextNode('  •  '));const line=liveText('span','','');const name=liveText('b','',c.name+': ');appendReferralIdentity(name,c);line.append(name,document.createTextNode(c.content));comments.appendChild(line)});
 }catch(e){console.warn('Story interactions unavailable',e)}
}
async function toggleCurrentStoryLike(){
 const item=userStoryItems[userStoryIndex];if(!item||userStoryOwner?.id===uid)return;const b=$('#userStoryLike');b.disabled=true;
 try{const data=await api('/api/live/status/'+item.id+'/like',{method:'POST'});userStoryLikedCurrent=!!data.liked;b.textContent=data.liked?storyUiText('liked'):storyUiText('like');b.style.background=data.liked?'#ffd3e8':'white';$('#userStoryLikeCount').textContent='♥ '+data.like_count}
 catch(e){toast(e.message)}finally{b.disabled=false}
}
async function commentCurrentStory(){
 const item=userStoryItems[userStoryIndex];if(!item||userStoryOwner?.id===uid)return;
 const text=prompt(language==='bn'?'স্টোরিতে কমেন্ট লিখুন':language==='hi'?'स्टोरी पर कमेंट लिखें':'Write a comment on this story');if(!text||!text.trim())return;
 try{const data=await api('/api/live/status/'+item.id+'/comment',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({content:text.trim()})});const line=liveText('div','','');const name=liveText('b','',data.comment.name+': ');appendReferralIdentity(name,data.comment);line.append(name,document.createTextNode(data.comment.content));$('#userStoryComments').appendChild(line);toast(language==='bn'?'কমেন্ট পাঠানো হয়েছে':language==='hi'?'कमेंट भेज दिया गया':'Comment sent')}
 catch(e){toast(e.message)}
}
async function shareCurrentStory(){
 const item=userStoryItems[userStoryIndex];if(!item)return;const text=userStoryOwner.name+' — '+item.content+'\nMAYABANDHAN';
 try{if(navigator.share)await navigator.share({title:'MAYABANDHAN Story',text});else{await navigator.clipboard.writeText(text);toast(language==='bn'?'স্টোরি কপি হয়েছে':language==='hi'?'स्टोरी कॉपी हो गई':'Story copied')}}
 catch(e){if(e.name!=='AbortError')toast(language==='bn'?'শেয়ার করা যায়নি':language==='hi'?'शेयर नहीं हो पाया':'Could not share')}
}
function nextUserStory(){if(userStoryIndex+1<userStoryItems.length){userStoryIndex++;renderUserStory()}else closeUserStories()}
function previousUserStory(){if(userStoryIndex>0){userStoryIndex--;renderUserStory()}}
async function deleteCurrentUserStory(){if(userStoryOwner?.id!==uid||!userStoryItems[userStoryIndex])return;const item=userStoryItems[userStoryIndex];if(!confirm(language==='bn'?'এই স্ট্যাটাসটি মুছে ফেলবে?':language==='hi'?'क्या यह स्टेटस हटाना है?':'Delete this story?'))return;try{await api('/api/live/status/item/'+item.id,{method:'DELETE'});userStoryItems.splice(userStoryIndex,1);if(!userStoryItems.length)closeUserStories();else{userStoryIndex=Math.min(userStoryIndex,userStoryItems.length-1);renderUserStory()}await refreshMyStories();refreshLiveUsers()}catch(e){toast(e.message)}}
function closeUserStories(){clearUserStoryPlayback();clearTimeout(userStoryTapTimer);userStoryTapTimer=null;userStoryLastTap=0;if(userStoryViewer)userStoryViewer.classList.add('hidden');userStoryItems=[];userStoryOwner=null;userStoryIndex=0}
function liveAvatarFor(id,selected){if(id==='maya_official_love_everything')return '/static/maya-logo.webp';if(selected&&USER_AVATARS.includes(selected))return selected;const saved=window.mayaUserAvatarMap?.[String(id)];if(saved&&USER_AVATARS.includes(saved))return saved;let hash=0;for(const ch of String(id))hash=(hash*31+ch.charCodeAt(0))>>>0;return USER_AVATARS[hash%USER_AVATARS.length]||'👤'}
function setPublicProfileAvatar(node,user,{official=false}={}){if(!node)return;node.replaceChildren();node.classList.add('maya-public-avatar-host');const addImage=(src,alt)=>{const img=document.createElement('img');img.className='maya-public-avatar-image';img.src=src;img.alt=alt;img.loading='lazy';img.decoding='async';img.onerror=()=>{img.remove();if(!official)node.appendChild(document.createTextNode(liveAvatarFor(user?.id||'',user?.avatar)))};node.appendChild(img)};if(official){addImage('/static/maya-logo.webp','MAYABANDHAN');return}const fallback=liveAvatarFor(user?.id||'',user?.avatar);if(user?.avatar_url)addImage(user.avatar_url,user?.name||'Profile');else node.appendChild(document.createTextNode(fallback))}
async function refreshLiveUsers(){
 const box=$('#liveUsersList');if(!box||$('#liveUsersModal').classList.contains('hidden')||!$('#liveChatPane').classList.contains('hidden')||liveUsersFetchBusy)return;
 liveUsersFetchBusy=true;
 try{await refreshMayaUserAvatars();const data=await api('/api/live/users?language='+encodeURIComponent(language));if(!$('#liveUsersModal').classList.contains('hidden')&&$('#liveChatPane').classList.contains('hidden')){window.liveCachedUsers=data.users;window.liveCurrentUser=data.me||null;renderLiveUsers(data.users)}}
 catch(e){if($('#liveChatPane').classList.contains('hidden'))box.replaceChildren(liveText('p','live-empty',liveUiText('loadError')))}
 finally{liveUsersFetchBusy=false}
}
function openPublicFriendList(user){
 let modal=document.getElementById('publicFriendListModal');
 if(!modal){
  modal=document.createElement('div');modal.id='publicFriendListModal';modal.className='public-friend-modal hidden';
  const card=document.createElement('section');card.className='public-friend-card';
  const close=document.createElement('button');close.type='button';close.className='public-friend-close';close.textContent='×';close.setAttribute('aria-label','Close');
  const title=document.createElement('h3');title.className='public-friend-title';
  const list=document.createElement('div');list.className='public-friend-list';
  close.onclick=()=>modal.classList.add('hidden');modal.addEventListener('click',e=>{if(e.target===modal)modal.classList.add('hidden')});
  card.append(close,title,list);modal.appendChild(card);document.body.appendChild(modal);
 }
 const title=modal.querySelector('.public-friend-title'),list=modal.querySelector('.public-friend-list');
 title.textContent=user.name;list.replaceChildren(liveText('p','public-friend-loading',language==='bn'?'বন্ধুদের তালিকা লোড হচ্ছে…':language==='hi'?'दोस्तों की सूची लोड हो रही है…':'Loading friends…'));
 modal.classList.remove('hidden');
 api('/api/friends/list/'+encodeURIComponent(user.id)).then(data=>{
  title.textContent=data.user.name;list.replaceChildren();
  if(!data.friends.length){list.appendChild(liveText('p','public-friend-empty',liveL('noFriends')));return}
  data.friends.forEach(friend=>{
   const row=liveText('div','public-friend-row',''),avatar=liveText('span','public-friend-avatar','');
   if(friend.id==='maya_official_love_everything'){const img=document.createElement('img');img.src=liveAvatarFor(friend.id);img.alt='MAYABANDHAN';avatar.appendChild(img)}else{const img=document.createElement('img');img.src='/api/public/profile/'+encodeURIComponent(friend.id)+'/avatar?fresh='+Date.now();img.alt='';img.onerror=()=>{img.remove();avatar.textContent=liveAvatarFor(friend.id)};avatar.appendChild(img)}
   appendReferralAvatarBadge(avatar,friend,{official:friend.id==='maya_official_love_everything'});const friendName=liveText('b','public-friend-name',friend.name);appendReferralIdentity(friendName,friend,{official:friend.id==='maya_official_love_everything'});row.append(avatar,friendName);
   if(data.can_manage){
    const remove=liveText('button','public-friend-remove',liveL('cancel'));remove.type='button';remove.title=language==='bn'?'বন্ধুত্ব বাতিল করুন':language==='hi'?'दोस्ती रद्द करें':'Cancel friendship';remove.setAttribute('aria-label',remove.title);
    remove.onclick=async()=>{const ok=window.confirm(language==='bn'?'এই বন্ধুত্বটি বাতিল করতে চান? OK করলে দুজনের Friend List থেকেই চলে যাবে।':language==='hi'?'क्या आप इस दोस्ती को हटाना चाहते हैं? OK करने पर दोनों की Friend List से हट जाएगा।':'Remove this friendship? It will disappear from both Friend Lists.');if(!ok)return;remove.disabled=true;try{await api('/api/friends/'+encodeURIComponent(friend.id),{method:'DELETE'});row.remove();const friendCached=(window.liveCachedUsers||[]).find(x=>x.id===friend.id);if(friendCached){friendCached.is_friend=false;friendCached.friend_ids=(friendCached.friend_ids||[]).filter(id=>id!==user.id);friendCached.friend_count=friendCached.friend_ids.length}if(window.liveCurrentUser?.id===user.id){window.liveCurrentUser.friend_ids=(window.liveCurrentUser.friend_ids||[]).filter(id=>id!==friend.id);window.liveCurrentUser.friend_count=window.liveCurrentUser.friend_ids.length}await refreshLiveUsers();if(!list.children.length)list.appendChild(liveText('p','public-friend-empty',liveL('noFriends')));}catch(e){remove.disabled=false;toast(e.message)}};
    row.appendChild(remove);
   }
   list.appendChild(row);
  });
 }).catch(e=>{list.replaceChildren(liveText('p','public-friend-empty',e.message))});
}
function makeFriendCluster(user){
 const button=liveText('button','live-friend-cluster','');button.type='button';button.title=liveL('viewFriends');button.setAttribute('aria-label',button.title);
 const ids=Array.isArray(user.friend_ids)?user.friend_ids:[],count=ids.length,cols=Math.ceil(Math.sqrt(count||1)),rows=Math.ceil((count||1)/cols),size=Math.max(4,Math.min(28,Math.floor(30/Math.max(cols,rows))-1));
 ids.forEach((id,index)=>{const bubble=liveText('span','live-friend-cluster-avatar','');const col=index%cols,row=Math.floor(index/cols);bubble.style.left=(col*30/cols+(30/cols-size)/2)+'px';bubble.style.top=(row*30/rows+(30/rows-size)/2)+'px';bubble.style.width=size+'px';bubble.style.height=size+'px';bubble.style.zIndex=String(10-index);if(id==='maya_official_love_everything'){const img=document.createElement('img');img.src=liveAvatarFor(id);img.alt='';bubble.appendChild(img)}else{const img=document.createElement('img');img.src='/api/public/profile/'+encodeURIComponent(id)+'/avatar';img.alt='';img.loading='lazy';img.onerror=()=>{img.remove();bubble.textContent=liveAvatarFor(id)};bubble.appendChild(img)}appendReferralAvatarBadge(bubble,(user.friend_badges||{})[id]||{}, {official:id==='maya_official_love_everything'});button.appendChild(bubble)});
 button.onclick=e=>{e.stopPropagation();openPublicFriendList(user)};return button;
}
function openFriendCancelDialog(friend){
 let modal=$('#friendCancelDialog');
 const returnToFriends=()=>{
  modal?.classList.add('hidden');
  window.liveDirectoryTab='friend';
  $('#liveChatPane')?.classList.add('hidden');
  $('#liveUsersList')?.classList.remove('hidden');
  document.querySelector('.live-directory-tabs')?.classList.remove('hidden');
  $('#liveUserProfileModal')?.classList.add('hidden');
  document.querySelectorAll('[data-live-tab]').forEach(b=>b.classList.toggle('active',b.dataset.liveTab==='friend'));
  renderLiveUsers(window.liveCachedUsers||[]);
 };
 if(!modal){
  modal=document.createElement('div');modal.id='friendCancelDialog';modal.className='public-friend-modal friend-cancel-modal hidden';
  const card=document.createElement('section');card.className='public-friend-card friend-cancel-card';
  const title=liveText('h3','public-friend-title',''),message=liveText('p','public-friend-empty',''),buttons=liveText('div','friend-cancel-actions','');
  const ok=liveText('button','friend-cancel-ok','OK'),cancel=liveText('button','friend-cancel-back','Cancel');
  ok.type='button';cancel.type='button';buttons.append(ok,cancel);card.append(title,message,buttons);modal.appendChild(card);
  modal.addEventListener('click',e=>{if(e.target===modal)returnToFriends()});
  document.documentElement.appendChild(modal);
 }
 const title=modal.querySelector('.public-friend-title'),message=modal.querySelector('.public-friend-empty'),ok=modal.querySelector('.friend-cancel-ok'),cancel=modal.querySelector('.friend-cancel-back');
 title.textContent=friend.name;message.textContent=liveL('deleteQuestion');ok.textContent=liveL('ok');cancel.textContent=liveL('cancel');
 ok.disabled=false;cancel.disabled=false;
 cancel.onclick=returnToFriends;
 ok.onclick=async()=>{
  ok.disabled=true;cancel.disabled=true;
  try{
   await api('/api/friends/'+encodeURIComponent(friend.id),{method:'DELETE'});
   const cached=(window.liveCachedUsers||[]).find(x=>x.id===friend.id);
   if(cached){cached.is_friend=false;cached.friend_ids=(cached.friend_ids||[]).filter(id=>id!==window.liveCurrentUser?.id);cached.friend_count=cached.friend_ids.length}
   if(window.liveCurrentUser){window.liveCurrentUser.friend_ids=(window.liveCurrentUser.friend_ids||[]).filter(id=>id!==friend.id);window.liveCurrentUser.friend_count=window.liveCurrentUser.friend_ids.length}
   await refreshLiveUsers();returnToFriends();toast(liveL('deleted'));
  }catch(e){ok.disabled=false;cancel.disabled=false;toast(e.message)}
 };
 modal.classList.remove('hidden');
}

/* MAYABANDHAN Live calling: browser-to-browser WebRTC only; no paid relay or recording. */
let mayaLiveCall=null, mayaIncomingCallTimer=null;
const mayaCallText=(bn,hi,en)=>language==='bn'?bn:language==='hi'?hi:en;
let mayaCallAudioContext=null,mayaCallRingTimer=null,mayaCallRingNodes=[];
function mayaCallRingtoneStart(){if(mayaCallRingTimer)return;try{const AudioCtx=window.AudioContext||window.webkitAudioContext;if(!AudioCtx)return;mayaCallAudioContext=mayaCallAudioContext||new AudioCtx();mayaCallAudioContext.resume().catch(()=>{});const ringOnce=()=>{if(!mayaCallAudioContext||mayaCallAudioContext.state==='closed')return;const ctx=mayaCallAudioContext,now=ctx.currentTime,gain=ctx.createGain();gain.gain.setValueAtTime(.0001,now);gain.gain.exponentialRampToValueAtTime(.10,now+.04);gain.gain.setValueAtTime(.10,now+.72);gain.gain.exponentialRampToValueAtTime(.0001,now+.92);gain.connect(ctx.destination);[440,480].forEach(freq=>{const osc=ctx.createOscillator();osc.type='sine';osc.frequency.value=freq;osc.connect(gain);osc.start(now);osc.stop(now+.94);mayaCallRingNodes.push(osc)})};ringOnce();mayaCallRingTimer=setInterval(ringOnce,3000)}catch(e){mayaCallRingTimer=null}}
function mayaCallRingtoneStop(){if(mayaCallRingTimer){clearInterval(mayaCallRingTimer);mayaCallRingTimer=null}mayaCallRingNodes.forEach(node=>{try{node.stop()}catch(e){}});mayaCallRingNodes=[]}
let mayaCallIceServersPromise=null,mayaCallTurnAvailable=false;
function mayaCallLoadIceServers(){
 if(!mayaCallIceServersPromise)mayaCallIceServersPromise=api('/api/live/calls/ice-servers').then(data=>{
  mayaCallTurnAvailable=!!data.turnAvailable;
  return Array.isArray(data.iceServers)&&data.iceServers.length?data.iceServers:[{urls:'stun:stun.l.google.com:19302'},{urls:'stun:stun.cloudflare.com:3478'}];
 }).catch(()=>{mayaCallTurnAvailable=false;return [{urls:'stun:stun.l.google.com:19302'},{urls:'stun:stun.cloudflare.com:3478'}]});
 return mayaCallIceServersPromise;
}
function mayaCallOpenSignalSocket(){
 const call=mayaLiveCall;if(!call||call.signalSocket||!window.WebSocket)return;
 const scheme=location.protocol==='https:'?'wss:':'ws:';
 try{
  const ws=new WebSocket(scheme+'//'+location.host+'/ws/live/calls?call_id='+encodeURIComponent(call.id));call.signalSocket=ws;
  ws.onopen=()=>{if(mayaLiveCall!==call)return;call.signalSocketReady=true;clearTimeout(call.pollTimer);mayaCallPoll();call.signalPingTimer=setInterval(()=>{if(ws.readyState===WebSocket.OPEN)try{ws.send('ping')}catch(e){}},20000)};
  ws.onmessage=e=>{if(mayaLiveCall!==call)return;let data={};try{data=JSON.parse(e.data)}catch(err){return}if(data.type==='ping'){try{ws.send('ping')}catch(err){}return}if(data.type==='event'){clearTimeout(call.pollTimer);mayaCallPoll()}};
  ws.onclose=()=>{if(mayaLiveCall!==call)return;call.signalSocketReady=false;clearInterval(call.signalPingTimer);clearTimeout(call.pollTimer);mayaCallPoll()};
  ws.onerror=()=>{call.signalSocketReady=false};
 }catch(e){call.signalSocketReady=false}
}
function mayaCallMarkMediaPlaying(peerId){
 const call=mayaLiveCall;if(!call)return;
 call.mediaReadyPeers=call.mediaReadyPeers||new Set();call.mediaReadyPeers.add(peerId);
 const state=call.participantStates?.get(peerId)||{};call.participantStates?.set(peerId,{...state,status:'connected'});
 call.connected=true;clearTimeout(call.ringTimeoutTimer);mayaCallRingtoneStop();mayaCallUpdateUI();
}
function mayaCallRequestIceRestart(peerId){
 const call=mayaLiveCall;if(!call)return;
 if(call.initiator){mayaCallRestartPeerIce(peerId).catch(e=>console.warn('ICE restart:',e))}
 else mayaCallSend('ice-restart-request',peerId,{}).catch(()=>{});
}
async function mayaCallRestartPeerIce(peerId){
 const call=mayaLiveCall,pc=call?.peers?.get(peerId);if(!call||!pc||call.iceRestartPending?.has(peerId))return;
 call.iceRestartPending=call.iceRestartPending||new Set();call.iceRestartPending.add(peerId);
 try{
  if(pc.signalingState!=='stable'){await new Promise(resolve=>setTimeout(resolve,350));if(pc.signalingState!=='stable')return}
  pc.restartIce();const offer=await pc.createOffer({iceRestart:true});await pc.setLocalDescription(offer);
  await mayaCallSend('offer',peerId,{description:pc.localDescription.toJSON(),ice_restart:true});
 }finally{setTimeout(()=>call.iceRestartPending?.delete(peerId),2500)}
}
function mayaCallEnsureUI(){
 const panel=document.querySelector('#liveUsersModal .live-users-panel');if(!panel)return null;
 let box=$('#mayaLiveCallPanel');
 if(!box){
  box=document.createElement('section');box.id='mayaLiveCallPanel';box.className='maya-live-call-panel hidden';
  box.innerHTML='<header class="maya-live-call-head"><div class="maya-live-call-person"><div class="maya-live-call-avatar"></div><div><b class="maya-live-call-name"></b><small class="maya-live-call-state"></small></div></div><button type="button" class="maya-live-call-min" aria-label="Collapse call panel" title="Collapse call panel">×</button></header><div class="maya-live-call-media"><video class="maya-live-call-remote" autoplay playsinline></video><audio class="maya-live-call-remote-audio" autoplay playsinline></audio><div class="maya-live-call-video-placeholder"><div class="maya-live-call-placeholder-avatar"></div><b class="maya-live-call-placeholder-name"></b></div><video class="maya-live-call-local" autoplay muted playsinline></video><div class="maya-live-call-audio">☎</div></div><div class="maya-live-call-status"><span class="maya-call-spinner"></span><span class="maya-call-loading-text">Preparing call…</span></div><div class="maya-live-call-participants"></div><div class="maya-live-call-controls"><button type="button" class="maya-live-call-add">＋ Add Person</button><button type="button" class="maya-live-call-end">End</button></div>';
  panel.appendChild(box);
  const mini=document.createElement('button');mini.id='mayaLiveCallMini';mini.type='button';mini.className='maya-live-call-mini hidden';mini.textContent='☎ '+mayaCallText('কল চলছে','कॉल जारी है','Call active');panel.appendChild(mini);
  box.querySelector('.maya-live-call-min').onclick=()=>{box.classList.add('hidden');$('#liveUsersModal')?.classList.remove('maya-live-call-expanded');mini.classList.remove('hidden');$('#liveUsersList')?.classList.remove('hidden');document.querySelector('.live-directory-tabs')?.classList.remove('hidden')};
  mini.onclick=()=>{mini.classList.add('hidden');box.classList.remove('hidden');$('#liveUsersModal')?.classList.add('maya-live-call-expanded');$('#liveUsersList')?.classList.add('hidden');document.querySelector('.live-directory-tabs')?.classList.add('hidden')};
  box.querySelector('.maya-live-call-add').onclick=()=>{box.classList.add('hidden');$('#liveUsersModal')?.classList.remove('maya-live-call-expanded');mini.classList.remove('hidden');$('#liveUsersList')?.classList.remove('hidden');document.querySelector('.live-directory-tabs')?.classList.remove('hidden');toast(mayaCallText('অন্য ইউজারের পাশে কল বাটন চাপুন','दूसरे यूज़र के पास कॉल बटन दबाएँ','Tap a call button beside another user to invite them'))};
  box.querySelector('.maya-live-call-add').textContent='＋ '+mayaCallText('আরও যোগ করুন','व्यक्ति जोड़ें','Add Person');
  box.querySelector('.maya-live-call-end').textContent=mayaCallText('কল শেষ','कॉल समाप्त करें','End call');
  box.querySelector('.maya-live-call-end').onclick=()=>mayaLiveCallEnd(true);
 }
 return box;
}
function mayaCallUpdateUI(){
 if(mayaLiveCall?.participants)mayaLiveCall.participants.add(mayaLiveCall.user?.id);
 if(uid&&!window.mayaCallSelfProfileLoaded&&!window.mayaCallSelfProfileLoading){window.mayaCallSelfProfileLoading=true;api('/api/profile/'+encodeURIComponent(uid)).then(profile=>{window.liveCurrentUser={...(window.liveCurrentUser||{}),...profile,id:uid};if(profile.avatar){window.mayaUserAvatarMap=window.mayaUserAvatarMap||{};window.mayaUserAvatarMap[uid]=profile.avatar}window.mayaCallSelfProfileLoaded=true;mayaCallUpdateUI()}).catch(()=>{}).finally(()=>{window.mayaCallSelfProfileLoading=false})}
 const box=mayaCallEnsureUI();if(!box||!mayaLiveCall)return;
 if(mayaLiveCall.user?.id&&!window.liveCachedUsers?.some(u=>u.id===mayaLiveCall.user.id)){api('/api/live/users').then(r=>{window.liveCachedUsers=r.users||[];mayaCallUpdateUI()}).catch(()=>{})}
 const cachedUser=(window.liveCachedUsers||[]).find(u=>u.id===mayaLiveCall.user?.id);if(cachedUser)mayaLiveCall.user={...mayaLiveCall.user,...cachedUser};
 const user=mayaLiveCall.user||{},avatar=box.querySelector('.maya-live-call-avatar');
 avatar.replaceChildren();setPublicProfileAvatar(avatar,user,{official:false});appendReferralAvatarBadge(avatar,user);
 const name=box.querySelector('.maya-live-call-name');name.replaceChildren(document.createTextNode(user.name||'Live call'));appendReferralIdentity(name,user);
 const isRinging=!mayaLiveCall.connected&&[...(mayaLiveCall.participantStates?.values()||[])].some(s=>s.status==='ringing');const callState=box.querySelector('.maya-live-call-state');callState.textContent=mayaLiveCall.connected?mayaCallText('সংযুক্ত','कनेक्टेड','Connected'):isRinging?mayaCallText('রিং হচ্ছে…','रिंग हो रही है…','Ringing…'):mayaCallText('কল হচ্ছে…','कॉल हो रही है…','Calling…');callState.classList.toggle('is-ringing',isRinging);
 const activeCount=[...(mayaLiveCall.participantStates?.values()||[])].filter(x=>['ringing','accepted','connected'].includes(x.status)).length||mayaLiveCall.participants?.size||1;box.querySelector('.maya-live-call-status').textContent=(mayaLiveCall.connected?mayaCallText('কল সংযুক্ত','कॉल जुड़ गई','Call connected'):isRinging?mayaCallText('রিং হচ্ছে — উত্তর অপেক্ষা করছে','रिंग हो रही है — जवाब का इंतज़ार','Ringing — waiting for answer'):mayaCallText('অন্য ইউজারের উত্তর অপেক্ষা করছে','दूसरे यूज़र के जवाब का इंतज़ार','Waiting for the other user'))+' · '+activeCount+' '+mayaCallText('জন','लोग','participants');
 box.querySelector('.maya-live-call-audio').hidden=mayaLiveCall.kind==='video';
 const placeholder=box.querySelector('.maya-live-call-video-placeholder');placeholder.hidden=mayaLiveCall.kind!=='video'||!!box.querySelector('.maya-live-call-remote').srcObject;const placeholderAvatar=box.querySelector('.maya-live-call-placeholder-avatar');placeholderAvatar.replaceChildren();setPublicProfileAvatar(placeholderAvatar,user,{official:false});appendReferralAvatarBadge(placeholderAvatar,user);box.querySelector('.maya-live-call-placeholder-name').textContent=user.name||'Live call';
 const loading=box.querySelector('.maya-call-loading-text');if(loading)loading.textContent=mayaLiveCall.connected?mayaCallText('সংযুক্ত হয়েছে','कनेक्ट हो गया','Connected'):mayaLiveCall.stream?mayaCallText('অন্য ইউজারের উত্তর অপেক্ষা করছে','दूसरे यूज़र के जवाब का इंतज़ार','Waiting for answer'):mayaCallText('কল প্রস্তুত হচ্ছে…','कॉल तैयार हो रही है…','Preparing call…');
 const local=box.querySelector('.maya-live-call-local');local.muted=true;local.playsInline=true;local.srcObject=mayaLiveCall.stream||null;if(mayaLiveCall.kind==='video'&&mayaLiveCall.stream?.getVideoTracks().length){local.play().catch(()=>{});}
 const people=box.querySelector('.maya-live-call-participants');people.replaceChildren();
 const ids=[...(mayaLiveCall.participants||new Set())];ids.forEach(id=>{const person=(id===uid?window.liveCurrentUser:null)||(window.liveCachedUsers||[]).find(u=>u.id===id)||({id,name:id===uid?(displayName||'You'):(id===mayaLiveCall.user?.id?mayaLiveCall.user.name:'Participant')});const chip=liveText('div','maya-live-call-participant','');const pic=liveText('span','maya-live-call-participant-avatar','');setPublicProfileAvatar(pic,person);appendReferralAvatarBadge(pic,person);const nm=liveText('span','maya-live-call-participant-name',person.name||'Participant');appendReferralIdentity(nm,person);const state=mayaLiveCall.participantStates?.get(id)||{status:id===uid?'connected':'ringing'};const statusText={offline:mayaCallText('অফলাইন','ऑफ़लाइन','Offline'),ringing:mayaCallText('রিং হচ্ছে','रिंग हो रही है','Ringing'),accepted:mayaCallText('গ্রহণ করেছে','स्वीकार किया','Accepted'),connected:mayaCallText('সংযুক্ত','जुड़ा हुआ','Connected'),declined:mayaCallText('প্রত্যাখ্যান করেছে','अस्वीकार किया','Declined'),left:mayaCallText('কল ছেড়েছে','कॉल छोड़ दी','Left')};const meta=liveText('small','maya-live-call-participant-status',statusText[state.status]||statusText.ringing);if(state.invitedBy){const inviter=(window.liveCachedUsers||[]).find(u=>u.id===state.invitedBy)||{name:state.invitedBy===uid?(displayName||'You'):'Participant'};meta.textContent+=' · '+mayaCallText('আমন্ত্রণ: ','आमंत्रित: ','Invited by ')+(inviter.name||'Participant')}chip.append(pic,nm,meta);people.appendChild(chip)});
 box.querySelector('.maya-live-call-media').classList.toggle('audio-only',mayaLiveCall.kind==='audio');
}
async function mayaCallSend(kind,to,payload={}){
 if(!mayaLiveCall)throw new Error('No active call');
 if(kind==='invite'){mayaLiveCall.outgoingInvites?.add(to);mayaLiveCall.participants?.add(to);mayaLiveCall.participantStates?.set(to,{status:'ringing',invitedBy:uid});mayaCallUpdateUI();for(const peerId of mayaLiveCall.peers?.keys()||[]){if(peerId!==to)api('/api/live/calls/events',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({call_id:mayaLiveCall.id,receiver_id:peerId,kind:'participant',payload:{user_id:to}})}).catch(()=>{})}}
 return api('/api/live/calls/events',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({call_id:mayaLiveCall.id,receiver_id:to,kind,payload})});
}
async function mayaCallMakePeer(peerId){
 if(!mayaLiveCall||mayaLiveCall.peers.has(peerId))return mayaLiveCall?.peers.get(peerId);
 const call=mayaLiveCall,iceServers=await (mayaCallIceServersPromise||mayaCallLoadIceServers());
 if(mayaLiveCall!==call)throw new Error('Call ended');
 const pc=new RTCPeerConnection({iceServers,iceCandidatePoolSize:8,bundlePolicy:'max-bundle',rtcpMuxPolicy:'require'});
 call.peers.set(peerId,pc);
 (call.stream?.getTracks()||[]).forEach(track=>{track.enabled=true;pc.addTrack(track,call.stream)});
 pc.ontrack=e=>{
  if(mayaLiveCall!==call)return;
  const remoteStream=e.streams[0]||new MediaStream([e.track]),box=mayaCallEnsureUI();
  if(box){
   const remoteVideo=box.querySelector('.maya-live-call-remote'),remoteAudio=box.querySelector('.maya-live-call-remote-audio');
   const audioTracks=remoteStream.getAudioTracks(),videoTracks=remoteStream.getVideoTracks();
   remoteAudio.autoplay=true;remoteAudio.playsInline=true;remoteAudio.muted=false;remoteAudio.volume=1;
   if(audioTracks.length){
    audioTracks.forEach(track=>{track.enabled=true;track.onunmute=()=>remoteAudio.play().catch(()=>{})});
    remoteAudio.srcObject=new MediaStream(audioTracks);
    remoteAudio.onplaying=()=>mayaCallMarkMediaPlaying(peerId);
    const playRemoteAudio=()=>remoteAudio.play().catch(()=>{box.addEventListener('pointerdown',()=>remoteAudio.play().catch(()=>{}),{once:true})});
    playRemoteAudio();
   }
   if(videoTracks.length){
    remoteVideo.srcObject=new MediaStream(videoTracks);remoteVideo.autoplay=true;remoteVideo.playsInline=true;remoteVideo.muted=true;
    remoteVideo.onplaying=()=>{if(!audioTracks.length)mayaCallMarkMediaPlaying(peerId)};
    remoteVideo.play().catch(()=>{});
    const placeholder=box.querySelector('.maya-live-call-video-placeholder');if(placeholder)placeholder.hidden=true;
   }
  }
  mayaCallUpdateUI();
 };
 pc.onicecandidate=e=>{if(e.candidate)mayaCallSend('ice',peerId,{candidate:e.candidate.toJSON()}).catch(()=>{})};
 pc.onconnectionstatechange=()=>{
  if(mayaLiveCall!==call)return;
  if(pc.connectionState==='connected'){call.transportConnected=true;clearTimeout(call.ringTimeoutTimer);mayaCallRingtoneStop()}
  else if(pc.connectionState==='failed'||pc.connectionState==='disconnected'){call.connected=false;mayaCallUpdateUI();if(pc.connectionState==='failed')mayaCallRequestIceRestart(peerId)}
  mayaCallUpdateUI();
 };
 pc.oniceconnectionstatechange=()=>{
  if(mayaLiveCall!==call)return;
  if(pc.iceConnectionState==='failed'){call.connected=false;mayaCallUpdateUI();mayaCallRequestIceRestart(peerId)}
  else if(pc.iceConnectionState==='disconnected'){
   call.connected=false;mayaCallUpdateUI();
   clearTimeout(pc._mayaDisconnectTimer);
   pc._mayaDisconnectTimer=setTimeout(()=>{if(mayaLiveCall===call&&pc.iceConnectionState==='disconnected')mayaCallRequestIceRestart(peerId)},2200);
  }else if(pc.iceConnectionState==='connected'||pc.iceConnectionState==='completed')clearTimeout(pc._mayaDisconnectTimer);
 };
 return pc;
}
async function mayaCallPoll(){
 const call=mayaLiveCall;if(!call)return;
 if(call.polling){call.pollAgain=true;return}
 call.polling=true;
 try{
  const data=await api('/api/live/calls/events?call_id='+encodeURIComponent(call.id)+'&after='+call.after);
  for(const ev of data.events||[]){
   if(mayaLiveCall!==call)return;
   call.after=Math.max(call.after,Number(ev.id)||0);
   if(ev.kind==='accept'&&call.outgoingInvites?.has(ev.from)){
    call.outgoingInvites.delete(ev.from);clearTimeout(call.ringTimeoutTimer);mayaCallRingtoneStop();
    if(!call.stream&&call.mediaPromise){call.stream=await call.mediaPromise;mayaCallUpdateUI()}
    call.participants.add(ev.from);call.participantStates.set(ev.from,{status:'accepted',invitedBy:uid});
    const pc=await mayaCallMakePeer(ev.from);const offer=await pc.createOffer();await pc.setLocalDescription(offer);
    await mayaCallSend('offer',ev.from,{description:pc.localDescription.toJSON()});
   }else if(ev.kind==='participant'){
    const newId=ev.payload?.user_id;
    if(newId&&newId!==uid&&!call.peers.has(newId)){
     call.participants.add(newId);call.participantStates.set(newId,{status:'ringing',invitedBy:ev.from});
     const pc=await mayaCallMakePeer(newId);const offer=await pc.createOffer();await pc.setLocalDescription(offer);
     await mayaCallSend('offer',newId,{description:pc.localDescription.toJSON(),invited_by:ev.from});mayaCallUpdateUI();
    }
   }else if(ev.kind==='offer'){
    if(!call.stream&&call.mediaPromise){call.stream=await call.mediaPromise;mayaCallUpdateUI()}
    if(mayaLiveCall!==call) return;
    call.participants.add(ev.from);call.participantStates.set(ev.from,{status:'accepted',invitedBy:ev.payload?.invited_by||ev.from});
    const pc=await mayaCallMakePeer(ev.from);
    if(pc.signalingState!=='stable'&&ev.payload?.ice_restart){try{await pc.setLocalDescription({type:'rollback'})}catch(err){}}
    await pc.setRemoteDescription(ev.payload.description);
    const queued=call.pendingIce?.get(ev.from)||[];
    for(const candidate of queued){try{await pc.addIceCandidate(candidate)}catch(err){}}
    call.pendingIce?.delete(ev.from);
    const answer=await pc.createAnswer();await pc.setLocalDescription(answer);
    await mayaCallSend('answer',ev.from,{description:pc.localDescription.toJSON()});
   }else if(ev.kind==='answer'){
    const pc=call.peers.get(ev.from);
    if(pc){await pc.setRemoteDescription(ev.payload.description);const queued=call.pendingIce?.get(ev.from)||[];for(const candidate of queued){try{await pc.addIceCandidate(candidate)}catch(err){}}call.pendingIce?.delete(ev.from)}
   }else if(ev.kind==='ice-restart-request'&&call.initiator){
    await mayaCallRestartPeerIce(ev.from);
   }else if(ev.kind==='ice'){
    if(ev.payload.candidate){
     const pc=call.peers.get(ev.from);
     if(pc?.remoteDescription){try{await pc.addIceCandidate(ev.payload.candidate)}catch(err){}}
     else{call.pendingIce=call.pendingIce||new Map();const queue=call.pendingIce.get(ev.from)||[];queue.push(ev.payload.candidate);call.pendingIce.set(ev.from,queue)}
    }
   }else if(ev.kind==='decline'){
    call.outgoingInvites?.delete(ev.from);if(!call.outgoingInvites.size)mayaCallRingtoneStop();
    call.participantStates?.set(ev.from,{status:'declined',invitedBy:uid});
    if(ev.payload?.reason==='subscription_required')toast(mayaCallText('অন্য সদস্যের কল করতে Subscription দরকার','दूसरे सदस्य को कॉल लेने के लिए सब्सक्रिप्शन चाहिए','The other member needs an active subscription to accept calls'));
    api('/api/live/calls/log?receiver_id='+encodeURIComponent(ev.from)+'&kind='+encodeURIComponent(call.kind)+'&duration=0&call_id='+encodeURIComponent(call.id)+'&outcome=declined&started_at='+Math.floor(call.started/1000),{method:'POST'}).catch(()=>{});
    mayaCallUpdateUI();
    if(call.peers.size===0&&call.outgoingInvites.size===0){await mayaLiveCallEnd(false);toast(mayaCallText('কল কেটে দেওয়া হয়েছে','कॉल अस्वीकार कर दी गई','Call was declined'));return}
   }else if(ev.kind==='leave'){
    call.peers.get(ev.from)?.close();call.peers.delete(ev.from);call.participantStates?.set(ev.from,{status:'left'});mayaCallUpdateUI();
    if(call.peers.size===0){await mayaLiveCallEnd(false);return}
   }else if(ev.kind==='end'){
    call.connected=false;await mayaLiveCallEnd(false);toast(mayaCallText('কল শেষ হয়েছে','कॉल समाप्त हो गई','Call ended'));return;
   }
  }
 }catch(e){console.warn('Live call signaling:',e)}
 finally{
  if(mayaLiveCall===call){
   call.polling=false;
   if(call.pollAgain){call.pollAgain=false;call.pollTimer=setTimeout(mayaCallPoll,0)}
   else call.pollTimer=setTimeout(mayaCallPoll,call.signalSocketReady?1500:250);
  }
 }
}
async function mayaStartLiveCall(user,kind){
 if(!user||user.is_official){toast(mayaCallText('এই অ্যাকাউন্টে কল করা যাবে না','इस अकाउंट पर कॉल नहीं कर सकते','This account cannot receive calls'));return}
 // Keep call controls visible for every eligible user, but route free users to the
 // subscription screen before creating call UI, requesting camera/microphone, or signaling.
 if(typeof window.mayaRequireActiveSubscription==='function'){
  const subscribed=await window.mayaRequireActiveSubscription();
  if(!subscribed)return;
 }
 if(mayaLiveCall){
  try{const result=await mayaCallSend('invite',user.id,{kind:mayaLiveCall.kind,inviter_name:displayName,inviter_id:uid});toast(result?.delivered===false?mayaCallText('ইউজার অফলাইনে আছে','यूज़र ऑफ़लाइन है','User is offline'):mayaCallText('কলের আমন্ত্রণ পাঠানো হয়েছে','कॉल आमंत्रण भेजा गया','Call invitation sent'))}catch(e){toast(e.message)}return;
 }
 if(!navigator.mediaDevices?.getUserMedia||!window.RTCPeerConnection){toast(mayaCallText('এই ব্রাউজারে কল সমর্থিত নয়','इस ब्राउज़र में कॉल समर्थित नहीं है','Calling is not supported in this browser'));return}
 try{
  mayaLiveCall={id:crypto.randomUUID().replace(/-/g,''),kind,user,stream:null,peers:new Map(),outgoingInvites:new Set(),participants:new Set([uid,user.id]),participantStates:new Map([[uid,{status:'connected'}],[user.id,{status:'ringing',invitedBy:uid}]]),after:0,pendingIce:new Map(),initiator:true,started:Date.now(),connected:false,mediaPromise:null,ringTimeoutTimer:null};
  const box=mayaCallEnsureUI();if(!box)throw new Error('Live call panel unavailable');
  $('#liveUsersModal')?.classList.remove('hidden');$('#liveUsersModal')?.classList.add('maya-live-call-expanded');box.classList.remove('hidden');$('#mayaLiveCallMini')?.classList.add('hidden');$('#liveUsersList')?.classList.add('hidden');document.querySelector('.live-directory-tabs')?.classList.add('hidden');mayaCallUpdateUI();
  // Fetch ICE credentials before signaling so TURN readiness can be surfaced clearly.
  mayaCallIceServersPromise=mayaCallLoadIceServers();
  await mayaCallIceServersPromise;
  if(!mayaCallTurnAvailable)toast(mayaCallText('TURN relay সেট করা নেই—কিছু মোবাইল নেটওয়ার্কে কল সংযোগ নাও হতে পারে','TURN relay सेट नहीं है—कुछ मोबाइल नेटवर्क पर कॉल कनेक्ट नहीं हो सकती','TURN relay is not configured; calls may fail on some mobile networks'));
  const inviteResult=await mayaCallSend('invite',user.id,{kind,caller_name:displayName,caller_id:uid});
  if(inviteResult?.delivered===false){mayaCallRingtoneStop();mayaLiveCall.participantStates.set(user.id,{status:'offline',invitedBy:uid});mayaLiveCall.outgoingInvites.delete(user.id);api('/api/live/calls/log?receiver_id='+encodeURIComponent(user.id)+'&kind='+encodeURIComponent(kind)+'&duration=0&call_id='+encodeURIComponent(mayaLiveCall.id)+'&outcome=missed&started_at='+Math.floor(mayaLiveCall.started/1000),{method:'POST'}).catch(()=>{});mayaCallUpdateUI();toast(mayaCallText('ইউজার অফলাইনে—কলটি মিসড হিসেবে চ্যাটে থাকবে','यूज़र ऑफ़लाइन है—मिस्ड कॉल चैट में दिखेगी','User is offline — a missed-call entry will appear in chat'));}
  else{
   mayaCallRingtoneStart();
   const callIdForMedia=mayaLiveCall.id;
   mayaLiveCall.mediaPromise=navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true},video:kind==='video'?{width:{ideal:720,max:1280},height:{ideal:720,max:720},frameRate:{ideal:24,max:30}}:false});
   mayaCallOpenSignalSocket();mayaCallPoll();
   mayaLiveCall.mediaPromise.then(stream=>{if(mayaLiveCall?.id===callIdForMedia){mayaLiveCall.stream=stream;mayaCallUpdateUI()}else stream.getTracks().forEach(t=>t.stop())}).catch(e=>{if(mayaLiveCall?.id===callIdForMedia){toast(e.message||mayaCallText('মাইক্রোফোন/ক্যামেরা চালু করা যায়নি','माइक/कैमरा चालू नहीं हो सका','Could not start microphone/camera'));mayaLiveCallEnd(true)}});
   mayaLiveCall.ringTimeoutTimer=setTimeout(async()=>{if(!mayaLiveCall||mayaLiveCall.connected)return;const call=mayaLiveCall;const targets=[...new Set([...call.outgoingInvites,...[...(call.participantStates||new Map()).entries()].filter(([id,state])=>id!==uid&&['ringing','accepted'].includes(state.status)).map(([id])=>id)])];for(const peerId of targets){api('/api/live/calls/log?receiver_id='+encodeURIComponent(peerId)+'&kind='+encodeURIComponent(call.kind)+'&duration=0&call_id='+encodeURIComponent(call.id)+'&outcome=missed&started_at='+Math.floor(call.started/1000),{method:'POST'}).catch(()=>{})}call.participantStates?.forEach((state,id)=>{if(id!==uid&&['ringing','accepted'].includes(state.status))call.participantStates.set(id,{...state,status:'offline'})});mayaCallRingtoneStop();mayaCallUpdateUI();toast(mayaCallText('এক মিনিটেও কল রিসিভ হয়নি—কল কেটে গেছে','एक मिनट में कॉल रिसीव नहीं हुई—कॉल कट गई','No answer after one minute — call ended'));await mayaLiveCallEnd(true)},60000);
  }
 }catch(e){mayaCallRingtoneStop();if(mayaLiveCall)await mayaLiveCallEnd(true);toast(e.message||mayaCallText('কল শুরু করা যায়নি','कॉल शुरू नहीं हो सकी','Could not start call'))}
}
async function mayaLiveCallEnd(sendEvent){
 const call=mayaLiveCall;if(!call)return;
 mayaLiveCall=null;clearTimeout(call.pollTimer);clearTimeout(call.ringTimeoutTimer);clearInterval(call.signalPingTimer);try{call.signalSocket?.close()}catch(e){}mayaCallRingtoneStop();
 if(sendEvent){const eventKind=call.participants?.size>2?'leave':'end';const recipients=new Set([...(call.peers?.keys()||[]),call.user?.id].filter(Boolean));for(const id of recipients)api('/api/live/calls/events',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({call_id:call.id,receiver_id:id,kind:eventKind,payload:{}})}).catch(()=>{})}
 call.peers.forEach(pc=>pc.close());call.stream?.getTracks().forEach(t=>t.stop());
 const seconds=Math.max(0,Math.floor((Date.now()-call.started)/1000));
 if(call.connected){const connectedPeers=[...(call.participantStates?.entries()||[])].filter(([id,state])=>id!==uid&&state.status==='connected').map(([id])=>id);const logKind=connectedPeers.length>1?'group':call.kind;for(const peerId of connectedPeers.filter(id=>String(uid)<String(id)))api('/api/live/calls/log?receiver_id='+encodeURIComponent(peerId)+'&kind='+encodeURIComponent(logKind)+'&duration='+seconds+'&call_id='+encodeURIComponent(call.id)+'&started_at='+Math.floor(call.started/1000),{method:'POST'}).catch(()=>{})}
 const box=$('#mayaLiveCallPanel');box?.classList.add('hidden');$('#mayaLiveCallMini')?.classList.add('hidden');$('#liveUsersModal')?.classList.remove('maya-live-call-expanded');
 if(mayaCallReturnToOrigin){mayaCallReturnToOrigin=false;$('#liveUsersModal')?.classList.add('hidden');return}
 $('#liveUsersList')?.classList.remove('hidden');document.querySelector('.live-directory-tabs')?.classList.remove('hidden');
}
function mayaShowIncomingCallPrompt(caller,kind){
 return new Promise(resolve=>{
  document.getElementById('mayaIncomingCallPrompt')?.remove();
  const overlay=document.createElement('div');overlay.id='mayaIncomingCallPrompt';overlay.className='maya-incoming-call-overlay';overlay.setAttribute('role','alertdialog');overlay.setAttribute('aria-modal','true');
  const card=document.createElement('section');card.className='maya-incoming-call-card';
  const icon=document.createElement('div');icon.className='maya-incoming-call-icon';icon.textContent=kind==='video'?'📹':'☎';
  const title=document.createElement('h2');title.textContent=mayaCallText('ইনকামিং কল','आने वाली कॉल','Incoming call');
  const name=document.createElement('b');name.className='maya-incoming-call-name';name.textContent=caller?.name||'User';
  const detail=document.createElement('p');detail.textContent=kind==='video'?mayaCallText('ভিডিও কল করছেন','वीडियो कॉल कर रहे हैं','is calling you by video'):mayaCallText('অডিও কল করছেন','ऑडियो कॉल कर रहे हैं','is calling you');
  const actions=document.createElement('div');actions.className='maya-incoming-call-actions';
  const decline=document.createElement('button');decline.type='button';decline.className='maya-incoming-call-decline';decline.textContent=mayaCallText('কেটে দিন','अस्वीकार करें','Decline');
  const accept=document.createElement('button');accept.type='button';accept.className='maya-incoming-call-accept';accept.textContent=mayaCallText('রিসিভ করুন','स्वीकार करें','Answer');
  let settled=false;const finish=value=>{if(settled)return;settled=true;overlay.remove();resolve(value)};
  decline.onclick=()=>{mayaCallRingtoneStop();finish(false)};
  accept.onclick=()=>{try{mayaCallAudioContext?.resume?.().catch(()=>{});navigator.vibrate?.(0)}catch(e){}mayaCallRingtoneStop();finish(true)};
  actions.append(decline,accept);card.append(icon,title,name,detail,actions);overlay.appendChild(card);
  overlay.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();decline.click()}});
  document.documentElement.appendChild(overlay);overlay.style.cssText='position:fixed!important;inset:0!important;width:100vw!important;height:100dvh!important;min-height:100vh!important;z-index:2147483647!important;display:flex!important;align-items:center!important;justify-content:center!important;overflow-y:auto!important;overscroll-behavior:contain!important;';accept.focus();
  try{navigator.vibrate?.([250,120,250,120,500])}catch(e){}
 });
}
async function mayaPollIncomingCalls(){
 if(mayaIncomingCallTimer)clearTimeout(mayaIncomingCallTimer);
 if(!uid||(document.hidden&&!mayaLiveCall)){mayaIncomingCallTimer=setTimeout(mayaPollIncomingCalls,6000);return}
 try{
  const data=await api('/api/live/calls/incoming');
  for(const invite of data.invites||[]){
   if(invite.from===uid||window.mayaSeenCallInvites?.has(invite.id))continue;
   window.mayaSeenCallInvites=window.mayaSeenCallInvites||new Set();window.mayaSeenCallInvites.add(invite.id);
   const caller=(window.liveCachedUsers||[]).find(u=>u.id===invite.from)||{id:invite.from,name:invite.payload?.caller_name||'User'};
   // Incoming users need their own active plan before accepting media/signaling.
   if(typeof window.mayaRequireActiveSubscription==='function'){
    const eligible=await window.mayaRequireActiveSubscription();
    if(!eligible){
     mayaCallRingtoneStop();
     api('/api/live/calls/events',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({call_id:invite.call_id,receiver_id:invite.from,kind:'decline',payload:{reason:'subscription_required'}})}).catch(()=>{});
     continue;
    }
   }
   mayaCallRingtoneStart();
   const yes=await mayaShowIncomingCallPrompt(caller,invite.payload?.kind==='video'?'video':'audio');
   if(!yes){mayaCallRingtoneStop();api('/api/live/calls/events',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({call_id:invite.call_id,receiver_id:invite.from,kind:'decline',payload:{}})}).catch(()=>{});continue}
   try{
    mayaCallRingtoneStop();const kind=invite.payload?.kind==='video'?'video':'audio';
    $('#liveUsersModal')?.classList.remove('hidden');startLivePolling();
    mayaLiveCall={id:invite.call_id,kind,user:caller,stream:null,mediaPromise:null,peers:new Map(),outgoingInvites:new Set(),participants:new Set([uid,invite.from]),participantStates:new Map([[uid,{status:'connected'}],[invite.from,{status:'accepted',invitedBy:invite.from}]]),after:0,pendingIce:new Map(),initiator:false,started:Date.now(),connected:false,ringTimeoutTimer:null};
    const callIdForMedia=mayaLiveCall.id;
    mayaCallIceServersPromise=mayaCallLoadIceServers();
    mayaLiveCall.mediaPromise=navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true},video:kind==='video'?{width:{ideal:720,max:1280},height:{ideal:720,max:720},frameRate:{ideal:24,max:30}}:false});
    mayaLiveCall.mediaPromise.then(stream=>{if(mayaLiveCall?.id===callIdForMedia){mayaLiveCall.stream=stream;mayaCallUpdateUI()}else stream.getTracks().forEach(t=>t.stop())}).catch(e=>{if(mayaLiveCall?.id===callIdForMedia){mayaCallSend('decline',invite.from,{reason:'media_unavailable'}).catch(()=>{});toast(e.message||mayaCallText('মাইক্রোফোন/ক্যামেরা চালু করা যায়নি','माइक/कैमरा चालू नहीं हो सका','Could not start microphone/camera'));mayaLiveCallEnd(false)}});
    const box=mayaCallEnsureUI();$('#liveUsersModal')?.classList.add('maya-live-call-expanded');box?.classList.remove('hidden');$('#mayaLiveCallMini')?.classList.add('hidden');$('#liveUsersList')?.classList.add('hidden');document.querySelector('.live-directory-tabs')?.classList.add('hidden');mayaCallUpdateUI();
    mayaCallOpenSignalSocket();await mayaCallSend('accept',invite.from,{});mayaCallPoll();break;
   }catch(e){mayaCallRingtoneStop();api('/api/live/calls/events',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({call_id:invite.call_id,receiver_id:invite.from,kind:'decline',payload:{reason:'media_unavailable'}})}).catch(()=>{});if(mayaLiveCall?.id===invite.call_id)await mayaLiveCallEnd(false);toast(e.message)}
  }
 }catch(e){}
 mayaIncomingCallTimer=setTimeout(mayaPollIncomingCalls,document.hidden?6000:1000);
}
// User-to-user calls are disabled; incoming-call polling is stopped.

function renderLiveUsers(users){
 const box=$('#liveUsersList');if(!box)return;box.replaceChildren();
 const mine=window.liveCurrentUser;const selected=window.liveDirectoryTab||'all';
 const middleName=value=>{const s=String(value||'Member');return s.length>14?s.slice(0,7)+'…'+s.slice(-5):s};
 const search=String($('#liveDirectorySearch')?.value||'').trim().toLocaleLowerCase();
 const visible=search?users.filter(u=>{const name=String(u.name||'').normalize('NFKC').toLocaleLowerCase();const uid=String(u.public_uid||'').replace(/\D/g,'');const q=search.replace(/\D/g,'');return name.includes(search)||(q.length>0&&uid.includes(q));}):selected==='friend'?users.filter(u=>u.is_friend&&!u.is_official):selected==='favorite'?users.filter(u=>u.is_favorite&&!u.is_official):users.filter(u=>!u.is_friend||u.is_official);
 if(!visible.length){const emptyText=selected==='friend'?(liveL('noFriends')):selected==='favorite'?(liveL('noFavorites')):liveUiText('empty');box.appendChild(liveText('p','live-empty',emptyText));return}
 visible.forEach(user=>{
  const row=document.createElement('div');row.className='live-user-row'+(user.is_official?' live-user-official':'');
  const avatar=liveText('span','live-user-avatar'+(user.has_status?' has-character-status':''),'');
  setPublicProfileAvatar(avatar,user,{official:!!user.is_official});
  appendReferralAvatarBadge(avatar,user,{official:!!user.is_official});avatar.title=liveUiText('profile');avatar.style.cursor='pointer';avatar.addEventListener('click',e=>{e.stopPropagation();openLiveUserDestination(user)})
  const details=liveText('button','live-user-details','');details.type='button';
  const nameLine=liveText('span','live-user-name-line','');const visibleName=liveText('b','',middleName(user.name));visibleName.title=String(user.name||'');nameLine.appendChild(visibleName);appendReferralIdentity(nameLine,user,{official:!!user.is_official});nameLine.style.cursor='pointer';nameLine.title=liveL('profile');nameLine.addEventListener('click',e=>{e.preventDefault();e.stopPropagation();openLiveUserProfile(user)});details.appendChild(nameLine);
  details.appendChild(liveText('small',user.is_official?'is-online':user.online?'is-online':'',user.is_official?liveUiText('official'):user.online?liveUiText('online'):liveUiText('offline')));
  // Story presence is shown by the avatar ring; omit the redundant “Story available” label.
  if(user.is_friend)details.appendChild(liveText('small','live-friend-label',liveL('friend')));
  
  details.onclick=e=>{e.stopPropagation();if(selected==='friend'&&user.is_friend)openFriendCancelDialog(user);else openLiveUserProfile(user)};
  const actions=liveText('span','live-user-actions','');
  if(!user.is_official){
  }
  if(!user.is_official&&user.is_friend){const group=liveText('button','live-friend-hug','🫂');group.type='button';group.title=liveL('viewFriends');group.setAttribute('aria-label',group.title);group.onclick=e=>{e.stopPropagation();openFriendCancelDialog(user)};actions.append(group);}else if(selected==='all'&&!user.is_official&&!user.is_friend){
   const add=liveText('button','live-user-add-friend','');add.type='button';add.title=language==='bn'?'ফ্রেন্ড রিকোয়েস্ট পাঠান':language==='hi'?'फ्रेंड रिक्वेस्ट भेजें':'Send friend request';add.setAttribute('aria-label',language==='bn'?'ফ্রেন্ড যোগ করুন':language==='hi'?'दोस्त जोड़ें':'Add friend');
   add.innerHTML=user.is_request_pending?'<span aria-hidden="true">✓</span>':'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 11a4 4 0 1 0-4-4 4 4 0 0 0 4 4ZM5 20a6 6 0 0 1 12 0M19 8v6m-3-3h6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>';
   add.classList.toggle('request-pending',!!user.is_request_pending);if(user.is_request_pending)add.title=language==='bn'?'রিকোয়েস্ট পাঠানো হয়েছে':language==='hi'?'अनुरोध भेजा गया':'Request sent';
   add.onclick=async e=>{e.stopPropagation();if(user.is_request_pending)return;const value=user.public_uid||'';if(!value){toast(language==='bn'?'UID পাওয়া যায়নি':language==='hi'?'UID नहीं मिला':'UID not found');return}add.disabled=true;try{const r=await api('/api/friends/request',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({receiver_uid:value})});if(r.status==='pending'){user.is_request_pending=true;add.disabled=false;add.innerHTML='<span aria-hidden="true">✓</span>';add.classList.add('request-pending');add.title=language==='bn'?'রিকোয়েস্ট পাঠানো হয়েছে':language==='hi'?'अनुरोध भेजा गया':'Request sent'}else if(r.status==='accepted'){user.is_friend=true;refreshLiveUsers()}toast(r.status==='accepted'?(language==='bn'?'তোমরা এখন বন্ধু':language==='hi'?'अब आप दोस्त हैं':'You are now friends'):(language==='bn'?'ফ্রেন্ড রিকোয়েস্ট পাঠানো হয়েছে':language==='hi'?'फ्रेंड रिक्वेस्ट भेजा गया':'Friend request sent'))}catch(err){add.disabled=false;toast(err.message)}};
   actions.append(add);
  }
  row.append(avatar,details,actions,liveText('span','live-user-arrow','›'));row.addEventListener('click',()=>{if(selected==='friend'&&user.is_friend)openFriendCancelDialog(user);else openLiveUserProfile(user)});box.appendChild(row);
 });
}
function openLiveUserActions(user){
 let overlay=$('#liveUserActionChooser');if(!overlay){overlay=document.createElement('div');overlay.id='liveUserActionChooser';overlay.className='live-user-action-chooser hidden';overlay.innerHTML='<div class="live-user-action-card"><button type="button" class="live-user-action-close" aria-label="Close">×</button><h3></h3><button type="button" class="live-user-action-profile"></button><button type="button" class="live-user-action-status"></button></div>';document.body.appendChild(overlay);overlay.addEventListener('click',e=>{if(e.target===overlay||e.target.closest('.live-user-action-close'))overlay.classList.add('hidden')})}
 const card=overlay.querySelector('.live-user-action-card'),title=card.querySelector('h3'),profile=card.querySelector('.live-user-action-profile'),status=card.querySelector('.live-user-action-status');title.textContent=user.name;profile.textContent=language==='bn'?'প্রোফাইল দেখুন':language==='hi'?'प्रोफ़ाइल देखें':'View Profile';profile.onclick=()=>{overlay.classList.add('hidden');openLiveUserProfile(user)};status.classList.toggle('hidden',!user.has_status);status.textContent=language==='bn'?'DP স্ট্যাটাস দেখুন':language==='hi'?'DP स्टेटस देखें':'View DP Status';status.onclick=()=>{overlay.classList.add('hidden');openUserStories(user.id,user.name)};overlay.classList.remove('hidden');
}
let liveProfileRequestToken=0;
function openLiveUserProfile(user){
 const requestToken=++liveProfileRequestToken;
 const modalNode=$('#liveUserProfileModal');
 if(modalNode){
  // Portal as a direct child of <html>, above the separately portalled Live dialog.
  if(modalNode.parentElement!==document.documentElement)document.documentElement.appendChild(modalNode);
  modalNode.style.removeProperty('display');
  modalNode.style.removeProperty('position');
  modalNode.style.removeProperty('inset');
  modalNode.style.removeProperty('z-index');
  modalNode.style.removeProperty('width');
  modalNode.style.removeProperty('height');
  modalNode.style.removeProperty('min-height');
  modalNode.style.removeProperty('place-items');
 }
 if(!modalNode)return;
 $('#liveUserProfileName').textContent=language==='bn'?'লোড হচ্ছে…':language==='hi'?'लोड हो रहा है…':'Loading profile…';
 $('#liveUserProfileUid').textContent='—';
 $('#liveUserProfileAbout').textContent=language==='bn'?'প্রোফাইল লোড হচ্ছে…':language==='hi'?'प्रोफ़ाइल लोड हो रही है…':'Loading profile…';
 modalNode.classList.remove('hidden');
 api('/api/live/profile/'+encodeURIComponent(user.id)).then(data=>{
  if(requestToken!==liveProfileRequestToken||modalNode.classList.contains('hidden'))return;
  const modal=$('#liveUserProfileModal'),card=modal.querySelector('.live-user-profile-card');let avatar=card.querySelector('.live-profile-avatar');if(!avatar){avatar=document.createElement('div');avatar.className='live-profile-avatar';card.insertBefore(avatar,card.querySelector('h3'))}setPublicProfileAvatar(avatar,{...data.user,id:user.id,avatar_url:data.user.avatar_url||user.avatar_url},{official:!!user.is_official});
  $('#liveUserProfileName').replaceChildren(document.createTextNode(data.user.name));appendReferralIdentity($('#liveUserProfileName'),data.user,{official:!!user.is_official});$('#liveUserProfileName').setAttribute('aria-label',language==='bn'?'প্রোফাইল: '+data.user.name:language==='hi'?'प्रोफ़ाइल: '+data.user.name:'Profile: '+data.user.name);const aboutTitle=language==='bn'?'পরিচয়':language==='hi'?'परिचय':'About';const uidTitle=language==='bn'?'ইউআইডি: ':language==='hi'?'यूआईडी: ':'UID: ';card.querySelector('.live-profile-about b').textContent=aboutTitle;const uidNode=$('#liveUserProfileUid')?.closest('.uid');if(uidNode&&uidNode.firstChild)uidNode.firstChild.textContent=uidTitle;appendReferralAvatarBadge(avatar,data.user,{official:!!user.is_official});let publicMeta=card.querySelector('.live-profile-public-meta');if(!publicMeta){publicMeta=document.createElement('div');publicMeta.className='live-profile-public-meta';$('#liveUserProfileName').insertAdjacentElement('afterend',publicMeta)}publicMeta.replaceChildren();if(!user.is_official){const isVerified=!!(data.user.referral_verified||data.user.quiz_verified);const tier=String(data.user.membership_tier||'Starter Member');if(data.user.referral_rank)publicMeta.appendChild(liveText('span','live-profile-rank-line',(language==='bn'?'রেফারেল র‍্যাঙ্ক #':language==='hi'?'रेफरल रैंक #':'Referral rank #')+data.user.referral_rank));if(data.user.quiz_rank)publicMeta.appendChild(liveText('span','live-profile-rank-line quiz-current-rank',(language==='bn'?'কুইজ র‍্যাঙ্ক #':language==='hi'?'क्विज़ रैंक #':'Quiz rank #')+data.user.quiz_rank));if(data.user.friend_count!=null)publicMeta.appendChild(liveText('span','live-profile-friends-line',(language==='bn'?'বন্ধু ':language==='hi'?'मित्र ':'Friends ')+data.user.friend_count))}$('#liveUserProfileUid').textContent=data.user.public_uid||'—';const uidField=$('#liveUserProfileUid')?.closest('.uid');if(uidField)uidField.hidden=!!user.is_official;
  const about=$('#liveUserProfileAbout');if(about){about.textContent=data.user.about||(words[language]?.noAbout|| (language==='bn'?'এখনো About লেখা হয়নি':language==='hi'?'अभी About जानकारी नहीं है':'No About information yet.'));}
  let quizBadgeBox=card.querySelector('.quiz-profile-badges');if(user.is_official){quizBadgeBox?.remove();quizBadgeBox=null}else{if(!quizBadgeBox){quizBadgeBox=document.createElement('section');quizBadgeBox.className='quiz-profile-badges';quizBadgeBox.innerHTML='<div class="quiz-profile-badges-head"><b>Badges</b></div><div class="quiz-profile-badges-grid"></div>';$('#liveUserProfileAbout').closest('.live-profile-about').insertAdjacentElement('afterend',quizBadgeBox)}renderQuizBadgeGallery(quizBadgeBox,data.user.quiz_badges||[])}
  const updateLiveProfileSeason=profile=>{if(user.is_official)return;if(quizBadgeBox)renderQuizBadgeGallery(quizBadgeBox,profile?.quiz_badges||[]);let rankLine=publicMeta.querySelector('.quiz-current-rank');if(!rankLine){rankLine=liveText('span','live-profile-rank-line quiz-current-rank','');publicMeta.appendChild(rankLine)}rankLine.textContent=profile?.quiz_rank?(language==='bn'?'কুইজ র‍্যাঙ্ক #':language==='hi'?'क्विज़ रैंक #':'Quiz rank #')+profile.quiz_rank:'';};updateLiveProfileSeason(data.user);
  clearInterval(window.mayaQuizBadgeRefreshTimer);window.mayaQuizBadgeRefreshTimer=setInterval(()=>{if(modal.classList.contains('hidden')){clearInterval(window.mayaQuizBadgeRefreshTimer);return}api('/api/live/profile/'+encodeURIComponent(user.id)).then(latest=>updateLiveProfileSeason(latest.user)).catch(()=>{})},30000);
  const statuses=Array.isArray(data.statuses)?data.statuses:[];
  let statusButton=$('#liveUserProfileViewStatus');
  if(!statusButton){statusButton=document.createElement('button');statusButton.id='liveUserProfileViewStatus';statusButton.type='button';statusButton.textContent=language==='bn'?'স্ট্যাটাস দেখুন':language==='hi'?'स्टेटस देखें':'View Status';$('#liveUserProfileAbout').closest('.live-profile-about').insertAdjacentElement('afterend',statusButton)}
  statusButton.hidden=!statuses.length;statusButton.onclick=()=>{if(statuses.length){modal.classList.add('hidden');openUserStories(user.id,data.user.name||user.name,data)}};
  avatar.classList.toggle('has-character-status',statuses.length>0);avatar.style.cursor=statuses.length?'pointer':'default';avatar.onclick=()=>{if(statuses.length){modal.classList.add('hidden');openUserStories(user.id,data.user.name||user.name,data)}};
  modal.onclick=e=>{if(e.target===modal){liveProfileRequestToken++;modal.classList.add('hidden')}};
 }).catch(e=>{if(requestToken===liveProfileRequestToken&&!modalNode.classList.contains('hidden'))toast(e.message)});
}
window.openLiveUserProfile=openLiveUserProfile;

window.mayaLiveActionMarkup=function(){return ''};
window.mayaOpenLiveChatFromExternal=()=>{};
window.mayaStartLiveCallFromExternal=()=>{};
function syncLiveFavoriteButton(user){const b=$('#liveChatFavorite');if(!b)return;b.hidden=!!user?.is_official;b.style.setProperty('display',user?.is_official?'none':'','important');const fav=!!user?.is_favorite;b.classList.toggle('active',fav);b.textContent=fav?'★':'☆'}
function syncLiveChatFriendButton(user){const b=$('#liveChatAddFriend');if(!b)return;b.hidden=!!user?.is_official;b.style.setProperty('display',user?.is_official?'none':'','important');const done=!!(user?.is_friend||user?.is_request_pending);b.classList.toggle('sent',done);b.disabled=done;b.textContent=done?'✓':'＋';b.title=user?.is_friend?(language==='bn'?'তোমরা বন্ধু':language==='hi'?'आप दोस्त हैं':'You are friends'):user?.is_request_pending?(language==='bn'?'রিকোয়েস্ট পাঠানো হয়েছে':language==='hi'?'अनुरोध भेजा गया':'Request sent'):(language==='bn'?'ফ্রেন্ড রিকোয়েস্ট পাঠান':language==='hi'?'फ्रेंड रिक्वेस्ट भेजें':'Send friend request')}
$('#liveChatAddFriend')?.addEventListener('click',async()=>{const user=liveOtherUser;if(!user||user.is_friend||user.is_request_pending)return;if(user.is_official){const b=$('#liveChatAddFriend');b.disabled=true;try{await api('/api/live/official-friend',{method:'POST'});user.is_friend=true;syncLiveChatFriendButton(user);const cached=(window.liveCachedUsers||[]).find(x=>x.id===user.id);if(cached)cached.is_friend=true;toast(language==='bn'?'MAYABANDHAN বন্ধু তালিকায় যোগ হয়েছে':language==='hi'?'MAYABANDHAN मित्र सूची में जुड़ गया':'MAYABANDHAN added to friends')}catch(e){b.disabled=false;toast(e.message)}return}const value=user.public_uid||'';if(!value){toast(language==='bn'?'UID পাওয়া যায়নি':language==='hi'?'UID नहीं मिला':'UID not found');return}const b=$('#liveChatAddFriend');b.disabled=true;try{const r=await api('/api/friends/request',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({receiver_uid:value})});if(liveOtherUser?.id!==user.id)return;if(r.status==='pending'){user.is_request_pending=true;syncLiveChatFriendButton(user);const cached=(window.liveCachedUsers||[]).find(x=>x.id===user.id);if(cached)cached.is_request_pending=true}else if(r.status==='accepted'){user.is_friend=true;syncLiveChatFriendButton(user);const cached=(window.liveCachedUsers||[]).find(x=>x.id===user.id);if(cached)cached.is_friend=true}toast(r.status==='accepted'?(language==='bn'?'তোমরা এখন বন্ধু':language==='hi'?'अब आप दोस्त हैं':'You are now friends'):(language==='bn'?'ফ্রেন্ড রিকোয়েস্ট পাঠানো হয়েছে':language==='hi'?'फ्रेंड रिक्वेस्ट भेजा गया':'Friend request sent'))}catch(e){b.disabled=false;toast(e.message)}});
$('#liveChatFavorite')?.addEventListener('click',async()=>{if(!liveOtherUser)return;try{const r=await api('/api/live/favorite',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({other_user_id:liveOtherUser.id})});liveOtherUser.is_favorite=r.favorite;syncLiveFavoriteButton(liveOtherUser);const u=(window.liveCachedUsers||[]).find(x=>x.id===liveOtherUser.id);if(u)u.is_favorite=r.favorite}catch(e){toast(e.message)}});
function openLiveChat(user){
 liveChatEpoch++;liveOtherUser=user;liveLastMessageId=0;const chatName=$('#liveChatName');chatName.replaceChildren(document.createTextNode(user.name));appendReferralIdentity(chatName,user,{official:!!user.is_official});chatName.style.cursor='pointer';chatName.title=liveUiText('profile');chatName.onclick=()=>openLiveUserProfile(user);const chatAvatar=$('#liveChatAvatar');setPublicProfileAvatar(chatAvatar,user,{official:!!user.is_official});appendReferralAvatarBadge(chatAvatar,user,{official:!!user.is_official});chatAvatar.classList.toggle('has-character-status',!!user.has_status);chatAvatar.onclick=()=>openLiveUserProfile(user);chatAvatar.style.cursor='pointer';$('#liveChatForm').classList.toggle('hidden',!!user.is_official);
 $('#liveChatPane').classList.remove('hidden');$('#liveUsersList').classList.add('hidden');document.querySelector('.live-directory-tabs')?.classList.add('hidden');$('#liveChatMessages').replaceChildren();syncLiveFavoriteButton(user);syncLiveChatFriendButton(user);pollLiveMessages();
}
function renderLiveMessage(message){
 const box=$('#liveChatMessages');let row;
 if(String(message.content||'').startsWith('MAYA_CALL_LOG:')){
  let log={};try{log=JSON.parse(message.content.slice('MAYA_CALL_LOG:'.length))}catch(e){}
  const kind=log.kind==='video'?mayaCallText('ভিডিও কল','वीडियो कॉल','Video call'):log.kind==='group'?mayaCallText('গ্রুপ কল','ग्रुप कॉल','Group call'):mayaCallText('অডিও কল','ऑडियो कॉल','Audio call');
  const mins=Math.floor((Number(log.duration)||0)/60),secs=(Number(log.duration)||0)%60;
  row=liveText('div','live-message maya-call-log'+(message.sender_id===uid?' mine':''),'');const outcome=log.outcome||'completed';const outcomeText=outcome==='declined'?mayaCallText('কল কেটে দিয়েছে','कॉल काट दी','Declined'):outcome==='missed'?mayaCallText('মিসড কল','मिस्ड कॉल','Missed call'):mayaCallText('কথা হয়েছে','बात हुई','Talked');row.appendChild(liveText('b','', (log.kind==='group'?'👥 ':'☎ ')+kind));row.appendChild(liveText('small','',outcomeText+' · '+mins+':'+String(secs).padStart(2,'0')+' · '+new Date(Number(log.called_at||message.created)*1000).toLocaleString()));
 }else if(String(message.content||'').startsWith('MAYA_FRIEND_REQUEST:')){
  let request;try{request=JSON.parse(message.content.slice('MAYA_FRIEND_REQUEST:'.length))}catch{request={}};
  row=liveText('div','live-message friend-request-card'+(message.sender_id===uid?' mine':''),'');row.dataset.requestId=String(request.request_id||'');
  const w=words[language]||words.en;row.appendChild(liveText('b','',message.sender_id===uid?(w.friendRequestSent||'ফ্রেন্ড রিকোয়েস্ট পাঠানো হয়েছে'):(w.friendRequestReceived||'🤝 {name} sent you a friend request.').replace('{name}',request.sender_name||'User')));
  if(request.status==='accepted')row.appendChild(liveText('p','friend-request-state',w.friendNowFriends||'✓ তোমরা এখন বন্ধু'));
  else if(request.status==='rejected')row.appendChild(liveText('p','friend-request-state',w.friendRequestDeclined||'রিকোয়েস্ট গ্রহণ করা হয়নি'));
  else if(request.status==='expired')row.appendChild(liveText('p','friend-request-state',language==='bn'?'রিকোয়েস্টের সময় শেষ হয়েছে':language==='hi'?'अनुरोध की समय-सीमा समाप्त':'Request expired'));
  else if(message.receiver_id===uid){
   const actions=liveText('div','friend-request-actions','');
   const accept=liveText('button','',w.friendAccept||'Accept');accept.type='button';accept.onclick=async()=>{try{await api('/api/friends/requests/'+request.request_id+'/accept',{method:'POST'});row.appendChild(liveText('p','friend-request-state',w.friendNowFriends||'✓ তোমরা এখন বন্ধু'));actions.remove();refreshLiveUsers()}catch(e){toast(e.message)}};
   const reject=liveText('button','',language==='bn'?'বাতিল':language==='hi'?'रद्द करें':'Cancel');reject.type='button';reject.onclick=async()=>{try{await api('/api/friends/requests/'+request.request_id+'/reject',{method:'POST'});actions.remove();row.appendChild(liveText('p','friend-request-state',w.friendRequestDeclined||'রিকোয়েস্ট গ্রহণ করা হয়নি'))}catch(e){toast(e.message)}};
   actions.append(accept,reject);row.appendChild(actions);
  }else row.appendChild(liveText('p','friend-request-state',w.friendRequestWaiting||'অপেক্ষায় আছে'));
 }else if(String(message.content||'').startsWith('MAYA_STORY_REF:')){
  let ref;try{ref=JSON.parse(message.content.slice('MAYA_STORY_REF:'.length))}catch{ref=null}
  if(ref&&ref.type==='story_reference'){
   row=liveText('div','live-message story-reference'+(message.sender_id===uid?' mine':''),'❤️ '+ref.actor+' '+liveUiText(ref.action==='like'?'likedStory':'commentedStory'));
   row.appendChild(liveText('div','story-reference-caption','“'+(ref.story||'')+'”'));
   if(ref.action==='comment')row.appendChild(liveText('div','story-reference-comment','💬 '+(ref.comment||'')));
  }
 }
 if(!row)row=liveText('div','live-message'+(message.sender_id===uid?' mine':''),message.content);
 row.dataset.messageId=String(message.id);
 const meta=liveText('span','live-message-meta','');meta.appendChild(liveText('span','live-message-time',new Date(Number(message.created||Date.now()/1000)*1000).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})));
 if(message.sender_id===uid){const delivered=!!message.delivered_at||!!message.read_at;const ticks=liveText('span','live-message-ticks'+(message.read_at?' read':delivered?' delivered':''),message.read_at?'✓✓':delivered?'✓✓':'✓');ticks.setAttribute('aria-label',message.read_at?'Seen':delivered?'Delivered':'Sent');meta.appendChild(ticks)}
 row.appendChild(meta);box.appendChild(row);box.scrollTop=box.scrollHeight;
}
async function pollLiveMessages(){
 const target=liveOtherUser?.id,epoch=liveChatEpoch;if(!target||$('#liveUsersModal').classList.contains('hidden')||$('#liveChatPane').classList.contains('hidden')||liveMessagesFetchBusy)return;
 liveMessagesFetchBusy=true;
 try{const data=await api('/api/live/messages/'+encodeURIComponent(target)+'?after='+liveLastMessageId);
  if(epoch!==liveChatEpoch||liveOtherUser?.id!==target)return;
  data.messages.forEach(m=>{renderLiveMessage(m);liveLastMessageId=Math.max(liveLastMessageId,m.id)});(data.receipts||[]).forEach(receipt=>{const row=$('#liveChatMessages [data-message-id="'+receipt.id+'"]');const ticks=row?.querySelector('.live-message-ticks');if(ticks){if(receipt.read_at){ticks.classList.remove('delivered');ticks.classList.add('read');ticks.textContent='✓✓';ticks.setAttribute('aria-label','Seen')}else if(receipt.delivered_at){ticks.classList.add('delivered');ticks.textContent='✓✓';ticks.setAttribute('aria-label','Delivered')}}});(data.friend_requests||[]).forEach(req=>{const card=$('#liveChatMessages [data-request-id="'+req.id+'"]');if(!card)return;card.querySelector('.friend-request-actions')?.remove();let state=card.querySelector('.friend-request-state');if(!state){state=liveText('p','friend-request-state','');card.appendChild(state)}const w=words[language]||words.en;state.textContent=req.status==='accepted'?(w.friendNowFriends||'✓ তোমরা এখন বন্ধু'):req.status==='rejected'?(w.friendRequestDeclined||'রিকোয়েস্ট গ্রহণ করা হয়নি'):req.status==='expired'?(language==='bn'?'রিকোয়েস্টের সময় শেষ হয়েছে':language==='hi'?'अनुरोध की समय-सीमा समाप्त':'Request expired'):(w.friendRequestWaiting||'অপেক্ষায় আছে');if(req.status==='accepted'&&card.dataset.friendApplied!=='1'){card.dataset.friendApplied='1';refreshLiveUsers()}});
 }catch(e){console.warn('Live chat refresh failed',e)}finally{liveMessagesFetchBusy=false;if(liveOtherUser&&epoch!==liveChatEpoch)setTimeout(pollLiveMessages,0)}
}
function updateLiveUnreadBadge(){const badge=$('#liveUnreadBadge');if(!badge)return;const show=liveUnreadTotal>liveBadgeDismissed&&$('#liveUsersModal').classList.contains('hidden');badge.classList.toggle('hidden',!show);badge.textContent=liveUnreadTotal>9?'9+':String(liveUnreadTotal)}
async function refreshLiveUnread(){if(!uid)return;try{const data=await api('/api/live/unread');liveUnreadTotal=Number(data.unread_count||0);if(liveUnreadTotal<liveBadgeDismissed)liveBadgeDismissed=liveUnreadTotal;updateLiveUnreadBadge()}catch(e){}}
function stopLiveUnreadPolling(){if(liveUnreadTimer){clearInterval(liveUnreadTimer);liveUnreadTimer=null}}
function startLiveUnreadPolling(){
 stopLiveUnreadPolling();
 if(!uid)return;
 const poll=()=>{if(document.visibilityState==='visible')refreshLiveUnread()};
 if(document.visibilityState==='visible'){poll();liveUnreadTimer=setInterval(poll,12000)}
 if(!window.__mayaLiveUnreadVisibilityBound){
  window.__mayaLiveUnreadVisibilityBound=true;
  document.addEventListener('visibilitychange',()=>{
   stopLiveUnreadPolling();
   if(document.visibilityState==='visible'&&uid){
    refreshLiveUnread();
    liveUnreadTimer=setInterval(()=>{if(document.visibilityState==='visible')refreshLiveUnread()},12000);
    if(!$('#liveUsersModal')?.classList.contains('hidden')){
     if(liveOtherUser)pollLiveMessages();else refreshLiveUsers();
    }
   }
  });
 }
}
function startLivePolling(){
 clearInterval(livePollTimer);refreshLiveUsers();let directoryTick=0;
 livePollTimer=setInterval(()=>{
  if(document.visibilityState!=='visible')return;
  if(liveOtherUser)pollLiveMessages();
  else if(++directoryTick>=4){directoryTick=0;refreshLiveUsers();}
 },1000);
}
function enableLiveButtonDrag(){
 const button=$('#liveUsersButton');if(!button||button.dataset.dragReady)return;button.dataset.dragReady='1';
 let startX=0,startY=0,originX=0,originY=0,moved=false,pointerId=null;
 const place=(x,y)=>{button.style.setProperty('left',x+'px','important');button.style.setProperty('top',y+'px','important');button.style.setProperty('right','auto','important');button.style.setProperty('bottom','auto','important')};
 const clamp=(x,y)=>({x:Math.max(0,Math.min(window.innerWidth-button.offsetWidth,x)),y:Math.max(0,Math.min(window.innerHeight-button.offsetHeight,y))});
 const saved=(()=>{try{return JSON.parse(localStorage.getItem('maya_live_button_pos')||'null')}catch(e){return null}})();
 if(saved&&Number.isFinite(saved.x)&&Number.isFinite(saved.y)){const p=clamp(saved.x,saved.y);place(p.x,p.y)}
 button.style.setProperty('touch-action','none','important');
 button.addEventListener('pointerdown',e=>{if(e.button!==undefined&&e.button!==0)return;pointerId=e.pointerId;startX=e.clientX;startY=e.clientY;const r=button.getBoundingClientRect();originX=r.left;originY=r.top;moved=false;try{button.setPointerCapture(pointerId)}catch(err){}});
 button.addEventListener('pointermove',e=>{if(pointerId!==e.pointerId)return;const dx=e.clientX-startX,dy=e.clientY-startY;if(!moved&&Math.hypot(dx,dy)<4)return;moved=true;const p=clamp(originX+dx,originY+dy);place(p.x,p.y);e.preventDefault()});
 const finish=e=>{if(pointerId!==e.pointerId)return;if(moved){const r=button.getBoundingClientRect();localStorage.setItem('maya_live_button_pos',JSON.stringify({x:r.left,y:r.top}));button.dataset.dragged='1'}pointerId=null};
 button.addEventListener('pointerup',finish);button.addEventListener('pointercancel',finish);
 button.addEventListener('click',e=>{if(button.dataset.dragged==='1'){e.preventDefault();e.stopImmediatePropagation();button.dataset.dragged='0'}},true);
}
const liveLauncher=$('#liveUsersButton'),liveDialog=$('#liveUsersModal');const portalLiveLayers=()=>{if(liveLauncher&&liveLauncher.parentElement!==document.documentElement)document.documentElement.appendChild(liveLauncher);if(liveDialog&&liveDialog.parentElement!==document.documentElement)document.documentElement.appendChild(liveDialog)};portalLiveLayers();new MutationObserver(()=>{if(liveLauncher?.parentElement!==document.documentElement||liveDialog?.parentElement!==document.documentElement)portalLiveLayers()}).observe(document.body,{childList:true,subtree:true});enableLiveButtonDrag();window.addEventListener('resize',()=>{const b=$('#liveUsersButton');if(!b)return;const r=b.getBoundingClientRect();const x=Math.max(0,Math.min(innerWidth-b.offsetWidth,r.left)),y=Math.max(0,Math.min(innerHeight-b.offsetHeight,r.top));b.style.setProperty('left',x+'px','important');b.style.setProperty('top',y+'px','important');b.style.setProperty('right','auto','important');b.style.setProperty('bottom','auto','important')});
window.liveFriendsOnly=false;
window.liveDirectoryTab='all';document.querySelectorAll('[data-live-tab]').forEach(button=>button.addEventListener('click',()=>{window.liveDirectoryTab=button.dataset.liveTab;document.querySelectorAll('[data-live-tab]').forEach(b=>b.classList.toggle('active',b===button));renderLiveUsers(window.liveCachedUsers||[])}));
$('#liveDirectorySearch')?.addEventListener('input',()=>renderLiveUsers(window.liveCachedUsers||[]));
$('#liveDirectorySearch').value='';$('#liveUsersButton').onclick=e=>{e?.preventDefault();e?.stopPropagation();liveBadgeDismissed=liveUnreadTotal;updateLiveUnreadBadge();$('#liveUsersModal').classList.remove('hidden');$('#liveChatPane').classList.add('hidden');$('#liveUsersList').classList.remove('hidden');$('#liveUsersList').replaceChildren(liveText('p','live-empty',liveUiText('loading')));document.querySelector('.live-directory-tabs')?.classList.remove('hidden');$('#liveUserProfileModal').classList.add('hidden');liveOtherUser=null;window.liveDirectoryTab='all';document.querySelectorAll('[data-live-tab]').forEach(b=>b.classList.toggle('active',b.dataset.liveTab==='all'));startLivePolling();};
$('#liveAddFriend')?.addEventListener('click',async()=>{const value=prompt('যার সঙ্গে বন্ধু হতে চাও তার ৬ সংখ্যার UID লিখুন');if(!value)return;try{const result=await api('/api/friends/request',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({receiver_uid:value.trim()})});toast(result.status==='accepted'?'তোমরা এখন বন্ধু':'ফ্রেন্ড রিকোয়েস্ট পাঠানো হয়েছে');refreshLiveUsers()}catch(e){toast(e.message)}});
$('#liveFriendsToggle')?.addEventListener('click',()=>{window.liveFriendsOnly=!window.liveFriendsOnly;$('#liveFriendsToggle').classList.toggle('active',window.liveFriendsOnly);renderLiveUsers(window.liveCachedUsers||[])});
$('#liveUserProfileClose')?.addEventListener('click',()=>{liveProfileRequestToken++;$('#liveUserProfileModal').classList.add('hidden')});
$('#liveUserProfileModal')?.addEventListener('click',e=>{if(e.target.id==='liveUserProfileModal'){liveProfileRequestToken++;e.currentTarget.classList.add('hidden')}});
$('#liveUsersClose').onclick=()=>{liveChatReturnToOrigin=false;if(mayaLiveCall){$('#mayaLiveCallPanel')?.classList.add('hidden');$('#mayaLiveCallMini')?.classList.remove('hidden');$('#liveUsersModal').classList.remove('maya-live-call-expanded');$('#liveUsersModal').classList.remove('hidden');toast(mayaCallText('কল চলছে—ছোট কল বাটন থেকে ফিরুন','कॉल जारी है—छोटे कॉल बटन से लौटें','Call active — return using the mini call button'));return}$('#liveUsersModal').classList.add('hidden');clearInterval(livePollTimer);liveChatEpoch++;liveOtherUser=null;updateLiveUnreadBadge()};
$('#liveBackToUsers').onclick=()=>{liveChatEpoch++;liveOtherUser=null;$('#liveChatPane').classList.add('hidden');if(liveChatReturnToOrigin){liveChatReturnToOrigin=false;$('#liveUsersModal').classList.add('hidden');return}$('#liveUsersList').classList.remove('hidden');document.querySelector('.live-directory-tabs')?.classList.remove('hidden');refreshLiveUsers();refreshLiveUnread()};
$('#liveChatForm').onsubmit=async e=>{e.preventDefault();const input=$('#liveChatInput'),content=input.value.trim(),target=liveOtherUser?.id,epoch=liveChatEpoch;if(!content||!target)return;if(typeof window.mayaRequireActiveSubscription==='function'){const active=await window.mayaRequireActiveSubscription();if(!active)return}if(epoch!==liveChatEpoch||liveOtherUser?.id!==target)return;input.value='';try{const data=await api('/api/live/messages',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({receiver_id:target,content})});if(epoch!==liveChatEpoch||liveOtherUser?.id!==target)return;renderLiveMessage(data.message);liveLastMessageId=Math.max(liveLastMessageId,data.message.id)}catch(err){if(epoch===liveChatEpoch&&liveOtherUser?.id===target){input.value=content;toast(err.message)}}};
$('#liveUsersModal').addEventListener('click',e=>{if(e.target.id==='liveUsersModal')$('#liveUsersClose').click()});
async function init(){
 $('#language').value=language; applyLanguage();
 const languageSelector=$('#language');
 // Intercept unsupported-language changes before any other change handler can
 // apply the selected language. This is the previously working Coming Soon flow.
 languageSelector.addEventListener('change',event=>{
  const selected=languageSelector.value;
  if(!['bn','hi','en'].includes(selected)){
   event.preventDefault();event.stopImmediatePropagation();
   showComingSoon(selected,'app');
   languageSelector.value=language;
  }
 },true);
 languageSelector.onchange=()=>setSupportedLanguage(languageSelector.value);
 try{
  chars=await api('/api/characters');chars=chars.sort((a,b)=>a.id-b.id);
  $('#homeView').classList.remove('hidden');
  await api('/api/setup',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:uid,name:displayName,character_id:chars[0]?.id??0})});
  // Live-message unread polling is disabled with user-to-user chat.
  // Profile and mode are independent after setup; fetch them together to avoid
  // serial database round trips while keeping the same startup behavior.
  await Promise.all([loadUserProfile(),refreshAdultMode()]);
  if(!['bn','hi','en'].includes(language))await loadLanguageSpecificContent().catch(e=>console.warn('Selected-language profile/status translation unavailable:',e));
  renderCards();
  window.mountMayaAICompanions?.();
 }catch(e){toast('Server connection error: '+e.message)}
}
const USER_AVATARS=['🦊','🐼','🐯','🦁','🐸','🐵','🐨','🐻','🐰','🐱','🐶','🐺','🦄','🐙','🦋','🐬','🐧','🦉','🐝','🐢','🐳','🦚','🐥','🐹','🐮','🐷','🐲','🌻','🌸','🌈','⭐','💜','💙','💚','🧡','❤️','🌙','🍀','🍓','🍒','🍉','🍇','⚡','🔥','🎧','🎨','🚀','👑'];
window.mayaUserAvatarMap=window.mayaUserAvatarMap||{};
let mayaAvatarMapFetchedAt=0,mayaAvatarMapFetchPromise=null;async function refreshMayaUserAvatars(force=false){const now=Date.now();if(!force&&window.mayaUserAvatarMap&&now-mayaAvatarMapFetchedAt<20000)return window.mayaUserAvatarMap;if(mayaAvatarMapFetchPromise)return mayaAvatarMapFetchPromise;mayaAvatarMapFetchPromise=(async()=>{try{const data=await api('/api/user-avatars');window.mayaUserAvatarMap=data.avatars||{};mayaAvatarMapFetchedAt=Date.now();const local=uid?localStorage.getItem('maya_profile_avatar_'+uid):'';if(uid&&local&&USER_AVATARS.includes(local)&&!window.mayaUserAvatarMap[uid]){await api('/api/profile/'+encodeURIComponent(uid)+'/avatar-choice',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({avatar:local})});window.mayaUserAvatarMap[uid]=local}if(uid&&window.mayaUserAvatarMap[uid])localStorage.setItem('maya_profile_avatar_'+uid,window.mayaUserAvatarMap[uid]);return window.mayaUserAvatarMap}catch(e){return window.mayaUserAvatarMap}finally{mayaAvatarMapFetchPromise=null}})();return mayaAvatarMapFetchPromise}
function avatarStorageKey(){return 'maya_profile_avatar_'+uid}
function avatarForUser(){let chosen=window.mayaUserAvatarMap?.[uid]||localStorage.getItem(avatarStorageKey());if(!chosen){let hash=0;for(const ch of String(uid))hash=(hash*31+ch.charCodeAt(0))>>>0;chosen=USER_AVATARS[hash%USER_AVATARS.length]}return USER_AVATARS.includes(chosen)?chosen:USER_AVATARS[0]}
function renderUserAvatar(){const chosen=avatarForUser();const profile=window.mayaOwnReferralIdentity||{};['#userProfileAvatar','#userProfilePhotoPreview'].forEach(sel=>{const node=$(sel);if(node){setPublicProfileAvatar(node,{...profile,id:uid,avatar_url:profile.avatar_url||''});appendReferralAvatarBadge(node,profile)}})}

async function copyUserProfileValue(value,label){
 const textValue=String(value||'').trim();
 if(!textValue){toast(language==='bn'?'কপি করার মতো তথ্য নেই':language==='hi'?'कॉपी करने के लिए जानकारी नहीं है':'Nothing to copy');return}
 try{
  if(navigator.clipboard&&window.isSecureContext)await navigator.clipboard.writeText(textValue);
  else{
   const field=document.createElement('textarea');field.value=textValue;field.setAttribute('readonly','');field.style.position='fixed';field.style.opacity='0';document.body.appendChild(field);field.select();
   const copied=document.execCommand('copy');field.remove();if(!copied)throw new Error('copy failed');
  }
  toast(language==='bn'?label+' কপি হয়েছে':language==='hi'?label+' कॉपी हो गया':label+' copied');
 }catch(e){toast(language==='bn'?'কপি করা যায়নি':language==='hi'?'कॉपी नहीं हो पाया':'Could not copy')}
}
$('#userProfileUidCopy')?.addEventListener('click',()=>copyUserProfileValue($('#userProfileUid')?.textContent,'UID'));
$('#userAboutCopy')?.addEventListener('click',()=>copyUserProfileValue($('#userAboutInput')?.value,'About'));

const QUIZ_BADGE_ICONS=['🔥','🐉','⚡','🌌','🦅','🌋','👁️','☀️','🌙','♾️','👑','🐅','🐺','🦁','💎','⭐','🌠','🔱','💖','⌛','🌀','🌹','🛡️','🏰','☄️','🧿','🦈','🦄','🪐','🗝️','🌺','💠','🦊','🪽','🏆','🦂','🌊','🦋','🔮','🐦‍🔥'];
function quizBadgeSvg(season){
 const i=(Math.max(1,Number(season)||1)-1)%QUIZ_BADGE_ICONS.length;
 const colors=[['#ffdc78','#a95b13','#4b185c'],['#8fe6ff','#1765b7','#171b59'],['#ff9af2','#7a2ac5','#21104f'],['#d7b6ff','#6938bd','#17153f'],['#ffe28a','#b47720','#39204d']];
 const c=colors[i%colors.length],icon=QUIZ_BADGE_ICONS[i],n=Math.max(1,Number(season)||1);
 return '<svg class="quiz-season-badge-art" viewBox="0 0 100 100" role="img" aria-label="S'+n+' badge"><defs><linearGradient id="qbg'+n+'" x1="0" y1="0" x2="1" y2="1"><stop stop-color="'+c[0]+'"/><stop offset=".48" stop-color="'+c[1]+'"/><stop offset="1" stop-color="'+c[2]+'"/></linearGradient><filter id="qglow'+n+'" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="2.2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs><path d="M50 3 62 13 80 12 84 29 97 42 88 57 89 77 69 82 50 97 31 82 11 77 12 57 3 42 16 29 20 12 38 13Z" fill="url(#qbg'+n+')" stroke="#fff0b4" stroke-width="2.5" filter="url(#qglow'+n+')"/><path d="M50 12 62 22 78 22 77 39 88 50 77 63 77 78 60 78 50 89 39 78 23 78 23 63 12 50 23 39 22 22 39 22Z" fill="#180e32" stroke="'+c[0]+'" stroke-width="2"/><text x="50" y="57" text-anchor="middle" font-size="32">'+icon+'</text><path d="M25 69H75L69 88H31Z" fill="#160d2a" stroke="#f8d77b" stroke-width="1.8"/><text x="50" y="82" text-anchor="middle" font-size="12" font-weight="900" fill="#ffe6a1" font-family="Arial,sans-serif">S'+n+'</text></svg>';
}
function renderQuizBadgeGallery(box,badges){
 if(!box)return;
 const grid=box.querySelector('.quiz-profile-badges-grid');if(!grid)return;
 const heading=box.querySelector('.quiz-profile-badges-head b');
 if(heading)heading.textContent=language==='bn'?'ব্যাজসমূহ':language==='hi'?'बैज':'Badges';
 grid.replaceChildren();
 const list=Array.isArray(badges)?badges:[];
 if(!list.length){
  const empty=document.createElement('small');empty.className='quiz-profile-badges-empty';
  empty.textContent=language==='bn'?'এখনো কোনো সিজন ব্যাজ নেই':language==='hi'?'अभी कोई सीज़न बैज नहीं है':'No season badges yet';
  grid.appendChild(empty);
 }
 list.forEach(item=>{
  const card=document.createElement('div');card.className='quiz-profile-badge-item'+(item.locked?' is-locked':'');
  const rank=Number(item.rank)||0;card.innerHTML=quizBadgeSvg(item.season_number)+'<span class="quiz-profile-badge-rank'+(rank<=3?' is-podium':rank<=10?' is-top-ten':'')+'">#'+rank+'</span>';
  card.title='Season '+Number(item.season_number)+' · Rank #'+rank;card.setAttribute('aria-label',card.title);grid.appendChild(card);
 });
 grid.setAttribute('tabindex','0');grid.setAttribute('aria-label',language==='bn'?'স্লাইড করে সব ব্যাজ দেখুন':language==='hi'?'सभी बैज देखने के लिए स्वाइপ করুন':'Swipe to view all badges');
 box.classList.remove('hidden');
}
async function loadUserProfile(){
 await refreshMayaUserAvatars();
 const profile=await api('/api/profile/'+encodeURIComponent(uid));
 if(profile.avatar&&USER_AVATARS.includes(profile.avatar)){window.mayaUserAvatarMap=window.mayaUserAvatarMap||{};window.mayaUserAvatarMap[uid]=profile.avatar;localStorage.setItem(avatarStorageKey(),profile.avatar)}
 displayName=profile.name||displayName;localStorage.maya_name=displayName;
 const name=$('#userProfileName'),phone=$('#userProfilePhone');
 const aboutInput=$('#userAboutInput'),aboutText=$('#userAboutText');if(aboutInput){aboutInput.value=profile.about||'';aboutInput.classList.add('hidden')}if(aboutText){aboutText.textContent=profile.about||window.mayaProfileEmptyAbout||'No About information yet.';aboutText.classList.remove('hidden')}$('#userAboutSave')?.classList.add('hidden')
 renderQuizBadgeGallery($('#userQuizBadges'),profile.quiz_badges||[]);
 let ownQuizRank=$('#userQuizRankLine');if(!ownQuizRank){ownQuizRank=document.createElement('small');ownQuizRank.id='userQuizRankLine';ownQuizRank.className='live-profile-rank-line quiz-current-rank';$('#userProfileName')?.insertAdjacentElement('afterend',ownQuizRank)}if(ownQuizRank)ownQuizRank.textContent=profile.quiz_rank?(language==='bn'?'কুইজ র‍্যাঙ্ক #':language==='hi'?'क्विज़ रैंक #':'Quiz rank #')+profile.quiz_rank:'';
 window.mayaOwnReferralIdentity=profile;const rv=!!profile.referral_verified,qv=!!profile.quiz_verified;if(name){name.replaceChildren(document.createTextNode(displayName));appendReferralIdentity(name,profile)}const ownTier=$('#userMembershipTier'),ownBadge=$('#userReferralVerified');ownTier?.classList.add('hidden');ownBadge?.classList.add('hidden');
 if(phone)phone.textContent=profile.phone||profile.email||'—';
 const uidField=$('#userProfileUid');if(uidField)uidField.textContent=profile.public_uid||'—';
 renderUserAvatar();
}

function applyLanguage(){
 document.documentElement.lang=language;
 const liveSearch=$('#liveDirectorySearch');
 if(liveSearch){
  const searchCopy={
   bn:{placeholder:'নাম বা ৬ সংখ্যার UID দিয়ে খুঁজুন',label:'নাম বা ৬ সংখ্যার UID দিয়ে সার্চ করুন'},
   hi:{placeholder:'नाम या 6 अंकों की UID से खोजें',label:'नाम या 6 अंकों की UID से खोजें'},
   en:{placeholder:'Search by name or 6-digit UID',label:'Search by name or 6-digit UID'}
  }[language]||{placeholder:'Search by name or 6-digit UID',label:'Search by name or 6-digit UID'};
  liveSearch.placeholder=searchCopy.placeholder;
  liveSearch.setAttribute('aria-label',searchCopy.label);
 }
 const w=words[language]||words.en;
 const ui={
  bn:{eyebrow:'তোমার গল্পের ছোট্ট পৃথিবী',home:'হোম',back:'ফিরে যাও',clear:'চ্যাট মুছুন',voice:'কথা বলতে ট্যাপ করুন',profile:'স্ট্যাটাস দেখুন',wall:'চ্যাট ওয়ালপেপার',delete:'আমার সব চ্যাট ও তথ্য মুছে দাও'},
  hi:{eyebrow:'आपकी बातचीत की छोटी-सी दुनिया',home:'होम',back:'वापस',clear:'चैट मिटाएँ',voice:'बोलने के लिए टैप करें',profile:'स्टेटस देखें',wall:'चैट वॉलपेपर',delete:'मेरी सभी चैट और जानकारी मिटाएँ'},
  en:{eyebrow:'YOUR LITTLE WORLD OF CONVERSATIONS',home:'Home',back:'Back',clear:'Clear chat',voice:'Tap to speak',profile:'View status',wall:'Chat wallpaper',delete:'Delete all my chats and data'}
 }[language]||localizedUiCopy[language]||{eyebrow:'YOUR LITTLE WORLD OF CONVERSATIONS',home:'Home',back:'Back',clear:'Clear chat',voice:'Tap to speak',profile:'View status',wall:'Chat wallpaper',delete:'Delete all my chats and data'};
 const set=(id,key)=>{const el=$(id);if(el&&w[key])el.textContent=w[key]};
 const pui=w.profileUi||{};
 const profileCopy={
  bn:{heading:'আমার প্রোফাইল',phone:'মোবাইল নম্বর',about:'পরিচয়',edit:'পরিচয় সম্পাদনা',save:'সেভ',aboutPlaceholder:'নিজের সম্পর্কে কিছু লিখুন…',myStories:'আমার স্টোরি',addStatus:'অ্যাড স্ট্যাটাস',newStatus:'নতুন স্ট্যাটাস',shareStatus:'স্ট্যাটাস শেয়ার করো',uid:'ইউজার আইডি',changeAvatar:'প্রোফাইল ছবি বদলান',back:'প্রোফাইলে ফিরে যান',cancel:'অ্যাকাউন্ট বাতিল',noAbout:'এখনো পরিচয় লেখা হয়নি'},
  hi:{heading:'मेरी प्रोफ़ाइल',phone:'मोबाइल नंबर',about:'परिचय',edit:'परिचय संपादित करें',save:'सेव करें',aboutPlaceholder:'अपने बारे में कुछ लिखें…',myStories:'मेरी स्टोरी',addStatus:'स्टेटस जोड़ें',newStatus:'नया स्टेटस',shareStatus:'स्टेटस शेयर करें',uid:'यूज़र आईडी',changeAvatar:'प्रोफ़ाइल फ़ोटो बदलें',back:'प्रोफ़ाइल पर वापस जाएँ',cancel:'अकाउंट रद्द करें',noAbout:'अभी परिचय नहीं लिखा गया है'},
  en:{heading:'My Profile',phone:'Phone number',about:'About',edit:'Edit About',save:'Save',aboutPlaceholder:'Write something about yourself…',myStories:'My Stories',addStatus:'Add Status',newStatus:'New Status',shareStatus:'Share Status',uid:'User ID',changeAvatar:'Change profile photo',back:'Back to profile',cancel:'Cancel account',noAbout:'No About information yet.'}
 }[language]||{};
 if(profileCopy.heading){$('#userProfileHeading').textContent=profileCopy.heading;$('#userProfilePhoneLabel').textContent=profileCopy.phone;$('#userAboutTitle').textContent=profileCopy.about;$('#profileAboutTitle').textContent=profileCopy.about;$('#userAboutEdit').setAttribute('aria-label',profileCopy.edit);$('#userAboutEdit').title=profileCopy.edit;$('#userAboutSave').textContent=profileCopy.save;$('#userAboutInput').placeholder=profileCopy.aboutPlaceholder;$('#userStoryHeading').textContent=profileCopy.myStories;$('#userAddStatus').lastElementChild.textContent=profileCopy.addStatus;$('#userStatusComposer').querySelector('h3').textContent=profileCopy.newStatus;$('#userStoryPost').textContent=profileCopy.shareStatus;document.querySelectorAll('.user-profile-field small').forEach(el=>{if(el.id==='userProfilePhoneLabel')return;if(el.textContent==='UID'||el.dataset.profileLabel==='uid'){el.textContent=profileCopy.uid;el.dataset.profileLabel='uid'}});$('#userAvatarEdit').setAttribute('aria-label',profileCopy.changeAvatar);$('#userProfileClose').setAttribute('aria-label',profileCopy.back);$('#userProfilePhotoPreview').setAttribute('aria-label',profileCopy.changeAvatar);$('#userStatusClose').setAttribute('aria-label',profileCopy.back);$('#userStatusComposer').setAttribute('aria-label',profileCopy.newStatus);$('#cancelAccount').textContent=profileCopy.cancel;$('#cancelAccount').setAttribute('aria-label',profileCopy.cancel);const liveProfileAbout=$('#liveUserProfileAbout')?.previousElementSibling;if(liveProfileAbout)liveProfileAbout.textContent=profileCopy.about;const liveProfileUid=$('#liveUserProfileUid')?.parentElement;if(liveProfileUid)liveProfileUid.firstChild.textContent=profileCopy.uid+': ';$('#liveUserProfileOpenChat').textContent=language==='bn'?'চ্যাট করুন':language==='hi'?'चैट करें':'Open Chat';window.mayaProfileEmptyAbout=profileCopy.noAbout}

 if(pui.about){$('#userAboutTitle').textContent=pui.about;$('#profileAboutTitle').textContent=pui.about}
 if(pui.edit){$('#userAboutEdit').setAttribute('aria-label',pui.edit);$('#userAboutEdit').setAttribute('title',pui.edit);}
 if(pui.save)$('#userAboutSave').textContent=pui.save;
 if(pui.aboutPlaceholder)$('#userAboutInput').placeholder=pui.aboutPlaceholder;
 if(pui.myStories)$('#userStoryHeading').textContent=pui.myStories;
 if(pui.addStatus&&$('#userAddStatus')?.lastElementChild)$('#userAddStatus').lastElementChild.textContent=pui.addStatus;
 if(pui.newStatus)$('#userStatusComposer').querySelector('h3').textContent=pui.newStatus;
 if(pui.shareStatus)$('#userStoryPost').textContent=pui.shareStatus;
 if(pui.uid)document.querySelectorAll('.user-profile-field small').forEach(el=>{if(el.textContent==='UID')el.textContent=pui.uid});
 if(pui.changeAvatar)$('#userAvatarEdit').setAttribute('aria-label',pui.changeAvatar);
 if(pui.backProfile)$('#userProfileClose').setAttribute('aria-label',pui.backProfile);
 if(pui.friend&&$('#liveAddFriend'))$('#liveAddFriend').setAttribute('aria-label',pui.friend);
 if(pui.friendList&&$('#liveFriendsToggle'))$('#liveFriendsToggle').setAttribute('aria-label',pui.friendList);
 if(pui.close){$('#liveUsersClose').setAttribute('aria-label',pui.close);$('#liveUserProfileClose').setAttribute('aria-label',pui.close)}

 set('#logoutBtn','logout');const shareAppBtn=$('#shareApp');if(shareAppBtn){const referralButtonLabel=language==='bn'?'রেফারেল ও পুরস্কার':language==='hi'?'रेफ़रल और पुरस्कार':'Referral and Rewards';shareAppBtn.textContent=referralButtonLabel;shareAppBtn.setAttribute('aria-label',referralButtonLabel)}set('#installApp','install');set('#deleteAccount','deleteAccount');set('#homeTitle','title');set('#homeSubtitle','subtitle');set('#privacyNote','privacy');set('#userProfileHeading','profileTitle');set('#userProfilePhoneLabel','phone');set('#userStoryPost','shareStatus');set('#userStoryInput','storyPlaceholder');set('#wallpaperTitle','wallTitle');set('#wallpaperDesc','wallDesc');set('#wallpaperClose','wallClose');const messageInput=$('#messageInput');if(messageInput&&w.placeholder)messageInput.placeholder=w.placeholder;const liveChatInput=$('#liveChatInput');if(liveChatInput&&w.storyPlaceholder)liveChatInput.placeholder=w.storyPlaceholder;
 const liveLabels=language==='bn'?{button:'লাইভ',aria:'লাইভ ইউজার',heading:'🌐 লাইভ ইউজার',sub:'ইউজারদের প্রোফাইল দেখুন এবং বন্ধু অনুরোধ পাঠান',chat:'চ্যাট',send:'পাঠান',story:'স্টোরি',myStory:'আমার স্টোরি',addStory:'স্ট্যাটাস লিখে শেয়ার করো',viewStory:'আমার স্টোরি দেখো',nameEdit:'নাম পরিবর্তন',storyPlaceholder:'তোমার স্ট্যাটাস লিখো…',profileTitle:'আমার প্রোফাইল',phone:'মোবাইল নম্বর',cancelAccount:'পার্মানেন্ট ডিলিট অ্যাকাউন্ট'}:language==='hi'?{button:'लाइव',aria:'लाइव यूज़र',heading:'🌐 लाइव यूज़र',sub:'यूज़र प्रोफ़ाइल देखें और फ्रेंड रिक्वेस्ट भेजें',chat:'चैट',send:'भेजें',story:'स्टोरी',myStory:'मेरी स्टोरी',addStory:'स्टेटस लिखकर शेयर करें',viewStory:'मेरी स्टोरी देखें',nameEdit:'नाम बदलें',storyPlaceholder:'अपना स्टेटस लिखें…',profileTitle:'मेरी प्रोफ़ाइल',phone:'मोबाइल नंबर',cancelAccount:'अकाउंट स्थायी रूप से डिलीट करें'}:{button:w.live||'Live',aria:w.liveUsers||'Live users',heading:'🌐 '+(w.liveUsers||'Live users'),sub:w.liveSub||'View user profiles and send friend requests',chat:'Profile',send:w.send||'Send',story:'Story',myStory:w.myStory||'My story',addStory:w.addStory||'Write and share a status',viewStory:w.viewMyStory||'View my story',nameEdit:w.editName||'Edit name',storyPlaceholder:w.storyPlaceholder||'Write your status…',profileTitle:w.profileTitle||'My profile',phone:w.phone||'Phone number',cancelAccount:w.cancelAccount||'Permanently Delete Account'};
  $('#userProfileHeading').textContent=w.profileTitle||liveLabels.profileTitle;$('#userProfilePhoneLabel').textContent=w.phone||liveLabels.phone;const cancelAccount=$('#cancelAccount');if(cancelAccount){cancelAccount.textContent=w.cancelAccount||liveLabels.cancelAccount;cancelAccount.setAttribute('aria-label',liveLabels.cancelAccount)}
 const liveBtn=$('#liveUsersButton');if(liveBtn){liveBtn.querySelector('small').textContent=w.live||liveLabels.button;liveBtn.setAttribute('aria-label',w.liveUsers||liveLabels.aria)}
 const liveHead=$('.live-users-head b'),liveSub=$('.live-users-head small');if(liveHead){liveHead.innerHTML='<span class="live-title-live">'+(language==='bn'?'লাইভ':language==='hi'?'लाइव':'LIVE')+'</span><span class="live-title-chat">'+(language==='bn'?'ইউজার':language==='hi'?'यूज़र':'USERS')+'</span>';liveHead.setAttribute('aria-label',language==='bn'?'লাইভ ইউজার':language==='hi'?'लाइव यूज़र':'LIVE USERS')}if(liveSub)liveSub.textContent=w.liveSub||liveLabels.sub;const tabNames=language==='bn'?['সব','বন্ধু','প্রিয়']:language==='hi'?['सभी','दोस्त','पसंदीदा']:['ALL','FRIEND','FAVORITE'];document.querySelectorAll('[data-live-tab]').forEach((b,i)=>b.textContent=tabNames[i]);
 const storyHead=$('#userStoryHeading'),storyPost=$('#userStoryPost'),storyOpen=$('#userStoryOpen'),nameEdit=$('#userProfileNameEdit');if(storyHead)storyHead.textContent=w.myStory||liveLabels.myStory;if(storyPost)storyPost.textContent=w.shareStatus||liveLabels.addStory;if(storyOpen)storyOpen.textContent=w.viewMyStory||liveLabels.viewStory;if(nameEdit)nameEdit.setAttribute('aria-label',liveLabels.nameEdit);
  const storyInput=$('#userStoryInput');if(storyInput)storyInput.placeholder=w.storyPlaceholder||liveLabels.storyPlaceholder;
 const liveInput=$('#liveChatInput'),liveSend=$('#liveChatSend');if(liveInput)liveInput.placeholder=w.placeholder||liveLabels.storyPlaceholder;if(liveSend)liveSend.setAttribute('aria-label',w.send||liveLabels.send);
 const updateLabel=$('#mayaAppUpdateLabel');if(updateLabel)updateLabel.textContent=updateText('label');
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
 if(!$('#characterProfile').classList.contains('hidden')&&active)renderCharacterProfile();applyUserStoryLanguage();applyBrandLanguage();applyLiveLanguage();if(window.liveCachedUsers&&!$('#liveUsersModal').classList.contains('hidden')&&$('#liveChatPane').classList.contains('hidden'))renderLiveUsers(window.liveCachedUsers);window.mountMayaAICompanions?.();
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
 if(!chars.length)return;
 const girls=chars.filter(c=>c.id<10),boys=chars.filter(c=>c.id>=10);
 const makeSide=(title,list,side)=>{
  const section=document.createElement('section');section.className='character-side '+side;
  const heading=document.createElement('h2');heading.className='character-side-title';heading.textContent=title;section.append(heading);
  const grid=document.createElement('div');grid.className='character-side-grid';
  list.forEach(c=>{
   const b=document.createElement('button');b.className='character';b.type='button';
   const frame=document.createElement('span');frame.className='avatar-window';frame.setAttribute('role','img');frame.setAttribute('aria-label',charName(c.id));
   setCharacterAvatar(frame,c.id);frame.dataset.statusCharacter=String(c.id);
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
 updateCharacterStatusRings();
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
function messageTime(value){const date=value?new Date(Number(value)*1000):new Date();return date.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})}
function addMessageMeta(node,created,role='assistant',read=false){
 const meta=document.createElement('span');meta.className='message-meta';meta.appendChild(Object.assign(document.createElement('time'),{dateTime:new Date(Number(created||Date.now()/1000)*1000).toISOString(),textContent:messageTime(created||Date.now()/1000)}));
 if(role==='user'){const ticks=document.createElement('span');ticks.className='message-ticks read';ticks.textContent='✓✓';ticks.setAttribute('aria-label','Seen');meta.appendChild(ticks)}
 node.appendChild(meta);return meta
}
function markChatMessagesRead(){document.querySelectorAll('#messages .bubble.user .message-ticks').forEach(t=>{t.classList.add('read');t.textContent='✓✓';t.setAttribute('aria-label','Seen')})}
function bubble(role,text,created=null,read=false){
 const d=document.createElement('div');d.className='bubble '+(role==='user'?'user':'bot');d.appendChild(document.createTextNode(String(text??'')));addMessageMeta(d,created||Date.now()/1000,role,read);
 $('#messages').append(d);$('#messages').scrollTop=$('#messages').scrollHeight;return d
}
function renderChatEvent(event){
  const type=String(event.content_type||event.event_type||'event'),meta=event.metadata&&typeof event.metadata==='object'?event.metadata:{};
  const card=document.createElement('div');card.className='bubble '+(event.role==='user'?'user':'bot')+' maya-chat-event maya-chat-event-'+type;
  if(type==='profile_card'){
   const title=document.createElement('b');title.textContent=String(meta.name||event.content||'Profile');card.appendChild(title);
   if(meta.avatar_url){const img=document.createElement('img');img.src=String(meta.avatar_url);img.alt=String(meta.name||'Profile');img.loading='lazy';img.style.cssText='display:block;max-width:160px;max-height:160px;border-radius:14px;margin:8px 0';card.appendChild(img)}
   for(const [label,value] of [['About',meta.about],['Phone',meta.phone],['Email',meta.email]])if(value){const row=document.createElement('p');row.textContent=label+': '+String(value);card.appendChild(row)}
  }else{
   const body=document.createElement('div');body.textContent=String(event.content||meta.label||'');card.appendChild(body);
   if(meta.attachment_url){const link=document.createElement('a');link.href=String(meta.attachment_url);link.target='_blank';link.rel='noopener noreferrer';link.textContent=String(meta.file_name||'Open attachment');card.appendChild(link)}
  }
  addMessageMeta(card,event.created||Date.now()/1000,event.role||'assistant',false);
  $('#messages').append(card);$('#messages').scrollTop=$('#messages').scrollHeight;return card;
 }
 async function saveChatEvent(eventType,content='',metadata={},role='user'){
  if(!active)throw new Error('Open a chat first');
  const result=await api('/api/chat/events',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:uid,character_id:active.id,session_id:chatSessionId,event_type:eventType,role,content:String(content??''),metadata:metadata&&typeof metadata==='object'?metadata:{}})});
  renderChatEvent({role,content_type:eventType,content,metadata});return result;
 }
 window.mayaSaveChatEvent=saveChatEvent;
 function bubblePhoto(id,index=0,created=null){const d=document.createElement('div');d.className='photo-bubble';d.setAttribute('role','img');d.setAttribute('aria-label',charName(id));if(id>=10){d.classList.add('boy-avatar');const img=document.createElement('img');img.className='boy-avatar-art';img.alt=charName(id);img.src=boyAvatarSvg(id);d.append(img)}else{d.classList.add('girl-avatar');const img=document.createElement('img');img.className='girl-avatar-art';img.alt=charName(id);img.src=girlAvatarSvg(id);d.append(img)}addMessageMeta(d,created||Date.now()/1000);$('#messages').append(d);$('#messages').scrollTop=$('#messages').scrollHeight}
let characterChatEpoch=0;
async function openChat(c){
 const epoch=++characterChatEpoch;
 document.body.classList.add('chat-open');
 active=c;chatSessionId=(window.crypto?.randomUUID?crypto.randomUUID():('maya-'+Date.now()+'-'+Math.random().toString(36).slice(2)));
 $('#activeName').textContent=charName(c.id);$('#activeAvatar').dataset.statusCharacter=String(c.id);setCharacterAvatar($('#activeAvatar'),c.id);updateCharacterStatusRings();$('#chatSub').textContent=tr('sub');$('#messageInput').placeholder=tr('placeholder');
 $('#homeView').classList.add('hidden');$('#mayaHomeUpdateLine')?.classList.add('hidden');$('#chatView').classList.remove('hidden');$('#messages').innerHTML='';applyWallpaper();
 try{const h=await api('/api/history/'+encodeURIComponent(uid)+'/'+c.id);if(epoch!==characterChatEpoch||active?.id!==c.id)return;if(h.length)h.forEach(m=>{if(m.content_type&&m.content_type!=='text')renderChatEvent(m);else{bubble(m.role,m.content,m.created,m.role==='user'&&false);if(m.role==='assistant')markChatMessagesRead();if(Number.isInteger(m.image_index))bubblePhoto(m.image_character??c.id,m.image_index,m.created)}});else bubble('assistant',({bn:'হ্যালো! আজ কোথায় আছো? কী করছো? 😊',hi:'हैलो! आज कहाँ हो और क्या कर रहे हो? 😊',en:'Hello! Where are you today, and what are you up to? 😊',ta:'வணக்கம்! இன்று எங்கே இருக்கிறீர்கள்? என்ன செய்கிறீர்கள்? 😊',te:'హలో! ఈరోజు ఎక్కడ ఉన్నారు? ఏమి చేస్తున్నారు? 😊',mr:'नमस्कार! आज कुठे आहात? काय करत आहात? 😊',gu:'નમસ્તે! આજે ક્યાં છો? શું કરી રહ્યા છો? 😊',kn:'ನಮಸ್ಕಾರ! ಇಂದು ಎಲ್ಲಿದ್ದೀರಿ? ಏನು ಮಾಡುತ್ತಿದ್ದೀರಿ? 😊',ml:'നമസ്കാരം! ഇന്ന് എവിടെയാണ്? എന്താണ് ചെയ്യുന്നത്? 😊',pa:'ਸਤ ਸ੍ਰੀ ਅਕਾਲ! ਅੱਜ ਕਿੱਥੇ ਹੋ? ਕੀ ਕਰ ਰਹੇ ਹੋ? 😊',ur:'السلام علیکم! آج کہاں ہیں؟ کیا کر رہے ہیں؟ 😊',or:'ନମସ୍କାର! ଆଜି କେଉଁଠି ଅଛନ୍ତି? କ’ଣ କରୁଛନ୍ତି? 😊',as:'নমস্কাৰ! আজি ক’ত আছা? কি কৰি আছা? 😊'})[language]||'Hello! What are you up to today? 😊')}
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
let statusAudioContext=null,statusMusicNodes=[],statusNarrationKey='',statusMusicTimer=null,statusUtterance=null,statusMusicKey='';
function stopStatusSound(){
 if('speechSynthesis'in window)window.speechSynthesis.cancel();
 statusUtterance=null;statusNarrationKey='';
 if(statusMusicTimer){clearInterval(statusMusicTimer);statusMusicTimer=null}
 statusMusicNodes.forEach(node=>{try{node.stop?.()}catch(e){}try{node.disconnect?.()}catch(e){}});
 statusMusicNodes=[];statusMusicKey='';
 if(statusAudioContext){try{statusAudioContext.close()}catch(e){}statusAudioContext=null}
}
function startStatusSound(item){
 if(!statusViewerChar||!item)return;
 const cleanText=String(item.text||'').replace(/[💗🌷✨🌙💕🌧️🥀💔🌫️🍂😄☕😂🍕😜😉💞🌟🌈🦋]/gu,'').trim();
 if(!cleanText)return;
 const key=language+'|'+statusViewerChar.id+'|'+String(item.number||'')+'|'+cleanText;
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
 if(statusMusicKey!==key){
  if(statusMusicTimer){clearInterval(statusMusicTimer);statusMusicTimer=null}
  statusMusicNodes.forEach(node=>{try{node.stop?.()}catch(e){}try{node.disconnect?.()}catch(e){}});
  statusMusicNodes=[];statusMusicKey=key;
  const AudioCtx=window.AudioContext||window.webkitAudioContext;
  if(AudioCtx){
   try{
    if(!statusAudioContext)statusAudioContext=new AudioCtx();
    const ctx=statusAudioContext,master=ctx.createGain();master.gain.value=0.12;master.connect(ctx.destination);
    let seed=0;for(const ch of key)seed=(Math.imul(seed,31)+ch.charCodeAt(0))>>>0;
    const random=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296};
    const roots=[174.61,185,196,207.65,220,233.08,246.94,261.63,277.18,293.66,311.13,329.63];
    const root=roots[seed%roots.length];
    const chordSets=[[0,4,7],[0,3,7],[0,5,9],[0,4,9],[0,3,8],[0,5,7],[0,2,7],[0,4,8]];
    const scales=[[0,2,4,7,9,12],[0,2,3,7,9,12],[0,3,5,7,10,12],[0,2,5,7,9,12],[0,3,5,8,10,12],[0,2,4,7,11,12]];
    const chord=chordSets[Math.floor(random()*chordSets.length)],scale=scales[Math.floor(random()*scales.length)];
    chord.forEach((step,i)=>{const osc=ctx.createOscillator(),gain=ctx.createGain();osc.type=['sine','triangle','sine'][i];osc.frequency.value=root*Math.pow(2,step/12);gain.gain.value=[0.10,0.065,0.045][i];osc.connect(gain);gain.connect(master);osc.start();statusMusicNodes.push(osc,gain)});
    const melody=ctx.createOscillator(),melodyGain=ctx.createGain();melody.type=['triangle','sine','sine','triangle'][Math.floor(random()*4)];melodyGain.gain.value=0.11;melody.connect(melodyGain);melodyGain.connect(master);melody.start();statusMusicNodes.push(melody,melodyGain);
    const notes=Array.from({length:10},()=>scale[Math.floor(random()*scale.length)]+12);
    let noteIndex=0;melody.frequency.setValueAtTime(root*Math.pow(2,notes[0]/12),ctx.currentTime);
    statusMusicTimer=setInterval(()=>{if(statusAudioContext)melody.frequency.setTargetAtTime(root*Math.pow(2,notes[noteIndex++%notes.length]/12),ctx.currentTime,0.12)},380+Math.floor(random()*260));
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
 const title=language==='bn'?'MAYABANDHAN স্ট্যাটাস':language==='hi'?'मायाबंधन स्टेटस':'MAYABANDHAN Status';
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
 viewer.innerHTML='<div class="status-progress" id="statusProgress"><span id="statusProgressFill"></span></div><header class="status-viewer-head"><div id="statusViewerAvatar" class="status-viewer-avatar"></div><div><b id="statusViewerName"></b><small id="statusViewerTime"></small></div><button type="button" id="statusViewerShare" aria-label="'+(language==='bn'?'শেয়ার':language==='hi'?'शेयर करें':'Share')+'" title="'+(language==='bn'?'শেয়ার':language==='hi'?'शेयर करें':'Share')+'" style="border:0;border-radius:10px;padding:8px 12px;background:#ffffff20;color:#fff;font-size:20px;margin-left:auto;margin-right:8px">↗</button><button type="button" id="statusViewerClose" aria-label="'+(language==='bn'?'বন্ধ করুন':language==='hi'?'बंद करें':'Close')+'">×</button></header><div class="status-artwork" id="statusArtwork"><div class="status-orbit status-orbit-one"></div><div class="status-orbit status-orbit-two"></div><div id="statusPortrait" class="status-portrait"></div><div class="status-art-icon" id="statusArtIcon"></div><div class="status-caption" id="statusCaption"></div><small id="statusCategory"></small></div><footer class="status-branding" id="statusBranding"></footer>';
 document.body.append(viewer);applyBrandLanguage();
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
 const cachedKey='maya_ui_i18n_v5_'+targetLanguage;
 const apply=translated=>{
  if(!Array.isArray(translated)||translated.length!==118+coreUiSources.length||translated.some(v=>typeof v!=='string'||!v.trim()))return false;
  romanticAbout[targetLanguage]=translated.slice(0,20);
  localizedStatusLines[targetLanguage]=[translated.slice(20,40),translated.slice(40,60)];
  bios[targetLanguage]=translated.slice(60,80);
  profileCopy[targetLanguage]={title:translated[80],online:translated[81],phone:translated[82],email:translated[83],about:translated[84],copy:translated[85],copied:translated[86]};
  statusMessages[targetLanguage]={no:translated[87],active:translated[88],hint:'Powered by Trader Imran'};
  if(language===targetLanguage)statusCategoryLabel=translated[89];
  localizedUiCopy[targetLanguage]={eyebrow:translated[90],home:translated[91],back:translated[92],clear:translated[93],voice:translated[94],profile:translated[95],wall:translated[96],delete:translated[97]};
  names[targetLanguage]=translated.slice(98,118);
  const core=translated.slice(118);
  words[targetLanguage]={...(words[targetLanguage]||{}),logout:core[0],shareApp:core[1],install:core[2],deleteAccount:core[3],wallTitle:core[4],wallDesc:core[5],wallClose:core[6],title:core[7],subtitle:core[8],privacy:core[9],placeholder:core[10],brand:core[11],foot:core[12],language:core[13],home:core[14],about:core[15],adult:core[16],profileTitle:core[17],phone:core[18],cancelAccount:core[19],addStory:core[20],newStatus:core[21],shareStatus:core[22],live:core[23],liveUsers:core[24],liveSub:core[25],send:core[26],myStory:core[27],viewMyStory:core[28],editName:core[29],storyPlaceholder:core[30],profile:core[31],noStatus:core[32],wallNames:core.slice(33,43),profileUi:{edit:core[43],save:core[44],about:core[45],aboutPlaceholder:core[46],myStories:core[47],addStatus:core[48],newStatus:core[49],shareStatus:core[50],uid:core[51],changeAvatar:core[52],backProfile:core[53],friend:core[54],friendList:core[55],close:core[56],cancel:core[57],online:core[58],offline:core[59]},liveLoadError:core[60],liveEmpty:core[61],liveOfficial:core[62],liveOnline:core[63],liveOffline:core[64],liveStoryAvailable:core[65],liveLikedStory:core[66],liveCommentedStory:core[67],storyDelete:core[68],storyClose:core[69],storyLike:core[70],storyLiked:core[71],storyComment:core[72],storyShare:core[73],storyBrand:core[74],noAbout:core[75],friendRequestSent:core[76],friendRequestReceived:core[77],friendNowFriends:core[78],friendRequestDeclined:core[79],friendRequestWaiting:core[80],friendAccept:core[81],friendReject:core[82]};
  if(language===targetLanguage)applyLanguage();
  return true;
 };
 try{const cached=localStorage.getItem(cachedKey);if(cached&&apply(JSON.parse(cached))){if(language===targetLanguage){renderCards();if(active&&!$('#characterProfile').classList.contains('hidden'))renderCharacterProfile();if(statusViewerChar)renderCharacterStatus();}return}}catch(e){}
 const coreUiSources=["Log out","Share app","Install app","Delete all my chats and data","Chat wallpaper","Choose a background for this character’s chat.","Close","Who would you like to chat with?","Choose your favourite companion","These are AI-powered virtual characters, not real people.","Write what’s on your mind…","Speak your heart, in your language 💗","Love Is Everything is a virtual companion • Be careful sharing personal information","Language","Home","About","18+ mode","My profile","Phone number","Permanently delete account","Add status","Write a status","Share status","Live","Live users","View user profiles and send friend requests","Send","My story","View my story","Change name","Write your status…","Profile","No status yet","Rose Garden","Heartbeat","Love Letter","Moonlight Love","Pink Romance","Sakura Love","Dreamy Hearts","Rose Petal","Starlight Love","Eternal Love","Edit","Save","About","Write something about yourself…","My stories","Add status","New status","Share status","UID","Change avatar","Back to profile","Friend","Friend list","Close","Cancel","Online","Offline","Could not load the user list. Please try again.","There are no other registered users yet.","● Official Account","● Online","○ Offline","● Story available","liked your story","commented on your story","Delete my story","Close","♡ Like","♥ Liked","💬 Comment","↗ Share","MAYABANDHAN Story","No About information yet.","Friend request sent.","🤝 {name} sent you a friend request.","✓ You are friends now.","Friend request was not accepted.","Waiting for a response.","Accept","Reject"];
 const source=[...romanticAbout.en,...localizedStatusLines.en[0],...localizedStatusLines.en[1],...bios.en,'Profile','Online','Phone number','Email address','About','Copy','Copied','No status','This status will be available for {n} more minutes','Active for 10 minutes','YOUR LITTLE WORLD OF CONVERSATIONS','Home','Back','Clear chat','Tap to speak','View status','Chat wallpaper','Delete all my chats and data',...names.en,...coreUiSources];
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
 photo.style.cursor='pointer';photo.setAttribute('role','button');photo.setAttribute('tabindex','0');photo.setAttribute('aria-label',language==='bn'?'স্ট্যাটাস দেখুন':language==='hi'?'स्टेटस देखें':'View status');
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
$('#activeAvatar').setAttribute('aria-label',language==='bn'?'স্ট্যাটাস দেখুন':language==='hi'?'स्टेटस देखें':'View status');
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
let chatSendQueue=[],chatQueueRunning=false;
async function sendChatText(text){
 if(!active||!text)return;
 const item={text,character:active.id,session:chatSessionId,epoch:characterChatEpoch,language};
 const input=$('#messageInput');input.value='';bubble('user',text);
 chatSendQueue.push(item);
 if(chatQueueRunning)return;
 chatQueueRunning=true;busy=true;
 $('#send').disabled=false;
 $('#voiceHold').disabled=true;
 try{
  while(chatSendQueue.length){
   const current=chatSendQueue.shift();
   const typing=document.createElement('div');typing.className='bubble bot typing';typing.setAttribute('role','status');typing.setAttribute('aria-live','polite');
   const avatar=document.createElement('img');avatar.className='typing-avatar';avatar.alt=charName(current.character);avatar.src=current.character>=10?boyAvatarSvg(current.character):girlAvatarSvg(current.character);
   const label=document.createElement('span');label.className='typing-label';label.textContent=typingText();
   const dots=document.createElement('span');dots.className='typing-dots';dots.textContent='…';
   typing.append(avatar,label,dots);
   if(current.epoch===characterChatEpoch&&active?.id===current.character)$('#messages').append(typing);
   try{
    const r=await api('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:uid,character_id:current.character,language:current.language,session_id:current.session,text:current.text})});
    typing.remove();
    if(current.epoch===characterChatEpoch&&active?.id===current.character&&chatSessionId===current.session){bubble('assistant',r.reply);markChatMessagesRead();if(Number.isInteger(r.image_character))bubblePhoto(r.image_character,r.image_index||0)}
   }catch(err){
    typing.remove();
    if(current.epoch===characterChatEpoch&&active?.id===current.character){bubble('assistant',tr('failed'));toast(err.message)}
   }
  }
 }finally{
  chatQueueRunning=false;busy=false;
  $('#send').disabled=false;
  $('#voiceHold').disabled=false;
  if(chatSendQueue.length)sendChatText(chatSendQueue.shift().text);
 }
}
let proactiveTimer=null,proactiveBusy=false;
function stopProactiveConversation(){if(proactiveTimer){clearInterval(proactiveTimer);proactiveTimer=null}proactiveBusy=false}
function startProactiveConversation(){stopProactiveConversation();}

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
const mayaIsStandalone=window.matchMedia('(display-mode: standalone)').matches||window.navigator.standalone===true||new URLSearchParams(window.location.search).get('source')==='pwa';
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
if('serviceWorker'in navigator){
 navigator.serviceWorker.addEventListener('controllerchange',()=>{if(mayaUpdateReloading)return;mayaUpdateReloading=true;if(mayaUpdateBusy)return;location.reload()});
 navigator.serviceWorker.register('/sw.js').then(reg=>{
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

function confirmPermanentDelete(){
 return new Promise(resolve=>{
  const overlay=document.createElement('div');overlay.className='maya-delete-confirm-overlay';overlay.setAttribute('role','dialog');overlay.setAttribute('aria-modal','true');
  let step=1;
  const labels=language==='bn'?{title:'অ্যাকাউন্ট স্থায়ীভাবে মুছবেন?',first:'আপনার লগইন, প্রোফাইল, চ্যাট, বন্ধু এবং সংরক্ষিত তথ্য মুছে ফেলা হবে। পরের ধাপে শেষবার নিশ্চিত করতে হবে।',lastTitle:'শেষবারের মতো নিশ্চিত করুন',last:'এই কাজটি ফেরানো যাবে না। অ্যাকাউন্টের সব তথ্য স্থায়ীভাবে মুছে যাবে। আপনি কি নিশ্চিত?',cancel:'বাতিল',next:'পরবর্তী ধাপ',remove:'স্থায়ীভাবে ডিলিট করুন'}:language==='hi'?{title:'अकाउंट हमेशा के लिए मिटाएँ?',first:'आपका लॉगिन, प्रोफ़ाइल, चैट, दोस्त और सहेजा गया डेटा मिट जाएगा। अगले चरण में अंतिम पुष्टि करनी होगी।',lastTitle:'अंतिम पुष्टि',last:'यह कार्रवाई वापस नहीं की जा सकती। अकाउंट का सारा डेटा हमेशा के लिए मिट जाएगा। क्या आप निश्चित हैं?',cancel:'रद्द करें',next:'अगला चरण',remove:'स्थायी रूप से डिलीट करें'}:{title:'Permanently delete your account?',first:'Your login, profile, chats, friends and saved data will be erased. You must confirm once more on the next screen.',lastTitle:'Final confirmation',last:'This cannot be undone. All account data will be permanently erased. Are you absolutely sure?',cancel:'Cancel',next:'Continue',remove:'Delete permanently'};
  let esc;const finish=value=>{if(esc)document.removeEventListener('keydown',esc);overlay.remove();resolve(value)};
  const render=()=>{overlay.replaceChildren();const card=document.createElement('section');card.className='maya-delete-confirm-card';const title=document.createElement('h2');title.textContent=step===1?labels.title:labels.lastTitle;const body=document.createElement('p');body.textContent=step===1?labels.first:labels.last;const actions=document.createElement('div');actions.className='maya-delete-confirm-actions';const cancel=document.createElement('button');cancel.type='button';cancel.className='maya-delete-cancel';cancel.textContent=labels.cancel;cancel.onclick=()=>finish(false);const next=document.createElement('button');next.type='button';next.className='maya-delete-next';next.textContent=step===1?labels.next:labels.remove;next.onclick=()=>{if(step===1){step=2;render()}else finish(true)};actions.append(cancel,next);card.append(title,body,actions);overlay.appendChild(card)};
  overlay.addEventListener('click',e=>{if(e.target===overlay)finish(false)});esc=e=>{if(e.key==='Escape')finish(false)};document.addEventListener('keydown',esc);document.body.appendChild(overlay);render();
 });
}
async function performPermanentAccountDeletion(button){if(!uid||!(await confirmPermanentDelete()))return;if(button)button.disabled=true;try{await api('/api/account/'+encodeURIComponent(uid),{method:'DELETE'});try{await api('/api/auth/logout',{method:'POST'})}catch(e){}['maya_uid','maya_remember_token','maya_recovery_device_token','maya_name','maya_login_records'].forEach(k=>localStorage.removeItem(k));localStorage.removeItem('maya_profile_avatar_'+uid);sessionStorage.clear();location.reload()}catch(e){if(button)button.disabled=false;toast(e.message||'Could not delete account')}}
$('#cancelAccount')?.addEventListener('click',()=>performPermanentAccountDeletion($('#cancelAccount')));
$('#deleteAccount')?.addEventListener('click',()=>performPermanentAccountDeletion($('#deleteAccount')));async function profilePhotoDataUrl(file){
 let source=null,objectUrl='';
 try{
  if(typeof createImageBitmap==='function')source=await createImageBitmap(file);
 }catch(e){}
 if(!source){
  objectUrl=URL.createObjectURL(file);
  const img=new Image();img.src=objectUrl;
  if(img.decode)await img.decode();else await new Promise((resolve,reject)=>{img.onload=resolve;img.onerror=reject});
  source=img;
 }
 const baseW=source.width||source.naturalWidth||0,baseH=source.height||source.naturalHeight||0;
 if(!baseW||!baseH)throw new Error(language==='bn'?'ছবিটি পড়া যায়নি':language==='hi'?'तस्वीर पढ़ी नहीं जा सकी':'Could not read the image');
 const maxEdge=Math.min(1440,Math.max(baseW,baseH));
 const scale0=Math.min(1,1440/maxEdge);
 let blob=null;
 for(let attempt=0;attempt<9;attempt++){
  const scale=scale0*[1,.92,.84,.76,.68,.60,.54,.48,.42][attempt];
  const canvas=document.createElement('canvas');
  canvas.width=Math.max(1,Math.round(baseW*scale));canvas.height=Math.max(1,Math.round(baseH*scale));
  const ctx=canvas.getContext('2d',{alpha:false});if(!ctx)throw new Error('Image processing is unavailable');
  ctx.fillStyle='#fff';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(source,0,0,canvas.width,canvas.height);
  const quality=[.88,.84,.80,.76,.72,.68,.64,.60,.56][attempt];
  blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',quality));
  if(blob&&blob.size<=2450000)break;
 }
 if(source.close)source.close();if(objectUrl)URL.revokeObjectURL(objectUrl);
 if(!blob||blob.size>2450000)throw new Error(language==='bn'?'ছবির সাইজ কমানো যায়নি। অন্য ছবি দিন।':language==='hi'?'तस्वीर का आकार कम नहीं हुआ। दूसरी तस्वीर चुनें।':'Could not compress this photo. Please choose another.');
 return await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result||''));reader.onerror=()=>reject(new Error('Could not prepare the photo'));reader.readAsDataURL(blob)});
}
function showAvatarChoices(){
 const box=$('#userAvatarChoices'),panel=$('.user-profile-panel'),toggle=$('#userAvatarEdit'),modal=$('#userProfileModal');
 if(!box||!panel||!toggle)return;
 box.replaceChildren();
 const upload=document.createElement('section');upload.className='user-photo-upload';
 const heading=document.createElement('b');heading.className='user-photo-upload-title';heading.textContent=language==='bn'?'নিজের প্রোফাইল ছবি দিন':language==='hi'?'अपनी प्रोफ़ाइल फ़ोटो लगाएँ':'Upload your profile photo';
 const hint=document.createElement('small');hint.className='user-photo-upload-hint';hint.textContent=language==='bn'?'ক্যামেরা, গ্যালারি অথবা ফাইলস থেকে ছবি বেছে নিন':language==='hi'?'कैमरा, गैलरी या फ़ाइलों से तस्वीर चुनें':'Choose a photo from Camera, Gallery or Files';
 const pickers=document.createElement('div');pickers.className='user-photo-pickers';
 let selectedPhoto=null,previewUrl='';
 const preview=document.createElement('div');preview.className='user-photo-preview hidden';
 const previewImage=document.createElement('img');previewImage.alt='Selected profile photo';
 const fileName=document.createElement('small');fileName.className='user-photo-file-name';
 const uploadButton=document.createElement('button');uploadButton.type='button';uploadButton.className='user-photo-upload-confirm';uploadButton.textContent=language==='bn'?'ছবি আপলোড করুন':language==='hi'?'फ़ोटो अपलोड करें':'Upload Photo';
 const status=document.createElement('p');status.className='user-photo-upload-status';status.setAttribute('role','status');
 preview.append(previewImage,fileName,uploadButton,status);
 const labels=[['profilePhotoCamera','📷',language==='bn'?'ক্যামেরা':language==='hi'?'कैमरा':'Camera','environment'],['profilePhotoGallery','🖼️',language==='bn'?'গ্যালারি':language==='hi'?'गैलरी':'Gallery',''],['profilePhotoFiles','📁',language==='bn'?'ফাইলস':language==='hi'?'फ़ाइलें':'Files','']];
 labels.forEach(([id,icon,label,capture])=>{
  const button=document.createElement('label');button.className='user-photo-pick-btn';button.append(document.createTextNode(icon+' '+label));
  const input=document.createElement('input');input.type='file';input.id=id;input.accept=id==='profilePhotoFiles'?'*/*':'image/*';if(capture)input.setAttribute('capture',capture);
  input.addEventListener('change',()=>{
   const file=input.files?.[0];if(!file)return;
   if(!file.type.startsWith('image/')){status.textContent=language==='bn'?'শুধু ছবির ফাইল বেছে নিন':language==='hi'?'केवल तस्वीर चुनें':'Please choose an image file';preview.classList.remove('hidden');return}
   if(file.size>20*1024*1024){status.textContent=language==='bn'?'২০ MB-এর মধ্যে ছবি বেছে নিন':language==='hi'?'20 MB से छोटी तस्वीर चुनें':'Choose a photo under 20 MB';preview.classList.remove('hidden');return}
   selectedPhoto=file;status.textContent='';fileName.textContent=file.name+' · '+(file.size/1024/1024).toFixed(2)+' MB';
   if(previewUrl)URL.revokeObjectURL(previewUrl);previewUrl=URL.createObjectURL(file);previewImage.src=previewUrl;preview.classList.remove('hidden');
   labels.forEach(([otherId])=>{const other=$('#'+otherId);if(other&&other!==input)other.value=''});
  });
  button.appendChild(input);pickers.appendChild(button);
 });
 upload.append(heading,hint,pickers,preview);box.appendChild(upload);
 USER_AVATARS.forEach(emoji=>{
  const btn=document.createElement('button');btn.type='button';btn.className='user-avatar-choice';btn.textContent=emoji;btn.setAttribute('aria-label','Choose '+emoji);
  btn.onclick=async()=>{btn.disabled=true;try{await api('/api/profile/'+encodeURIComponent(uid)+'/avatar-choice',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({avatar:emoji})});localStorage.setItem(avatarStorageKey(),emoji);window.mayaUserAvatarMap=window.mayaUserAvatarMap||{};window.mayaUserAvatarMap[uid]=emoji;renderUserAvatar();if(userStoryOwner?.id===uid&&userStoryViewer&&!userStoryViewer.classList.contains('hidden'))renderUserStory();if(window.liveCachedUsers)renderLiveUsers(window.liveCachedUsers);closeAvatarChoices();toast(language==='bn'?'অ্যাভাটার বদলানো হয়েছে':language==='hi'?'अवतार बदल दिया गया':'Avatar updated')}catch(e){toast(e.message||'Avatar could not be updated')}finally{btn.disabled=false}};
  box.appendChild(btn);
 });
 uploadButton.onclick=async()=>{
  if(!selectedPhoto)return;
  uploadButton.disabled=true;uploadButton.textContent=language==='bn'?'একটু অপেক্ষা করুন… আপলোড হচ্ছে':language==='hi'?'कृपया प्रतीक्षा करें… अपलोड हो रहा है':'Please wait… Uploading';status.textContent='';
  try{
   const dataUrl=await profilePhotoDataUrl(selectedPhoto);
   const result=await api('/api/profile/'+encodeURIComponent(uid)+'/avatar',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({data_url:dataUrl})});
   const avatarUrl=result.avatar_url||'';
   window.mayaOwnReferralIdentity={...(window.mayaOwnReferralIdentity||{}),id:uid,avatar_url:avatarUrl};
   renderUserAvatar();
   if(userStoryOwner?.id===uid&&userStoryViewer&&!userStoryViewer.classList.contains('hidden')){userStoryOwner.avatar_url=avatarUrl;renderUserStory()}
   if(window.mayaLiveCall?.user?.id===uid){window.mayaLiveCall.user.avatar_url=avatarUrl;window.mayaCallUpdateUI?.()}
   window.dispatchEvent(new CustomEvent('maya:profile-avatar-updated',{detail:{user_id:uid,avatar_url:avatarUrl}}));
   if(previewUrl)URL.revokeObjectURL(previewUrl);
   closeAvatarChoices();
   toast(language==='bn'?'প্রোফাইল ছবি আপলোড হয়েছে':language==='hi'?'प्रोफ़ाइल फ़ोटो अपलोड हो गई':'Profile photo uploaded');
  }catch(e){status.textContent=e.message|| (language==='bn'?'ছবি আপলোড করা যায়নি':language==='hi'?'फ़ोटो अपलोड नहीं हुई':'Photo upload failed')}
  finally{uploadButton.disabled=false;uploadButton.textContent=language==='bn'?'ছবি আপলোড করুন':language==='hi'?'फ़ोटो अपलोड करें':'Upload Photo'}
 };
 modal?.classList.add('avatar-open');panel.classList.add('avatar-mode');box.classList.remove('hidden');toggle.textContent='×';toggle.setAttribute('aria-label',language==='bn'?'প্রোফাইলে ফিরে যান':language==='hi'?'प्रोफ़ाइल पर वापस जाएँ':'Back to profile');
}function closeAvatarChoices(){const panel=$('.user-profile-panel'),box=$('#userAvatarChoices'),toggle=$('#userAvatarEdit');panel?.classList.remove('avatar-mode');$('#userProfileModal')?.classList.remove('avatar-open');box?.classList.add('hidden');if(toggle){toggle.textContent='✎';toggle.setAttribute('aria-label',(authLocales[language]||authLocales.bn).changeAvatar||'Change avatar')}}
function openUserProfile(){$('#userProfileModal').classList.remove('hidden');$('#userAvatarChoices').classList.add('hidden');loadUserProfile();refreshMyStories();clearInterval(window.mayaOwnQuizBadgeRefreshTimer);window.mayaOwnQuizBadgeRefreshTimer=setInterval(()=>{if($('#userProfileModal').classList.contains('hidden')){clearInterval(window.mayaOwnQuizBadgeRefreshTimer);return}loadUserProfile().catch(()=>{})},30000)}
$('#userAboutEdit').onclick=()=>{$('#userProfileModal').classList.add('about-edit-open');$('#userAboutInput').classList.remove('hidden');$('#userAboutSave').classList.remove('hidden');$('#userAboutText').classList.add('hidden');$('#userAboutInput').focus()};
$('#userAboutSave').onclick=async()=>{const about=$('#userAboutInput').value.trim();try{await api('/api/profile/'+encodeURIComponent(uid),{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:displayName,about})});$('#userAboutText').textContent=about||window.mayaProfileEmptyAbout||'No About information yet.';$('#userAboutText').classList.remove('hidden');$('#userAboutInput').classList.add('hidden');$('#userAboutSave').classList.add('hidden');$('#userProfileModal').classList.remove('about-edit-open');toast(language==='bn'?'About আপডেট হয়েছে':language==='hi'?'About अपडेट हो गया':'About updated')}catch(e){toast(e.message)}};
$('#userProfilePhotoPreview').onclick=()=>openUserStories(uid,displayName);


$('#userProfileNameEdit').onclick=async()=>{const label=language==='bn'?'নতুন নাম লিখো':language==='hi'?'नया नाम लिखें':'Enter a new name';const next=window.prompt(label,displayName);if(next===null)return;const name=next.trim();if(!name){toast(language==='bn'?'নাম খালি রাখা যাবে না':language==='hi'?'नाम खाली नहीं हो सकता':'Name cannot be empty');return}try{const data=await api('/api/profile/'+encodeURIComponent(uid),{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({name})});displayName=data.name;localStorage.maya_name=displayName;await loadUserProfile();toast(language==='bn'?'নাম বদলে গেছে':language==='hi'?'नाम बदल गया':'Name updated')}catch(e){toast(e.message)}};
async function refreshMyStories(){try{const data=await api('/api/live/status/'+encodeURIComponent(uid));const count=$('#userStoryCount');if(count)count.textContent=String(data.statuses.length)+'/20';const open=$('#userStoryOpen');if(open)open.disabled=!data.statuses.length;const has=!!data.statuses.length;['#userProfileAvatar','#userProfilePhotoPreview'].forEach(sel=>$(sel)?.classList.toggle('has-character-status',has))}catch(e){console.warn('Could not load own stories',e)}}
$('#userAddStatus').onclick=()=>{$('#userStatusComposer').classList.remove('hidden');$('#userStoryInput').focus()};
function closeUserStatusComposer(){$('#userStatusComposer')?.classList.add('hidden')}
$('#userStatusClose').onclick=closeUserStatusComposer;
$('#userStatusComposer').addEventListener('click',e=>{if(e.target.id==='userStatusComposer')closeUserStatusComposer()});
$('#userStoryForm').onsubmit=async e=>{e.preventDefault();const input=$('#userStoryInput'),content=input.value.trim();if(!content)return;try{await api('/api/live/status',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({content,icon:statusDecor[Math.floor(Math.random()*statusDecor.length)],theme:Math.floor(Math.random()*statusPalettes.length)})});input.value='';closeUserStatusComposer();await refreshMyStories();toast(language==='bn'?'স্ট্যাটাস শেয়ার হয়েছে':language==='hi'?'स्टेटस शेयर हो गया':'Status shared')}catch(err){toast(err.message)}};

$('#profileMenuToggle').onclick=openUserProfile;
$('#userAvatarEdit').onclick=()=>$('.user-profile-panel')?.classList.contains('avatar-mode')?closeAvatarChoices():showAvatarChoices();
$('#userProfileClose').onclick=()=>{$('#userStatusComposer')?.classList.add('hidden');closeAvatarChoices();$('#userProfileModal').classList.add('hidden')};
$('#userProfileModal').addEventListener('click',e=>{if(e.target.id==='userProfileModal'){closeAvatarChoices();closeUserStatusComposer();e.currentTarget.classList.add('hidden')}});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){if(!$('#userStatusComposer')?.classList.contains('hidden'))closeUserStatusComposer();else if($('.user-profile-panel')?.classList.contains('avatar-mode'))closeAvatarChoices();else $('#userProfileModal')?.classList.add('hidden')}});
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

function renderInstallGate(selectedGateLanguage){
 const gateLang=selectedGateLanguage||gateUiLanguage||'bn';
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
 const c=copy[gateLang]||copy.bn;
 const gateKickerLabels={bn:'ভালোবাসাই সবকিছু',hi:'प्यार ही सब कुछ है',en:'LOVE IS EVERYTHING',ta:'அன்பே அனைத்தும்',te:'ప్రేమే సర్వస్వం',mr:'प्रेम हेच सर्वस्व',gu:'પ્રેમ જ બધું છે',kn:'ಪ್ರೀತಿಯೇ ಎಲ್ಲವೂ',ml:'സ്നേഹമാണ് എല്ലാം',pa:'ਪਿਆਰ ਹੀ ਸਭ ਕੁਝ ਹੈ',ur:'محبت ہی سب کچھ ہے',or:'ଭଲପାଇବା ହିଁ ସବୁକିଛି',as:'মৰমেই সকলো'};
 const gateKicker=$('#gateKicker');if(gateKicker)gateKicker.textContent=gateKickerLabels[gateLang]||gateKickerLabels.bn;
 const languageLabels={bn:'ভাষা বেছে নিন',hi:'भाषा चुनें',en:'Choose language',ta:'மொழியைத் தேர்ந்தெடுக்கவும்',te:'భాషను ఎంచుకోండి',mr:'भाषा निवडा',gu:'ભાષા પસંદ કરો',kn:'ಭಾಷೆಯನ್ನು ಆಯ್ಕೆಮಾಡಿ',ml:'ഭാഷ തിരഞ്ഞെടുക്കുക',pa:'ਭਾਸ਼ਾ ਚੁਣੋ',ur:'زبان منتخب کریں',or:'ଭାଷା ବାଛନ୍ତୁ',as:'ভাষা বাছনি কৰক'};
 const aboutOptions={"bn":[["মনের কাছের মানুষ","MAYABANDHAN—এমন এক আপন ঠিকানা, যেখানে মনের কথা বলা যায় মন খুলে। গল্প, হাসি, অভিমান, ভালো লাগা আর বন্ধুত্বের নানা রঙে কাটুক আপনার সময়।"],["অনুভূতির বন্ধন","কিছু কথা থাকে, যা সবাইকে বলা যায় না। কিছু অনুভূতি বোঝার জন্য দরকার আপন পরিবেশ। এখানে গল্প, ভালোবাসা, বন্ধুত্ব আর মনের কথা ভাগ করে নিন।"],["নিজের মতো একটা জগৎ","হাসি, গল্প, ভালো লাগা, মিষ্টি অভিমান আর ভালোবাসা—জীবনের সুন্দর মুহূর্তগুলো উপভোগ করুন নিজের মতো করে।"],["একটু অন্যরকম অনুভূতি","ব্যস্ত দিনের মাঝে একটু আনন্দ, একটু গল্প, একটু ভালো লাগা। নতুন অভিজ্ঞতা আর সুন্দর মুহূর্তের জন্য ঘুরে দেখুন MAYABANDHAN।"],["যেখানে মনের কথা আপন","মনের ভেতর জমে থাকা গল্প, স্বপ্ন আর না-বলা কথাগুলোকে দিন একটু জায়গা। নিজের মতো সময় কাটান, অনুভূতি ভাগ করে নিন।"],["গল্পের শুরু হোক আজ","নতুন গল্প, নতুন পরিচয়, মজার আড্ডা আর মনে রাখার মতো মুহূর্ত—প্রতিদিনের একঘেয়েমি ভেঙে শুরু হোক আনন্দের সময়।"],["হাসি আর আড্ডার ঠিকানা","মন ভালো করা কথা, হালকা মজা, মিষ্টি খুনসুটি আর প্রাণখোলা আড্ডায় ভরে উঠুক আপনার অবসর।"],["সম্পর্কের নানা রং","বন্ধুত্ব, বিশ্বাস, যত্ন, ভালোবাসা আর অভিমানের গল্প—সম্পর্কের প্রতিটি অনুভূতিকে নতুনভাবে উপভোগ করুন।"],["আপনার সময়, আপনার মতো","কখনো গল্প করতে ইচ্ছে হলে, কখনো মন হালকা করতে, আবার কখনো শুধু একটু হাসতে—সময় কাটান নিজের পছন্দমতো।"],["প্রতিদিনের ছোট্ট আনন্দ","দিনের শেষে নিজের জন্য রাখুন কিছু সুন্দর মুহূর্ত। গল্প করুন, হাসুন, মনের কথা বলুন—MAYABANDHAN থাকুক আপনার পাশে।"]],"hi":[["दिल के करीब","MAYABANDHAN एक ऐसा अपना-सा ठिकाना है जहाँ दिल की बातें खुलकर कही जा सकती हैं। कहानियों, हँसी, दोस्ती और प्यारे पलों के साथ अपना समय बिताएँ।"],["भावनाओं का रिश्ता","कुछ बातें हर किसी से नहीं कही जातीं। अपनापन भरे माहौल में अपनी कहानियाँ, भावनाएँ, दोस्ती और मन की बातें साझा करें।"],["अपनी पसंद की दुनिया","हँसी, कहानियाँ, अपनापन और प्यार—ज़िंदगी के खूबसूरत पलों का आनंद अपने अंदाज़ में लें।"],["कुछ अलग एहसास","व्यस्त दिन के बीच थोड़ी खुशी, कुछ बातें और अच्छा समय। MAYABANDHAN पर नए अनुभवों का आनंद लें।"],["जहाँ दिल की बात सुनी जाए","मन में छिपी कहानियों, सपनों और अनकही बातों को जगह दें। अपने अंदाज़ में समय बिताएँ और भावनाएँ साझा करें।"],["आज से नई कहानी","नई कहानियाँ, मज़ेदार बातें और यादगार पल—रोज़मर्रा की एकरसता से थोड़ा विराम लें।"],["हँसी और बातचीत","मन खुश करने वाली बातें, हल्की मस्ती और खुलकर गपशप—आपका खाली समय बने और भी प्यारा।"],["रिश्तों के कई रंग","दोस्ती, भरोसा, परवाह, प्यार और रूठने-मनाने की कहानियों को नए अंदाज़ में महसूस करें।"],["आपका समय, आपका अंदाज़","कभी बात करने का मन हो, कभी मन हल्का करना हो या बस मुस्कुराना हो—समय बिताएँ अपनी पसंद से।"],["हर दिन की छोटी खुशी","दिन के अंत में अपने लिए कुछ अच्छे पल रखें। बातें करें, हँसें और दिल की बात कहें।"]],"en":[["Close to the heart","MAYABANDHAN is a warm place to speak freely. Spend time with stories, laughter, friendship, little joys and all the colours of everyday feelings."],["A bond of feelings","Some thoughts are hard to share with everyone. Find a welcoming space for stories, friendship, affection and the things on your mind."],["A world of your own","Laughter, stories, sweet moments and affection—enjoy life's little moments in your own way."],["A different kind of feeling","A little joy, a good story and a pleasant break from a busy day. Explore new experiences with MAYABANDHAN."],["A place for your thoughts","Give your stories, dreams and unspoken thoughts a little space. Take your time and share what is on your mind."],["Let a new story begin","Fresh stories, fun conversations and memorable moments—take a cheerful break from the everyday routine."],["A home for smiles and chats","Enjoy light-hearted talks, playful moments and cheerful conversations that brighten your free time."],["Many colours of connection","Explore stories of friendship, trust, care, affection and the little ups and downs that make relationships special."],["Your time, your way","Whether you feel like talking, clearing your mind or simply smiling, spend a little time just the way you like."],["A little joy every day","Save a few lovely moments for yourself. Share a story, have a laugh and say what is on your mind."]],"ta":[["மனதிற்கு நெருக்கமான இடம்","மனதில் உள்ளதைத் திறந்த மனதுடன் பகிர்ந்து கொள்ளும் அன்பான இடம் MAYABANDHAN. கதைகள், சிரிப்பு, நட்பு மற்றும் இனிய தருணங்களுடன் நேரத்தை மகிழ்ச்சியாகக் கழியுங்கள்."],["உணர்வுகளின் பிணைப்பு","சில எண்ணங்களை எல்லோரிடமும் பகிர முடியாது. கதைகள், நட்பு, அன்பு மற்றும் மனதில் உள்ள உணர்வுகளை இங்கே பகிருங்கள்."],["உங்களுக்கான உலகம்","சிரிப்பு, கதைகள், இனிய தருணங்கள் மற்றும் அன்பு—வாழ்க்கையின் அழகான தருணங்களை உங்கள் விருப்பப்படி அனுபவியுங்கள்."],["மாறுபட்ட ஓர் உணர்வு","பரபரப்பான நாளில் சிறிது மகிழ்ச்சி, சிறு உரையாடல், இனிய ஓய்வு. MAYABANDHAN-இல் புதிய அனுபவங்களை ரசிக்கவும்."],["மனதின் பேச்சுக்கான இடம்","உங்கள் கதைகள், கனவுகள், சொல்லாத எண்ணங்களுக்கு இடம் கொடுங்கள். மனதில் உள்ளதைப் பகிர்ந்து நேரத்தை மகிழுங்கள்."],["இன்றே புதிய கதை தொடங்கட்டும்","புதிய கதைகள், சுவையான உரையாடல்கள், நினைவில் நிற்கும் தருணங்கள்—அன்றாட அலுப்பிலிருந்து சிறு ஓய்வு பெறுங்கள்."],["சிரிப்பும் உரையாடலும்","மனதை மகிழ்விக்கும் பேச்சுகள், சிறு நகைச்சுவை, இனிய உரையாடல்கள் உங்கள் ஓய்வு நேரத்தை அழகாக்கட்டும்."],["உறவுகளின் பல நிறங்கள்","நட்பு, நம்பிக்கை, அக்கறை, அன்பு மற்றும் உறவுகளின் இனிய தருணங்களைப் புதிய விதமாக அனுபவியுங்கள்."],["உங்கள் நேரம், உங்கள் விருப்பம்","பேச வேண்டும் என்றாலும், மனதை இலகுவாக்க வேண்டும் என்றாலும், சிரிக்க வேண்டும் என்றாலும்—உங்கள் விருப்பப்படி நேரம் செலவிடுங்கள்."],["ஒவ்வொரு நாளும் ஒரு சிறு மகிழ்ச்சி","நாளின் முடிவில் உங்களுக்காகச் சில இனிய தருணங்களை வைத்துக் கொள்ளுங்கள். பேசுங்கள், சிரியுங்கள், மனதைப் பகிருங்கள்."]],"te":[["మనసుకు దగ్గరైన చోటు","మనసులోని మాటలను స్వేచ్ఛగా చెప్పుకునే ఆప్యాయమైన చోటు MAYABANDHAN. కథలు, నవ్వులు, స్నేహం, చిన్న చిన్న ఆనందాలతో సమయాన్ని గడపండి."],["భావాల అనుబంధం","కొన్ని మాటలు అందరితో చెప్పలేం. కథలు, స్నేహం, ప్రేమ, మనసులోని భావాలను ఇక్కడ పంచుకోండి."],["మీ సొంత ప్రపంచం","నవ్వులు, కథలు, మధుర క్షణాలు, ఆప్యాయత—జీవితంలోని అందమైన క్షణాలను మీ ఇష్టానుసారం ఆస్వాదించండి."],["కొత్త అనుభూతి","బిజీ రోజులో కాస్త ఆనందం, చిన్న సంభాషణ, మంచి విరామం. MAYABANDHANలో కొత్త అనుభవాలను ఆస్వాదించండి."],["మనసు మాటలకు చోటు","మీ కథలు, కలలు, చెప్పని మాటలకు కొంత చోటివ్వండి. మీ మనసులోని భావాలను పంచుకోండి."],["ఈరోజే కొత్త కథ మొదలు","కొత్త కథలు, సరదా మాటలు, గుర్తుండిపోయే క్షణాలు—రోజువారీ హడావుడి నుంచి కాస్త విరామం తీసుకోండి."],["నవ్వులు, కబుర్ల చిరునామా","మనసును హాయిగా చేసే మాటలు, సరదా కబుర్లు మీ ఖాళీ సమయాన్ని మరింత అందంగా మార్చాలి."],["బంధాల ఎన్నో రంగులు","స్నేహం, నమ్మకం, శ్రద్ధ, ప్రేమ, అలకల కథలను కొత్తగా ఆస్వాదించండి."],["మీ సమయం, మీ ఇష్టం","మాట్లాడాలనిపించినా, మనసు తేలిక చేసుకోవాలనిపించినా, నవ్వాలనిపించినా—మీకు నచ్చినట్లు గడపండి."],["ప్రతిరోజూ చిన్న ఆనందం","రోజు చివర్లో మీకోసం కొన్ని మంచి క్షణాలు ఉంచుకోండి. మాట్లాడండి, నవ్వండి, మనసులోని మాట చెప్పండి."]],"mr":[["मनाच्या जवळचे ठिकाण","मनातल्या गोष्टी मोकळेपणाने सांगण्यासाठी MAYABANDHAN हे आपलेसे ठिकाण आहे. कथा, हसू, मैत्री आणि आनंदी क्षणांसोबत वेळ घालवा."],["भावनांचे नाते","काही गोष्टी प्रत्येकाशी बोलता येत नाहीत. कथा, मैत्री, आपुलकी आणि मनातील भावना येथे व्यक्त करा."],["तुमचे स्वतःचे जग","हसू, गोष्टी, गोड क्षण आणि प्रेम—आयुष्यातील सुंदर क्षणांचा आनंद आपल्या पद्धतीने घ्या."],["एक वेगळा अनुभव","व्यस्त दिवसात थोडा आनंद, गप्पा आणि छान विरंगुळा. MAYABANDHAN सोबत नवे अनुभव घ्या."],["मनातील गोष्टींसाठी जागा","तुमच्या कथा, स्वप्ने आणि न बोललेल्या गोष्टींना थोडी जागा द्या. मन मोकळे करा."],["आज सुरू होऊ द्या नवी गोष्ट","नव्या कथा, मजेदार गप्पा आणि आठवणीत राहणारे क्षण—रोजच्या धावपळीतून थोडा विरंगुळा घ्या."],["हसण्याचे आणि गप्पांचे ठिकाण","मन प्रसन्न करणाऱ्या गप्पा, हलकी मस्ती आणि आनंदी क्षणांनी मोकळा वेळ सुंदर करा."],["नात्यांचे अनेक रंग","मैत्री, विश्वास, काळजी, प्रेम आणि नात्यांमधील छोट्या रुसव्याफुगव्यांचा आनंद घ्या."],["तुमचा वेळ, तुमच्या पद्धतीने","बोलावेसे वाटो, मन हलके करावेसे वाटो किंवा फक्त हसावेसे वाटो—वेळ आपल्या आवडीनुसार घालवा."],["दररोजचा छोटासा आनंद","दिवसाच्या शेवटी स्वतःसाठी काही सुंदर क्षण ठेवा. बोला, हसा आणि मनातले सांगा."]],"gu":[["મનની નજીકનું સ્થાન","મનની વાત ખુલ્લા દિલથી કહેવાનું પોતાનું સ્થાન એટલે MAYABANDHAN. વાતો, હાસ્ય, મિત્રતા અને ખુશીની પળો સાથે સમય વિતાવો."],["લાગણીઓનો સંબંધ","કેટલીક વાતો દરેકને કહી શકાતી નથી. અહીં વાતો, મિત્રતા, લાગણી અને મનની વાતો વહેંચો."],["તમારી પોતાની દુનિયા","હાસ્ય, વાતો, મીઠી પળો અને પ્રેમ—જીવનની સુંદર પળો તમારી રીતે માણો."],["એક અલગ અનુભવ","વ્યસ્ત દિવસમાં થોડો આનંદ, થોડી વાતો અને સરસ વિરામ. MAYABANDHAN સાથે નવા અનુભવો માણો."],["મનની વાતો માટે જગ્યા","તમારી વાતો, સપનાં અને ન કહી શકાયેલી લાગણીઓને થોડી જગ્યા આપો. મનની વાત વહેંચો."],["આજથી નવી વાત શરૂ","નવી વાતો, મજેદાર ગપસપ અને યાદગાર પળો—રોજિંદી દોડધામમાંથી થોડો વિરામ લો."],["હાસ્ય અને વાતોનું સરનામું","મન ખુશ કરે તેવી વાતો, હળવી મસ્તી અને આનંદભરી ગપસપથી ફુરસદનો સમય સુંદર બનાવો."],["સંબંધોના અનેક રંગ","મિત્રતા, વિશ્વાસ, કાળજી, પ્રેમ અને સંબંધોની મીઠી નારાજગીની વાતો માણો."],["તમારો સમય, તમારી રીતે","વાત કરવી હોય, મન હળવું કરવું હોય કે બસ હસવું હોય—તમને ગમે તેમ સમય વિતાવો."],["દરરોજની નાની ખુશી","દિવસના અંતે તમારા માટે થોડી સુંદર પળો રાખો. વાતો કરો, હસો અને મનની વાત કહો."]],"kn":[["ಮನಸ್ಸಿಗೆ ಹತ್ತಿರವಾದ ತಾಣ","ಮನದ ಮಾತುಗಳನ್ನು ಮುಕ್ತವಾಗಿ ಹಂಚಿಕೊಳ್ಳುವ ಆತ್ಮೀಯ ತಾಣ MAYABANDHAN. ಕಥೆಗಳು, ನಗು, ಸ್ನೇಹ ಮತ್ತು ಸಂತಸದ ಕ್ಷಣಗಳೊಂದಿಗೆ ಸಮಯ ಕಳೆಯಿರಿ."],["ಭಾವನೆಗಳ ಬಂಧ","ಕೆಲವು ಮಾತುಗಳನ್ನು ಎಲ್ಲರೊಂದಿಗೂ ಹಂಚಿಕೊಳ್ಳಲು ಸಾಧ್ಯವಿಲ್ಲ. ಕಥೆಗಳು, ಸ್ನೇಹ, ಪ್ರೀತಿ ಮತ್ತು ಮನದ ಭಾವನೆಗಳನ್ನು ಇಲ್ಲಿ ಹಂಚಿಕೊಳ್ಳಿ."],["ನಿಮ್ಮದೇ ಆದ ಲೋಕ","ನಗು, ಕಥೆಗಳು, ಮಧುರ ಕ್ಷಣಗಳು ಮತ್ತು ಪ್ರೀತಿ—ಜೀವನದ ಸುಂದರ ಕ್ಷಣಗಳನ್ನು ನಿಮ್ಮ ರೀತಿಯಲ್ಲಿ ಆನಂದಿಸಿ."],["ಒಂದು ವಿಭಿನ್ನ ಅನುಭವ","ಬಿಡುವಿಲ್ಲದ ದಿನದಲ್ಲಿ ಸ್ವಲ್ಪ ಸಂತೋಷ, ಮಾತುಕತೆ ಮತ್ತು ವಿಶ್ರಾಂತಿ. MAYABANDHAN ಜೊತೆ ಹೊಸ ಅನುಭವಗಳನ್ನು ಪಡೆಯಿರಿ."],["ಮನದ ಮಾತಿಗೆ ಒಂದು ಜಾಗ","ನಿಮ್ಮ ಕಥೆಗಳು, ಕನಸುಗಳು ಮತ್ತು ಹೇಳದ ಮಾತುಗಳಿಗೆ ಸ್ವಲ್ಪ ಜಾಗ ನೀಡಿ. ಮನದ ಭಾವನೆಗಳನ್ನು ಹಂಚಿಕೊಳ್ಳಿ."],["ಇಂದೇ ಹೊಸ ಕಥೆ ಆರಂಭವಾಗಲಿ","ಹೊಸ ಕಥೆಗಳು, ಮೋಜಿನ ಮಾತುಕತೆ ಮತ್ತು ನೆನಪಿನಲ್ಲಿ ಉಳಿಯುವ ಕ್ಷಣಗಳು—ದಿನನಿತ್ಯದ ಗಡಿಬಿಡಿಯಿಂದ ಸ್ವಲ್ಪ ವಿರಾಮ ಪಡೆಯಿರಿ."],["ನಗು ಮತ್ತು ಮಾತುಕತೆಯ ತಾಣ","ಮನಸ್ಸಿಗೆ ಸಂತೋಷ ನೀಡುವ ಮಾತುಗಳು, ಹಾಸ್ಯ ಮತ್ತು ಆತ್ಮೀಯ ಸಂಭಾಷಣೆಗಳಿಂದ ಬಿಡುವಿನ ಸಮಯವನ್ನು ಸುಂದರಗೊಳಿಸಿ."],["ಸಂಬಂಧಗಳ ಹಲವು ಬಣ್ಣಗಳು","ಸ್ನೇಹ, ನಂಬಿಕೆ, ಕಾಳಜಿ, ಪ್ರೀತಿ ಮತ್ತು ಸಂಬಂಧಗಳ ಸಿಹಿ ಮುನಿಸಿನ ಕಥೆಗಳನ್ನು ಆಸ್ವಾದಿಸಿ."],["ನಿಮ್ಮ ಸಮಯ, ನಿಮ್ಮ ರೀತಿಯಲ್ಲಿ","ಮಾತನಾಡಲು, ಮನಸ್ಸು ಹಗುರಗೊಳಿಸಲು ಅಥವಾ ಸುಮ್ಮನೆ ನಗಲು—ನಿಮಗೆ ಇಷ್ಟವಾದಂತೆ ಸಮಯ ಕಳೆಯಿರಿ."],["ಪ್ರತಿದಿನದ ಪುಟ್ಟ ಸಂತೋಷ","ದಿನದ ಕೊನೆಯಲ್ಲಿ ನಿಮಗಾಗಿ ಕೆಲವು ಸುಂದರ ಕ್ಷಣಗಳನ್ನು ಉಳಿಸಿಕೊಳ್ಳಿ. ಮಾತನಾಡಿ, ನಕ್ಕು, ಮನದ ಮಾತು ಹಂಚಿಕೊಳ್ಳಿ."]],"ml":[["മനസ്സിനോട് ചേർന്ന ഇടം","മനസ്സിലുള്ളത് തുറന്നു പറയാൻ സ്വന്തം ഇടം—അതാണ് MAYABANDHAN. കഥകളും ചിരിയും സൗഹൃദവും സന്തോഷ നിമിഷങ്ങളും പങ്കിടൂ."],["വികാരങ്ങളുടെ ബന്ധം","ചില കാര്യങ്ങൾ എല്ലാവരോടും പറയാനാവില്ല. കഥകളും സൗഹൃദവും സ്നേഹവും മനസ്സിലെ ചിന്തകളും ഇവിടെ പങ്കിടൂ."],["നിങ്ങളുടേതായ ലോകം","ചിരിയും കഥകളും മധുര നിമിഷങ്ങളും സ്നേഹവും—ജീവിതത്തിലെ മനോഹര നിമിഷങ്ങൾ നിങ്ങളുടെ രീതിയിൽ ആസ്വദിക്കൂ."],["വ്യത്യസ്തമായൊരു അനുഭവം","തിരക്കേറിയ ദിവസത്തിൽ അല്പം സന്തോഷവും സംസാരവും നല്ലൊരു ഇടവേളയും. MAYABANDHAN-ൽ പുതിയ അനുഭവങ്ങൾ കണ്ടെത്തൂ."],["മനസ്സുതുറക്കാൻ ഒരിടം","നിങ്ങളുടെ കഥകൾക്കും സ്വപ്നങ്ങൾക്കും പറയാതെ പോയ വാക്കുകൾക്കും ഇടം നൽകൂ. മനസ്സിലുള്ളത് പങ്കിടൂ."],["ഇന്ന് പുതിയൊരു കഥ തുടങ്ങാം","പുതിയ കഥകളും രസകരമായ സംസാരവും ഓർമ്മയിൽ നിൽക്കുന്ന നിമിഷങ്ങളും—ദൈനംദിന തിരക്കിൽ നിന്ന് അല്പം മാറിനിൽക്കൂ."],["ചിരിയുടെയും സംസാരത്തിന്റെയും ഇടം","മനസ്സ് സന്തോഷിപ്പിക്കുന്ന സംഭാഷണങ്ങളും ചെറിയ തമാശകളും നിങ്ങളുടെ ഒഴിവുസമയം മനോഹരമാക്കട്ടെ."],["ബന്ധങ്ങളുടെ പല നിറങ്ങൾ","സൗഹൃദം, വിശ്വാസം, കരുതൽ, സ്നേഹം, ചെറിയ പിണക്കങ്ങൾ—ബന്ധങ്ങളുടെ ഭംഗി ആസ്വദിക്കൂ."],["നിങ്ങളുടെ സമയം, നിങ്ങളുടെ ഇഷ്ടം","സംസാരിക്കാനോ മനസ്സ് ലഘൂകരിക്കാനോ ഒന്ന് ചിരിക്കാനോ തോന്നുമ്പോൾ ഇഷ്ടമുള്ള രീതിയിൽ സമയം ചെലവഴിക്കൂ."],["ഓരോ ദിവസവും ചെറിയ സന്തോഷം","ദിവസാവസാനം നിങ്ങൾക്കായി കുറച്ച് നല്ല നിമിഷങ്ങൾ മാറ്റിവെക്കൂ. സംസാരിക്കൂ, ചിരിക്കൂ, മനസ്സ് തുറക്കൂ."]],"pa":[["ਦਿਲ ਦੇ ਨੇੜੇ ਥਾਂ","ਮਨ ਦੀਆਂ ਗੱਲਾਂ ਖੁੱਲ੍ਹ ਕੇ ਸਾਂਝੀਆਂ ਕਰਨ ਲਈ ਆਪਣੀ ਜਿਹੀ ਥਾਂ—MAYABANDHAN। ਕਹਾਣੀਆਂ, ਹਾਸੇ, ਦੋਸਤੀ ਅਤੇ ਖੁਸ਼ੀ ਦੇ ਪਲਾਂ ਨਾਲ ਸਮਾਂ ਬਿਤਾਓ।"],["ਅਹਿਸਾਸਾਂ ਦਾ ਰਿਸ਼ਤਾ","ਕੁਝ ਗੱਲਾਂ ਹਰ ਕਿਸੇ ਨਾਲ ਨਹੀਂ ਸਾਂਝੀਆਂ ਕੀਤੀਆਂ ਜਾਂਦੀਆਂ। ਇੱਥੇ ਕਹਾਣੀਆਂ, ਦੋਸਤੀ, ਪਿਆਰ ਅਤੇ ਮਨ ਦੀਆਂ ਗੱਲਾਂ ਸਾਂਝੀਆਂ ਕਰੋ।"],["ਤੁਹਾਡੀ ਆਪਣੀ ਦੁਨੀਆ","ਹਾਸਾ, ਕਹਾਣੀਆਂ, ਮਿੱਠੇ ਪਲ ਅਤੇ ਪਿਆਰ—ਜ਼ਿੰਦਗੀ ਦੇ ਸੋਹਣੇ ਪਲ ਆਪਣੇ ਅੰਦਾਜ਼ ਵਿੱਚ ਮਾਣੋ।"],["ਇੱਕ ਵੱਖਰਾ ਅਹਿਸਾਸ","ਰੁਝੇਵੇਂ ਭਰੇ ਦਿਨ ਵਿੱਚ ਥੋੜ੍ਹੀ ਖੁਸ਼ੀ, ਕੁਝ ਗੱਲਾਂ ਅਤੇ ਸੋਹਣਾ ਜਿਹਾ ਵਿਰਾਮ। MAYABANDHAN ਨਾਲ ਨਵੇਂ ਤਜਰਬੇ ਮਾਣੋ।"],["ਮਨ ਦੀ ਗੱਲ ਲਈ ਥਾਂ","ਆਪਣੀਆਂ ਕਹਾਣੀਆਂ, ਸੁਪਨਿਆਂ ਅਤੇ ਅਣਕਹੀਆਂ ਗੱਲਾਂ ਨੂੰ ਥਾਂ ਦਿਓ। ਮਨ ਦੀ ਗੱਲ ਸਾਂਝੀ ਕਰੋ।"],["ਅੱਜ ਨਵੀਂ ਕਹਾਣੀ ਸ਼ੁਰੂ ਹੋਵੇ","ਨਵੀਆਂ ਕਹਾਣੀਆਂ, ਮਜ਼ੇਦਾਰ ਗੱਲਾਂ ਅਤੇ ਯਾਦਗਾਰ ਪਲ—ਰੋਜ਼ਾਨਾ ਦੀ ਭੱਜ-ਦੌੜ ਤੋਂ ਥੋੜ੍ਹਾ ਆਰਾਮ ਲਓ।"],["ਹਾਸੇ ਤੇ ਗੱਲਾਂ ਦਾ ਟਿਕਾਣਾ","ਮਨ ਖੁਸ਼ ਕਰਨ ਵਾਲੀਆਂ ਗੱਲਾਂ, ਹਲਕੀ ਮਸਤੀ ਅਤੇ ਪਿਆਰੀ ਗੱਲਬਾਤ ਨਾਲ ਆਪਣਾ ਵਿਹਲਾ ਸਮਾਂ ਸੋਹਣਾ ਬਣਾਓ।"],["ਰਿਸ਼ਤਿਆਂ ਦੇ ਕਈ ਰੰਗ","ਦੋਸਤੀ, ਭਰੋਸਾ, ਪਰਵਾਹ, ਪਿਆਰ ਅਤੇ ਰਿਸ਼ਤਿਆਂ ਦੀਆਂ ਨਿੱਕੀਆਂ-ਨਿੱਕੀਆਂ ਨਾਰਾਜ਼ਗੀਆਂ ਦੀਆਂ ਕਹਾਣੀਆਂ ਮਾਣੋ।"],["ਤੁਹਾਡਾ ਸਮਾਂ, ਤੁਹਾਡੇ ਤਰੀਕੇ ਨਾਲ","ਗੱਲ ਕਰਨ, ਮਨ ਹਲਕਾ ਕਰਨ ਜਾਂ ਸਿਰਫ਼ ਮੁਸਕਰਾਉਣ ਦਾ ਮਨ ਹੋਵੇ—ਸਮਾਂ ਆਪਣੀ ਪਸੰਦ ਨਾਲ ਬਿਤਾਓ।"],["ਹਰ ਦਿਨ ਦੀ ਨਿੱਕੀ ਖੁਸ਼ੀ","ਦਿਨ ਦੇ ਅੰਤ ਵਿੱਚ ਆਪਣੇ ਲਈ ਕੁਝ ਸੋਹਣੇ ਪਲ ਰੱਖੋ। ਗੱਲਾਂ ਕਰੋ, ਹੱਸੋ ਅਤੇ ਮਨ ਦੀ ਗੱਲ ਦੱਸੋ।"]],"ur":[["دل کے قریب جگہ","MAYABANDHAN ایک اپنائیت بھری جگہ ہے جہاں دل کی بات کھل کر کہی جا سکتی ہے۔ کہانیاں، ہنسی، دوستی اور خوشگوار لمحوں کے ساتھ وقت گزاریں۔"],["احساسات کا رشتہ","کچھ باتیں ہر کسی سے نہیں کہی جاتیں۔ یہاں کہانیاں، دوستی، محبت اور دل کے احساسات بانٹیں۔"],["آپ کی اپنی دنیا","ہنسی، کہانیاں، پیارے لمحے اور محبت—زندگی کے خوبصورت لمحات اپنے انداز میں گزاریں۔"],["ایک الگ سا احساس","مصروف دن میں تھوڑی خوشی، چند باتیں اور ایک اچھا وقفہ۔ MAYABANDHAN کے ساتھ نئے تجربات سے لطف اٹھائیں۔"],["دل کی باتوں کے لیے جگہ","اپنی کہانیوں، خوابوں اور ان کہی باتوں کو جگہ دیں۔ اپنے دل کی بات بانٹیں۔"],["آج ایک نئی کہانی شروع ہو","نئی کہانیاں، دلچسپ گفتگو اور یادگار لمحے—روزمرہ کی مصروفیت سے ذرا سا وقفہ لیں۔"],["ہنسی اور گفتگو کا ٹھکانا","دل خوش کرنے والی باتیں، ہلکی پھلکی شرارت اور پیاری گفتگو آپ کے فارغ وقت کو خوبصورت بنائے۔"],["رشتوں کے کئی رنگ","دوستی، بھروسہ، خیال، محبت اور رشتوں کی چھوٹی چھوٹی ناراضیوں کی کہانیوں سے لطف اٹھائیں۔"],["آپ کا وقت، آپ کے انداز میں","بات کرنے، دل ہلکا کرنے یا بس مسکرانے کا دل ہو—اپنی پسند کے مطابق وقت گزاریں۔"],["ہر دن کی چھوٹی خوشی","دن کے اختتام پر اپنے لیے چند خوبصورت لمحے رکھیں۔ بات کریں، ہنسیں اور دل کی بات کہیں۔"]],"or":[["ମନର ନିକଟ ଠିକଣା","ମନର କଥା ଖୋଲି କହିବା ପାଇଁ ଏକ ଆପଣାର ଠିକଣା—MAYABANDHAN। କାହାଣୀ, ହସ, ବନ୍ଧୁତା ଓ ଖୁସିର ମୁହୂର୍ତ୍ତ ସହ ସମୟ କାଟନ୍ତୁ।"],["ଭାବନାର ବନ୍ଧନ","କିଛି କଥା ସମସ୍ତଙ୍କୁ କହିହୁଏ ନାହିଁ। ଏଠାରେ କାହାଣୀ, ବନ୍ଧୁତା, ଭଲପାଇବା ଓ ମନର କଥା ବାଣ୍ଟନ୍ତୁ।"],["ନିଜର ଏକ ଦୁନିଆ","ହସ, କାହାଣୀ, ମଧୁର ମୁହୂର୍ତ୍ତ ଓ ଭଲପାଇବା—ଜୀବନର ସୁନ୍ଦର ମୁହୂର୍ତ୍ତକୁ ନିଜ ଢଙ୍ଗରେ ଉପଭୋଗ କରନ୍ତୁ।"],["ଏକ ନୂଆ ଅନୁଭବ","ବ୍ୟସ୍ତ ଦିନ ମଧ୍ୟରେ ଟିକେ ଖୁସି, କିଛି କଥା ଓ ଭଲ ବିରତି। MAYABANDHAN ସହ ନୂଆ ଅନୁଭବ ପାଆନ୍ତୁ।"],["ମନର କଥା ପାଇଁ ଜାଗା","ଆପଣଙ୍କ କାହାଣୀ, ସ୍ୱପ୍ନ ଓ ଅକୁହା କଥାକୁ ଟିକେ ଜାଗା ଦିଅନ୍ତୁ। ମନର ଭାବନା ବାଣ୍ଟନ୍ତୁ।"],["ଆଜି ନୂଆ କାହାଣୀ ଆରମ୍ଭ ହେଉ","ନୂଆ କାହାଣୀ, ମଜାଦାର କଥା ଓ ସ୍ମରଣୀୟ ମୁହୂର୍ତ୍ତ—ଦୈନନ୍ଦିନ ବ୍ୟସ୍ତତାରୁ ଟିକେ ବିରତି ନିଅନ୍ତୁ।"],["ହସ ଓ କଥାର ଠିକଣା","ମନ ଖୁସି କରୁଥିବା କଥା, ହାଲୁକା ମଜା ଓ ଆନନ୍ଦଦାୟକ ଆଳାପରେ ଅବସରକୁ ସୁନ୍ଦର କରନ୍ତୁ।"],["ସମ୍ପର୍କର ଅନେକ ରଙ୍ଗ","ବନ୍ଧୁତା, ବିଶ୍ୱାସ, ଯତ୍ନ, ଭଲପାଇବା ଓ ସମ୍ପର୍କର ଛୋଟ ଅଭିମାନର କାହାଣୀ ଉପଭୋଗ କରନ୍ତୁ।"],["ଆପଣଙ୍କ ସମୟ, ଆପଣଙ୍କ ଢଙ୍ଗରେ","କଥା ହେବାକୁ, ମନ ହାଲୁକା କରିବାକୁ କିମ୍ବା ହସିବାକୁ ଇଚ୍ଛା ହେଲେ—ନିଜ ପସନ୍ଦରେ ସମୟ କାଟନ୍ତୁ।"],["ପ୍ରତିଦିନର ଛୋଟ ଖୁସି","ଦିନ ଶେଷରେ ନିଜ ପାଇଁ କିଛି ସୁନ୍ଦର ମୁହୂର୍ତ୍ତ ରଖନ୍ତୁ। କଥା ହୁଅନ୍ତୁ, ହସନ୍ତୁ ଓ ମନର କଥା କୁହନ୍ତୁ।"]],"as":[["মনৰ ওচৰৰ ঠাই","মনৰ কথা খুলি ক’ব পৰা আপোন ঠাই—MAYABANDHAN। কাহিনী, হাঁহি, বন্ধুত্ব আৰু আনন্দৰ মুহূৰ্তৰে সময় কটাওক।"],["অনুভূতিৰ বন্ধন","কিছুমান কথা সকলোৰে আগত ক’ব নোৱাৰি। ইয়াত কাহিনী, বন্ধুত্ব, মৰম আৰু মনৰ অনুভূতি ভাগ-বতৰা কৰক।"],["নিজৰ দৰে এখন পৃথিৱী","হাঁহি, কাহিনী, মিঠা মুহূৰ্ত আৰু মৰম—জীৱনৰ সুন্দৰ সময়খিনি নিজৰ ধৰণে উপভোগ কৰক।"],["এটা বেলেগ অনুভৱ","ব্যস্ত দিনটোৰ মাজত অলপ আনন্দ, অলপ কথা আৰু এটা ভাল বিৰতি। MAYABANDHAN-ৰ সৈতে নতুন অভিজ্ঞতা লওক।"],["মনৰ কথাৰ বাবে এখন ঠাই","আপোনাৰ কাহিনী, সপোন আৰু নোকোৱা কথাবোৰৰ বাবে অলপ ঠাই ৰাখক। মনৰ কথা ভাগ-বতৰা কৰক।"],["আজিৰে পৰা নতুন কাহিনী","নতুন কাহিনী, ধেমেলীয়া কথা আৰু মনত ৰৈ যোৱা মুহূৰ্ত—দৈনন্দিন ব্যস্ততাৰ পৰা অলপ বিৰতি লওক।"],["হাঁহি আৰু কথাৰ ঠিকনা","মন ভাল কৰা কথা, অলপ ধেমালি আৰু আনন্দৰ আলাপে আপোনাৰ আজৰি সময় সুন্দৰ কৰক।"],["সম্পৰ্কৰ নানা ৰং","বন্ধুত্ব, বিশ্বাস, যত্ন, মৰম আৰু সম্পৰ্কৰ সৰু সৰু অভিমানৰ কাহিনী উপভোগ কৰক।"],["আপোনাৰ সময়, আপোনাৰ ধৰণে","কথা পাতিবলৈ, মন পাতল কৰিবলৈ বা কেৱল হাঁহিবলৈ মন গ’লে—নিজৰ পছন্দমতে সময় কটাওক।"],["প্ৰতিদিনৰ সৰু আনন্দ","দিনটোৰ শেষত নিজৰ বাবে কেইটামান সুন্দৰ মুহূৰ্ত ৰাখক। কথা পাতক, হাঁহক আৰু মনৰ কথা কওক।"]]};
 const values=[c[0],languageLabels[gateLang]||languageLabels.bn,c[2],c[1],c[4]];
 const gateHint=$('#installGateHint');if(gateHint)gateHint.style.visibility='hidden';
 const ids=['gateTagline','gateLanguageLabel','gateInstallText','installGateHint','gateAboutTitle'];
 ids.forEach((id,i)=>{const el=$('#'+id);if(el)el.textContent=values[i]});
 const list=$('#gateAboutOptions');if(list){list.replaceChildren();(aboutOptions[gateLang]||aboutOptions.bn).forEach(([title,description],index)=>{const article=document.createElement('article');article.className='gate-about-option';const heading=document.createElement('h3');heading.textContent=(index+1)+'. '+title;const paragraph=document.createElement('p');paragraph.textContent=description;article.append(heading,paragraph);list.append(article)});}
 const progressLabel=$('#installGateProgressLabel'),progressDone=$('#installGateProgressDone');
 const progressText={bn:['লোড হচ্ছে…','সম্পন্ন','ইনস্টল সম্পূর্ণ ✓'],hi:['लोड हो रहा है…','पूरा हुआ','इंस्टॉल पूरा हुआ ✓'],en:['Loading…','Complete','Install Complete ✓'],ta:['ஏற்றப்படுகிறது…','முடிந்தது','நிறுவல் முடிந்தது ✓'],te:['లోడ్ అవుతోంది…','పూర్తయింది','ఇన్‌స్టాల్ పూర్తయింది ✓'],mr:['लोड होत आहे…','पूर्ण झाले','इन्स्टॉल पूर्ण झाले ✓'],gu:['લોડ થઈ રહ્યું છે…','પૂર્ણ થયું','ઇન્સ્ટોલ પૂર્ણ થયું ✓'],kn:['ಲೋಡ್ ಆಗುತ್ತಿದೆ…','ಪೂರ್ಣಗೊಂಡಿದೆ','ಇನ್‌ಸ್ಟಾಲ್ ಪೂರ್ಣಗೊಂಡಿದೆ ✓'],ml:['ലോഡ് ചെയ്യുന്നു…','പൂർത്തിയായി','ഇൻസ്റ്റാൾ പൂർത്തിയായി ✓'],pa:['ਲੋਡ ਹੋ ਰਿਹਾ ਹੈ…','ਪੂਰਾ ਹੋਇਆ','ਇੰਸਟਾਲ ਪੂਰਾ ਹੋਇਆ ✓'],ur:['لوڈ ہو رہا ہے…','مکمل','انسٹال مکمل ہوگیا ✓'],or:['ଲୋଡ୍‌ ହେଉଛି…','ସମ୍ପୂର୍ଣ୍ଣ','ଇନଷ୍ଟଲ୍‌ ସମ୍ପୂର୍ଣ୍ଣ ✓'],as:['লোড হৈ আছে…','সম্পূৰ্ণ','ইনষ্টল সম্পূৰ্ণ হ’ল ✓']};
 const pt=progressText[gateLang]||progressText.bn;
 if(progressLabel)progressLabel.textContent=pt[0];
 if(progressDone)progressDone.textContent=pt[2];
 const gate=$('#installGate');if(gate)gate.setAttribute('aria-label',({bn:'MAYABANDHAN ইনস্টলেশন',hi:'MAYABANDHAN इंस्टॉलेशन',en:'MAYABANDHAN installation'}[gateLang]||'MAYABANDHAN installation'));
 const selector=$('#gateLanguage');if(selector)selector.setAttribute('aria-label',languageLabels[gateLang]||languageLabels.en);
 const aboutList=$('#gateAboutOptions');if(aboutList)aboutList.setAttribute('aria-label',({bn:'অ্যাপ সম্পর্কে দশটি বর্ণনা',hi:'ऐप के बारे में दस विवरण',en:'Ten descriptions about the app'}[gateLang]||'App descriptions'));
 const btn=$('#installGateButton');if(btn){btn.hidden=false;btn.style.display='block';btn.innerHTML='<span aria-hidden="true">↓</span> <span id="gateInstallText"></span>';const label=$('#gateInstallText');if(label)label.textContent=c[2]}applyBrandLanguage();
}

window.addEventListener('beforeinstallprompt',e=>{
 e.preventDefault();installPrompt=e;
 const b=$('#installApp');if(b)b.classList.remove('hidden');
 const gate=$('#installGateButton');if(gate){gate.disabled=false;gate.setAttribute('aria-disabled','false')}
});
window.addEventListener('appinstalled',()=>{
 installPrompt=null;localStorage.setItem('maya_pwa_installed','yes');window.mayaGateInstallConfirmed=true;
});
async function promptMayaInstall(){
 const button=$('#installGateButton'),hint=$('#installGateHint');
 if(!button||button.dataset.counting==='yes')return;
 const gateLanguage=gateUiLanguage||'bn';
 const labels={
  bn:{install:'অ্যাপ ইনস্টল করুন',installing:'ইনস্টল হচ্ছে…',loading:'লোড হচ্ছে…',done:'সম্পন্ন',complete:'ইনস্টল সম্পূর্ণ ✓',process:'প্রক্রিয়া সম্পন্ন ✓',aria:'ইনস্টলেশনের অগ্রগতি',ios:'Safari-এর Share বোতাম চাপুন, তারপর “Add to Home Screen” বেছে নিন।',android:'Chrome-এর ⋮ মেনু খুলে “অ্যাপ ইনস্টল করুন” বা “হোম স্ক্রিনে যোগ করুন” চাপুন।',other:'ব্রাউজারের Install আইকন অথবা মেনু থেকে MAYABANDHAN ইনস্টল করুন।',installed:'MAYABANDHAN ইনস্টল হয়েছে। হোম স্ক্রিন থেকে অ্যাপটি খুলুন।'},
  hi:{install:'ऐप इंस्टॉल करें',installing:'इंस्टॉल हो रहा है…',loading:'लोड हो रहा है…',done:'पूरा हुआ',complete:'इंस्टॉल पूरा हुआ ✓',process:'प्रक्रिया पूरी हुई ✓',aria:'इंस्टॉलेशन की प्रगति',ios:'Safari में Share दबाएँ, फिर “Add to Home Screen” चुनें।',android:'Chrome के ⋮ मेनू में “Install app” या “Add to Home screen” चुनें।',other:'ब्राउज़र के Install आइकन या मेनू से MAYABANDHAN इंस्टॉल करें।',installed:'MAYABANDHAN इंस्टॉल हो गया है। इसे होम स्क्रीन से खोलें।'},
  en:{install:'Install the app',installing:'Installing…',loading:'Loading…',done:'Complete',complete:'Install Complete ✓',process:'Done ✓',aria:'Installation progress',ios:'In Safari, tap Share, then choose “Add to Home Screen”.',android:'Open the Chrome ⋮ menu and choose “Install app” or “Add to Home screen”.',other:'Use the browser Install icon or menu to install MAYABANDHAN.',installed:'MAYABANDHAN is installed. Open it from your home screen.'},
  ta:{install:'செயலியை நிறுவவும்',installing:'நிறுவப்படுகிறது…',loading:'ஏற்றப்படுகிறது…',done:'முடிந்தது',complete:'நிறுவல் முடிந்தது ✓',process:'செயல்முறை முடிந்தது ✓',aria:'நிறுவல் முன்னேற்றம்',ios:'Safari-இல் Share என்பதைத் தொட்டு “Add to Home Screen” தேர்ந்தெடுக்கவும்.',android:'Chrome ⋮ மெனுவைத் திறந்து “Install app” அல்லது “Add to Home screen” தேர்ந்தெடுக்கவும்.',other:'உலாவியின் Install குறியீடு அல்லது மெனுவைப் பயன்படுத்தி MAYABANDHAN-ஐ நிறுவவும்.',installed:'MAYABANDHAN நிறுவப்பட்டது. முகப்புத் திரையிலிருந்து திறக்கவும்.'},
  te:{install:'యాప్‌ను ఇన్‌స్టాల్ చేయండి',installing:'ఇన్‌స్టాల్ అవుతోంది…',loading:'లోడ్ అవుతోంది…',done:'పూర్తయింది',complete:'ఇన్‌స్టాల్ పూర్తయింది ✓',process:'ప్రక్రియ పూర్తయింది ✓',aria:'ఇన్‌స్టాలేషన్ పురోగతి',ios:'Safariలో Share నొక్కి “Add to Home Screen” ఎంచుకోండి.',android:'Chrome ⋮ మెనూలో “Install app” లేదా “Add to Home screen” ఎంచుకోండి.',other:'బ్రౌజర్ Install చిహ్నం లేదా మెనూ ద్వారా MAYABANDHANను ఇన్‌స్టాల్ చేయండి.',installed:'MAYABANDHAN ఇన్‌స్టాల్ అయింది. హోమ్ స్క్రీన్ నుంచి తెరవండి.'},
  mr:{install:'ॲप इंस्टॉल करा',installing:'इंस्टॉल होत आहे…',loading:'लोड होत आहे…',done:'पूर्ण झाले',complete:'इन्स्टॉल पूर्ण झाले ✓',process:'प्रक्रिया पूर्ण झाली ✓',aria:'इन्स्टॉलेशनची प्रगती',ios:'Safari मध्ये Share दाबा आणि “Add to Home Screen” निवडा.',android:'Chrome ⋮ मेनूमधून “Install app” किंवा “Add to Home screen” निवडा.',other:'ब्राउझरमधील Install चिन्ह किंवा मेनूमधून MAYABANDHAN इंस्टॉल करा.',installed:'MAYABANDHAN इंस्टॉल झाले आहे. होम स्क्रीनवरून उघडा.'},
  gu:{install:'ઍપ ઇન્સ્ટોલ કરો',installing:'ઇન્સ્ટોલ થઈ રહ્યું છે…',loading:'લોડ થઈ રહ્યું છે…',done:'પૂર્ણ થયું',complete:'ઇન્સ્ટોલ પૂર્ણ થયું ✓',process:'પ્રક્રિયા પૂર્ણ થઈ ✓',aria:'ઇન્સ્ટોલેશન પ્રગતિ',ios:'Safariમાં Share દબાવી “Add to Home Screen” પસંદ કરો.',android:'Chrome ⋮ મેનૂમાં “Install app” અથવા “Add to Home screen” પસંદ કરો.',other:'બ્રાઉઝરના Install ચિહ્ન અથવા મેનૂથી MAYABANDHAN ઇન્સ્ટોલ કરો.',installed:'MAYABANDHAN ઇન્સ્ટોલ થયું છે. હોમ સ્ક્રીન પરથી ખોલો.'},
  kn:{install:'ಆ್ಯಪ್ ಸ್ಥಾಪಿಸಿ',installing:'ಸ್ಥಾಪಿಸಲಾಗುತ್ತಿದೆ…',loading:'ಲೋಡ್ ಆಗುತ್ತಿದೆ…',done:'ಪೂರ್ಣಗೊಂಡಿದೆ',complete:'ಇನ್‌ಸ್ಟಾಲ್ ಪೂರ್ಣಗೊಂಡಿದೆ ✓',process:'ಪ್ರಕ್ರಿಯೆ ಪೂರ್ಣಗೊಂಡಿದೆ ✓',aria:'ಸ್ಥಾಪನೆಯ ಪ್ರಗತಿ',ios:'Safariಯಲ್ಲಿ Share ಒತ್ತಿ “Add to Home Screen” ಆಯ್ಕೆಮಾಡಿ.',android:'Chrome ⋮ ಮೆನುವಿನಲ್ಲಿ “Install app” ಅಥವಾ “Add to Home screen” ಆಯ್ಕೆಮಾಡಿ.',other:'ಬ್ರೌಸರ್‌ನ Install ಚಿಹ್ನೆ ಅಥವಾ ಮೆನುವಿನಿಂದ MAYABANDHAN ಸ್ಥಾಪಿಸಿ.',installed:'MAYABANDHAN ಸ್ಥಾಪಿಸಲಾಗಿದೆ. ಹೋಮ್ ಸ್ಕ್ರೀನ್‌ನಿಂದ ತೆರೆಯಿರಿ.'},
  ml:{install:'ആപ്പ് ഇൻസ്റ്റാൾ ചെയ്യുക',installing:'ഇൻസ്റ്റാൾ ചെയ്യുന്നു…',loading:'ലോഡ് ചെയ്യുന്നു…',done:'പൂർത്തിയായി',complete:'ഇൻസ്റ്റാൾ പൂർത്തിയായി ✓',process:'പ്രക്രിയ പൂർത്തിയായി ✓',aria:'ഇൻസ്റ്റാളേഷൻ പുരോഗതി',ios:'Safari-യിൽ Share അമർത്തി “Add to Home Screen” തിരഞ്ഞെടുക്കുക.',android:'Chrome ⋮ മെനുവിൽ “Install app” അല്ലെങ്കിൽ “Add to Home screen” തിരഞ്ഞെടുക്കുക.',other:'ബ്രൗസറിലെ Install ഐക്കൺ അല്ലെങ്കിൽ മെനു ഉപയോഗിച്ച് MAYABANDHAN ഇൻസ്റ്റാൾ ചെയ്യുക.',installed:'MAYABANDHAN ഇൻസ്റ്റാൾ ചെയ്തു. ഹോം സ്ക്രീനിൽ നിന്ന് തുറക്കുക.'},
  pa:{install:'ਐਪ ਇੰਸਟਾਲ ਕਰੋ',installing:'ਇੰਸਟਾਲ ਹੋ ਰਿਹਾ ਹੈ…',loading:'ਲੋਡ ਹੋ ਰਿਹਾ ਹੈ…',done:'ਪੂਰਾ ਹੋਇਆ',complete:'ਇੰਸਟਾਲ ਪੂਰਾ ਹੋਇਆ ✓',process:'ਪ੍ਰਕਿਰਿਆ ਪੂਰੀ ਹੋਈ ✓',aria:'ਇੰਸਟਾਲੇਸ਼ਨ ਦੀ ਪ੍ਰਗਤੀ',ios:'Safari ਵਿੱਚ Share ਦਬਾਓ, ਫਿਰ “Add to Home Screen” ਚੁਣੋ।',android:'Chrome ⋮ ਮੀਨੂ ਵਿੱਚ “Install app” ਜਾਂ “Add to Home screen” ਚੁਣੋ।',other:'ਬ੍ਰਾਊਜ਼ਰ ਦੇ Install ਨਿਸ਼ਾਨ ਜਾਂ ਮੀਨੂ ਤੋਂ MAYABANDHAN ਇੰਸਟਾਲ ਕਰੋ।',installed:'MAYABANDHAN ਇੰਸਟਾਲ ਹੋ ਗਿਆ ਹੈ। ਹੋਮ ਸਕ੍ਰੀਨ ਤੋਂ ਖੋਲ੍ਹੋ।'},
  ur:{install:'ایپ انسٹال کریں',installing:'انسٹال ہو رہی ہے…',loading:'لوڈ ہو رہا ہے…',done:'مکمل',complete:'انسٹال مکمل ہوگیا ✓',process:'عمل مکمل ہوگیا ✓',aria:'انسٹالیشن کی پیش رفت',ios:'Safari میں Share دبائیں، پھر “Add to Home Screen” منتخب کریں۔',android:'Chrome ⋮ مینو میں “Install app” یا “Add to Home screen” منتخب کریں۔',other:'براؤزر کے Install آئیکن یا مینو سے MAYABANDHAN انسٹال کریں۔',installed:'MAYABANDHAN انسٹال ہوگئی ہے۔ ہوم اسکرین سے کھولیں۔'},
  or:{install:'ଆପ୍‌ ଇନଷ୍ଟଲ୍‌ କରନ୍ତୁ',installing:'ଇନଷ୍ଟଲ୍‌ ହେଉଛି…',loading:'ଲୋଡ୍‌ ହେଉଛି…',done:'ସମ୍ପୂର୍ଣ୍ଣ',complete:'ଇନଷ୍ଟଲ୍‌ ସମ୍ପୂର୍ଣ୍ଣ ✓',process:'ପ୍ରକ୍ରିୟା ସମ୍ପୂର୍ଣ୍ଣ ✓',aria:'ଇନଷ୍ଟଲ୍‌ ପ୍ରଗତି',ios:'Safariରେ Share ଦବାଇ “Add to Home Screen” ବାଛନ୍ତୁ।',android:'Chrome ⋮ ମେନୁରୁ “Install app” କିମ୍ବା “Add to Home screen” ବାଛନ୍ତୁ।',other:'ବ୍ରାଉଜରର Install ଚିହ୍ନ କିମ୍ବା ମେନୁରୁ MAYABANDHAN ଇନଷ୍ଟଲ୍‌ କରନ୍ତୁ।',installed:'MAYABANDHAN ଇନଷ୍ଟଲ୍‌ ହୋଇଛି। ହୋମ୍‌ ସ୍କ୍ରିନ୍‌ରୁ ଖୋଲନ୍ତୁ।'},
  as:{install:'এপ ইনষ্টল কৰক',installing:'ইনষ্টল হৈ আছে…',loading:'লোড হৈ আছে…',done:'সম্পূৰ্ণ',complete:'ইনষ্টল সম্পূৰ্ণ হ’ল ✓',process:'প্ৰক্ৰিয়া সম্পূৰ্ণ হ’ল ✓',aria:'ইনষ্টলৰ অগ্ৰগতি',ios:'Safari-ত Share টিপি “Add to Home Screen” বাছনি কৰক।',android:'Chrome ⋮ মেনুৰ পৰা “Install app” বা “Add to Home screen” বাছনি কৰক।',other:'ব্ৰাউজাৰৰ Install চিহ্ন বা মেনুৰ পৰা MAYABANDHAN ইনষ্টল কৰক।',installed:'MAYABANDHAN ইনষ্টল হৈছে। হোম স্ক্ৰীনৰ পৰা খোলক।'}
 };
 const t=labels[gateLanguage]||labels.bn;
 const manualMessage=/iphone|ipad|ipod/i.test(navigator.userAgent||'')?t.ios:/android/i.test(navigator.userAgent||'')?t.android:t.other;
 button.dataset.counting='yes';button.disabled=true;window.mayaGateInstallConfirmed=false;
 if(hint){hint.style.visibility='hidden';hint.textContent=''}
 let accepted=false,choicePromise=null;
 if(installPrompt){
  const promptEvent=installPrompt;installPrompt=null;
  try{await promptEvent.prompt();choicePromise=promptEvent.userChoice.then(choice=>{accepted=!!choice&&choice.outcome==='accepted'}).catch(()=>{});}
  catch(err){console.warn('PWA install prompt failed:',err)}
 }
 const progress=$('#installGateProgress'),fill=$('#installGateProgressFill'),percent=$('#installGatePercent'),progressLabel=$('#installGateProgressLabel'),done=$('#installGateProgressDone');
 if(progress){progress.hidden=false;progress.setAttribute('aria-label',t.aria);}
 button.textContent=t.installing;
 if(progressLabel)progressLabel.textContent=t.loading;
 for(let value=0;value<=100;value++){
  if(fill)fill.style.width=value+'%';
  if(percent)percent.textContent=value+'%';
  await new Promise(resolve=>setTimeout(resolve,100));
 }
 if(choicePromise)await choicePromise;
 accepted=accepted||window.mayaGateInstallConfirmed===true;
 const completed=accepted?t.complete:t.process;
 if(button){button.textContent=completed;button.disabled=true;}
 if(progressLabel)progressLabel.textContent=t.done;
 if(done){done.hidden=false;done.textContent=completed;}
 if(hint){hint.textContent=accepted?t.installed:manualMessage;hint.style.visibility='visible';}
 button.dataset.counting='no';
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

const installButton=$('#installApp');if(installButton)installButton.addEventListener('click',promptMayaInstall);
const installGateButton=$('#installGateButton');if(installGateButton)installGateButton.addEventListener('click',promptMayaInstall);


const existingAccountMessages={
 bn:'এই নম্বর/ইমেইলে ইতিমধ্যেই অ্যাকাউন্ট আছে। লগইন করুন।',
 hi:'इस नंबर/ईमेल से पहले से अकाउंट मौजूद है। लॉगिन करें।',
 en:'An account already exists with this number/email. Please log in.',
 ta:'இந்த மொபைல் எண்/மின்னஞ்சலுக்கு ஏற்கனவே கணக்கு உள்ளது. உள்நுழையவும்.',
 te:'ఈ మొబైల్ నంబర్/ఇమెయిల్‌తో ఇప్పటికే ఖాతా ఉంది. లాగిన్ చేయండి.',
 mr:'या मोबाईल नंबर/ईमेलसाठी खाते आधीपासून आहे. लॉगिन करा.',
 gu:'આ મોબાઇલ નંબર/ઈમેઇલ સાથે પહેલેથી એકાઉન્ટ છે. લૉગિન કરો.',
 kn:'ಈ ಮೊಬೈಲ್ ಸಂಖ್ಯೆ/ಇಮೇಲ್‌ಗೆ ಈಗಾಗಲೇ ಖಾತೆ ಇದೆ. ಲಾಗಿನ್ ಮಾಡಿ.',
 ml:'ഈ മൊബൈൽ നമ്പർ/ഇമെയിലിന് ഇതിനകം അക്കൗണ്ട് ഉണ്ട്. ലോഗിൻ ചെയ്യുക.',
 pa:'ਇਸ ਮੋਬਾਈਲ ਨੰਬਰ/ਈਮੇਲ ਨਾਲ ਪਹਿਲਾਂ ਹੀ ਖਾਤਾ ਹੈ। ਲੌਗਇਨ ਕਰੋ।',
 ur:'اس موبائل نمبر/ای میل پر پہلے سے اکاؤنٹ موجود ہے۔ لاگ اِن کریں۔',
 or:'ଏହି ମୋବାଇଲ୍ ନମ୍ବର/ଇମେଲ୍‌ରେ ପୂର୍ବରୁ ଆକାଉଣ୍ଟ ଅଛି। ଲଗଇନ୍ କରନ୍ତୁ।',
 as:'এই ম’বাইল নম্বৰ/ইমেইলত ইতিমধ্যে একাউণ্ট আছে। লগইন কৰক।'
};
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
 const w=authLocales[authPageLanguage]||authLocales.bn;
 const put=(id,value)=>{const el=$('#'+id);if(el)el.textContent=value};
 put('authEyebrow',w.tag);put('authHint',w.hint);put('authLoginTab',w.login);put('authRegisterTab',w.register);
 put('authNameLabelText',w.name);put('authIdentifierLabel',w.identifier);put('authPasswordLabel',w.password);put('authNote',w.note);
 put('authLanguageLabel',w.lang);put('authTagline',w.tagline);put('mayaAppUpdateLabel',(updateWords[authPageLanguage]||updateWords.en).label||updateWords.en.label);if(typeof fpText==='function')put('forgotPasswordLink',fpText('link'));
 const input=$('#authIdentifier');if(input)input.placeholder='+91... / name@example.com';
 const sel=$('#authLanguage');if(sel)sel.value=authPageLanguage;
 setAuthMode(authMode);applyBrandLanguage();
}
$('#authLanguage')?.addEventListener('change',e=>{const selected=e.target.value;if(!authLocales[selected])return;if(!['bn','hi','en'].includes(selected)){showComingSoon(selected,'auth');e.target.value=authPageLanguage;return}authPageLanguage=selected;localStorage.setItem('maya_auth_language',selected);localStorage.setItem('maya_gate_language',selected);applyAuthLanguage()});
const authOtpUi={
 bn:{send:'Send OTP',continue:'Continue',label:'OTP এখানে দিন',fab:'এখানে OTP আসবে',title:'আপনার OTP',wait:'অপেক্ষা করুন…',ready:'OTP এসে গেছে। বাটনে চাপ দিয়ে দেখুন।',changed:'নাম, নম্বর বা পাসওয়ার্ড বদলেছে। আবার Send OTP চাপুন।',missing:'OTP আসার পর এখানে লিখুন'},
 hi:{send:'OTP भेजें',continue:'जारी रखें',label:'यहाँ OTP दर्ज करें',fab:'यहाँ OTP आएगा',title:'आपका OTP',wait:'कृपया प्रतीक्षा करें…',ready:'OTP आ गया है। बटन दबाकर देखें।',changed:'नाम, नंबर या पासवर्ड बदल गया। फिर से OTP भेजें।',missing:'OTP आने के बाद यहाँ दर्ज करें'},
 en:{send:'Send OTP',continue:'Continue',label:'Enter OTP here',fab:'OTP will appear here',title:'Your OTP',wait:'Please wait…',ready:'Your OTP is ready. Tap the button to view it.',changed:'Your name, number, or password changed. Send a new OTP.',missing:'Enter the OTP here when it arrives'},
 ta:{send:'OTP அனுப்பு',continue:'தொடரவும்',label:'OTP-ஐ இங்கே உள்ளிடவும்',fab:'OTP',title:'உங்கள் OTP',wait:'காத்திருக்கவும்…',ready:'OTP வந்துவிட்டது. பொத்தானைத் தட்டவும்.',changed:'பெயர், எண் அல்லது கடவுச்சொல் மாறியது. மீண்டும் OTP அனுப்பவும்.',missing:'OTP வந்ததும் இங்கே உள்ளிடவும்'},
 te:{send:'OTP పంపండి',continue:'కొనసాగించండి',label:'OTP ఇక్కడ నమోదు చేయండి',fab:'OTP',title:'మీ OTP',wait:'దయచేసి వేచి ఉండండి…',ready:'OTP వచ్చింది. బటన్‌ను నొక్కి చూడండి.',changed:'పేరు, నంబర్ లేదా పాస్‌వర్డ్ మారింది. మళ్లీ OTP పంపండి.',missing:'OTP వచ్చిన తర్వాత ఇక్కడ నమోదు చేయండి'},
 mr:{send:'OTP पाठवा',continue:'पुढे जा',label:'OTP येथे टाका',fab:'OTP',title:'तुमचा OTP',wait:'कृपया थांबा…',ready:'OTP आला आहे. बटण दाबून पाहा.',changed:'नाव, क्रमांक किंवा पासवर्ड बदलला. पुन्हा OTP पाठवा.',missing:'OTP आल्यावर येथे टाका'},
 gu:{send:'OTP મોકલો',continue:'ચાલુ રાખો',label:'OTP અહીં દાખલ કરો',fab:'OTP',title:'તમારો OTP',wait:'કૃપા કરીને રાહ જુઓ…',ready:'OTP આવી ગયો છે. બટન દબાવી જુઓ.',changed:'નામ, નંબર અથવા પાસવર્ડ બદલાયો. ફરી OTP મોકલો.',missing:'OTP આવ્યા પછી અહીં દાખલ કરો'},
 kn:{send:'OTP ಕಳುಹಿಸಿ',continue:'ಮುಂದುವರಿಸಿ',label:'OTP ಅನ್ನು ಇಲ್ಲಿ ನಮೂದಿಸಿ',fab:'OTP',title:'ನಿಮ್ಮ OTP',wait:'ದಯವಿಟ್ಟು ಕಾಯಿರಿ…',ready:'OTP ಬಂದಿದೆ. ಬಟನ್ ಒತ್ತಿ ನೋಡಿ.',changed:'ಹೆಸರು, ಸಂಖ್ಯೆ ಅಥವಾ ಪಾಸ್‌ವರ್ಡ್ ಬದಲಾಗಿದೆ. ಮತ್ತೆ OTP ಕಳುಹಿಸಿ.',missing:'OTP ಬಂದ ನಂತರ ಇಲ್ಲಿ ನಮೂದಿಸಿ'},
 ml:{send:'OTP അയയ്ക്കുക',continue:'തുടരുക',label:'OTP ഇവിടെ നൽകുക',fab:'OTP',title:'നിങ്ങളുടെ OTP',wait:'ദയവായി കാത്തിരിക്കുക…',ready:'OTP എത്തി. ബട്ടൺ അമർത്തി നോക്കൂ.',changed:'പേര്, നമ്പർ അല്ലെങ്കിൽ പാസ്‌വേഡ് മാറി. വീണ്ടും OTP അയയ്ക്കുക.',missing:'OTP വന്ന ശേഷം ഇവിടെ നൽകുക'},
 pa:{send:'OTP ਭੇਜੋ',continue:'ਜਾਰੀ ਰੱਖੋ',label:'OTP ਇੱਥੇ ਦਰਜ ਕਰੋ',fab:'OTP',title:'ਤੁਹਾਡਾ OTP',wait:'ਕਿਰਪਾ ਕਰਕੇ ਉਡੀਕ ਕਰੋ…',ready:'OTP ਆ ਗਿਆ ਹੈ। ਬਟਨ ਦਬਾ ਕੇ ਵੇਖੋ।',changed:'ਨਾਮ, ਨੰਬਰ ਜਾਂ ਪਾਸਵਰਡ ਬਦਲ ਗਿਆ। ਮੁੜ OTP ਭੇਜੋ।',missing:'OTP ਆਉਣ ਤੋਂ ਬਾਅਦ ਇੱਥੇ ਦਰਜ ਕਰੋ'},
 ur:{send:'OTP بھیجیں',continue:'جاری رکھیں',label:'OTP یہاں درج کریں',fab:'OTP',title:'آپ کا OTP',wait:'براہِ کرم انتظار کریں…',ready:'OTP آ گیا ہے۔ بٹن دبا کر دیکھیں۔',changed:'نام، نمبر یا پاس ورڈ بدل گیا۔ دوبارہ OTP بھیجیں۔',missing:'OTP آنے کے بعد یہاں درج کریں'},
 or:{send:'OTP ପଠାନ୍ତୁ',continue:'ଜାରି ରଖନ୍ତୁ',label:'OTP ଏଠାରେ ଦିଅନ୍ତୁ',fab:'OTP',title:'ଆପଣଙ୍କ OTP',wait:'ଦୟାକରି ଅପେକ୍ଷା କରନ୍ତୁ…',ready:'OTP ଆସିଗଲା। ବଟନ୍ ଦବାଇ ଦେଖନ୍ତୁ।',changed:'ନାମ, ନମ୍ବର କିମ୍ବା ପାସୱାର୍ଡ ବଦଳିଛି। ପୁଣି OTP ପଠାନ୍ତୁ।',missing:'OTP ଆସିବା ପରେ ଏଠାରେ ଦିଅନ୍ତୁ'},
 as:{send:'OTP পঠিয়াওক',continue:'আগবাঢ়ক',label:'OTP ইয়াত দিয়ক',fab:'OTP',title:'আপোনাৰ OTP',wait:'অনুগ্ৰহ কৰি অপেক্ষা কৰক…',ready:'OTP আহি গৈছে। বুটামত টিপি চাওক।',changed:'নাম, নম্বৰ বা পাছৱৰ্ড সলনি হৈছে। পুনৰ OTP পঠিয়াওক।',missing:'OTP অহাৰ পিছত ইয়াত দিয়ক'}
};
let authRegistrationOtpReady=false,authRegistrationOtpValue='',authOtpRevealTimer=null,authRegistrationOtpSnapshot='';
function authOtpText(key){return (authOtpUi[authPageLanguage]||authOtpUi.en)[key]||authOtpUi.en[key]}
function playOtpNotification(){try{const C=window.AudioContext||window.webkitAudioContext;if(!C)return;const c=new C();const now=c.currentTime;[880,1320].forEach((f,i)=>{const o=c.createOscillator(),g=c.createGain();o.type='sine';o.frequency.value=f;g.gain.setValueAtTime(.0001,now+i*.12);g.gain.exponentialRampToValueAtTime(.12,now+i*.12+.025);g.gain.exponentialRampToValueAtTime(.0001,now+i*.12+.22);o.connect(g);g.connect(c.destination);o.start(now+i*.12);o.stop(now+i*.12+.24)});setTimeout(()=>c.close(),700)}catch(e){}}
function resetAuthRegistrationOtp(){
 if(authOtpRevealTimer){clearTimeout(authOtpRevealTimer);authOtpRevealTimer=null}
 authRegistrationOtpReady=false;authRegistrationOtpValue='';authRegistrationOtpSnapshot='';$('#authOtpFab')?.classList.remove('otp-ready');
 $('#authOtpLabelWrap')?.classList.add('hidden');$('#authOtpFab')?.classList.add('hidden');$('#authOtpPopup')?.classList.add('hidden');$('#authOtpDot')?.classList.add('hidden');
 if($('#authOtp'))$('#authOtp').value='';
 const shown=$('#authOtpValue');if(shown)shown.textContent='••••';if($('#authOtpFabText'))$('#authOtpFabText').textContent=authOtpText('fab');
 const hint=$('#authOtpPopupHint');if(hint)hint.textContent=authOtpText('wait');
}
function setAuthMode(mode){
 authMode=mode;
 const reg=mode==='register';
 $('#authNameLabel').classList.toggle('hidden',!reg);
 $('#authName').required=reg;
 $('#authPassword').minLength=reg?8:1;
 $('#authPassword').autocomplete=reg?'new-password':'current-password';
 const authCopy=authLocales[authPageLanguage]||authLocales.bn;
 $('#authSubmit').textContent=reg?authOtpText(authRegistrationOtpReady?'continue':'send'):authCopy.login;
 $('#authLoginTab').classList.toggle('selected',!reg);
 $('#authRegisterTab').classList.toggle('selected',reg);
 if(!reg)resetAuthRegistrationOtp();
 else{
  $('#authOtpFab')?.classList.remove('hidden');
  if($('#authOtpLabel'))$('#authOtpLabel').textContent=authOtpText('label');
 }
 if($('#authOtpFabText'))$('#authOtpFabText').textContent=authOtpText('fab');
 if($('#authOtpPopupTitle'))$('#authOtpPopupTitle').textContent=authOtpText('title');
}
$('#authLoginTab').onclick=()=>{setAuthMode('login');$('#authError').textContent=''};
$('#authRegisterTab').onclick=()=>{setAuthMode('register');$('#authError').textContent=''};
(function enableOtpFabDrag(){
 const b=$('#authOtpFab');if(!b||b.dataset.dragReady)return;b.dataset.dragReady='1';let sx=0,sy=0,ox=0,oy=0,pid=null,moved=false;
 const place=(x,y)=>{b.style.setProperty('left',x+'px','important');b.style.setProperty('top',y+'px','important');b.style.setProperty('right','auto','important');b.style.setProperty('bottom','auto','important')};
 const clamp=(x,y)=>({x:Math.max(0,Math.min(innerWidth-b.offsetWidth,x)),y:Math.max(0,Math.min(innerHeight-b.offsetHeight,y))});
 try{const saved=JSON.parse(localStorage.getItem('maya_otp_fab_pos')||'null');if(saved&&Number.isFinite(saved.x)&&Number.isFinite(saved.y)){const p=clamp(saved.x,saved.y);place(p.x,p.y)}}catch(e){}
 b.style.setProperty('touch-action','none','important');
 b.addEventListener('pointerdown',e=>{if(e.button!==undefined&&e.button!==0)return;pid=e.pointerId;sx=e.clientX;sy=e.clientY;const r=b.getBoundingClientRect();ox=r.left;oy=r.top;moved=false;try{b.setPointerCapture(pid)}catch(err){}});
 b.addEventListener('pointermove',e=>{if(pid!==e.pointerId)return;const dx=e.clientX-sx,dy=e.clientY-sy;if(!moved&&Math.hypot(dx,dy)<4)return;moved=true;const p=clamp(ox+dx,oy+dy);place(p.x,p.y);e.preventDefault()});
 const end=e=>{if(pid!==e.pointerId)return;if(moved){const r=b.getBoundingClientRect();localStorage.setItem('maya_otp_fab_pos',JSON.stringify({x:r.left,y:r.top}));b.dataset.dragged='1'}pid=null};
 b.addEventListener('pointerup',end);b.addEventListener('pointercancel',end);
 b.addEventListener('click',e=>{if(b.dataset.dragged==='1'){e.preventDefault();e.stopImmediatePropagation();b.dataset.dragged='0'}},true);
})();
// OTP is displayed directly on the floating button; no popup click is needed.
$('#authOtpPopup')?.addEventListener('click',e=>{if(e.target===$('#authOtpPopup'))$('#authOtpPopup').classList.add('hidden')});
$('#authForm').addEventListener('submit',async e=>{
 e.preventDefault();
 $('#authError').textContent='';
 const submit=$('#authSubmit'),identifier=$('#authIdentifier').value.trim(),password=$('#authPassword').value;
 submit.disabled=true;submit.textContent=authOtpText('wait');
 try{
  let result;
  if(authMode==='register'&&!authRegistrationOtpReady){
   result=await api('/api/auth/register/request-otp',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({identifier,password,name:$('#authName').value.trim(),language})});
   authRegistrationOtpValue=result.otp;authRegistrationOtpReady=true;
   authRegistrationOtpSnapshot=JSON.stringify({identifier,password,name:$('#authName').value.trim(),language});
   $('#authOtpLabelWrap').classList.remove('hidden');$('#authOtpFab').classList.remove('hidden');$('#authOtpFab').classList.remove('otp-ready');$('#authOtpDot').classList.add('hidden');
   $('#authOtpLabel').textContent=authOtpText('label');$('#authOtpFabText').textContent=authOtpText('fab');$('#authOtpPopupTitle').textContent=authOtpText('title');
   const popupHint=$('#authOtpPopupHint');if(popupHint)popupHint.textContent=authOtpText('wait');
   $('#authSubmit').textContent=authOtpText('continue');
   const delay=5000+Math.floor(Math.random()*3001);
   authOtpRevealTimer=setTimeout(()=>{if(authRegistrationOtpReady){$('#authOtpFabText').textContent=authRegistrationOtpValue;$('#authOtp').value=authRegistrationOtpValue;$('#authOtpValue').textContent='••••';$('#authOtpPopup')?.classList.add('hidden');$('#authOtpDot').classList.remove('hidden');$('#authOtpFab').classList.add('otp-ready');playOtpNotification()}authOtpRevealTimer=null},delay);
   $('#authError').textContent='';
   return;
  }
  if(authMode==='register'){
   const snapshot=JSON.stringify({identifier,password,name:$('#authName').value.trim(),language});
   if(snapshot!==authRegistrationOtpSnapshot){resetAuthRegistrationOtp();setAuthMode('register');throw Error(authOtpText('changed'))}
   const otp=$('#authOtp').value.trim();
   if(!/^\d{4}$/.test(otp))throw Error(authOtpText('missing'));
   result=await api('/api/auth/register/verify-otp',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({identifier,otp})});
  }else{
   result=await api('/api/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({identifier,password,language})});
  }
  localStorage.setItem('maya_pwa_install_marker_v1',window.crypto?.randomUUID?.()||('pwa-'+Date.now()+'-'+Math.random().toString(36).slice(2)));saveMayaLoginRecord(identifier,authMode);uid=result.user_id;localStorage.maya_uid=uid;if(result.remember_token)localStorage.setItem('maya_remember_token',result.remember_token);if(result.recovery_device_token)saveRecoveryTokenForIdentifier(identifier,result.recovery_device_token);displayName=result.name||friendFallback();localStorage.maya_name=displayName;
  $('#authOtpPopup').classList.add('hidden');resetAuthRegistrationOtp();
  $('#authView').classList.add('hidden');$('#logoutBtn').classList.remove('hidden');
  await init();
 }catch(err){const msg=String(err.message||'');const duplicate=authMode==='register'&&(err.status===409||/(already|exist|registered|duplicate|আগে থেকেই|ইতিমধ্যে|অ্যাকাউন্ট আছে|पहले से|ஏற்கனவே|ఇప్పటికే)/i.test(msg));if(duplicate){const notice=existingAccountMessages[authPageLanguage]||existingAccountMessages.en;setAuthMode('login');$('#authError').textContent=notice;$('#authIdentifier').value=identifier;$('#authPassword').focus()}else $('#authError').textContent=msg||localizedRequestError('')||(authLocales[authPageLanguage]||authLocales.bn).error}
 finally{submit.disabled=false;if(authMode==='register')submit.textContent=authOtpText(authRegistrationOtpReady?'continue':'send');else setAuthMode(authMode)}
});

const forgotLocales={
bn:{link:'পাসওয়ার্ড ভুলে গেছেন?',title:'পাসওয়ার্ড পুনরুদ্ধার',phone:'মোবাইল নম্বর / ইমেইল',ok:'ওকে',cancel:'বাতিল',send:'OTP সফলভাবে তৈরি হয়েছে',wrongNumber:'ভুল নম্বর/ইমেইল অথবা এই ডিভাইসে আগে লগইন করা হয়নি',otpLabel:'এখানে OTP লিখুন',fab:'এখানে OTP আসবে',otpPopup:'আপনার OTP',verify:'OTP যাচাই করুন',verifyRight:'সঠিক OTP — যাচাই সম্পন্ন',wrongOtp:'ভুল OTP',newPassword:'নতুন পাসওয়ার্ড',confirmPassword:'কনফার্ম পাসওয়ার্ড',mismatch:'পাসওয়ার্ড মিলছে না',changed:'পাসওয়ার্ড সফলভাবে পরিবর্তন হয়েছে',wait:'অপেক্ষা করুন…',min:'পাসওয়ার্ড কমপক্ষে ৮ অক্ষরের হতে হবে'},
hi:{link:'पासवर्ड भूल गए?',title:'पासवर्ड रीसेट',phone:'मोबाइल नंबर / ईमेल',ok:'ठीक है',cancel:'रद्द करें',send:'OTP सफलतापूर्वक बनाया गया',wrongNumber:'गलत नंबर/ईमेल या इस डिवाइस पर पहले लॉगिन नहीं किया गया',otpLabel:'यहाँ OTP दर्ज करें',fab:'OTP यहाँ आएगा',otpPopup:'आपका OTP',verify:'OTP सत्यापित करें',verifyRight:'सही OTP — सत्यापन पूरा',wrongOtp:'गलत OTP',newPassword:'नया पासवर्ड',confirmPassword:'पासवर्ड की पुष्टि करें',mismatch:'पासवर्ड मेल नहीं खाते',changed:'पासवर्ड सफलतापूर्वक बदल दिया गया',wait:'कृपया प्रतीक्षा करें…',min:'पासवर्ड कम से कम 8 अक्षरों का होना चाहिए'},
en:{link:'Forgot Password?',title:'Reset Password',phone:'Mobile number / Email',ok:'OK',cancel:'Cancel',send:'OTP generated successfully',wrongNumber:'Wrong number/email or this device has not logged in to this account before',otpLabel:'Enter OTP here',fab:'OTP will appear here',otpPopup:'Your OTP',verify:'Verify OTP',verifyRight:'Correct OTP — verified',wrongOtp:'Wrong OTP',newPassword:'New Password',confirmPassword:'Confirm Password',mismatch:'Passwords do not match',changed:'Password successfully changed',wait:'Please wait…',min:'Password must be at least 8 characters'}
};
function fpText(key){const pack=forgotLocales[authPageLanguage]||forgotLocales.en;return pack[key]??forgotLocales.en[key]??key}
function fpStatus(message,good=false){const el=$('#forgotStatus');if(el){el.textContent=message;el.classList.toggle('success',good)}}
let fpRevealTimer=null;
function fpReset(){if(fpRevealTimer){clearTimeout(fpRevealTimer);fpRevealTimer=null}['forgotPhone','forgotOtp','forgotNewPassword','forgotConfirmPassword'].forEach(id=>{const el=$('#'+id);if(el)el.value=''});$('#forgotOtpForm').classList.add('hidden');$('#forgotPasswordForm').classList.add('hidden');$('#forgotOtpFab').classList.add('hidden');$('#forgotOtpPopup').classList.add('hidden');$('#forgotOtpDot').classList.add('hidden');$('#forgotOtpValue').textContent='••••';$('#forgotOtpFabText').textContent=fpText('fab');if($('#forgotOtp'))$('#forgotOtp').value='';fpStatus('')}
function openForgotPassword(){$('#authCard').classList.add('hidden');$('#forgotPasswordView').classList.remove('hidden');fpReset();$('#forgotTitle').textContent=fpText('title');$('#forgotPhoneLabel').textContent=fpText('phone');$('#forgotPhoneOk').textContent=fpText('ok');$('#forgotCancel').textContent=fpText('cancel');$('#forgotOtpLabel').textContent=fpText('otpLabel');$('#forgotVerifyButton').textContent=fpText('verify');$('#forgotOtpFabText').textContent=fpText('fab');$('#forgotOtpPopupTitle').textContent=fpText('otpPopup');$('#forgotNewPasswordLabel').textContent=fpText('newPassword');$('#forgotConfirmPasswordLabel').textContent=fpText('confirmPassword');$('#forgotPasswordOk').textContent=fpText('ok');$('#forgotPhone').focus()}
function closeForgotPassword(){$('#forgotPasswordView').classList.add('hidden');$('#authCard').classList.remove('hidden');fpReset();setAuthMode('login')}
$('#forgotPasswordLink')?.addEventListener('click',openForgotPassword);
$('#forgotCancel')?.addEventListener('click',closeForgotPassword);
$('#forgotPhoneForm')?.addEventListener('submit',async e=>{e.preventDefault();const identifier=$('#forgotPhone').value.trim(),btn=$('#forgotPhoneOk');btn.disabled=true;btn.textContent=fpText('wait');try{const result=await api('/api/auth/forgot/request',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({identifier})});$('#forgotOtpForm').classList.remove('hidden');if(fpRevealTimer)clearTimeout(fpRevealTimer);fpRevealTimer=setTimeout(()=>{if(!$('#forgotPasswordView').classList.contains('hidden')){$('#forgotOtpValue').textContent='••••';$('#forgotOtpFabText').textContent=result.otp;$('#forgotOtp').value=result.otp;$('#forgotOtpFab').classList.remove('hidden');$('#forgotOtpDot').classList.remove('hidden');playOtpNotification();fpStatus(fpText('send'),true)}fpRevealTimer=null},7000)}catch(err){fpStatus(err.message||fpText('wrongNumber'))}finally{btn.disabled=false;btn.textContent=fpText('ok')}});
let fpPointer=null,fpDragged=false,fpSuppressClick=false;const fpFab=$('#forgotOtpFab');
fpFab?.addEventListener('pointerdown',e=>{fpPointer={x:e.clientX,y:e.clientY,left:fpFab.getBoundingClientRect().left,top:fpFab.getBoundingClientRect().top};fpDragged=false;fpFab.setPointerCapture(e.pointerId)});
fpFab?.addEventListener('pointermove',e=>{if(!fpPointer)return;const dx=e.clientX-fpPointer.x,dy=e.clientY-fpPointer.y;if(Math.abs(dx)>5||Math.abs(dy)>5)fpDragged=true;if(fpDragged){fpFab.style.left=Math.max(4,Math.min(innerWidth-fpFab.offsetWidth-4,fpPointer.left+dx))+'px';fpFab.style.top=Math.max(4,Math.min(innerHeight-fpFab.offsetHeight-4,fpPointer.top+dy))+'px';fpFab.style.right='auto';fpFab.style.bottom='auto'}});
fpFab?.addEventListener('pointerup',()=>{fpPointer=null;if(fpDragged){fpSuppressClick=true;setTimeout(()=>{fpSuppressClick=false;fpDragged=false},250)}});
fpFab?.addEventListener('click',e=>{if(fpDragged||fpSuppressClick){e.preventDefault();e.stopPropagation()}});
$('#forgotOtpPopup')?.addEventListener('click',e=>{if(e.target===$('#forgotOtpPopup'))$('#forgotOtpPopup').classList.add('hidden')});
$('#forgotOtpPopupCard')?.addEventListener('click',e=>e.stopPropagation());
let fpPopupDrag=null;$('#forgotOtpPopupCard')?.addEventListener('pointerdown',e=>{fpPopupDrag={x:e.clientX,y:e.clientY};e.currentTarget.setPointerCapture(e.pointerId)});
$('#forgotOtpPopupCard')?.addEventListener('pointermove',e=>{if(!fpPopupDrag)return;const dx=e.clientX-fpPopupDrag.x,dy=e.clientY-fpPopupDrag.y;if(Math.abs(dx)+Math.abs(dy)>2)e.currentTarget.style.transform='translate('+dx+'px,'+dy+'px)'});
$('#forgotOtpPopupCard')?.addEventListener('pointerup',()=>{fpPopupDrag=null});
$('#forgotOtpForm')?.addEventListener('submit',async e=>{e.preventDefault();const btn=$('#forgotVerifyButton');btn.disabled=true;btn.textContent=fpText('wait');try{await api('/api/auth/forgot/verify',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({identifier:$('#forgotPhone').value.trim(),otp:$('#forgotOtp').value.trim()})});fpStatus(fpText('verifyRight'),true);$('#forgotPasswordForm').classList.remove('hidden');$('#forgotOtpPopup').classList.add('hidden')}catch(err){fpStatus(err.message||fpText('wrongOtp'))}finally{btn.disabled=false;btn.textContent=fpText('verify')}});
$('#forgotPasswordForm')?.addEventListener('submit',async e=>{e.preventDefault();const password=$('#forgotNewPassword').value,confirm=$('#forgotConfirmPassword').value;if(password.length<8){fpStatus(fpText('min'));return}if(password!==confirm){fpStatus(fpText('mismatch'));return}const btn=$('#forgotPasswordOk');btn.disabled=true;btn.textContent=fpText('wait');try{await api('/api/auth/forgot/complete',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({identifier:$('#forgotPhone').value.trim(),password,confirm_password:confirm})});fpStatus(fpText('changed'),true);const completedIdentifier=$('#forgotPhone').value.trim();setTimeout(()=>{closeForgotPassword();$('#authIdentifier').value=completedIdentifier;$('#authPassword').value=''},1400)}catch(err){fpStatus(err.message||fpText('mismatch'))}finally{btn.disabled=false;btn.textContent=fpText('ok')}});

const logoutConfirmLocales={
 bn:{cancel:'বাতিল',ok:'ওকে'},
 hi:{cancel:'रद्द करें',ok:'ठीक है'},
 en:{cancel:'Cancel',ok:'OK'},
 ta:{cancel:'ரத்து',ok:'சரி'},
 te:{cancel:'రద్దు',ok:'సరే'},
 mr:{cancel:'रद्द करा',ok:'ठीक आहे'},
 gu:{cancel:'રદ કરો',ok:'બરાબર'},
 kn:{cancel:'ರದ್ದುಮಾಡಿ',ok:'ಸರಿ'},
 ml:{cancel:'റദ്ദാക്കുക',ok:'ശരി'},
 pa:{cancel:'ਰੱਦ ਕਰੋ',ok:'ਠੀਕ ਹੈ'},
 ur:{cancel:'منسوخ کریں',ok:'ٹھیک ہے'},
 or:{cancel:'ବାତିଲ୍',ok:'ଠିକ୍ ଅଛି'},
 as:{cancel:'বাতিল',ok:'ঠিক আছে'}
};
function confirmLogout(){
 return new Promise(resolve=>{
  const labels=logoutConfirmLocales[language]||logoutConfirmLocales.en;
  const overlay=document.createElement('div');
  overlay.className='maya-delete-confirm-overlay';
  overlay.setAttribute('role','dialog');
  overlay.setAttribute('aria-modal','true');
  const card=document.createElement('section');
  card.className='maya-delete-confirm-card';
  const actions=document.createElement('div');
  actions.className='maya-delete-confirm-actions';
  const finish=value=>{document.removeEventListener('keydown',onKey);overlay.remove();resolve(value)};
  const cancel=document.createElement('button');
  cancel.type='button';cancel.className='maya-delete-cancel';cancel.textContent=labels.cancel;
  cancel.onclick=()=>finish(false);
  const ok=document.createElement('button');
  ok.type='button';ok.className='maya-delete-next';ok.textContent=labels.ok;
  ok.onclick=()=>finish(true);
  actions.append(cancel,ok);card.append(actions);overlay.append(card);
  overlay.addEventListener('click',e=>{if(e.target===overlay)finish(false)});
  const onKey=e=>{if(e.key==='Escape')finish(false)};
  document.addEventListener('keydown',onKey);
  document.body.append(overlay);
 });
}
$('#logoutBtn').onclick=async()=>{
 if(!(await confirmLogout()))return;
 const button=$('#logoutBtn');if(button)button.disabled=true;
 try{await api('/api/auth/logout',{method:'POST'})}catch(e){}
 localStorage.removeItem('maya_uid');localStorage.removeItem('maya_remember_token');location.reload();
};
async function bootAuth(){
 // Chrome shows the multilingual install page; the installed PWA opens the 4 PM app.
 const gate=$('#installGate');
 const shell=$('.shell');
 if(!mayaIsStandalone){
  if(gate){gate.style.display='flex';gate.classList.remove('hidden');}
  if(shell)shell.style.display='none';
  const supportedGateLanguages=['bn','hi','en','ta','te','mr','gu','kn','ml','pa','ur','or','as'];
  const savedGateLanguage=localStorage.getItem('maya_language')||localStorage.getItem('maya_gate_language')||localStorage.getItem('maya_auth_language')||'bn';
  gateUiLanguage=supportedGateLanguages.includes(savedGateLanguage)?savedGateLanguage:'bn';
  authPageLanguage=gateUiLanguage;
  document.documentElement.lang=gateUiLanguage;
  renderInstallGate(gateUiLanguage);
  applyAuthLanguage();
  const gateLanguage=$('#gateLanguage');
  if(gateLanguage){
   gateLanguage.value=gateUiLanguage;
   gateLanguage.addEventListener('change',()=>{
    const selected=gateLanguage.value;
    if(!supportedGateLanguages.includes(selected))return;
    if(!['bn','hi','en'].includes(selected)){showComingSoon(selected,'gate');gateLanguage.value=gateUiLanguage;return}
    gateUiLanguage=selected;authPageLanguage=selected;
    localStorage.setItem('maya_gate_language',selected);
    localStorage.setItem('maya_auth_language',selected);
    localStorage.setItem('maya_language',selected);
    document.documentElement.lang=selected;
    renderInstallGate(selected);applyAuthLanguage();
    gateLanguage.value=selected;
   });
  }
  return;
 }
 if(gate){gate.style.display='none';gate.classList.add('hidden');}
 if(shell)shell.style.display='';
 const splash=$('#launchSplash');
 splash?.classList.remove('hidden');
 // A PWA install marker distinguishes a continuing installation from a fresh install.
 // Browser cookies can outlive removal of the installed PWA, so never trust a cookie
 // or remember token when this installation marker is missing.
 const installMarkerKey='maya_pwa_install_marker_v1';
 const existingInstallMarker=localStorage.getItem(installMarkerKey);
 if(!existingInstallMarker){
  try{await fetch('/api/auth/logout',{method:'POST',credentials:'same-origin',cache:'no-store'})}catch(e){}
  localStorage.removeItem('maya_uid');
  localStorage.removeItem('maya_remember_token');
  // Keep this device's recovery credential across browser/PWA launches and logout.
  // It is required to recover the same account after the session cookie is cleared.
 }
 // Do not hold the login screen for an artificial delay; check the session immediately.
 let session=null,sessionChecked=false;
 for(let attempt=0;existingInstallMarker&&attempt<3;attempt++){
  try{session=await api('/api/auth/session');sessionChecked=true;break}
  catch(e){if(attempt<2)await new Promise(resolve=>setTimeout(resolve,1200*(attempt+1)))}
 }
 if(session?.authenticated&&session.user_id&&!String(session.user_id).startsWith('guest_')){
  uid=session.user_id;localStorage.maya_uid=uid;if(session.remember_token)localStorage.setItem('maya_remember_token',session.remember_token);if(session.recovery_device_token)localStorage.setItem('maya_recovery_device_token',session.recovery_device_token);displayName=session.name||displayName;
  $('#authView').classList.add('hidden');$('#logoutBtn').classList.remove('hidden');
  splash?.classList.add('hidden');await init();return;
 }
 if(!sessionChecked&&localStorage.maya_uid){
  $('#authView').classList.add('hidden');$('#homeView').classList.add('hidden');$('#logoutBtn').classList.add('hidden');
  splash?.classList.add('hidden');toast(language==='bn'?'ইন্টারনেট সংযোগ পাওয়া যাচ্ছে না। লগইন সেশন আবার যাচাই করা হচ্ছে…':language==='hi'?'इंटरनेट कनेक्शन उपलब्ध नहीं है। लॉगिन सत्र फिर से जाँचा जा रहा है…':'No internet connection. Checking the login session again…');
  setTimeout(()=>bootAuth(),5000);return;
 }
 splash?.classList.add('hidden');
 const savedIdentifier=localStorage.getItem('maya_last_login_identifier');if(savedIdentifier&&!$('#authIdentifier').value)$('#authIdentifier').value=savedIdentifier;
 setAuthMode('login');applyAuthLanguage();
 $('#authView').classList.remove('hidden');
 $('#homeView').classList.add('hidden');$('#mayaHomeUpdateLine')?.classList.add('hidden');
 $('#logoutBtn').classList.add('hidden');
}


/* MAYABANDHAN notification inbox — localized, compact, selectable and deletable. */
(function(){
 let lastNotificationId=0,audio=null,timer=null,lastNotificationUid='',currentItems=[],selectionMode=false,selectedIds=new Set(),pressTimer=null,longPressTriggered=false;
 const el=id=>document.getElementById(id);
 const words={
  bn:{heading:'🔔 নোটিফিকেশন',mark:'সব পড়া হয়েছে',empty:'এখনো কোনো নোটিফিকেশন নেই',select:'Select all',delete:'ডিলিট',cancel:'বাতিল',payment_submitted:'পেমেন্ট রিকোয়েস্ট জমা হয়েছে',welcome:'MAYABANDHAN-এ স্বাগতম',friend_request:'নতুন Friend Request',friend_accepted:'Friend Request গ্রহণ করা হয়েছে',message:'নতুন Live Message',story_like:'আপনার Story-তে Like',story_comment:'আপনার Story-তে Comment',story_post:'বন্ধুর নতুন Story',subscription_rejected:'Subscription রিভিউ আপডেট',subscription_cancelled:'Subscription বাতিল হয়েছে',official_story:'MAYABANDHAN-এর নতুন Official Story',call:'Incoming Call',subscription:'Subscription চালু হয়েছে',subscription_reminder:'Subscription নিন',referral_reward:'Referral Reward পেয়েছেন',announcement:'MAYABANDHAN-এর নতুন আপডেট'},
  hi:{heading:'🔔 सूचनाएँ',mark:'सभी पढ़ें',empty:'अभी कोई सूचना नहीं है',select:'सभी चुनें',delete:'मिटाएँ',cancel:'रद्द करें',payment_submitted:'भुगतान अनुरोध जमा हुआ',welcome:'MAYABANDHAN में आपका स्वागत है',friend_request:'नई Friend Request',friend_accepted:'Friend Request स्वीकार हुई',message:'नया Live Message',story_like:'आपकी Story को Like मिला',story_comment:'आपकी Story पर Comment',story_post:'दोस्त की नई Story',subscription_rejected:'Subscription समीक्षा अपडेट',subscription_cancelled:'Subscription रद्द किया गया',official_story:'MAYABANDHAN की नई Official Story',call:'आने वाली Call',subscription:'Subscription चालू हो गया',subscription_reminder:'Subscription लें',referral_reward:'Referral Reward मिला',announcement:'MAYABANDHAN का नया अपडेट'},
  en:{heading:'🔔 Notifications',mark:'Mark all read',empty:'No notifications yet',select:'Select all',delete:'Delete',cancel:'Cancel',payment_submitted:'Payment request submitted',welcome:'Welcome to MAYABANDHAN',friend_request:'New Friend Request',friend_accepted:'Friend Request Accepted',message:'New Live Message',story_like:'Your Story received a Like',story_comment:'New Story Comment',story_post:'Friend posted a Story',subscription_rejected:'Subscription review update',subscription_cancelled:'Subscription cancelled',call:'Incoming Call',subscription:'Subscription Activated',subscription_reminder:'Get a Subscription',referral_reward:'Referral Reward Unlocked',announcement:'New MAYABANDHAN Update',official_story:'New MAYABANDHAN Story'}
 };
 const lang=()=>words[language||'bn']?language:'en';
 function unlock(){try{const C=window.AudioContext||window.webkitAudioContext;if(!C)return;audio=audio||new C();if(audio.state==='suspended')audio.resume().catch(()=>{})}catch(e){}}
 function beep(){try{unlock();if(!audio||audio.state!=='running')return;const n=audio.currentTime;[0,.16].forEach((d,i)=>{const o=audio.createOscillator(),g=audio.createGain();o.type='sine';o.frequency.setValueAtTime(i?1046:784,n+d);g.gain.setValueAtTime(.0001,n+d);g.gain.exponentialRampToValueAtTime(.12,n+d+.025);g.gain.exponentialRampToValueAtTime(.0001,n+d+.2);o.connect(g);g.connect(audio.destination);o.start(n+d);o.stop(n+d+.22)})}catch(e){}}
 document.addEventListener('pointerdown',unlock,{once:true,passive:true});
 function localized(item){
  const L=lang(),w=words[L];let title=w[item.kind]||item.title||w.announcement,body=item.body||'';
  if(item.kind==='subscription')body=L==='bn'?'অভিনন্দন! আপনার Subscription Plan সফলভাবে চালু হয়েছে।':L==='hi'?'बधाई हो! आपका Subscription Plan सफलतापूर्वक चालू हो गया है।':'Congratulations! Your subscription plan is now active.';
  else if(item.kind==='payment_submitted')body=L==='bn'?'আপনার পেমেন্টের ছবি জমা হয়েছে। যাচাই সম্পন্ন হলে Subscription চালু হবে।':L==='hi'?'आपकी भुगतान रसीद जमा हो गई है। जाँच पूरी होने पर Subscription चालू होगा।':'Your payment receipt was submitted. Your subscription will activate after review.';
  else if(item.kind==='subscription_reminder')body=L==='bn'?'MAYABANDHAN-এর সব সুবিধা ব্যবহার করতে একটি Subscription Plan নিন।':L==='hi'?'MAYABANDHAN की सुविधाएँ जारी रखने के लिए Subscription Plan लें।':'Choose a subscription plan to use MAYABANDHAN features.';
  else if(item.kind==='friend_request'){const name=body.split(' আপনাকে')[0]||'বন্ধু';body=L==='bn'?name+' আপনাকে Friend Request পাঠিয়েছেন।':L==='hi'?name+' ने आपको Friend Request भेजी है।':name+' sent you a Friend Request.'}
  else if(item.kind==='friend_accepted')body=L==='bn'?'আপনার Friend Request গ্রহণ করা হয়েছে।':L==='hi'?'आपकी Friend Request स्वीकार कर ली गई है।':'Your Friend Request was accepted.';
  else if(item.kind==='call'){const name=body.split(' আপনাকে')[0]||'বন্ধু';body=L==='bn'?name+' আপনাকে কল করছেন।':L==='hi'?name+' आपको Call कर रहे हैं।':name+' is calling you.'}
  else if(item.kind==='story_like'){const name=body.split(' আপনার Story')[0]||'বন্ধু';body=L==='bn'?name+' আপনার Story-তে Like দিয়েছেন।':L==='hi'?name+' ने आपकी Story को Like किया।':name+' liked your Story.'}
  else if(item.kind==='story_post'){const name=body.split(' একটি নতুন Story')[0]||'বন্ধু';body=L==='bn'?name+' একটি নতুন Story দিয়েছেন।':L==='hi'?name+' ने एक नई Story पोस्ट की है।':name+' posted a new Story.'}
  else if(item.kind==='official_story')body=L==='bn'?'MAYABANDHAN একটি নতুন Official Story প্রকাশ করেছে।':L==='hi'?'MAYABANDHAN ने एक नई Official Story पोस्ट की है।':'MAYABANDHAN published a new official story.';
  else if(item.kind==='referral_reward')body=L==='bn'?'আপনার Referral Reward যোগ হয়েছে। বিস্তারিত দেখতে Referral পেজ খুলুন।':L==='hi'?'आपका Referral Reward जोड़ दिया गया है। विवरण के लिए Referral पेज खोलें।':'Your referral reward has been added. Open the Referral page for details.';
  else if(item.kind==='subscription_cancelled')body=L==='bn'?'আপনার Subscription Admin থেকে বাতিল করা হয়েছে।':L==='hi'?'आपका Subscription Admin ने रद्द किया है।':'Your subscription was cancelled by the admin.';
  else if(item.kind==='subscription_rejected'&&!body)body=L==='bn'?'আপনার পেমেন্ট রিভিউ অনুমোদিত হয়নি। Help & Support-এ যোগাযোগ করুন।':L==='hi'?'आपका भुगतान रिव्यू स्वीकृत नहीं हुआ। Help & Support से संपर्क करें।':'Your payment review was not approved. Contact Help & Support.';
  return {title,body};
 }
 function setSelectionMode(on){selectionMode=!!on;selectedIds.clear();render(currentItems)}
 function render(items){
  currentItems=Array.isArray(items)?items:[];
  const box=el('notificationList');if(!box)return;box.replaceChildren();
  el('notificationSelectionActions')?.classList.toggle('hidden',!selectionMode);
  if(!currentItems.length){const p=document.createElement('p');p.className='notification-empty';p.textContent=words[lang()].empty;box.append(p);return}
  const icons={welcome:'💗',message:'💬',friend_request:'👥',friend_accepted:'🤝',story_like:'❤️',story_comment:'💬',story_post:'📖',subscription_rejected:'⚠️',subscription_cancelled:'⚠️',payment_submitted:'💳',official_story:'📖',call:'📞',subscription:'🎉',subscription_reminder:'⭐',referral_reward:'🎁',announcement:'📢'};
  currentItems.forEach(item=>{
   const id=Number(item.id),row=document.createElement('article');row.className='notification-item'+(item.read_at?'':' unread')+(selectedIds.has(id)?' selected':'');
   const icon=document.createElement('span');icon.className='notification-item-icon';icon.textContent=icons[item.kind]||'🔔';
   const content=document.createElement('div');content.className='notification-item-content';
   const title=document.createElement('b'),body=document.createElement('div'),time=document.createElement('small'),t=localized(item);
   title.textContent=t.title;body.textContent=t.body;time.textContent=new Date(Number(item.created)*1000).toLocaleString();content.append(title,body,time);
   if(item.kind==='friend_request'&&Number(item.request_id)>0){
    const accept=document.createElement('button');accept.type='button';accept.className='notification-accept-friend';accept.textContent=lang()==='bn'?'অ্যাকসেপ্ট':lang()==='hi'?'स्वीकार करें':'Accept';
    accept.addEventListener('click',async e=>{e.stopPropagation();accept.disabled=true;try{await api('/api/friends/requests/'+Number(item.request_id)+'/accept',{method:'POST'});toast(lang()==='bn'?'Friend Request গ্রহণ করা হয়েছে':lang()==='hi'?'Friend Request स्वीकार कर लिया गया':'Friend Request accepted');await refresh(false)}catch(err){toast(err.message||'Request failed');accept.disabled=false}});content.appendChild(accept);
   }
   const remove=document.createElement('button');remove.type='button';remove.className='notification-delete-one';remove.textContent='×';remove.setAttribute('aria-label',lang()==='bn'?'ডিলিট':lang()==='hi'?'मिटाएँ':'Delete');remove.addEventListener('click',e=>{e.stopPropagation();deleteItems([id])});
   const check=document.createElement('span');check.className='notification-select-check';check.textContent=selectedIds.has(id)?'✓':'';
   row.append(icon,content,remove,check);
   row.addEventListener('click',()=>{if(longPressTriggered){longPressTriggered=false;return}if(selectionMode){selectedIds.has(id)?selectedIds.delete(id):selectedIds.add(id);render(currentItems)}});
   row.addEventListener('pointerdown',()=>{longPressTriggered=false;clearTimeout(pressTimer);pressTimer=setTimeout(()=>{longPressTriggered=true;if(!selectionMode)setSelectionMode(true);selectedIds.add(id);render(currentItems)},520)});
   ['pointerup','pointercancel','pointerleave'].forEach(ev=>row.addEventListener(ev,()=>clearTimeout(pressTimer)));
   row.addEventListener('contextmenu',e=>{e.preventDefault();if(!selectionMode)setSelectionMode(true);selectedIds.add(id);render(currentItems)});
   box.append(row);
  });
 }
 async function deleteItems(ids,all=false){
  if(!uid)return;
  try{const removeIds=all?currentItems.map(x=>Number(x.id)):ids.map(Number);const pending=currentItems.filter(x=>removeIds.includes(Number(x.id))&&x.kind==='friend_request'&&Number(x.request_id)>0);for(const item of pending){try{await api('/api/friends/requests/'+Number(item.request_id)+'/reject',{method:'POST'})}catch(e){}}await api('/api/notifications/'+encodeURIComponent(uid),{method:'DELETE',headers:{'Content-Type':'application/json'},body:JSON.stringify(all?{all:true}:{ids})});selectedIds.clear();selectionMode=false;await refresh(false)}catch(e){}
 }
 async function refresh(playSound=false){
  if(!uid||uid==='undefined'||uid==='null')return;
  try{
   if(lastNotificationUid!==uid){lastNotificationUid=uid;lastNotificationId=0}
   const d=await api('/api/notifications/'+encodeURIComponent(uid));
   const count=Number(d.unread_count||0),badge=el('notificationBadge');
   if(badge){badge.textContent=count>99?'99+':String(count);badge.classList.toggle('hidden',count<1)}
   const newest=Math.max(0,...(d.notifications||[]).map(x=>Number(x.id||0)));
   if(lastNotificationId===0)lastNotificationId=newest;
   else if(playSound&&newest>lastNotificationId){beep();lastNotificationId=newest}
   else if(newest>lastNotificationId)lastNotificationId=newest;
   if(!el('notificationPanel')?.classList.contains('hidden'))render(d.notifications||[]);
  }catch(e){}
 }
 async function open(){const panel=el('notificationPanel');if(!panel||!uid)return;panel.classList.toggle('hidden');if(!panel.classList.contains('hidden')){try{const d=await api('/api/notifications/'+encodeURIComponent(uid));setSelectionMode(false);render(d.notifications||[]);await api('/api/notifications/'+encodeURIComponent(uid)+'/read',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({all:true})});await refresh(false)}catch(e){}}}
 function labels(){const w=words[lang()];if(el('notificationHeading'))el('notificationHeading').textContent=w.heading;if(el('notificationMarkAll'))el('notificationMarkAll').textContent=w.mark;if(el('notificationSelectAll'))el('notificationSelectAll').textContent=w.select;if(el('notificationDeleteSelected'))el('notificationDeleteSelected').textContent=w.delete;if(el('notificationSelectionCancel'))el('notificationSelectionCancel').textContent=w.cancel;if(!el('notificationPanel')?.classList.contains('hidden'))refresh(false)}
 el('notificationButton')?.addEventListener('click',open);
 el('notificationClose')?.addEventListener('click',()=>{el('notificationPanel')?.classList.add('hidden');setSelectionMode(false)});
 el('notificationMarkAll')?.addEventListener('click',async()=>{try{await api('/api/notifications/'+encodeURIComponent(uid)+'/read',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({all:true})});await refresh(false)}catch(e){}});
 el('notificationSelectAll')?.addEventListener('click',()=>{selectedIds=new Set(currentItems.map(x=>Number(x.id)));render(currentItems)});
 el('notificationDeleteSelected')?.addEventListener('click',()=>{if(selectedIds.size)deleteItems([...selectedIds])});
 el('notificationSelectionCancel')?.addEventListener('click',()=>setSelectionMode(false));
 el('language')?.addEventListener('change',labels);
 const init=()=>{labels();refresh(false);if(timer)clearInterval(timer);timer=setInterval(()=>refresh(true),12000)};
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init,{once:true});else init();
 window.mayaRefreshNotifications=()=>refresh(false);
})();;


/* Slim header menu popup controller. */
(()=>{
 if(window.mayaHeaderMenuController)return;
 window.mayaHeaderMenuController=true;
 const button=document.getElementById('headerMenuButton');
 const popup=document.getElementById('headerMenuPopup');
 const faq=document.getElementById('menuFaqButton');
  const helpSupport=document.getElementById('menuHelpSupportButton');
 if(!button||!popup)return;
 const close=()=>{popup.classList.add('hidden');button.setAttribute('aria-expanded','false')};
 button.setAttribute('aria-haspopup','true');
 button.setAttribute('aria-expanded','false');
 button.addEventListener('click',event=>{
  event.stopPropagation();
  const opening=popup.classList.contains('hidden');
  popup.classList.toggle('hidden',!opening);
  button.setAttribute('aria-expanded',String(opening));
 });
 popup.addEventListener('click',event=>event.stopPropagation());
 document.addEventListener('click',event=>{
  if(!popup.classList.contains('hidden')&&!popup.contains(event.target)&&event.target!==button)close();
 });
 document.addEventListener('keydown',event=>{if(event.key==='Escape')close()});
 faq?.addEventListener('click',()=>{close()});
 helpSupport?.addEventListener('click',()=>{close()});
})();

/* MAYABANDHAN A-to-Z app guide: fully localized Bengali, Hindi and English. */
(()=>{
 const modal=document.getElementById('mayaAppGuide'),body=document.getElementById('mayaAppGuideBody'),closeBtn=document.getElementById('mayaAppGuideClose'),faq=document.getElementById('menuFaqButton'),menu=document.getElementById('headerMenuPopup'),menuToggle=document.getElementById('headerMenuButton');
 if(!modal||!body||!faq)return;
 const guide={
 bn:{title:'MAYABANDHAN · সম্পূর্ণ অ্যাপ গাইড A থেকে Z',intro:'MAYABANDHAN-এর শুরু থেকে শেষ পর্যন্ত ব্যবহার, প্রতিটি প্রধান সুবিধা, অ্যাকাউন্ট, কথোপকথন, বন্ধুত্ব, Live, Story, Quiz, Referral, Subscription, Payment এবং নিরাপত্তা—সবকিছু ধাপে ধাপে পড়ুন। অ্যাপের ভাষা বাংলা থাকলে পুরো গাইড বাংলায় দেখাবে।',welcome:'MAYABANDHAN পরিবারের সঙ্গে থাকার জন্য ধন্যবাদ। নিজের ভাষায় গল্প করুন, নতুন মানুষের সঙ্গে পরিচিত হন, নিরাপদে ব্যবহার করুন এবং আপনার পছন্দের সুবিধাগুলো উপভোগ করুন। আরও নতুন সুবিধা ভবিষ্যতে যুক্ত করার পরিকল্পনা রয়েছে। ভালো থাকুন—MAYABANDHAN Team 💗',steps:[
 ['১. MAYABANDHAN পরিচিতি','MAYABANDHAN হলো নিজের ভাষায় কথোপকথন, ভার্চুয়াল চরিত্রের সঙ্গে স্বাভাবিক আলাপ, বন্ধু তৈরি, Live ব্যবহারকারী, Story, Quiz, Referral এবং সদস্যপদ সুবিধা এক জায়গায় পাওয়ার একটি ডিজিটাল প্ল্যাটফর্ম।'],
 ['২. ভাষা নির্বাচন','অ্যাপের Language অপশন থেকে বাংলা, हिन्दी অথবা English বেছে নিন। আপনি যে ভাষা নির্বাচন করবেন, সমর্থিত অ্যাপের লেখা ও এই গাইড সেই ভাষায় দেখাবে। অন্য ভাষাগুলো এখনো Coming Soon।'],
 ['৩. নতুন অ্যাকাউন্ট তৈরি','প্রথমবার ব্যবহার করলে Register/Create Account বেছে নিয়ে নাম, মোবাইল নম্বর অথবা ইমেইল এবং প্রয়োজনীয় তথ্য দিন। স্ক্রিনে দেখানো OTP যাচাই ও পাসওয়ার্ড তৈরির ধাপ সম্পন্ন করুন। নিজের সঠিক তথ্য ব্যবহার করুন।'],
 ['৪. লগইন ও পাসওয়ার্ড পুনরুদ্ধার','আগে অ্যাকাউন্ট থাকলে একই মোবাইল নম্বর/ইমেইল ও পাসওয়ার্ড দিয়ে Login করুন। পাসওয়ার্ড ভুলে গেলে Forgot Password ব্যবহার করে OTP যাচাইয়ের মাধ্যমে নতুন পাসওয়ার্ড সেট করুন। OTP কাউকে দেবেন না।'],
 ['৫. হোম পেজ ও চরিত্র নির্বাচন','লগইন করার পর Home থেকে উপলব্ধ বিভাগ ও চরিত্রগুলো দেখুন। আপনার পছন্দের কথোপকথনের ধরন বা চরিত্র বেছে নিয়ে তার Chat খুলুন। কোন চরিত্র বা সুবিধা উপলব্ধ, তা অ্যাপের বর্তমান তালিকায় দেখানো হবে।'],
 ['৬. স্বাভাবিক, মানুষের মতো কথোপকথন','পছন্দের ভার্চুয়াল চরিত্রের সঙ্গে এমন সহজ ও স্বাভাবিকভাবে কথা বলুন, যেন পরিচিত কারও সঙ্গে বন্ধুত্বপূর্ণ আলাপ করছেন। নিজের মনের কথা লিখুন; চরিত্রটি কথার প্রসঙ্গ বুঝে উষ্ণ ও কথোপকথনের মতো উত্তর দেওয়ার চেষ্টা করে। এটি এমন একটি ভার্চুয়াল কথোপকথনের চরিত্র, যা মানুষের মতো স্বাভাবিক ও আন্তরিকভাবে কথা বলার জন্য তৈরি।'],
 ['৭. Character Chat-এর সুবিধা','চ্যাট বক্সে বার্তা লিখে Send চাপুন। উত্তর আসার সময় টাইপিং নির্দেশক দেখা যেতে পারে। প্রতিটি চরিত্রের সঙ্গে আলাদা কথোপকথন থাকে। দৈনিক ফ্রি মেসেজের নির্ধারিত সীমা শেষ হলে অ্যাপ Subscription নেওয়ার বার্তা দেখায়; সক্রিয় প্ল্যানে প্রযোজ্য Chat সুবিধা ব্যবহার করুন।'],
 ['৮. চ্যাট নিয়ন্ত্রণ ও ব্যক্তিগতকরণ','চ্যাট স্ক্রিনে উপলব্ধ Back, Clear Chat, নাম সম্পাদনা এবং Wallpaper অপশন ব্যবহার করুন। Clear Chat করলে সংশ্লিষ্ট চরিত্রের কথোপকথন মুছে যেতে পারে—নিশ্চিত করার আগে ভালো করে পড়ুন। পছন্দের ব্যাকগ্রাউন্ড থেকে চ্যাটের Wallpaper বেছে নিন।'],
 ['৯. ১৮+ মোড ও ব্যক্তিগত সতর্কতা','অ্যাপে ১৮+ Mode অপশন থাকলে সেটি কেবল প্রাপ্তবয়স্ক ব্যবহারকারীদের জন্য। নিজের বয়স ও প্রযোজ্য নিয়ম মেনে ব্যবহার করুন। ভার্চুয়াল চরিত্রের সঙ্গে কথা বলার সময় OTP, পাসওয়ার্ড, ব্যাংক তথ্য বা সংবেদনশীল ব্যক্তিগত তথ্য শেয়ার করবেন না।'],
 ['১০. Live Users','Home থেকে Live বাটনে গেলে উপলব্ধ ব্যবহারকারীদের তালিকা দেখতে পারবেন। All, Friend এবং Favorite ট্যাব ব্যবহার করে তালিকা সাজিয়ে দেখুন। কোনো ব্যবহারকারীর নাম বা প্রোফাইলে চাপলে উপলব্ধ প্রোফাইল তথ্য দেখুন।'],
 ['১১. Friend Request ও বন্ধুত্ব','অন্য ব্যবহারকারীর কাছে Friend Request পাঠান এবং Notification থেকে আসা অনুরোধ দেখুন। অনুরোধ গ্রহণ বা প্রত্যাখ্যান/বন্ধ করার জন্য স্ক্রিনে থাকা সংশ্লিষ্ট অপশন ব্যবহার করুন। Friend তালিকা থেকে আপনার সংযুক্ত ব্যবহারকারীদের দেখুন।'],
 ['১২. Favorite ও অনলাইন অবস্থা','যে ব্যবহারকারীকে Favorite হিসেবে রাখতে চান, তার জন্য উপলব্ধ Favorite অপশন ব্যবহার করুন। অনলাইন/অফলাইন চিহ্ন থাকলে তা ব্যবহারকারীর সংযোগের অবস্থা বোঝাতে সাহায্য করে; সব সময় তাৎক্ষণিক উপস্থিতির নিশ্চয়তা নয়।'],
 ['১৩. Live Chat ও বার্তার চিহ্ন','Live Chat-এ অন্য ব্যবহারকারীর সঙ্গে বার্তা আদান-প্রদানের সুবিধা ব্যবহার করুন। এক টিক, দুই টিক বা নীল টিকের অর্থ অ্যাপের বর্তমান স্ট্যাটাস নির্দেশনা অনুযায়ী বুঝুন। Live Chat-এ বার্তা পাঠানো Subscription-নির্ভর হতে পারে; লক দেখালে প্ল্যান দেখুন।'],
 ['১৪. Voice/Video Call ও Live সুবিধা','অ্যাপে যেসব Call বা Live যোগাযোগের অপশন বর্তমানে চালু ও আপনার অ্যাকাউন্টে উপলব্ধ, সেগুলো সংশ্লিষ্ট বাটন থেকে ব্যবহার করুন। নেটওয়ার্ক বা অপর পক্ষের প্রাপ্যতার কারণে সংযোগ নাও হতে পারে। কোনো অপশন লক থাকলে Subscription স্ক্রিনে শর্ত দেখুন।'],
 ['১৫. Profile, নাম, DP ও UID','Profile থেকে নিজের নাম, প্রোফাইল ছবি বা Avatar, About এবং UID-এর মতো প্রদর্শিত তথ্য দেখুন বা উপলব্ধ হলে সম্পাদনা করুন। অন্যের Profile খুলে তাদের প্রকাশিত তথ্য দেখুন। অপ্রয়োজনীয় ব্যক্তিগত তথ্য প্রকাশ করবেন না।'],
 ['১৬. Story/Status ও Official Story','নিজের Profile/Story অংশ থেকে উপলব্ধ হলে Story বা Status পোস্ট করুন এবং অন্যদের Story দেখুন। Story নির্দিষ্ট সময়ের পর অদৃশ্য হয়; পোস্ট করার সময় অ্যাপে দেখানো সময়সীমা অনুসরণ করুন। MAYABANDHAN-এর Official Story/আপডেট থাকলে তা Live বা সংশ্লিষ্ট Official অংশে দেখুন।'],
 ['১৭. Profile Share ও App Share','কোনো Profile বা Story-তে Share অপশন থাকলে সেটি ব্যবহার করে শেয়ার করুন। Home-এর Share App অপশন দিয়ে MAYABANDHAN-এর অ্যাপ লিংক অন্যদের পাঠাতে পারেন। শেয়ার করার আগে কী তথ্য প্রকাশ হচ্ছে দেখে নিন।'],
 ['১৮. Quiz ও বিষয়ভিত্তিক বিভাগ','Quiz অংশে উপলব্ধ সাধারণ ও বিষয়ভিত্তিক প্রশ্নের বিভাগ খুলুন। প্রশ্ন পড়ে সঠিক উত্তর নির্বাচন করুন। ফ্রি উত্তরের দৈনিক সীমা ও রিসেটের সময় অ্যাপের বর্তমান Quiz স্ক্রিনে দেখুন; সীমা শেষ হলে প্রযোজ্য Subscription প্রয়োজন হতে পারে।'],
 ['১৯. Points ও Leaderboard','Quiz বা অন্য যোগ্য কার্যক্রমে পয়েন্ট পাওয়া গেলে সেগুলো আপনার স্কোরে যুক্ত হয়। Leaderboard-এ অংশগ্রহণকারীদের র‍্যাঙ্ক দেখুন। পয়েন্ট, র‍্যাঙ্ক এবং পুরস্কারের শর্ত সংশ্লিষ্ট স্ক্রিনে প্রদর্শিত নিয়ম অনুযায়ী নির্ধারিত হয়।'],
 ['২০. Referral ও ব্যক্তিগত লিংক','Referral অংশে আপনার ব্যক্তিগত Referral Code ও Share Link দেখুন। Copy Link বা Copy Code দিয়ে বন্ধুদের পাঠান। নতুন ব্যবহারকারী আপনার লিংক/কোডের মাধ্যমে সাইন আপ করলে সিস্টেমে রেফারেল যুক্ত হতে পারে; সঠিক অ্যাট্রিবিউশনের জন্য সাইন আপের সময় রেফারেল লিংক ব্যবহার করা জরুরি।'],
 ['২১. Referral Rewards ও Ranking','Referral Dashboard-এ আপনার রেফারেল, সাইনআপ, পেইড সাবস্ক্রাইবার, যোগ্য পুরস্কার, সদস্যপদ স্তর এবং Leaderboard-সংক্রান্ত তথ্য দেখুন। পুরস্কার কেবল সিস্টেমে যাচাই হওয়া যোগ্য রেফারেলের ভিত্তিতে গণনা হয়। বর্তমান মাইলস্টোন, ব্যাজ বা পুরস্কারের শর্ত Referral স্ক্রিনে দেখানো তথ্যই চূড়ান্ত।'],
 ['২২. Subscription কেন দরকার','Free ব্যবহার করে অ্যাপের বিভিন্ন অংশ ঘুরে দেখুন। দৈনিক ফ্রি সীমা বা Subscription-লক করা কাজের সীমায় পৌঁছালে সক্রিয় প্ল্যান নিয়ে আরও বেশি যোগ্য Chat, Live Chat, Call, Quiz বা অন্যান্য লক করা সুবিধা ব্যবহার করতে পারবেন। আপনার অ্যাকাউন্টে কোন সুবিধা অন্তর্ভুক্ত, তা প্ল্যান ও অ্যাপের বর্তমান লক-স্ক্রিনে যাচাই করুন।'],
 ['২৩. Subscription Plan ও মেয়াদ','Subscription পেজে উপলব্ধ ১ মাস, ২ মাস, ৩ মাস, ৬ মাস ও ১ বছরের প্ল্যানের মূল্য ও মেয়াদ দেখুন। বর্তমানে দেখানো মূল্যই প্রযোজ্য। যাচাই সম্পন্ন হয়ে প্ল্যান সক্রিয় হলে মেয়াদ শুরু হয়; নবায়নের ক্ষেত্রে অ্যাপের বর্তমান নিয়ম অনুসরণ করা হয়।'],
 ['২৪. QR/UPI Payment ও যাচাই','পছন্দের প্ল্যান নির্বাচন করে অ্যাপে দেখানো QR/UPI নির্দেশনা অনুসরণ করুন এবং নির্দিষ্ট পরিমাণ পাঠান। এরপর পেমেন্টের আসল স্ক্রিনশট আপলোড করে যাচাই সম্পন্ন করুন। সিস্টেম স্ক্রিনশট থেকে প্রাপকের নাম ও Amount মিলিয়ে দেখতে পারে; এটি ব্যাংকের সরাসরি Settlement নিশ্চিতকরণ নয়। একই স্ক্রিনশট পুনরায় ব্যবহার করবেন না।'],
 ['২৫. Payment সমস্যা হলে','Subscription পেজ খোলার পর স্ক্রিনে দেখানো সময়সীমার মধ্যে যাচাই সম্পন্ন করুন। Amount বা প্রাপকের তথ্য না মিললে, স্ক্রিনশট পড়া না গেলে বা সময় শেষ হলে Help & Support-এ যোগাযোগ করুন। Pending/Failed পেমেন্টকে সফল ধরে নেবেন না; প্রয়োজনে Admin-এর পর্যালোচনা লাগতে পারে।'],
 ['২৬. Notification ও Requests','Notification বাটনে Friend Request, অ্যাকাউন্ট, পেমেন্ট, Subscription এবং অন্যান্য উপলব্ধ নোটিফিকেশন দেখুন। প্রতিটি নোটিফিকেশনের পাশে থাকা Accept, Dismiss, Close বা Delete-এর মতো অপশন ব্যবহার করুন।'],
 ['২৭. H&S — Help & Support','তিন-ডট মেনু খুলে F&Q এবং তার নিচের H&S (Help & Support) বাটন ব্যবহার করুন। অ্যাকাউন্ট, OTP, লগইন, চ্যাট, Live, Quiz, Referral, Subscription বা Payment সমস্যা হলে সহায়তার নির্দেশনা পড়ুন।'],
 ['২৮. অ্যাপ ইনস্টল ও আপডেট','Install App অপশন ব্যবহার করে সমর্থিত ডিভাইসে MAYABANDHAN-কে Home Screen-এ যোগ করুন। ইনস্টল করার পর ইন্টারনেট সংযোগ রেখে অ্যাপ খুলুন, যাতে উপলব্ধ নতুন সংস্করণ লোড হয়। Admin-এর জন্য আলাদা Install সুবিধা থাকলে সেটি কেবল অনুমোদিত Admin ব্যবহার করবেন।'],
 ['২৯. Logout ও Account Delete','Profile থেকে Logout করলে বর্তমান অ্যাকাউন্ট থেকে বেরিয়ে যাবেন; পরে একই লগইন তথ্য দিয়ে আবার প্রবেশ করতে পারবেন। Account Delete/স্থায়ী মুছে ফেলার অপশন ব্যবহার করলে অ্যাকাউন্টের তথ্য ও চ্যাট স্থায়ীভাবে মুছে যেতে পারে। নিশ্চিত করার আগে সতর্কভাবে পড়ুন।'],
 ['৩০. Admin, Official ও ভবিষ্যৎ সুবিধা','Admin Panel কেবল অনুমোদিত Admin-এর জন্য। সেখানে অনুমতি অনুযায়ী ব্যবহারকারী সহায়তা, প্রশ্নোত্তর, Official Message/Story, Blue Tick, Subscription এবং অন্যান্য পরিচালনামূলক কাজ করা হয়। সাধারণ ব্যবহারকারীরা Admin Panel ব্যবহার করতে পারবেন না। MAYABANDHAN-এ ভবিষ্যতে আরও নতুন সুবিধা যোগ করার পরিকল্পনা রয়েছে; পরিকল্পিত সুবিধাকে চালু সুবিধা মনে করবেন না।'],
 ['৩১. নিরাপদ ও সুন্দর ব্যবহার','সম্মানজনক ভাষা ব্যবহার করুন, অপরিচিত কারও সঙ্গে ব্যক্তিগত বা আর্থিক তথ্য শেয়ার করবেন না, OTP/পাসওয়ার্ড গোপন রাখুন এবং সন্দেহজনক অনুরোধ এড়িয়ে চলুন। মূল্য, সীমা, সময় ও ফিচার আপডেট হতে পারে—অ্যাপের বর্তমান স্ক্রিনে প্রদর্শিত তথ্য অনুসরণ করুন।']
 ]},
 hi:{title:'MAYABANDHAN · पूरी ऐप गाइड A से Z',intro:'MAYABANDHAN को शुरू से अंत तक कैसे इस्तेमाल करें—अकाउंट, बातचीत, दोस्ती, Live, Story, Quiz, Referral, Subscription, Payment और सुरक्षा सहित सभी मुख्य सुविधाएँ क्रम से पढ़ें। ऐप की भाषा हिन्दी होने पर पूरी गाइड हिन्दी में दिखेगी।',welcome:'MAYABANDHAN परिवार का हिस्सा बनने के लिए धन्यवाद। अपनी भाषा में बातचीत करें, नए लोगों से जुड़ें और सुविधाओं का समझदारी व सुरक्षित तरीके से आनंद लें। भविष्य में और भी नई सुविधाएँ जोड़ने की योजना है। शुभकामनाएँ—MAYABANDHAN Team 💗',steps:[
 ['१. MAYABANDHAN का परिचय','MAYABANDHAN एक डिजिटल प्लेटफ़ॉर्म है जहाँ अपनी भाषा में बातचीत, वर्चुअल किरदारों से सहज संवाद, दोस्ती, Live Users, Story, Quiz, Referral और सदस्यता सुविधाएँ मिलती हैं।'],
 ['२. भाषा चुनें','ऐप के Language विकल्प में বাংলা, हिन्दी या English चुनें। चुनी गई भाषा के अनुसार समर्थित ऐप टेक्स्ट और यह गाइड दिखाई देगी। अन्य भाषाएँ अभी Coming Soon हैं।'],
 ['३. नया अकाउंट बनाएँ','पहली बार उपयोग करने पर Register/Create Account चुनें। नाम, मोबाइल नंबर या ईमेल और माँगी गई जानकारी भरें। स्क्रीन पर दिए OTP सत्यापन और पासवर्ड बनाने के चरण पूरे करें।'],
 ['४. लॉगिन और पासवर्ड रिकवरी','पहले से अकाउंट है तो उसी मोबाइल नंबर/ईमेल और पासवर्ड से Login करें। पासवर्ड भूलने पर Forgot Password से OTP सत्यापन करके नया पासवर्ड बनाएँ। OTP किसी को न बताएँ।'],
 ['५. Home और किरदार चुनना','लॉगिन के बाद Home पर उपलब्ध सेक्शन और किरदार देखें। अपनी पसंद का बातचीत वाला किरदार चुनकर उसका Chat खोलें। उपलब्ध किरदार और सुविधाएँ ऐप की मौजूदा सूची में दिखाई जाती हैं।'],
 ['६. सहज, इंसान जैसी बातचीत','अपने चुने हुए वर्चुअल किरदार से ऐसे सहज और स्वाभाविक अंदाज़ में बात करें, जैसे किसी परिचित से दोस्ताना बातचीत कर रहे हों। अपनी बात लिखें; किरदार संदर्भ समझकर गर्मजोशी से जवाब देने की कोशिश करता है। यह वर्चुअल बातचीत का किरदार है, जिसे सहज और स्वाभाविक मानवीय अंदाज़ में बात करने के लिए तैयार किया गया है।'],
 ['७. Character Chat','Chat बॉक्स में संदेश लिखकर Send दबाएँ। जवाब तैयार होने पर टाइपिंग संकेत दिख सकता है। हर किरदार की बातचीत अलग रहती है। रोज़ की मुफ़्त संदेश सीमा पूरी होने पर ऐप Subscription लेने का संदेश दिखाता है; सक्रिय प्लान में लागू Chat सुविधाएँ मिलती हैं।'],
 ['८. Chat नियंत्रण और Wallpaper','Chat स्क्रीन पर उपलब्ध Back, Clear Chat, नाम बदलने और Wallpaper विकल्प इस्तेमाल करें। Clear Chat से उस किरदार की बातचीत मिट सकती है—पुष्टि से पहले ध्यान से पढ़ें। पसंद का Chat Wallpaper चुनें।'],
 ['९. 18+ Mode और गोपनीयता','ऐप में 18+ Mode उपलब्ध हो तो उसका उपयोग केवल वयस्क करें और लागू नियमों का पालन करें। OTP, पासवर्ड, बैंक जानकारी या संवेदनशील निजी जानकारी किसी वर्चुअल किरदार या अन्य व्यक्ति को न भेजें।'],
 ['१०. Live Users','Home के Live बटन से उपलब्ध उपयोगकर्ताओं की सूची खोलें। All, Friend और Favorite टैब से सूची देखें। किसी नाम या प्रोफ़ाइल पर टैप करके उपलब्ध प्रोफ़ाइल जानकारी पढ़ें।'],
 ['११. Friend Request और दोस्ती','दूसरे उपयोगकर्ताओं को Friend Request भेजें। Notification में आई रिक्वेस्ट देखें और स्क्रीन पर उपलब्ध विकल्प से स्वीकार या अस्वीकार करें। Friend सूची में जुड़े हुए उपयोगकर्ता दिखेंगे।'],
 ['१२. Favorite और Online स्थिति','किसी उपयोगकर्ता को Favorite में रखने के लिए उपलब्ध Favorite विकल्प चुनें। Online/Offline संकेत उपयोगकर्ता की कनेक्शन स्थिति समझने में मदद करता है; यह हर समय लाइव उपस्थिति की गारंटी नहीं है।'],
 ['१३. Live Chat और Message Ticks','Live Chat में अन्य उपयोगकर्ताओं से संदेश भेजने की सुविधा इस्तेमाल करें। एक टिक, दो टिक या नीला टिक संदेश की स्थिति बताने के लिए है; इसका अर्थ ऐप में दिए मौजूदा संकेत के अनुसार समझें। Live Chat संदेश Subscription पर निर्भर हो सकते हैं।'],
 ['१४. Voice/Video Call और Live सुविधाएँ','ऐप में जो Call या Live संपर्क विकल्प अभी चालू हैं और आपके अकाउंट में उपलब्ध हैं, उन्हें संबंधित बटन से खोलें। नेटवर्क या दूसरे उपयोगकर्ता की उपलब्धता के कारण कॉल कनेक्ट न हो सकती है। लॉक दिखने पर Subscription की शर्तें देखें।'],
 ['१५. Profile, नाम, DP और UID','Profile में अपना नाम, फोटो/Avatar, About और UID जैसी दिखाई गई जानकारी देखें या उपलब्ध होने पर बदलें। दूसरे उपयोगकर्ता की Profile खोलकर उनकी साझा की गई जानकारी देखें। निजी जानकारी सार्वजनिक न करें।'],
 ['१६. Story/Status और Official Story','Profile/Story सेक्शन से उपलब्ध होने पर अपनी Story या Status पोस्ट करें और दूसरों की Story देखें। Story तय समय के बाद हट जाती है; पोस्ट करते समय ऐप में दिखाई गई अवधि देखें। MAYABANDHAN की Official Story या अपडेट संबंधित Official सेक्शन में देखें।'],
 ['१७. Profile Share और App Share','किसी Profile या Story पर Share विकल्प उपलब्ध हो तो उससे साझा करें। Home के Share App विकल्प से MAYABANDHAN का ऐप लिंक दोस्तों को भेज सकते हैं। साझा करने से पहले देखें कि कौन-सी जानकारी जा रही है।'],
 ['१८. Quiz और विषय श्रेणियाँ','Quiz सेक्शन में सामान्य और विषय-आधारित उपलब्ध श्रेणियाँ खोलें। सवाल पढ़कर सही जवाब चुनें। मुफ़्त जवाबों की दैनिक सीमा और Reset समय Quiz स्क्रीन पर देखें; सीमा पूरी होने पर Subscription की आवश्यकता हो सकती है।'],
 ['१९. Points और Leaderboard','Quiz या अन्य योग्य गतिविधि से मिलने वाले Points आपके स्कोर में जुड़ते हैं। Leaderboard में प्रतिभागियों की रैंक देखें। Points, रैंक और पुरस्कार की शर्तें संबंधित स्क्रीन पर दिखाए गए नियमों से तय होती हैं।'],
 ['२०. Referral और निजी लिंक','Referral सेक्शन में अपना व्यक्तिगत Referral Code और Share Link देखें। Copy Link या Copy Code से दोस्तों को भेजें। नया उपयोगकर्ता आपके लिंक/कोड से साइन अप करे तो Referral दर्ज हो सकता है; सही पहचान के लिए साइन अप करते समय Referral Link इस्तेमाल करें।'],
 ['२१. Referral Rewards और Ranking','Referral Dashboard में Referral, Signup, Paid Subscribers, योग्य Rewards, Membership स्तर और Leaderboard की जानकारी देखें। पुरस्कार केवल सिस्टम द्वारा सत्यापित योग्य Referral पर आधारित होते हैं। मौजूदा माइलस्टोन, बैज और इनाम की शर्तें Referral स्क्रीन पर दी गई जानकारी से तय होंगी।'],
 ['२२. Subscription क्यों लें','Free में ऐप के कई हिस्से देखें। दैनिक मुफ़्त सीमा या Subscription-लॉक सुविधा तक पहुँचने पर सक्रिय प्लान लेकर अधिक योग्य Chat, Live Chat, Call, Quiz या अन्य लॉक सुविधाएँ इस्तेमाल कर सकते हैं। आपके प्लान में कौन-सी सुविधा है, यह मौजूदा Plan और लॉक स्क्रीन पर जाँचें।'],
 ['२३. Subscription Plan और अवधि','Subscription पेज पर उपलब्ध १ महीना, २ महीने, ३ महीने, ६ महीने और १ साल के प्लान की कीमत और अवधि देखें। वर्तमान स्क्रीन पर दिखाई गई कीमत लागू होगी। सत्यापन के बाद प्लान सक्रिय होने पर अवधि शुरू होती है; Renewal ऐप के मौजूदा नियमों के अनुसार होता है।'],
 ['२४. QR/UPI Payment और Verification','प्लान चुनकर ऐप में दिखाए QR/UPI निर्देशों का पालन करें और सही राशि भेजें। फिर असली भुगतान स्क्रीनशॉट अपलोड करके Verification पूरा करें। सिस्टम स्क्रीनशॉट में Payee Name और Amount मिलाने की कोशिश कर सकता है; यह बैंक से सीधे Settlement की पुष्टि नहीं है। एक ही स्क्रीनशॉट दोबारा इस्तेमाल न करें।'],
 ['२५. Payment में समस्या','Subscription पेज खोलने के बाद स्क्रीन पर दी समय-सीमा के भीतर Verification पूरा करें। Amount या Payee जानकारी न मिले, स्क्रीनशॉट पढ़ा न जाए या समय समाप्त हो जाए तो Help & Support से संपर्क करें। Pending/Failed भुगतान सफल नहीं माना जाता; Admin समीक्षा की आवश्यकता हो सकती है।'],
 ['२६. Notification और Requests','Notification बटन में Friend Request, अकाउंट, Payment, Subscription और अन्य उपलब्ध सूचनाएँ देखें। हर सूचना के साथ दिए Accept, Dismiss, Close या Delete जैसे विकल्प इस्तेमाल करें।'],
 ['२७. H&S — Help & Support','तीन-बिंदु मेनू खोलकर F&Q और उसके नीचे H&S (Help & Support) बटन चुनें। अकाउंट, OTP, Login, Chat, Live, Quiz, Referral, Subscription या Payment समस्या के लिए सहायता निर्देश पढ़ें।'],
 ['२८. ऐप Install और Update','Install App विकल्प से समर्थित डिवाइस पर MAYABANDHAN को Home Screen में जोड़ें। इंस्टॉल के बाद इंटरनेट कनेक्शन के साथ ऐप खोलें ताकि उपलब्ध नया संस्करण लोड हो सके। Admin के लिए अलग Install विकल्प हो तो उसका उपयोग केवल अधिकृत Admin करें।'],
 ['२९. Logout और Account Delete','Profile से Logout करने पर आप मौजूदा अकाउंट से बाहर हो जाएँगे; बाद में उसी लॉगिन जानकारी से फिर प्रवेश कर सकते हैं। Account Delete का विकल्प अकाउंट की जानकारी और Chat स्थायी रूप से मिटा सकता है। पुष्टि से पहले सावधानी से पढ़ें।'],
 ['३०. Admin, Official और आने वाली सुविधाएँ','Admin Panel केवल अधिकृत Admin के लिए है। अनुमति के अनुसार वहाँ User Support, Q&A, Official Message/Story, Blue Tick, Subscription और संचालन से जुड़े काम किए जाते हैं। सामान्य उपयोगकर्ता Admin Panel नहीं चला सकते। भविष्य में और सुविधाएँ जोड़ने की योजना है; नियोजित सुविधाओं को अभी उपलब्ध न समझें।'],
 ['३१. सुरक्षित और अच्छा अनुभव','सम्मानजनक भाषा रखें, अनजान लोगों के साथ निजी या वित्तीय जानकारी साझा न करें, OTP/पासवर्ड गोपनीय रखें और संदिग्ध अनुरोधों से बचें। कीमत, सीमा, समय और सुविधाएँ बदल सकती हैं—ऐप की मौजूदा स्क्रीन पर दी जानकारी मानें।']
 ]},
 en:{title:'MAYABANDHAN · Complete App Guide A to Z',intro:'Explore MAYABANDHAN from start to finish: account setup, conversations, friends, Live, Stories, Quiz, Referrals, Subscription, payments and safety. When your app language is English, the complete guide appears in English.',welcome:'Thank you for being part of the MAYABANDHAN family. Start conversations in your language, connect with others and enjoy the available features thoughtfully and safely. We plan to bring many more features in the future. Warm wishes, MAYABANDHAN Team 💗',steps:[
 ['1. Welcome to MAYABANDHAN','MAYABANDHAN brings together conversations in your language, natural chats with virtual characters, friendships, Live Users, Stories, Quiz, Referrals and membership features in one digital platform.'],
 ['2. Choose your language','Open the Language option and choose বাংলা, हिन्दी or English. Supported app text and this guide follow your selected language. Other languages are currently marked Coming Soon.'],
 ['3. Create an account','For your first visit, choose Register/Create Account. Enter your name, mobile number or email, and the requested details. Complete the OTP verification and password setup shown on screen.'],
 ['4. Log in or recover your password','If you already have an account, log in with the same mobile number/email and password. If you forget your password, use Forgot Password and complete OTP verification to set a new one. Never share your OTP.'],
 ['5. Home and choosing a character','After login, explore the available sections and characters on Home. Choose the conversation style or character you like and open its Chat. The current in-app list shows which characters and features are available.'],
 ['6. Natural, human-like conversations','Talk with a virtual character in an easy, natural way—much like having a friendly conversation with someone you know. Share what is on your mind; the character tries to understand the context and respond warmly and conversationally. These are virtual conversation characters designed to communicate in a natural, warm and human-like way.'],
 ['7. Character Chat','Write a message in the chat box and press Send. A typing indicator may appear while a reply is being prepared. Each character has its own conversation. When the daily free message allowance is reached, the app prompts you to subscribe; an active plan provides the applicable Chat access.'],
 ['8. Chat controls and wallpaper','Use the available Back, Clear Chat, name-editing and Wallpaper options on the chat screen. Clear Chat may erase the conversation with that character, so read the confirmation carefully. Choose a preferred background from the available chat wallpapers.'],
 ['9. 18+ Mode and privacy','If 18+ Mode is available, it is for adults only. Follow applicable rules and age requirements. Do not share OTPs, passwords, banking details or sensitive personal information with virtual characters or other users.'],
 ['10. Live Users','Open the Live button from Home to browse the available user list. Use All, Friend and Favorite tabs to explore it. Tap a user’s name or profile to view the information they have made available.'],
 ['11. Friend Requests and connections','Send Friend Requests to other users. Open Notification to review incoming requests and use the available controls to accept or decline them. Your connected users appear in the Friend list.'],
 ['12. Favorites and online status','Use the available Favorite control to keep a user in your favorites. Online/Offline indicators can help show connection status, but should not be treated as a guarantee of real-time availability.'],
 ['13. Live Chat and message ticks','Use Live Chat to exchange messages with other users where available. Single, double or blue ticks indicate message status according to the app’s current indicators. Live Chat messaging may require an active Subscription; check the plan details if access is locked.'],
 ['14. Voice/Video Calls and Live options','Use Call or Live communication options that are currently enabled and available to your account. Network conditions or the other user’s availability may prevent a connection. If an option is locked, review the Subscription requirements shown in the app.'],
 ['15. Profile, name, DP and UID','Open Profile to view or, where available, edit your name, profile photo/avatar, About and UID. You can also view information other users choose to share on their profiles. Avoid publishing private information.'],
 ['16. Stories/Status and Official Story','Use the Profile/Story section to post your own Story or Status when available, and view other users’ Stories. Stories disappear after the displayed time limit; check the duration shown when posting. Look for MAYABANDHAN Official Stories or updates in the relevant Official area.'],
 ['17. Share a Profile or the App','Use Share on a Profile or Story when the option is available. The Share App option on Home lets you send the MAYABANDHAN app link to others. Check what information will be shared before sending.'],
 ['18. Quiz and topic categories','Open the available general and topic-based categories in Quiz. Read each question and select your answer. Check the current Quiz screen for the daily free-answer allowance and reset time; a Subscription may be required after the allowance is used.'],
 ['19. Points and Leaderboard','Points earned through Quiz or other eligible activities may contribute to your score. View participant rankings on the Leaderboard. Points, ranks and reward eligibility follow the rules displayed in the relevant screen.'],
 ['20. Referral and your personal link','Open Referral to find your personal Referral Code and Share Link. Use Copy Link or Copy Code to share them. A new signup may be attributed to you when the person registers through your referral; use the referral link during signup for correct attribution.'],
 ['21. Referral Rewards and ranking','The Referral Dashboard shows your referrals, signups, paid subscribers, eligible rewards, membership levels and leaderboard information. Rewards are based on eligible referrals verified by the system. Current milestones, badges and reward conditions are defined by the Referral screen.'],
 ['22. Why choose a Subscription?','Use Free access to explore many parts of the app. When you reach a daily free allowance or a Subscription-locked action, an active plan can unlock more eligible Chat, Live Chat, Call, Quiz or other locked features. Check the current plan and lock screen to confirm exactly what is included in your account.'],
 ['23. Subscription plans and duration','The Subscription page lists available plans such as 1 month, 2 months, 3 months, 6 months and 1 year, with their current prices and duration. The displayed price applies. The subscription period begins after successful activation; renewals follow the rules shown in the app.'],
 ['24. QR/UPI payment and verification','Choose a plan, follow the QR/UPI instructions shown in the app and send the exact amount. Then upload the original payment screenshot to complete verification. The system may compare the payee name and amount read from the screenshot; this is not direct settlement confirmation from a bank. Do not reuse a screenshot.'],
 ['25. If a payment does not verify','After opening the Subscription page, complete verification within the time window shown in the app. If the amount or payee details do not match, the screenshot cannot be read, or the window expires, contact Help & Support. Pending or Failed payments are not successful payments; Admin review may be needed.'],
 ['26. Notifications and requests','Open Notification to review Friend Requests, account alerts, payment and subscription updates, and other available notices. Use the action shown for each item, such as Accept, Dismiss, Close or Delete.'],
 ['27. H&S — Help & Support','Open the three-dot menu and choose F&Q, then the H&S (Help & Support) button below it. Read the available guidance for account, OTP, login, chat, Live, Quiz, Referral, Subscription or payment issues.'],
 ['28. Install and update the app','Use Install App to add MAYABANDHAN to the Home Screen on a supported device. After installation, open the app with an internet connection so the available latest version can load. If a separate Admin Install option is provided, it is for authorized Admin use only.'],
 ['29. Logout and account deletion','Logout from Profile signs you out of the current account; you can return later using the same login details. Account Delete may permanently erase account information and chats. Read the confirmation carefully before proceeding.'],
 ['30. Admin, Official updates and what is coming','The Admin Panel is reserved for authorized Admin users. Depending on permissions, it supports user assistance, Q&A, Official Messages/Stories, Blue Tick, Subscription and operational tasks. Regular users cannot operate the Admin Panel. More features are planned for the future; planned features should not be mistaken for features already available.'],
 ['31. Safe and respectful use','Treat others respectfully, avoid sharing private or financial information with strangers, keep OTPs and passwords secret, and be cautious of suspicious requests. Prices, limits, timing and features may change; follow the current information displayed in the app.']
 ]}
 };
 const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
 function render(){
  const selected=document.getElementById('language')?.value;const saved=(()=>{try{return localStorage.getItem('maya_language')}catch(e){return ''}})();const lang=['bn','hi','en'].includes(selected)?selected:(['bn','hi','en'].includes(saved)?saved:(['bn','hi','en'].includes(window.language)?window.language:(typeof language!=='undefined'&&['bn','hi','en'].includes(language)?language:'bn')));
  const data=guide[lang]||guide.bn;
  document.getElementById('mayaAppGuideTitle').textContent=data.title;
  body.innerHTML='<p class="maya-guide-intro">'+esc(data.intro)+'</p>'+data.steps.map(s=>'<article class="maya-guide-step"><h3>'+esc(s[0])+'</h3><p>'+esc(s[1])+'</p></article>').join('')+'<section class="maya-guide-welcome"><h3>'+(lang==='bn'?'💗 MAYABANDHAN পরিবারের পক্ষ থেকে':lang==='hi'?'💗 MAYABANDHAN परिवार की ओर से':'💗 A message from the MAYABANDHAN family')+'</h3><p>'+esc(data.welcome)+'</p></section>';
 }
 function open(){
  render();
  modal.classList.remove('hidden');
  if(menu){menu.classList.add('hidden');menuToggle?.setAttribute('aria-expanded','false')}
  document.body.style.overflow='hidden';
  closeBtn?.focus();
 }
 function close(){
  modal.classList.add('hidden');
  document.body.style.overflow='';
  if(menu){menu.classList.remove('hidden');menuToggle?.setAttribute('aria-expanded','true')}
  faq?.focus();
 }
 faq.addEventListener('click',open);
 closeBtn?.addEventListener('click',close);
 modal.addEventListener('click',e=>{e.stopPropagation();if(e.target===modal)close()});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!modal.classList.contains('hidden'))close()});
 window.mayaRenderAppGuide=render;
})();



/* Localized MAYABANDHAN H&S prepared-answer chat. */
(()=>{
const $=id=>document.getElementById(id),modal=$('mayaHelpSupportChat'),button=$('menuHelpSupportButton'),close=$('mayaSupportClose'),form=$('mayaSupportForm'),input=$('mayaSupportInput'),messages=$('mayaSupportMessages'),quick=$('mayaSupportQuick');
if(!modal||!button||!close||!form||!input||!messages||!quick)return;
const ui={
bn:{title:'MAYABANDHAN সহায়তা',hint:'MAYABANDHAN Support Team',placeholder:'আপনার প্রশ্ন লিখুন…',send:'পাঠান',welcome:'নমস্কার! MAYABANDHAN অ্যাপ সম্পর্কে কী জানতে চান? প্রশ্ন লিখুন অথবা নিচের বিষয় বেছে নিন।',fallback:'এই প্রশ্নটির নির্দিষ্ট উত্তর এখনো তালিকায় নেই। Login, OTP, Chat, Live, Story, Quiz, Referral, Subscription বা Payment-এর মতো বিষয় লিখে আবার প্রশ্ন করুন।',quick:['অ্যাকাউন্ট','লগইন / OTP','বন্ধু ও Live','Story / Profile','Quiz','Referral','Subscription','Payment'],you:'আপনি'},
hi:{title:'MAYABANDHAN सहायता',hint:'MAYABANDHAN Support Team',placeholder:'अपना सवाल लिखें…',send:'भेजें',welcome:'नमस्ते! MAYABANDHAN ऐप के बारे में क्या जानना चाहते हैं? सवाल लिखें या नीचे कोई विषय चुनें।',fallback:'इस सवाल का खास जवाब अभी सूची में नहीं है। Login, OTP, Chat, Live, Story, Quiz, Referral, Subscription या Payment जैसे विषय लिखकर फिर पूछें।',quick:['अकाउंट','Login / OTP','दोस्त और Live','Story / Profile','Quiz','Referral','Subscription','Payment'],you:'आप'},
en:{title:'MAYABANDHAN Help & Support',hint:'MAYABANDHAN Support Team',placeholder:'Type your question…',send:'Send',welcome:'Hello! What would you like to know about MAYABANDHAN? Type your question or choose a topic below.',fallback:'This exact question is not in the help list yet. Try a topic such as Login, OTP, Chat, Live, Story, Quiz, Referral, Subscription or Payment.',quick:['Account','Login / OTP','Friends & Live','Story / Profile','Quiz','Referral','Subscription','Payment'],you:'You'}
};
const data={
bn:[
[['register','নতুন অ্যাকাউন্ট','account create','signup','notun account','account khulbo','account kivabe khulbo','amar account','ami account khulbo','account banabo'],'নতুন অ্যাকাউন্ট কীভাবে খুলব?','Login স্ক্রিনে Register/Create Account বেছে নিন। নাম, মোবাইল নম্বর বা ইমেইল দিন, OTP যাচাই করুন এবং পাসওয়ার্ড তৈরি করুন।'],
[['login','লগইন','log in','dhukte parchi na','login hocche na','amar login hocche na','login korte parchi na'],'লগইন হচ্ছে না কেন?','মোবাইল নম্বর/ইমেইল ও পাসওয়ার্ড ঠিক আছে কি না দেখুন এবং ইন্টারনেট পরীক্ষা করুন। পাসওয়ার্ড ভুলে গেলে Forgot Password ব্যবহার করুন।'],
[['otp','ওটিপি','otp ashe na','otp pachhi na','code ashe na','amar otp asche na','otp pachhi na keno'],'OTP না এলে কী করব?','নম্বর বা ইমেইল ঠিক লিখেছেন কি না দেখুন। নেটওয়ার্ক, SMS ও ইমেইল ইনবক্স পরীক্ষা করে স্ক্রিনে থাকলে কিছুক্ষণ পরে আবার OTP চান। কাউকে OTP দেবেন না।'],
[['password','পাসওয়ার্ড','pass bhule','password bhule','forgot password','password vule gechi','pass vule gechi'],'পাসওয়ার্ড ভুলে গেলে?','Forgot Password চাপুন, অ্যাকাউন্টের মোবাইল/ইমেইল দিন, OTP যাচাই করুন এবং নতুন পাসওয়ার্ড সেট করুন।'],
[['language','ভাষা','bangla','বাংলা','hindi','হিন্দি','english','bhasha'],'অ্যাপের ভাষা কীভাবে বদলাব?','Language তালিকা থেকে বাংলা, हिन्दी অথবা English বেছে নিন। F&Q ও H&S-সহ সমর্থিত লেখা নির্বাচিত ভাষায় দেখাবে। অন্য ভাষা Coming Soon।'],
[['character','চরিত্র','কথা বলব','chat start','kotha bolbo','conversation'],'কথোপকথন শুরু করব কীভাবে?','Home থেকে পছন্দের কথোপকথনের চরিত্র বেছে Chat খুলুন। বার্তা লিখে Send চাপুন। প্রতিটি চরিত্রের আলাদা কথোপকথন থাকে।'],
[['free message','message limit','daily message','ফ্রি মেসেজ','message sesh','২০ মেসেজ'],'ফ্রি Chat সীমা শেষ হলে?','দৈনিক ফ্রি মেসেজের সীমা শেষ হলে অ্যাপ Subscription নিতে বলবে। বর্তমান সীমা ও প্ল্যানের সুবিধা অ্যাপের স্ক্রিনে দেখুন।'],
[['clear chat','চ্যাট মুছ','chat delete','history delete'],'পুরোনো Chat মুছব কীভাবে?','চরিত্রের Chat স্ক্রিনে Clear Chat অপশন থাকলে ব্যবহার করুন। নিশ্চিত করার আগে সতর্কবার্তা পড়ুন; মুছে গেলে ফেরত নাও পাওয়া যেতে পারে।'],
[['live','লাইভ','live users','লাইভ ইউজার','all friend favorite'],'Live Users কোথায় পাব?','Home-এর Live বাটনে চাপুন। All, Friend ও Favorite ট্যাব থেকে তালিকা দেখুন। প্রোফাইল খুলতে ব্যবহারকারীর নাম বা ছবিতে চাপুন।'],
[['friend request','ফ্রেন্ড রিকোয়েস্ট','বন্ধু অনুরোধ','bondhu','friend add','request pathabo','bondhu request pathabo','friend request kivabe pathabo'],'Friend Request পাঠাব বা গ্রহণ করব কীভাবে?','Live Users থেকে প্রোফাইল খুলে Friend Request পাঠান। আসা অনুরোধ Notification-এ দেখুন এবং Accept বা Reject করুন।'],
[['favorite','প্রিয়','প্রিয়','fav','favourite'],'Favorite-এ কাউকে রাখব কীভাবে?','Live Users বা প্রোফাইলে Favorite/তারকা অপশন থাকলে চাপুন। Favorite ট্যাব থেকে তালিকা দেখতে পারবেন।'],
[['online','offline','এক টিক','দুই টিক','নীল টিক','tick','seen'],'টিক চিহ্নগুলোর মানে কী?','Live Chat-এর টিক বার্তা পাঠানো, পৌঁছানো বা দেখা হওয়ার অবস্থা বোঝায়। সঠিক অর্থ চ্যাট স্ক্রিনের বর্তমান নির্দেশনা অনুযায়ী বুঝুন।'],
[['live chat','লাইভ চ্যাট','live message'],'Live Chat-এ মেসেজ যাচ্ছে না কেন?','Live Chat-এ বার্তা পাঠানো Subscription-নির্ভর হতে পারে। আপনার প্ল্যানে সুবিধাটি আছে কি না দেখুন; লক থাকলে Subscription পেজের নির্দেশ পড়ুন।'],
[['call','কল','voice call','video call','ভিডিও কল','ভয়েস কল'],'Voice/Video Call কীভাবে করব?','Live-এ আপনার অ্যাকাউন্টে চালু ও উপলব্ধ Call অপশন ব্যবহার করুন। নেটওয়ার্ক বা অপর ব্যবহারকারীর অনুপস্থিতিতে কল নাও লাগতে পারে।'],
[['profile','প্রোফাইল','dp','avatar','about','uid','নাম পরিবর্তন'],'Profile, DP বা About বদলাব কীভাবে?','Profile খুলে Edit অপশন ব্যবহার করুন। উপলব্ধ থাকলে নাম, DP/Avatar ও About পরিবর্তন করুন। UID আপনার পরিচিতি নম্বর।'],
[['story','স্টোরি','status','স্ট্যাটাস','story delete','status dibo','story dibo','status kaise lagaye'],'Story/Status পোস্ট করব কীভাবে?','Profile-এর Story/Status অংশে নতুন লেখা দিয়ে পোস্ট করুন। Story-এর সময়সীমা পোস্টের সময় অ্যাপে দেখানো হয়। নিজের Story মুছতে Delete অপশন ব্যবহার করুন।'],
[['quiz','কুইজ','প্রশ্ন উত্তর','quiz answer','খেলব','quiz khelbo','quiz kaise khele'],'Quiz কীভাবে খেলব?','Quiz বিভাগে ক্যাটাগরি বেছে প্রশ্নের উত্তর দিন। দৈনিক ফ্রি উত্তরের সীমা ও Reset সময় Quiz স্ক্রিনে দেখুন; সীমা শেষে Subscription লাগতে পারে।'],
[['leaderboard','লিডারবোর্ড','rank','র‍্যাঙ্ক','points','পয়েন্ট','badge','ব্যাজ'],'Points ও Leaderboard কোথায়?','Quiz Leaderboard এবং Profile-এর Badge/Rank অংশে উপলব্ধ স্কোর, অবস্থান ও ব্যাজ দেখুন। পুরস্কারের শর্ত সংশ্লিষ্ট স্ক্রিনে থাকে।'],
[['referral','রেফারেল','refer','referral link','referral code','invite','bondhu pathabo','refer korbo','referral kaise kare'],'Referral Link/Code কোথায় পাব?','Referral and Rewards পেজে ব্যক্তিগত Link ও Code দেখুন। Copy Link বা Copy Code দিয়ে শেয়ার করুন; সাইন আপের সময় লিংক/কোড ব্যবহার করতে হবে।'],
[['reward','পুরস্কার','paid referral','referral rank','blue tick','ব্লু টিক'],'Referral Reward বা Blue Tick কীভাবে পাব?','Referral Dashboard-এ যোগ্য রেফারেল, Paid Subscribers, র‍্যাঙ্ক ও বর্তমান পুরস্কারের শর্ত দেখুন। সিস্টেমে যাচাই হওয়া রেফারেলই গণনা হয়।'],
[['subscription','সাবস্ক্রিপশন','plan','প্ল্যান','premium','মেয়াদ','renew','subscription nebo','subscription kaise le'],'Subscription Plan ও মেয়াদ কোথায়?','Subscription পেজে উপলব্ধ প্ল্যান, মূল্য ও মেয়াদ দেখুন। পেমেন্ট যাচাই ও প্ল্যান সক্রিয় হলে মেয়াদ শুরু হয়।'],
[['payment','পেমেন্ট','qr','upi','phonepe','ফোনপে','screenshot','স্ক্রিনশট','utr','টাকা পাঠ','taka pathabo','payment korlam'],'QR/UPI দিয়ে পেমেন্ট করব কীভাবে?','প্ল্যান বেছে QR/UPI নির্দেশনা মেনে সঠিক টাকা পাঠান। তারপর আসল পেমেন্ট স্ক্রিনশট ও চাওয়া তথ্য জমা দিয়ে যাচাই করুন।'],
[['pending','failed','payment verify','পেমেন্ট সমস্যা','payment problem','পেমেন্ট আটকে'],'Payment Pending/Failed হলে?','Pending বা Failed মানে পেমেন্ট সফলভাবে যাচাই হয়নি। একই স্ক্রিনশট বারবার দেবেন না। Subscription পেজের সময়সীমা ও নির্দেশনা দেখুন।'],
[['notification','নোটিফিকেশন','request accept','অনুরোধ গ্রহণ'],'Notification কোথায় পাব?','উপরের 🔔 বাটনে চাপুন। Friend Request ও অন্যান্য নোটিশ দেখুন এবং Accept, Dismiss বা Delete অপশন ব্যবহার করুন।'],
[['help','support','সহায়তা','সাহায্য','faq','h&s'],'Help & Support কোথায়?','তিন-ডট মেনু খুলে F&Q অথবা H&S চাপুন। এখানে অ্যাপ ব্যবহারের সাধারণ প্রশ্নের প্রস্তুত উত্তর পাওয়া যাবে।'],
[['install','ইনস্টল','home screen','pwa','update','আপডেট'],'অ্যাপ Install/Update করব কীভাবে?','Install App বাটনে সমর্থিত ডিভাইসে Home Screen-এ অ্যাপ যোগ করুন। নতুন আপডেট পেতে ইন্টারনেট রেখে অ্যাপ আবার খুলুন।'],
[['logout','লগআউট','sign out','ber hobo'],'Logout করব কীভাবে?','Profile খুলে Logout চাপুন। পরে একই লগইন তথ্য দিয়ে আবার অ্যাকাউন্টে ঢুকতে পারবেন।'],
[['delete account','অ্যাকাউন্ট ডিলিট','account delete','permanent delete','স্থায়ীভাবে মুছ'],'অ্যাকাউন্ট Delete করলে কী হবে?','Profile-এর Account Delete/Cancel Account অপশনে অ্যাকাউন্ট স্থায়ীভাবে মুছে যেতে পারে। প্রোফাইল ও তথ্য হারাতে পারেন; নিশ্চিত করার আগে সতর্কবার্তা পড়ুন।'],
[['privacy','নিরাপত্তা','scam','otp share','password share','ব্যক্তিগত তথ্য'],'অ্যাকাউন্ট নিরাপদ রাখব কীভাবে?','OTP, পাসওয়ার্ড, ব্যাংক তথ্য কাউকে দেবেন না। সন্দেহজনক অনুরোধ এড়িয়ে চলুন এবং অপ্রয়োজনীয় ব্যক্তিগত তথ্য প্রকাশ করবেন না।']
],
hi:[
[['register','नया अकाउंट','नया खाता','account create','signup','naya account','mera account kaise','account kaise banau','mujhe account banana'],'नया अकाउंट कैसे बनाएँ?','Login स्क्रीन पर Register/Create Account चुनें। नाम, मोबाइल या ईमेल भरें, OTP सत्यापित करें और पासवर्ड बनाएँ।'],
[['login','लॉगिन','log in','login nahi','login nahi ho','sign in','mera login nahi ho raha'],'Login नहीं हो रहा, क्या करूँ?','मोबाइल/ईमेल और पासवर्ड जाँचें तथा इंटरनेट देखें। पासवर्ड भूल गए हों तो Forgot Password चुनें।'],
[['otp','ओटीपी','otp nahi','otp nahi aa','code nahi','otp nahi aa raha'],'OTP नहीं आए तो क्या करें?','मोबाइल नंबर/ईमेल सही दर्ज करें। नेटवर्क और SMS/ईमेल इनबॉक्स देखें। विकल्प हो तो थोड़ी देर बाद OTP फिर माँगें। OTP किसी को न बताएँ।'],
[['password','पासवर्ड','password bhool','pass bhul','forgot password'],'पासवर्ड भूलने पर क्या करें?','Forgot Password चुनें, अकाउंट का मोबाइल/ईमेल दें, OTP सत्यापित करें और नया पासवर्ड बनाएँ।'],
[['language','भाषा','hindi','हिंदी','bangla','बंगाली','english','bhasha'],'ऐप की भाषा कैसे बदलें?','Language सूची से বাংলা, हिन्दी या English चुनें। F&Q और H&S सहित समर्थित टेक्स्ट चुनी हुई भाषा में दिखेगा। बाकी भाषाएँ Coming Soon हैं।'],
[['character','किरदार','बातचीत','chat start','baat karu','conversation'],'बातचीत कैसे शुरू करें?','Home पर पसंद का बातचीत वाला किरदार चुनें और Chat खोलें। संदेश लिखकर Send दबाएँ। हर किरदार की बातचीत अलग रहती है।'],
[['free message','message limit','daily message','मुफ्त संदेश','फ्री मैसेज','message khatam'],'मुफ़्त Chat सीमा पूरी होने पर?','दैनिक मुफ़्त संदेश सीमा पूरी होने पर ऐप Subscription लेने का संदेश दिखाता है। मौजूदा सीमा और प्लान की सुविधाएँ स्क्रीन पर देखें।'],
[['clear chat','chat delete','चैट हट','history delete'],'पुरानी Chat कैसे हटाएँ?','किरदार की Chat स्क्रीन पर Clear Chat विकल्प हो तो चुनें। पुष्टि से पहले चेतावनी पढ़ें; हटाई गई बातचीत वापस न मिले।'],
[['live','लाइव','live users','लाइव यूज़र','all friend favorite'],'Live Users कहाँ मिलेंगे?','Home पर Live दबाएँ। All, Friend और Favorite टैब देखें। प्रोफ़ाइल खोलने के लिए उपयोगकर्ता के नाम या फोटो पर टैप करें।'],
[['friend request','फ्रेंड रिक्वेस्ट','दोस्त अनुरोध','dost','friend add','request bheju','dost kaise jode','friend request kaise bheje'],'Friend Request कैसे भेजें या स्वीकार करें?','Live Users में प्रोफ़ाइल खोलकर Friend Request भेजें। आने वाली रिक्वेस्ट Notification में देखें और Accept या Reject करें।'],
[['favorite','पसंदीदा','fav','favourite'],'Favorite में किसी को कैसे रखें?','Live Users या प्रोफ़ाइल में Favorite/स्टार विकल्प उपलब्ध हो तो दबाएँ। सूची Favorite टैब में मिलेगी।'],
[['online','offline','एक टिक','दो टिक','नीला टिक','tick','seen'],'Ticks का क्या मतलब है?','Live Chat के टिक संदेश भेजे जाने, पहुँचने या देखे जाने की स्थिति बताते हैं। सही अर्थ चैट स्क्रीन के मौजूदा संकेत से समझें।'],
[['live chat','लाइव चैट','live message'],'Live Chat संदेश क्यों नहीं जा रहा?','Live Chat संदेश भेजना Subscription पर निर्भर हो सकता है। अपने प्लान में सुविधा देखें; लॉक होने पर Subscription पेज के निर्देश पढ़ें।'],
[['call','कॉल','voice call','video call','वीडियो कॉल','voice'],'Voice/Video Call कैसे करें?','Live में वही Call विकल्प इस्तेमाल करें जो आपके अकाउंट में उपलब्ध है। नेटवर्क या दूसरे उपयोगकर्ता की उपलब्धता के कारण कॉल न लगे।'],
[['profile','प्रोफ़ाइल','dp','avatar','about','uid'],'Profile, DP या About कैसे बदलें?','Profile में Edit चुनें। उपलब्ध होने पर नाम, DP/Avatar और About बदलें। UID आपकी पहचान संख्या है।'],
[['story','स्टोरी','status','स्टेटस','story delete','status kaise lagaye'],'Story/Status कैसे पोस्ट करें?','Profile के Story/Status भाग में लिखकर पोस्ट करें। अवधि पोस्ट करते समय दिखाई जाती है। अपनी Story हटाने के लिए Delete चुनें।'],
[['quiz','क्विज़','क्विज','सवाल जवाब','quiz answer'],'Quiz कैसे खेलें?','Quiz में श्रेणी चुनें और सवालों के जवाब दें। दैनिक मुफ़्त सीमा और Reset समय Quiz स्क्रीन पर देखें; सीमा के बाद Subscription लग सकता है।'],
[['leaderboard','लीडरबोर्ड','rank','रैंक','points','पॉइंट','badge','बैज'],'Points और Leaderboard कहाँ देखें?','Quiz Leaderboard और Profile के Badge/Rank भाग में स्कोर, रैंक और बैज देखें। पुरस्कार की शर्तें संबंधित स्क्रीन पर होती हैं।'],
[['referral','रेफ़रल','refer','referral link','referral code','invite'],'Referral Link/Code कहाँ मिलेगा?','Referral and Rewards पेज खोलें। अपना Link और Code Copy Link/Copy Code से साझा करें। Signup के समय लिंक/कोड इस्तेमाल करें।'],
[['reward','इनाम','पुरस्कार','paid referral','referral rank','blue tick','ब्लू टिक'],'Referral Reward या Blue Tick कैसे मिलेगा?','Referral Dashboard में योग्य Referral, Paid Subscribers, रैंक और मौजूदा पुरस्कार शर्तें देखें। सिस्टम से सत्यापित Referral ही गिने जाते हैं।'],
[['subscription','सब्सक्रिप्शन','plan','प्लान','premium','अवधि','renew'],'Subscription Plan और अवधि कहाँ देखें?','Subscription पेज पर उपलब्ध प्लान, कीमत और अवधि देखें। भुगतान सत्यापन और प्लान सक्रिय होने पर अवधि शुरू होती है।'],
[['payment','पेमेंट','qr','upi','phonepe','screenshot','स्क्रीनशॉट','utr','पैसे भेज','paise bhej diye','payment pending hai'],'QR/UPI से भुगतान कैसे करें?','प्लान चुनें, QR/UPI निर्देश से सही राशि भेजें और असली भुगतान स्क्रीनशॉट व माँगी गई जानकारी Verification के लिए जमा करें।'],
[['pending','failed','payment verify','पेमेंट समस्या','payment problem','भुगतान अटका'],'Payment Pending/Failed हो तो?','Pending या Failed का मतलब भुगतान सत्यापित नहीं हुआ। वही स्क्रीनशॉट दोबारा न दें। Subscription पेज की समय-सीमा और निर्देश देखें।'],
[['notification','नोटिफिकेशन','request accept','अनुरोध'],'Notification कहाँ मिलेंगे?','ऊपर 🔔 बटन दबाएँ। Friend Request और सूचनाएँ देखें तथा Accept, Dismiss या Delete विकल्प इस्तेमाल करें।'],
[['help','support','मदद','सहायता','faq','h&s'],'Help & Support कहाँ है?','तीन-बिंदु मेनू खोलें और F&Q या H&S चुनें। यहाँ ऐप इस्तेमाल करने के सामान्य सवालों के तैयार जवाब मिलेंगे।'],
[['install','इंस्टॉल','home screen','pwa','update','अपडेट'],'ऐप Install/Update कैसे करें?','Install App से समर्थित डिवाइस पर Home Screen में जोड़ें। अपडेट पाने के लिए इंटरनेट के साथ ऐप फिर खोलें।'],
[['logout','लॉगआउट','sign out','बाहर निकल'],'Logout कैसे करें?','Profile खोलकर Logout दबाएँ। बाद में उसी Login जानकारी से फिर प्रवेश कर सकते हैं।'],
[['delete account','अकाउंट डिलीट','account delete','permanent delete','खाता हटाना'],'Account Delete करने पर क्या होगा?','Profile का Account Delete/Cancel Account विकल्प अकाउंट और संबंधित जानकारी स्थायी रूप से मिटा सकता है। पुष्टि से पहले चेतावनी पढ़ें।'],
[['privacy','सुरक्षा','scam','otp share','password share','निजी जानकारी'],'अकाउंट सुरक्षित कैसे रखें?','OTP, पासवर्ड और बैंक जानकारी किसी को न दें। संदिग्ध अनुरोधों से बचें और अनावश्यक निजी जानकारी सार्वजनिक न करें।']
],
en:[
[['register','create account','new account','signup','sign up'],'How do I create an account?','Choose Register/Create Account on the login screen. Enter your name, mobile number or email, verify the OTP and create a password.'],
[['login','log in','sign in','cannot login','cant login'],'Why can’t I log in?','Check your mobile/email and password, then check your internet connection. Use Forgot Password if you cannot remember your password.'],
[['otp','verification code','otp not','code not'],'What if I do not receive an OTP?','Check your mobile number/email and your network, SMS or email inbox. If available, request another OTP after a short wait. Never share your OTP.'],
[['password','forgot password','reset password'],'How do I reset my password?','Choose Forgot Password, enter the mobile number or email linked to your account, verify the OTP and set a new password.'],
[['language','change language','bengali','bangla','hindi','english'],'How do I change the app language?','Choose বাংলা, हिन्दी or English from Language. Supported F&Q and Help & Support text follows your selected language. Other languages are Coming Soon.'],
[['character','start chat','conversation','talk to'],'How do I start a conversation?','Choose a conversation character on Home and open Chat. Type a message and press Send. Each character has a separate conversation.'],
[['free message','message limit','daily message','free chat'],'What happens when the free Chat limit ends?','When the daily free message allowance is used, the app prompts you to subscribe. Check the current limit and plan benefits shown in the app.'],
[['clear chat','delete chat','chat history'],'How do I clear a conversation?','Use Clear Chat on the relevant character’s Chat screen if available. Read the confirmation; deleted conversations may not be recoverable.'],
[['live','live users','live list','all friend favorite'],'Where do I find Live Users?','Tap Live on Home. Browse All, Friend and Favorite tabs. Tap a user’s name or photo to view their profile.'],
[['friend request','add friend','accept request','send request'],'How do I send or accept a Friend Request?','Open a profile from Live Users to send a Friend Request. Incoming requests appear in Notification, where you can Accept or Reject them.'],
[['favorite','favourite','star user'],'How do I add someone to Favorites?','Use the Favorite/star option on Live Users or a profile when available. Open the Favorite tab to view the list.'],
[['online','offline','single tick','double tick','blue tick','seen','message ticks'],'What do the message ticks mean?','Live Chat ticks indicate message sending, delivery or seen status. Follow the current explanation shown in the chat screen.'],
[['live chat','live message'],'Why can’t I send a Live Chat message?','Live Chat messaging may depend on your Subscription. Check your plan and review the Subscription page if the feature is locked.'],
[['call','voice call','video call'],'How do I make a Voice or Video Call?','Use a Call option in Live only when it is enabled and available to your account. Network conditions or the other user’s availability may prevent a connection.'],
[['profile','dp','avatar','about','uid'],'How do I edit my Profile, DP or About?','Open Profile and choose Edit. Update your name, DP/avatar or About where available. Your UID is shown as your account identifier.'],
[['story','status','post story','delete story'],'How do I post a Story or Status?','Write and post from the Story/Status section in Profile. The app shows the duration when posting. Use Delete to remove your own Story when available.'],
[['quiz','play quiz','quiz limit','daily quiz'],'How do I play Quiz?','Open Quiz, choose a category and answer the questions. Check the Quiz screen for the daily free allowance and reset time; a Subscription may be needed after the limit.'],
[['leaderboard','rank','points','badge','badges'],'Where can I see Points and Leaderboard?','Check the Quiz Leaderboard and Badge/Rank area in Profile. Reward conditions are shown on the relevant screen.'],
[['referral','refer','referral link','referral code','invite'],'Where can I find my Referral Link or Code?','Open Referral and Rewards. Copy your personal Link or Code and share it. Use it during signup for correct referral attribution.'],
[['reward','rewards','paid referral','referral rank','blue tick'],'How do Referral Rewards or Blue Tick work?','Review eligible referrals, paid subscribers, ranking and current reward rules in the Referral Dashboard. Only referrals verified by the system count.'],
[['subscription','plan','premium','duration','renew'],'Where can I see Subscription plans and duration?','Open Subscription to view available plans, prices and durations. The period starts after payment verification and successful activation.'],
[['payment','qr','upi','phonepe','screenshot','utr','pay'],'How do I pay by QR or UPI?','Choose a plan, follow its QR/UPI instructions and send the exact amount. Submit the original payment screenshot and requested details for verification.'],
[['pending','failed','payment issue','payment verify','not activated'],'What if my payment is Pending or Failed?','Pending or Failed means the payment has not been verified successfully. Do not reuse a screenshot. Check the Subscription page instructions and time window.'],
[['notification','notifications','alerts','request accept'],'Where do I manage Notifications?','Tap the 🔔 button. Review Friend Requests and other notices, then use the available Accept, Dismiss or Delete action.'],
[['help','support','faq','h&s'],'Where is Help & Support?','Open the three-dot menu and choose F&Q or H&S. This chat provides prepared answers to common questions about the app.'],
[['install','installation','home screen','pwa','update app'],'How do I install or update the app?','Use Install App to add MAYABANDHAN to the Home Screen on a supported device. Reopen it with an internet connection to receive available updates.'],
[['logout','log out','sign out'],'How do I log out?','Open Profile and tap Logout. You can sign in again later with the same account details.'],
[['delete account','account deletion','permanent delete','remove account'],'What happens if I delete my account?','Account Delete/Cancel Account in Profile may permanently erase your account and related information. Read the confirmation carefully.'],
[['privacy','security','scam','share otp','share password'],'How do I keep my account safe?','Never share your OTP, password, banking details or private documents. Avoid suspicious requests and do not publish unnecessary personal information.']
]};
const lang=()=>typeof language!=='undefined'&&['bn','hi','en'].includes(language)?language:(['bn','hi','en'].includes(localStorage.maya_language)?localStorage.maya_language:'bn');
const norm=s=>String(s||'').toLowerCase().normalize('NFKC').replace(/[\u200c\u200d]/g,'').replace(/[^\p{L}\p{N}\s]/gu,' ').replace(/\s+/g,' ').trim();
function add(kind,value){const row=document.createElement('div');row.className='maya-support-row '+(kind==='user'?'is-user':'is-team');const bubble=document.createElement('div');bubble.className='maya-support-bubble';bubble.textContent=value;if(kind==='user')row.append(bubble);else{const avatar=document.createElement('img');avatar.className='maya-support-avatar';avatar.src='/static/maya-logo.webp?v=20261226-logo2';avatar.alt='MAYABANDHAN';const wrap=document.createElement('div'),name=document.createElement('b');wrap.className='maya-support-message-wrap';name.className='maya-support-sender';name.textContent='MAYABANDHAN Support Team';wrap.append(name,bubble);row.append(avatar,wrap)}messages.append(row);messages.scrollTop=messages.scrollHeight}
function answer(q){const query=norm(q);let chosen=null,top=0;for(const item of data[lang()]){let score=0;for(const key of item[0]){const k=norm(key);if(k&&query.includes(k))score+=Math.min(5,Math.max(1,k.length/4))}if(score>top){top=score;chosen=item}}return chosen&&top>0?chosen[2]:ui[lang()].fallback}
function send(q){q=String(q||'').trim();if(!q)return;add('user',q);input.value='';setTimeout(()=>add('team',answer(q)),150)}
function open(){const l=lang(),t=ui[l];$('mayaSupportTitle').textContent=t.title;$('mayaSupportHint').textContent=t.hint;input.placeholder=t.placeholder;$('mayaSupportSend').textContent=t.send;messages.replaceChildren();add('team',t.welcome);quick.replaceChildren();const ids=[0,1,8,14,16,18,20,21];t.quick.forEach((label,i)=>{const b=document.createElement('button');b.type='button';b.textContent=label;b.onclick=()=>send(data[l][ids[i]][1]);quick.append(b)});modal.classList.remove('hidden');document.body.style.overflow='hidden';input.focus()}
function shut(){modal.classList.add('hidden');document.body.style.overflow='';button.focus()}
button.addEventListener('click',e=>{e.preventDefault();e.stopPropagation();$('headerMenuPopup')?.classList.add('hidden');$('headerMenuButton')?.setAttribute('aria-expanded','false');open()});
close.addEventListener('click',shut);modal.addEventListener('click',e=>{if(e.target===modal)shut()});form.addEventListener('submit',e=>{e.preventDefault();send(input.value)});document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!modal.classList.contains('hidden'))shut()});window.mayaHelpSupportOpen=open;
})();
