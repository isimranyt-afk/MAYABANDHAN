const $=s=>document.querySelector(s);
let installPrompt=null;
let uid=localStorage.maya_uid||'';
let authMode='login';
const ACTIVE_LANGUAGES=['bn','hi','en'];
const COMING_SOON_LANGUAGES={ta:'Tamil',te:'Telugu',mr:'Marathi',gu:'Gujarati',kn:'Kannada',ml:'Malayalam',pa:'Punjabi',ur:'Urdu',or:'Odia',as:'Assamese'};
let chars=[],active=null,chatSessionId=null,language=ACTIVE_LANGUAGES.includes(localStorage.maya_language)?localStorage.maya_language:'bn',busy=false,fullPhotoSprite=true,adultMode=false,displayName=localStorage.maya_name||'বন্ধু';

const words={
bn:{authTitle:'Love Is Everything',login:'লগইন',register:'নতুন অ্যাকাউন্ট',authHintRegister:'প্রথমবার ব্যবহার করলে নতুন অ্যাকাউন্ট তৈরি করুন। পরে একই মোবাইল নম্বর/ইমেইল ও পাসওয়ার্ড দিয়ে লগইন করবেন।',authHintLogin:'আগে অ্যাকাউন্ট তৈরি করে থাকলে মোবাইল নম্বর/ইমেইল ও পাসওয়ার্ড দিয়ে লগইন করুন।',authName:'নাম',identifier:'মোবাইল নম্বর / ইমেইল',password:'পাসওয়ার্ড',create:'অ্যাকাউন্ট তৈরি করুন',authNote:'একই পাসওয়ার্ড দিয়ে মোবাইল নম্বর অথবা ইমেইল ব্যবহার করে লগইন করা যাবে।',logout:'লগআউট',install:'অ্যাপ ইনস্টল',adult:'১৮+ মোড',deleteAccount:'আমার সব চ্যাট ও তথ্য মুছে দাও',wallTitle:'চ্যাটের ওয়ালপেপার',wallDesc:'এই চরিত্রের চ্যাটের জন্য পছন্দের ব্যাকগ্রাউন্ড বেছে নাও।',wallClose:'বন্ধ করো',wallNames:['রোজ গার্ডেন','হার্টবিট','লাভ লেটার','মুনলাইট লাভ','পিঙ্ক রোমান্স','সাকুরা লাভ','ড্রিমি হার্টস','রোজ পেটাল','স্টারলাইট লাভ','ইটারনাল লাভ'],clearLabel:'চ্যাট মুছুন',backLabel:'ফিরে যাও',sendLabel:'পাঠাও',editName:'নাম',title:'কার সঙ্গে গল্প করবে?',subtitle:'তোমার পছন্দের সঙ্গীকে বেছে নাও',action:'চ্যাট শুরু করো',empty:'হ্যালো! আজ তোমার সঙ্গে গল্প করতে ভালো লাগবে। 💗',placeholder:'মনের কথা লিখো…',typing:'লিখছি…',failed:'দুঃখিত, এখন উত্তর দিতে পারছি না। একটু পরে আবার চেষ্টা করো।',clear:'এই চরিত্রের সঙ্গে তোমার পুরো চ্যাট মুছে ফেলবে?',cleared:'চ্যাট মুছে ফেলা হয়েছে। আবার গল্প শুরু করি। 💗',sub:'অনলাইন • তোমার সঙ্গে গল্প করছে',home:'হোম',privacy:'এরা AI-চালিত ভার্চুয়াল চরিত্র, বাস্তব মানুষ নয়।',language:'ভাষা',about:'পরিচয়',confirm:'মুছে ফেলো',brand:'মনের কথা, নিজের ভাষায় 💗',foot:'মায়াবন্ধন একটি ভার্চুয়াল সঙ্গী • ব্যক্তিগত তথ্য শেয়ারে সতর্ক থাকো',inshallah:'ইনশাআল্লাহ'},
hi:{brand:'दिल की बात, अपनी भाषा में 💗',foot:'मायाबंधन एक वर्चुअल साथी है • निजी जानकारी साझा करने में सावधान रहें',language:'भाषा',home:'होम',privacy:'ये AI द्वारा संचालित वर्चुअल किरदार हैं, असली लोग नहीं।',typing:'लिख रही हूँ…',failed:'माफ़ करना, अभी जवाब नहीं दे पा रही। थोड़ी देर बाद कोशिश करें।',cleared:'चैट मिटा दी गई। फिर से बात शुरू करें। 💗',sub:'ऑनलाइन • आपसे बातें कर रही है',placeholder:'अपने दिल की बात लिखो…',action:'चैट शुरू करें',empty:'नमस्ते! आज तुमसे बातें करके अच्छा लगेगा। 💗',clear:'क्या इस किरदार के साथ पूरी चैट मिटानी है?',confirm:'मिटाएँ',inshallah:'इंशाअल्लाह',authTitle:'मायाबंधन',login:'लॉगिन',register:'नया अकाउंट',authHintRegister:'पहली बार उपयोग कर रहे हैं तो नया अकाउंट बनाएँ। बाद में उसी मोबाइल नंबर/ईमेल और पासवर्ड से लॉगिन करें।',authHintLogin:'पहले से अकाउंट है तो मोबाइल नंबर/ईमेल और पासवर्ड से लॉगिन करें।',authName:'नाम',identifier:'मोबाइल नंबर / ईमेल',password:'पासवर्ड',create:'अकाउंट बनाएँ',authNote:'उसी पासवर्ड से मोबाइल नंबर या ईमेल द्वारा लॉगिन किया जा सकता है।',logout:'लॉगआउट',install:'ऐप इंस्टॉल',adult:'18+ मोड',deleteAccount:'मेरी सभी चैट और जानकारी मिटाएँ',wallTitle:'चैट वॉलपेपर',wallDesc:'इस किरदार की चैट के लिए बैकग्राउंड चुनें।',wallClose:'बंद करें',wallNames:['रोज़ गार्डन','हार्टबीट','लव लेटर','मूनलाइट लव','पिंक रोमांस','सकुरा लव','ड्रीमी हार्ट्स','रोज़ पेटल','स्टारलाइट लव','इटरनल लव'],clearLabel:'चैट मिटाएँ',backLabel:'वापस',sendLabel:'भेजें',editName:'नाम',title:'किससे बातें करोगे?',subtitle:'अपनी पसंद की साथी चुनें',action:'चैट शुरू करें',empty:'नमस्ते! आज तुमसे बातें करके अच्छा लगेगा। 💗',placeholder:'अपने दिल की बात लिखो…',typing:'लिख रही हूँ…',failed:'माफ़ करना, अभी जवाब नहीं दे पा रही। थोड़ी देर बाद कोशिश करो।',clear:'क्या इस किरदार के साथ पूरी चैट मिटानी है?',cleared:'चैट मिटा दी गई। फिर से बात शुरू करें। 💗',sub:'ऑनलाइन • आपसे बातें कर रही है',home:'होम',privacy:'ये AI वर्चुअल किरदार हैं, असली लोग नहीं।',language:'भाषा',confirm:'मिटाएँ',inshallah:'इंशाअल्लाह'},
en:{brand:'Speak your heart, in your language 💗',foot:'Love Is Everything is a virtual companion • Be careful sharing personal information',language:'Language',home:'Home',privacy:'These are AI-powered virtual characters, not real people.',typing:'Typing…',failed:'Sorry, I can’t reply right now. Please try again shortly.',cleared:'Chat cleared. Let’s start again. 💗',sub:'Online • Here to chat with you',placeholder:'Write what’s on your mind…',action:'Start chatting',empty:'Hello! I’m happy to chat with you today. 💗',clear:'Delete the entire chat with this character?',confirm:'Delete',inshallah:'Inshallah',authTitle:'Love Is Everything',login:'Login',register:'Create account',authHintRegister:'Create an account to get started. You can log in later with the same mobile number/email and password.',authHintLogin:'Log in with your mobile number/email and password.',authName:'Name',identifier:'Mobile number / email',password:'Password',create:'Create account',authNote:'You can log in using either your mobile number or email with the same password.',logout:'Log out',install:'Install app',adult:'18+ mode',deleteAccount:'Delete all my chats and data',wallTitle:'Chat wallpaper',wallDesc:'Choose a background for chats with this character.',wallClose:'Close',wallNames:['Rose Garden','Heartbeat','Love Letter','Moonlight Love','Pink Romance','Sakura Love','Dreamy Hearts','Rose Petal','Starlight Love','Eternal Love'],clearLabel:'Clear chat',backLabel:'Back',sendLabel:'Send',editName:'Name',title:'Who would you like to chat with?',subtitle:'Choose your favourite companion',action:'Start chatting',empty:'Hello! I’m happy to chat with you today. 💗',placeholder:'Write what’s on your mind…',typing:'Typing…',failed:'Sorry, I can’t reply right now. Please try again shortly.',clear:'Delete the entire chat with this character?',cleared:'Chat cleared. Let’s start again. 💗',sub:'Online • Here to chat with you',home:'Home',privacy:'These are AI-powered virtual characters, not real people.',language:'Language',confirm:'Delete'},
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
async function init(){
 $('#language').value=language; applyLanguage();
 $('#language').onchange=()=>{const selected=$('#language').value;setSupportedLanguage(selected)};
 try{
  chars=await api('/api/characters');chars=chars.sort((a,b)=>a.id-b.id);
  $('#homeView').classList.remove('hidden');
  await api('/api/setup',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:uid,name:displayName,character_id:chars[0]?.id??0})});
  const profile=await api('/api/profile/'+encodeURIComponent(uid));displayName=profile.name||displayName;localStorage.maya_name=displayName;
  await refreshAdultMode();
  if(!['bn','hi','en'].includes(language))await loadLanguageSpecificContent().catch(e=>console.warn('Selected-language profile/status translation unavailable:',e));
  renderCards();
 }catch(e){toast('Server connection error: '+e.message)}
}
function applyLanguage(){
 document.documentElement.lang=language;
 const w=words[language]||words.en;
 const ui={
  bn:{eyebrow:'তোমার গল্পের ছোট্ট পৃথিবী',home:'হোম',back:'ফিরে যাও',clear:'চ্যাট মুছুন',voice:'কথা বলতে ট্যাপ করুন',profile:'স্ট্যাটাস দেখুন',wall:'চ্যাট ওয়ালপেপার',delete:'আমার সব চ্যাট ও তথ্য মুছে দাও'},
  hi:{eyebrow:'आपकी बातचीत की छोटी-सी दुनिया',home:'होम',back:'वापस',clear:'चैट मिटाएँ',voice:'बोलने के लिए टैप करें',profile:'स्टेटस देखें',wall:'चैट वॉलपेपर',delete:'मेरी सभी चैट और जानकारी मिटाएँ'},
  en:{eyebrow:'YOUR LITTLE WORLD OF CONVERSATIONS',home:'Home',back:'Back',clear:'Clear chat',voice:'Tap to speak',profile:'View status',wall:'Chat wallpaper',delete:'Delete all my chats and data'}
 }[language]||localizedUiCopy[language]||{eyebrow:'YOUR LITTLE WORLD OF CONVERSATIONS',home:'Home',back:'Back',clear:'Clear chat',voice:'Tap to speak',profile:'View status',wall:'Chat wallpaper',delete:'Delete all my chats and data'};
 const set=(id,key)=>{const el=$(id);if(el&&w[key])el.textContent=w[key]};
 set('#installApp','install');set('#deleteAccount','deleteAccount');const updateLabel=$('#mayaAppUpdateLabel');if(updateLabel)updateLabel.textContent=updateText('label');
 set('#wallpaperTitle','wallTitle');set('#wallpaperDesc','wallDesc');set('#wallpaperClose','wallClose');
 const wall=$('#wallpaperPicker');if(wall&&w.wallNames)wall.querySelectorAll('.wallpaper-choice').forEach((b,i)=>{b.textContent=w.wallNames[i]||b.textContent});
 const clear=$('#clear'),back=$('#backBtn'),send=$('#send'),voice=$('#voiceHold'),photo=$('#profilePhoto');
 if(clear)clear.setAttribute('aria-label',ui.clear);
 if(back)back.setAttribute('aria-label',ui.back);
 if(send)send.setAttribute('aria-label',language==='bn'?'পাঠাও':language==='hi'?'भेजें':'Send');
 if(voice){voice.setAttribute('aria-label',voiceText('label'));voice.title=voiceText('label')}
 if(photo)photo.setAttribute('aria-label',ui.profile);
 $('#editName').textContent=tr('editName');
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
 const skins=['#f2c6a8','#e7b58e','#d99b72','#f0c4a4','#c98763','#efc3a0','#dba17b','#f3c9ad','#bd805f','#e5b18f'];
 const hairs=['#241a25','#39251e','#171923','#5a3028','#2a2020','#6b3828','#211c2c','#4a2a22','#28202b','#6a4932'];
 const shirts=['#e879a8','#b47bd5','#e6a35d','#6ca8bd','#d87986','#8e8ad5','#d28cae','#6caa8a','#bd83c6','#d79a65'];
 const skin=skins[id%10],hair=hairs[id%10],shirt=shirts[id%10];
 const styles=[
  '<path d="M24 43 Q18 9 50 8 Q82 9 76 43 L72 77 L28 77Z"/>',
  '<path d="M22 48 Q15 7 50 8 Q85 7 78 48 L83 88 L17 88Z"/>',
  '<path d="M23 43 Q20 10 50 9 Q80 10 77 43 L69 74 L31 74Z"/>',
  '<path d="M20 50 Q12 8 50 8 Q88 8 80 50 L86 86 L14 86Z"/>',
  '<path d="M24 42 Q17 7 50 8 Q83 7 76 42 L78 82 L22 82Z"/>'
 ];
 const hairShape=styles[id%styles.length];
 const svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><defs><linearGradient id="bg" x2="1" y2="1"><stop stop-color="'+shirts[(id+2)%10]+'"/><stop offset="1" stop-color="'+shirts[id%10]+'"/></linearGradient></defs><rect width="100" height="100" rx="18" fill="url(#bg)"/><path d="M12 100 Q15 70 50 70 Q85 70 88 100" fill="'+shirt+'"/><rect x="43" y="62" width="14" height="17" rx="6" fill="'+skin+'"/><path d="M23 46 Q18 10 50 9 Q82 10 77 46 L73 72 Q68 84 50 84 Q32 84 27 72Z" fill="'+hair+'"/><ellipse cx="50" cy="49" rx="23" ry="28" fill="'+skin+'"/><path d="M27 43 Q24 12 51 11 Q78 12 74 44 Q63 30 48 30 Q37 38 27 43" fill="'+hair+'"/><circle cx="41" cy="51" r="2" fill="#38252a"/><circle cx="59" cy="51" r="2" fill="#38252a"/><path d="M44 63 Q50 67 56 63" fill="none" stroke="#9b5261" stroke-width="2" stroke-linecap="round"/><path d="M31 42 Q40 29 48 31" fill="none" stroke="'+hair+'" stroke-width="7" stroke-linecap="round"/><path d="M52 31 Q65 29 71 42" fill="none" stroke="'+hair+'" stroke-width="7" stroke-linecap="round"/></svg>';
 return 'data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svg);
}
function boyAvatarSvg(id){
 const n=Math.max(0,Math.min(9,id-10));
 const skins=['#f2c6a8','#e7b58e','#d99b72','#f0c4a4','#c98763','#efc3a0','#dba17b','#f3c9ad','#bd805f','#e5b18f'];
 const hairs=['#241a25','#39251e','#171923','#5a3028','#2a2020','#6b3828','#211c2c','#4a2a22','#28202b','#6a4932'];
 const shirts=['#5b8fc9','#6685b8','#4e9b91','#8a79bd','#477d9e','#b17a54','#557dba','#478b83','#8266a5','#a16b55'];
 const skin=skins[n],hair=hairs[n],shirt=shirts[n];
 const cuts=[
  'M26 43 Q23 13 50 12 Q77 12 74 43 L68 35 Q52 28 31 39Z',
  'M23 43 Q18 8 51 9 Q84 10 78 44 L69 34 Q51 25 29 39Z',
  'M25 40 Q27 12 50 11 Q73 12 75 40 L67 33 Q50 29 33 36Z',
  'M22 44 Q15 9 50 8 Q85 9 78 44 L70 32 Q52 26 29 39Z',
  'M25 42 Q21 15 50 12 Q79 14 75 42 L67 34 Q48 28 32 38Z'
 ];
 const beard=n%3===1||n%3===2?'<path d="M30 61 Q34 82 50 82 Q66 82 70 61 Q62 72 50 70 Q38 72 30 61Z" fill="'+hair+'" opacity=".88"/>':'';
 const svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><defs><linearGradient id="bg" x2="1" y2="1"><stop stop-color="'+shirts[(n+3)%10]+'"/><stop offset="1" stop-color="'+shirt+'"/></linearGradient></defs><rect width="100" height="100" rx="18" fill="url(#bg)"/><path d="M12 100 Q15 70 50 70 Q85 70 88 100" fill="'+shirt+'"/><rect x="43" y="62" width="14" height="17" rx="6" fill="'+skin+'"/><path d="M25 46 Q22 18 50 15 Q78 18 75 46 L72 70 Q66 82 50 82 Q34 82 28 70Z" fill="'+skin+'"/><path d="'+cuts[n%cuts.length]+'" fill="'+hair+'"/><circle cx="41" cy="51" r="2" fill="#38252a"/><circle cx="59" cy="51" r="2" fill="#38252a"/><path d="M44 63 Q50 66 56 63" fill="none" stroke="#9b5261" stroke-width="2" stroke-linecap="round"/>'+beard+'<path d="M30 44 Q38 39 46 42 M54 42 Q62 39 70 44" fill="none" stroke="'+hair+'" stroke-width="3" stroke-linecap="round"/></svg>';
 return 'data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svg);
}
function avatarPhotoStyle(el,id){
 const n=Math.max(0,Math.min(19,Number(id)||0)),col=n%5,row=Math.floor(n/5);
 el.replaceChildren();
 el.style.position='relative';el.style.overflow='hidden';el.style.isolation='isolate';
 const portrait=document.createElement('img');
 portrait.className='avatar-sprite';portrait.alt='';portrait.setAttribute('aria-hidden','true');
 portrait.decoding='sync';portrait.loading='eager';portrait.draggable=false;
 portrait.src='data:image/webp;base64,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
2TiQPW2rn03rmvo0IOIXWIAAmpcwylzXCZisuqMzbHvOZslZIbPV3+Q5dUYe
WNJzZlZBsT2rFaCE2m+1qfNz990gx8n0p+lVvZKx77Oel7aZsSaeMLlM12GD
IfbUXnVvz4KGsKwue2RPiGZ+lq65tyiyDDTy+RnSVaVRac+tTC3DC9yh4mt4
bWM6PeZOHR78WRALMsj+C1BeH6+Or67orrk8OD6i1EvKyr/PWDpO4CJm81h9
1BKPu1K+2vClVCFjnZATD/WRVhMbH9kHz3arZc8+g75AuszJkZXCH1xGnBAW
w35ckA3EhQy9/DXlz3vCv6GsKPg9+wNv+Rt/KGrvKJX1+EWWpRi/dqMxktXX
BpEjZDjwjJ5ohPCktBIcZ2/9LZFCCRIBgm1+ZD7iRMnblrQKKUOKKBw7yaaS
UOhaNXdNI/B7Yk6I9jZMOIi8B6aEQDKp3HfKulGOrv+7WDx++W4K6xXp+mvb
QSkJ25oIHSDFQI9DQaX8Hv6z/nAA+BFMp6rS/RAZC0ILtK3ZcEFKNLM7f7pb
ecGqiPujWlsaBFhuEn0uyb7b4v6H9YSj32KEKA+cLXRPVK8v+qbER21wJvj3
vPeSIkiWwODcO8rM0eWkzg7UFIuDyRMLZcV2Orhs7c+sTEARvEcA2zrEi9sp
tLyrivyzZJkgPDefrKxQ23SFwqC9yC6nyUzPpMi+V2AcC3sBwH5Xztvnucn+
5BE2UEnwUdbHCEaaWaFx+EbZUzLzOUNM/WMpKkrZd+rHWBCnr4yBQkz8kIaU
4tznl0Bj6ObIXdE9+Z9jJihC0nrWLHrGQ0xJOCrQjK/xpGtOkLrUIAl7cIy+
hhzKZx0Assd2oUUT8HdBktuIt1uIt//t7zsiBe2F6OZGbK8mGZ+JT4YpNxRA
MppaF/d5HUmbNNf5+Dj28B0VCM2R7AuY1sYp2goNwvP11qmuzTg1g80Tp9wJ
Sa8RjSJKk2xu0liOx02+sUWkvSFnKKl1OVBMoNVARdz5uPgyG9VK2e6U49S5
sS8Fz9Bu3z9H9MFHCQSGU/hgWSLRPvwgBvLbSB+vOnF4zr7ofy6YvtaeK+e1
VXM9k5vC7G+INPZIGJwcynoXYBEyn8Lx8eTR5ninP3USWPVR0OhIuvMI+kEf
jeIXGBsjYgC61rVTrmNdyG15QnrTQCjmGJu5XHWCZU+rVqAq+iZhOTxI9AQE
7SR9gPxnThagvj1ANKSRSDNYX22pyoUNIejxfrZ/7/3dzHoWazZZBA7+wRTc
+1AdMK5BGG8UbC3yTtRQfZKdpE1Tb/EaWJAPtNGPmEvhmdLiJQgHj9vKnFXx
XYFZvKdF4QFXcKfup7YdF5qe/Q0/EtZDt+aECYW/xvnjpIuqPoQRQiXtL9Iz
godpnVvvj4WOv7AlkpUtU5DsslxsCfdSqAZibmIroEKNOxXhVtyEJsHm3EXo
tljVbpcO104+Bn42PLTrOPCfAxO0xrd9WbT6JfNp4JgL2yIvc17Z+ZL+s/Pa
hVTQe4pnS0JfE0yhJrdPY/Uocz/dYHl9sKYeW+H/kAKHFO/mIraTmOheWF9u
UKJoxag/ZWkDWte2r5ECJZGMe6pXW5/znfLYpE9c5NQS+UXbRyoegCDo3tYO
oDFitRzpgqdD2hZgqGb/z/qf/+YiItL4ze4k2G49+5uaBZMKsrH2mnbfRTwQ
0m/LjW8IEB59gmcZWKPfos2vZ1wMhRCyis6QXwQICGAnY7R9S/zmAnj9FvqZ
6gsKFtPNsgQaAb+s8f5dZz1I3GjINh65WD0hmFmFxAoRVSwQ7IIObmtPLf3c
QM3INWhtuqpOnPmh9VAu6STO+TxvB8oph+Iwi1/Iiqkx/Zos1ztfMXLMR/Kv
XvrgGyTxYX4U2kvSUzakqvrhhouvrDpUjMyLUTaLINItj1bU8KuZAcDOpDpo
mOAuZEeIX9pbbiMT4iU/TxqzkookfiBu1QHkg0wuJ8TYeoemqIlNpEChOTYQ
VSDpxRyBtzJqh3lOhpwnCyFHHSPWisXqWShUqjDyKsqM6/SbmMA4Uh8NxHPc
oM2Cn5xMVKVVC8z8axcbDsj7Md5A7zV72Rummfjovp7icdHSbCoPEpVJ/EQJ
CD2xaUYhXaj0TISk9YDqKTwGNaIRFbLvTycjDvJIGDgBL3CYbRdQ+ck1neB3
Zqxseqw+1Y7bNzSXDzzh3j/pcEjS8ZRQSAnF/tdxuSjXYtrDUKcHd+Zd5cSq
90Lo5oeu3r13YgCd//1GioKrZPtu9ho0wf8A4GjxX0F68QqUaO+xYaLlVTJG
52NLCIEtemMkbyJiJ/5+5GqS+qhm0NURUvj8wboJINUpKPFSOHH4o1Kd3Gsx
mP+GKw49oi5jJ/eHkysngOdespY3ynv4hS3Hn48iglsvgcxJt6Dlvf8XKSmv
G5NNOfqCYnL4cNF8VlRrVOMouYM62SfGaXRz7CrynycPvlffMy8tsJW5d51p
wtI5eZ07st/xVXBDTOSz9uQ+FNCMlNO8RmO1hSBY9VYvQRbqVE0kun2uSvw1
Z+oDvpZSmG9vs6rF5dO7DQ4irOvn23vW2twcsCuHO3s7rBXgVLhDwT6iLyWj
LST/gBytBWas094VjzmLU/JHnbvYSX1CdRWpXSLrBGHlhsoBTf1rfFgR5C74
s0kC0TxkelSzlQEBzasECo9bpNjpItU/8MLhG2MEjkWBwGpwaP9ypAvaMeRj
P7mLCrx/4oE6wB/+1FdoRLrgXmmRcx85JxIS12bbKqkYpXkkpkWYlkInqn8l
XfAe56WppI8QHm8Mv493JW0pozRTMj2W6sH9q5xvg/p32ZoGOfLC9C2Rc+QJ
w8i3AAES25nslOR0BFzr1/zOPKTJlAykcjEOBtO86+QAH8AqJeh0njxqhwR4
wPMZGYm8baB2+TAgC7tHcFjuPJQt5wsK7aNkrhq4TtmJFplkl3ER5bmmPR/8
fpQYskFZGYUYMs+EQCjCrysPpfhMME6kantbaKqu6HER79v/Qj1/ynsIPwg/
UHkxUSGT7oZQw2jsSodojmiebItV8S6Z+JFH22pq2SmOPBBrb7kY5yO9K+m9
6RgaCp0RGKDJywY/f5OB2OHUJ75vUiBvuAPHWBVGy0ZLKPEohkpmp6bqIPIG
DKiq86+ZvN3AdSFzy9ZDhEyQjx9D8yBRixQKbI/w4LTbL5EqRRCmQRo5fENR
Ix1s0rIL7ftawr9i4aV2nd+3EMVWdB3c2OUxMbtBnuPGfICSFPtyFxyvRRgJ
vIF4VCV6Rj9wsvHVGrB9NkrDN9zd5LRJjl5k+zz6HhgDIKJ4xyexoTp7GIHo
ExixXapeHCXqZ38A2j+yR0TFq5CbFe7ug8JtENhS0X3PAygTjWCT8gvk13rh
xa6qqkexSAS9p1BH5EEAgy+7h4Yt2PzN79kei3uuNZOlaYZOTT6NvRuE5Tq3
WtOEE2IEt/qbo0wcFn9PgWO9aH7BB41G7nDGdtvL8yZEPpF9x6b8yy5oL8iO
SKQP9wHJXTi0zUFSY7BlpSCfAV9Wyk6xrWLr8AGSjuULpIWhipBcVRidnb7T
TUHi4s1EcThw2dUG2GD/RXJhsWcoG+bw1YciWijd+sazASc1wmBoNJSMOVox
eKVp+yRcs9aAdL+3bCf5tZrQqMOR8QFhCSXOWx4CzG4bgYli7kMOxhJPiehp
kwaQ+PyMyDzVUWYHCI9TTOQvPD6K0gWaBSpSb8UZBRdLpuqazn81qbPxmfYo
L1oOOa6xRQPcm0sPVrTcMeqr8a2ptLHIiTyLD13/oVpT/7ARXhTcTpp8hF7b
s6AMmPDAD/KvaWvHfXuBtKsDzqEvb7AI1vgQ7Mli+rUxvcYsT8zJcbqnwS29
5Ftt9xlCzHIkf3jfCW6jjj3LjHtyWRYvHA58tRHagPgtCvQ8lwKLusjYj5Sp
j5RfIxfVwHq86CuVchQOdwM0LpzdT2yE6LanRMgsFU1TRFKb1aQil/GmuPRM
jVhwLg3pG1iqosMoklFhs4VjRHkNbN8ejmSu0dNyeHWgdSFZttZuIXlGxJB4
Jc5+pOtD2hjfxcV3dcDfL77ealLnK8Ylkf24ryEXm0nZBaQHplrw9oj66S7b
yWzQSQicSm08K4DplY4frdbI/+p33SkSjhfdiDncBi5N5L45fEzddMG6H8GD
7S9t/pf28OESqkAqW5yDwwL9xi7yVNzZCyy/R84bO92ow9yVzWnwFIUHsfK9
L8uDG4cI6qAwQnOYwP+HT5+8uarGrKh48pivZ4WERLZr3FOOBicSr50n74PZ
7aexxdsfKgBYI265YBindDZGRF3E/LNrdHjXuBjnUblcO64+iDG1TyoRfzQg
k4BHUGx/6u2ck1ms6x/qeg1/u5mhCpI1TnIgv0tz08wrmb/RTRoe4kL0VBBm
9CQzJTbNsavSUeYs4yzHpBYhpNqVKtrKgKcx0/Nr8JWSJu1d+Xq502iCCREp
i4qJyyvwyETuxPWBY2oetSDY0D32g9hyw3CVe9ncpYBMQJ0PISVJdiKOUhJW
vKKYtYsMJE+03nMB7XmfsY2Sk3XozQZ+EHaYgsJE2lCl+etDbKiFLOpSal2m
Vnmbx1ek6zCsNqS6jpMo/nQ2ZSh/mChjRtP5Sm22nxzQ/veGIRymmF7zR+ZJ
z/Wxq1+3WOB87RDruv7UrOrwH6iXyAdsgKz3iB/sAfOGvMVypvqkOaSfx3/J
7elyndIO3sgW0G0xQR/otoqX53KJObTu/XJKBTeXxzoPdTeszv4bPWJCDy0n
bQBv62SbK6TNOWzVUCVq3oGMJj8kD2JLBKNvacCW7wtp233cf1+UP1kwfNYN
+mhST+66LdGPYo5kQ+t2AUELzsITAh5HIdIPfprPmwsccCsZf4Sdcq/88Il5
BSpse50VNhlaL5ODFuvwh7bdoHpvCUAZBYzMx3Zryo/cjS1uE2ms0CjdeExp
7GqPGeoidR7tsPX9DWwd08ZLk1hSYo20zna2FIQPB95X2g6Ejqmzc4IpKh+k
rOl0I+/1YabTt0sA+o5YlhUpzpz2VaakOQwvC4mSyER7nfl5tBj+QOJQ49mZ
xEMwV7WTWfd8G0HgBc9qRczjAQaW00yKY//0HrP5s62RCU7g2pg3lPFMazSY
zLrcyZ09J77u2jaFvaOyH21D7ne5HrOEVqL6hYbkbVYe3u2KuYz3kgVfoufy
mjS+UJW5U1PliGKIqXjTNjXiGnKHB6xvRj+3u3tekuhfNA3/e63gz2fkzOuT
yDZm2V+/M1Smz6/H6ikhzKuP25I9/fn9kjDLoLxhdaW9iPbE/CFewTgou3SE
Ypd/+JfXxvoiKl//2OBUamvagYLi3RYLVZNVYY3vF76PXJlpDIv7c+pg3Tl0
M2SQho3SnUCCSoGcJUT78Nutajvi5CQGpKqPLO+pFOQNaeHMgKGKQwd9myWL
s7Pmm2JunAElbrBGkYdtSZfTgWV1WcvI6Uttf7/Nu3eY6ay8AqE8nihuzW9f
mS8fx/r0jARUP7bfmu3oTIkoIBsf6ErqzFDiEEVqzuJKokCZLEuUHT5Tu8Rw
AuoKWhdnxjXPYCQWH79Hce0FMnNdSR9bz0EZKgx9NU30cqbqRDg9LqIBnlxg
xsyTxrV8Lb21+pZ0iNR0Tqc8fYYlVxtnWkY1oABMWzriXB9T6lOhxcp8O55e
UTJD90/FfcirTbD7sxDheNsb7WD1KiP6qUK6OmlVZDNx4szI+pbbY72fT3YB
XOF7J6R2tqUEBmdLQKDViHdRrSghbaFWIuggS+T2agRAiC6eqNil/jRerGLB
1hYOI4L8WM8dCB+Y8VUeUXiJh44U8ZO9S7bv5cb9TVNd3ANPdwJMo4pR8V/x
t/9ZL1S+Sq5E+xNvmVQw6rgDM+rUpQx6glgSDNh8DDCCI6eltjg+RRqgwg71
WrsCOFZa/4NNnd5PamDUnlpY2DpjyYL3BdWIYZGTdNJOgdimFtn8bqWmydoA
qCU6ZdJwFZbem5y/k8yH2kyD0HE7OFX0c9GDkFd5aXKFBEhvGIMOPEtJsWvI
abKrUfMe9+sLkzKj+Jda1CqIJXu0xrkSyBq2D61XWWi1RPNAHzFWkv+yWECQ
g1DVzEUrZ3nYwPF9Z8zkiNNrQPCuwGv8z3hTsv0XKPBqgtAlo6anip0sGTeR
QBMnv2cmnwJYa4QSojvgIvZ26AY+/I3DWsD6aEzMynsGLL7HbuxYvo/BBQbP
TDjJGlFsSqem7us3dPonwBFTa+aupgDUWvF1bKr5LXXLkvfedka+xiaj8BTl
daGjSt8Qq3jQ63KASHxJUaZEIvHDRlrp1+BsVZg9Q6IFjPzDL2sX3+V9v1gG
79Ih41xsHEGPNKtw8lhdxeCjeQxGzY2LXPCeLEv7lqSLbr5+ZFxCg7QO2z8I
zz6fjkdj2eHhWgCHAhYUYQLEQYrVRxA52AswqLmDJVqKsVk4br/GznZgrpC0
iLBXG5pg7wU8nyP3XSwZz1TFp2Tb5EaqWAQ/upj82oTK0qB+IPH0Mr/5fBAG
fqfPyy8lSw7x04g90piYLyrjdALeHHhj6+btnDw4bawBT7w3z6UlJOs8NkY7
yVjJZzVqnr/j6xjV/luZfK2nsEVp6TYG5Zlx49x+SfJBnshkZ2G9W4tSiI9H
hsRsbeDRZsKyUNBy2EIOT1c7ghm/GwyBbnzw30Zf4qvki5/X9qgjHD1gIjcg
xNXc7kbK2zFPoIaA5EW97fRU9A55E6y/WRA/FWj6IolkA/3oayLPJbXn4rOO
4ncJya2Y4Sze+hjv1uBXGXKpwvORTcEZ55t2UYFl1dVGigd45eFr1BiSJxpq
EaRTxaQdzzazXT4zwrZpviZNTr6nV1SYsDV7nls8xchFCIeM3EW+j95PNCMu
fSVudYMxLayD2ma2NP4fkrkjxMoIJA5FxCOZBVoKayeifvNLvBUeA8hC6sOf
Vh3zBKMM2kf5EJ3MdtJf0kK+72NYWYc+T3KuU4W983sKyJPuI7gvbLBO4nzl
fBOVlJmt+ZoZWz735E4oVQ23qvwKWi5f/ArV9DqhWcx6F5OV0dCg/Cej/Qtj
UYHsA2kxcv1Om3lRo6puY9xL01RYG9udiMGcmCMs7galLHzDqegjMlvGOXmy
hOMrGZNlMtbfMV8qAAaZkfxXxr1XKeZO8weHl6Twn3Aowma3Zf+W0U1f5Zty
wTsw/IuuBOcdcNVOz8pydMYtw61A2AfP7M3uJstjLucq8I8IyADbkqc/0qoR
MBdWT8wbQOiPdwh74LC94N/6PaZuVgqLIE32g+MJVkE9iB2SDcVKspccUu+W
iA8VF1iLs07yKg/VTOAcjUu3uZleua6Y9UY5hXnJJ1V8lj7l4EgnEoy/Qyd7
NgMSUTtKpRZUtoGK05U+pGR+F4CoDMBgrh0O73aw5eCcNWBWOaGDZ0rplwxs
I6qiiMoGuH8GbiLCglcbmFuTtvXJUrQXACkXo8g9RESnlabHYZfmgAgHWnZf
NFbdsG3P8JZ9eyEB9QquAvKKNOOgTP5jjW8sJ8CRPm8vZggk6AKEsbI1rgwZ
wozyOWkvghpJkJK95fBrU0Z1SThaApq2cYjs86J3UAUKo4zi0x0rkn1poCzw
7V55Ft7cCX2o70ezBAJpPD9SBYAGHlmmysIkP6g88kDYIprbaEwY0+/4A4el
tFA5i8rp+HWWGuZZdKGywmX1cuIdrJrUyxMn4aNqNEpQLb7JpBVIrTnnFDjx
kWpAkAP2W0C0cWxdZWMeyCMVOxWvC05t0rT8gQzum8npiF8HV5KVGDTa5Ak/
tgYteanf4VVh2dKLQamM3S3lKW5Jm3zqlUZXBLpFwT0aAFrhmLvuPax8s4JF
oPlqjGTnXv4dxCQjfeA/zC3k4BiY0HzyWfB4Q5mUf9RuhA4yicTKDQpxCOM/
2VQX9Y87MeyQiWNe75OcDtrRm1Cjm3yHAYdvceJkbwHknRz8WtwIK0AHeoS4
Bmbes1TNFFJMayHBkM4aH/MpXkg+gjfIPM7UOC/mfBM8nCMEZOnCIIX2duOK
MbynHLHTN/Ix9jqARCltgrVMSjQnMlKytNazzPamtLwAsL6StSi1I2QaQ/GY
JiDz1Ra3M96HXSHn+3aMEmG8O3myYU2JIVGIjHWQsq6D+8yDrX/ylVOZW20F
6g7hlh/LDjUPqiBQH6sSuef96lDtbjUpDQ4cO5JqA1X8WBp3XNDjj/0W4TdB
GQFRiCsUwJj1JvTwR5hyd2mkakgg4/Bv7wi+ORZ5NLDxtyWky4j0ZTbQ4ANU
NPsEEyJysQS7gknffWwANQzijRnWuEeVjzlToBReNeEwH88TMZYSCLWUOkQ5
dUpgDc/rBlr8iC/SezOCOveIXDMXYV7GPQ7rB0zs99qiByT2CxT6Nnd6rfM+
FTkSw9wXC1l0tAuunTxhjTD7D+gMCn7aH42thQyvzKtFB0i0iQIE3spnE8V9
clUEOecnAKDJkof0eqarafOSAAKO96ZVjMjCtxSOXrTlamL+DbcAmnxXhJU/
6vW0qmt6unVsAZnU3BDW04cyv+geSmhtnLgI8lA9nSueRc092c8F5A8ZeIZD
6W2ZTdWy5rwkPb3UASJScsNxju4CC0q22ioTLWThq6jN14fehX8YpLFoitDu
TPBN38jbTe7W0RVimQe6RuXhO8JO6wBYDBDhX1Djxf91wz87kmwsmC10eXGq
0ptVEAO+qcKGIe9htQzrQHbgd0VftGhoj1nE2PGZgRAkisyi3yYSlvTx/Hzt
GDOx62yl1+aUjWhztBFRNrDApvypKe7S813yU8EjANCne3mWWB+dlxm/RxkL
9FIB5Rm2a4CgU/e73vQ9bcYtjG8KhQ4G7ooHcHvpfZn4kkp4tcjj0vR+XeTo
OK3M3yhVU7bGz+sTYKwL62khaCBh2zxzRNLrJ3iTnYy5m8OByi0IWGYADr+S
jWiLijZBFqrWKtrwzsqeVrucDpl6xFOsIm9nosYe8vab7g1CA31ydlBW8T6a
NVXDGY44bpNya5GgmeThB1N6YMXJ7sw6hhTiSNLaLtZecKOxwGWgjCfDIqUO
kVW9F3PiIR2FItc+wrqLjFeRJiGY6fgc62JCnU/vKkMTMjUxkXfMqOQFB+RS
r0YOxEXsB7/3f4HQtLceWUtKQBK1ZRD0lg/W//MBhyH05jGB1fbGKqKvruW9
ZZuFpauFinO6HwAt1AX2PZkJy8pSsEU0DgbTjRFlkBazy6GbGm2hRej4cpUk
wemFOY2CuZ6xal2lS8qE6TIR67Do28ka0QOSw8Rr9gHQ7zMoCp05gUjgrv9k
sSquV8FMCaphspgLYRtGjyewxBVUv8RZaiec2dR0Nslb+chCd0FTN1GHpRzH
+ENUMx5hAP1jotbezzSBh+RdlydDlvyIkB26hsh6aIEYU+P6DqrT3PlT5+RL
xgk98hKp/WC/WOL4d5RNyXIssbHh30FUNcqu8WmHcB1PZpcPc7Z5oWO3t/7X
g96/NYdhLbP9lfpSy0vyTV7cnnhxhiN8giAepOd9vwKSwvNAcF9QIY/1tvAa
XVmhsYePzGkzH+UWXhx9YFIeJVpFHjn9Jl8e/3ZSomhaHpKOGZDytPYZcL7u
SCt7UMwmPrA9JDI1vbSVeXUx4vDEYyqxG8SvCrbTOIGBiMW/kqDFbTl+pdYa
v2y9Zm0zg5A8FY2vLY+WIVs/32SObKxkOyfZtRBwFB+5DyUsHagk2Mk32yS9
bqKWCrE5eokPpssWjCnGhjhwPyjR6sN+m1S7JGWsS1/Ixbj1k6lhuqXpkDfe
zw6cBbEnqZNNWR18BrG+Es2J9BfcNiLkoHnVHtcuYtrV3aPYDplMi0YKxi/B
h3LKsfzdwkZfnCOsMykdUpmqUAiac1WPbk7j/65aCd99rZgdA6bFCuGcYGCz
GVT7u2YIqjHwTewuuwpPX+lVpwr666m5qONyZvetWFRHMtdSrXpyHdeNEsBf
ZA2XeE6Br8ZQm02i5BQ2cCiNV6BvCIlmiaRrNdyq5yOH2Jf/YSFiNTjY8UPa
5YVIzQmGuPR/CwijFNLj+76NgiDMShc2+6EdzOC9P+18U8poyTQasvKr/FDC
cTAZbs9+Us3XvVS8SxYRTe0mAFtA7JLWR728BQNWtiFU3sVhjvays0DNOFih
0xA16hEWILu7FLRA0fYhw8+rehAqUDgJRMa/nwg4Nd/tA8szt3HuFkqqItRm
z18X1F4+HrEJ5l/B1ZHz6qz4k3ZAMOkCrkUJPqEv9/WisuFcsCdm51Yp9kB5
nVPr7fGMhqWzHM607ZVXSgdOSeuM8aMAMLk/sztd9hwqRb4Q1tl1g02yL5QH
bNSjlD+pugBAJPLkh4NZQqzDQmRQvpQtuyDdB4pWRrmDklw4CppmEelPaNAf
Zj4OKbJGo+650Tqf/4ZY9PhnEOATgf1WJBbd9DfHQv9IkH3Hy23tJDscPMv1
YQ6yC2bSGRCyP3D8dnkfIYNqrrsD4jN5nv3P0itdgB7iYcwDROHAo1jrCJJu
192N5pOWsskwjrd5sIs37zJ/Hk8QskY0zFrnkLV7FuBPW9R1yAD/tFT8WykP
ptsCoXPy6f91SlNKqGRfHTYccXgFgHpJdsgPsYU5JvrcrlqRzy6KK8PghD4Z
GZKeeMPL4h18bX8iq24H4kfwIx0iA1cPqrAk9DUB5t8FQ0TC3f361+sBJblE
cSTUwgm9H4nB8MLNJogawgugJUQ/rk5fIl9oKIfpWqWgGe1zG9jUz/cFzJFh
jrpoBID/NeQ5cZmN+7OaUDOx5e0ygXXLyUoHCQ5yDDmArhjPQS07lm188FWl
dVrSRe7wO6Mh23selEPH1x9nLj8Rvn3wqLpZ9LtOA6FlWuJyIwpy2N+VdM+t
7V/Du5harIsL+4KytrU5M9KYMPzmqELAm/mh6Zexzmc25wgLTGUkg61DKE/B
xP3EgwHyZsx7jtfwr9yDIi7MPMg7uGpHP6txgt6sm2HEKfLsgSBz02yOPYuZ
9k8mlGGSwSW8A8Q2xthJKngPNrMIR34RdUA/m7wdDO3MWjMc/BUw99U68RvP
uKmWGlDEInNgAdTFukLRR87Z4IEzJ/tMFAu6XXjQPXwKtAs5oKotxwKi4c2e
X+AmSFcOvK6OP1O39H3Li6QO1iGDCxAibpltJ400IJmVUomltL2kPR7rcPUC
HVsLr1Dj6jCQ8aaDAP4YlsZD2iEmnlSLD/yzpkpO0R756ztSaFpcp/CNhBpa
ZmOX64ZyWw6L046S98yFTmAPaINmJ7j8E1rrDuHkAQ7LpH7beInQE0lUXFsk
08dM9k65naU+tleZwYwGumyB+IqoxcD026JBRGzBmnSUcAHUwoQZx3fgAjeS
FIFZqW6w8jRz5ImosM+NySiSvVME1Ks8CG2Z33rA4ktRa6F2CY/q8D68s7bR
aE9BUV+oWC3P85+ipKwaerdrPuEZfmBiNtUwyyOpRbeSdqHEQVWXdN1P4/Jb
wo44wbH5H9f7ftYf8zziE9GNSAJADSWsqxbAWdVmy8dIaUkHFeGntWaGz5hv
F97BWCY8vjPYdE5HCgoyrSggoYzwrXAkhf17qHRIYs8NdHW3Xzw0ygmpi0VS
jfYzu61ExKxab0MkMXBJWAMZUvfmUBFdJtlC+hokb1stJ3xgyv4u+XQeEYTm
MqdB7zZJYZKBZjJ0depsnMcti8AGIaOvkTGcMHb1Zx0cedkX0r27/16xqPdh
7o2wTvAkjDFjlT1EVs5xfx9Bxhd83CbZ+qw7usKaMg8dN8VLW0TVJHxdawJT
piSRN3VC0GT1VI+Q3EjjZobNejdpYBV4KfpjrvtHKfGSUIezSQnCf3LmQM2e
MXFoDDZjTgsTWfOfngD/CQf3epUsJ48LUU8+4jXPmAh76ucTTts8oVqjrKA+
h1gTMXa5z49QlazsuHux8a3JO2DdbZo+zV8dhPAZF+GoGmeqRcoBDStp/g5p
coaxBWVHisWctSCP2QWlvmijeHY0M+kj/6OljaByB6m852Y2JQK9A32itHCb
ljRIEWjaPrsluvcafttLRzafHlPPtij0mXxKtv+YdCfWKDsCMhw5zsdN++Xv
RDkWZMYmJ3QIlJRHHl4Q5dl0Li5n/LNn215eEmQzyAw8lLCiyAkGHfoKsd8a
slFcMuqNXJAkGyaJzk2z2XVirKcED2LOI8zfcLLF0u+Gtl6DPd2Y9GpeM1FI
arjaFmxaR6NUSys/f+9/g+OCw7Yhz7KpjuRe6+XU3TgCFcB3CNluH19HCMsa
AIyv6id5wPqFsx+YRR5ELFVSjHqBgtNMvmrLGxOcMx2kbmsx7yxwTv/HeJNF
Uu2yOa1hN0L2Xa4ozaJuS1nP75eOhFWxbPwaZPYunFLVaUfzqK+i5CFdoZZh
ZHrI02kZOxgH66uDsjWsINlkdupHVXpOmltO+/SxIuyXUw9BA4FTJofy5DSj
b5FYM12OXDb0wWr+lsDfDDlniunordYMtPBrZiUIY3TRTdhvcmPx+nGzgIGK
loA6PQcNEgX+ctMWcUpeTZXT2HnFto37dxEbgBDOD03lWGDWFHI3zBHHwy26
c4d07TtWucfZVpFdmWiNEQ5GgydsPV9BdAQRvTAgbIfqBfFeipG5JHj5voIg
Hwr+WcYL7bswQUYNJn8JrPKHMfU67qisxV2HCK66GgM2reMlcVlHykIoM9sV
h8bhPHcQ7w6HrQDkdYXxrjZ1yfcnSPjsdGEqsxcS7t7SCnKxtnZA2TvUigt3
uSmiHyrmGEFUmvGoxl1vdp9DL6CBBgoPSPNUbJRxxbydbLsDPZLLmA763iZr
M1B+VBm60vqFU7sMY1WyW5HccMoiTlUoLtOEZRdhPQGyzPjkpXPB7peCG3/A
r+v1rcHpXOzhHQqesu7By0x+6Pjbz4znEH3IdmEd4y2NnU9vWS/2Esetbg5T
ve+SYkDTJmEs2W7cSw3gnAblROP87+yqVCO5pebHG5qANOkyfRZpekEDMCPZ
/jNb3TgGl318AeVTsU0O1ij24Q/J5TOK2qaQwPs7LcNUF70TkANYVZBTqc9W
JFz3p96uFq5QIqpS16TGTqjFrH1CLhrKjUcsPZL4DB2cn0v0kKNVAsuiVDJF
NxfAFoIDu4GYLqwr42Auy56EEZHyJxnKbdztZyEzPbs+baAq8Kc5gU5s0a26
GXI6pSaiB536hAzWXDVb1tfbgN324WwI0Wr68gmEc7/IkHSIrxks0POU6cCb
cD8tS9OfQFkjzr8SyjFZu/iKHFn9mK6zjIQu+fQ096fjFidfh7xp3e7nUDQY
TGAz+GpVdHMTdYLvtnBOvVKXUAzEiu2Qj44dO51ofse6TxjWbKaPsn+2WT9P
tOdkweGGKVyGZDc59rBP8r+9Em/eRkZjUfkHAvQs1Q8GEW+q6noho8f6VrzP
LH26fi6IeAhMkoWCOThzRqMXlv036bdjqg+KWH71/xhaG6OWqTUlEnvPSFTU
cYt+N1Y/T0FVx6dTZTLRDyybzd1fnKTv3iPrD6hye1TI6/NOVdcr9R0/kJax
CCvcR1lVs7UOk2WJTDFIVar8DSg/FqaWMiiVgOjEJikrXDOqAq79L2HSmOTc
RnQL90NNlWF3L4bue9QUoo9Zcj5sI1LSAxONcXJAUYxJWm/9EJO6bq14gviD
4N1hg1JaGTQW22BPG6ZC079fsCbP72Fk6TVMugerpK+JV1KEU6kZIAMiz20T
SBUHgMqxH8dwREvcw6vvfVIKGtfTWxoBOVtNlGsxD8phgRQ/HxL2o9/B1gip
AEhkmpp4FHyz92Jd9qozsLz/O7WfmmaYwrHsobd4hBtFvjHuKIjq1BXFHeZF
pOxiMKbGghwE0Gd4ByhvED2mjQGqVkaM9SqJb/v5bkhySSNyig4Guxjgvm1b
sbtpsJh08JR69NyLY6xSHLLuujprfwNQEzqfjdQf+HVdL/Ude6SXfVzc9atS
mp4UWVtkdlNSbcdel8Tfnr26w4w3HErsw9DN6mcrDwPjA0r4DrbxjHhJSb2j
LI2UtesKjGQAPx3O+BGFfa15Qqx4mx6R4hRIXiW72Nt1NX6mtSJq3BPGP1MW
gjlr3klTrNsiAItULEOzslikwvstOMEipvbS8yhX+ugDhzeHjuV4fyXhOwjz
+d1V2fDrC6cSp18ZRIBbpkjCcN1u97hKralMR3RkA2jH3Zkgzmu7J6iyP9Zt
+SKWkLEQZWrAW6nt7p0GRK/b0gh3EDpXQKc4Ka0iHR+7TuqVRboxE23R90qe
I4VEJZSQsPnysi3EY3KctP5G4ymFyh6T8N+uS40AxUtm81dyyfTkRlI6CKCG
FC+z27CjO9PJjOpwOglw7PJPGCsvB9nbmeFFPl/kIjLGkPzy2e4hqu2S0rRd
Z7M6vt4jqC3mBo79jE9z80IDY8FkJzW0ptR3OhM4vpsQpNg8JJCP0oN3DNkN
ze0yg0jmutpkPRSgFj2Aq17lOqWvcCFhrYRosvp145ICHO1zYoygAA==
';
 portrait.style.cssText='position:absolute!important;display:block!important;visibility:visible!important;opacity:1!important;z-index:10!important;max-width:none!important;max-height:none!important;width:500%!important;height:400%!important;left:'+(-col*100)+'%!important;top:'+(-row*100)+'%!important;object-fit:fill!important;border:0!important;border-radius:0!important;pointer-events:none!important';
 el.append(portrait);
}
function setCharacterAvatar(el,id){
 el.classList.remove('boy-avatar','girl-avatar');el.classList.add(id>=10?'boy-avatar':'girl-avatar');avatarPhotoStyle(el,id);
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
function bubblePhoto(id,index=0){const d=document.createElement('div');d.className='photo-bubble '+(id>=10?'boy-avatar':'girl-avatar');d.setAttribute('role','img');d.setAttribute('aria-label',charName(id));avatarPhotoStyle(d,id);$('#messages').append(d);$('#messages').scrollTop=$('#messages').scrollHeight}
async function openChat(c){
 document.body.classList.add('chat-open');
 active=c;chatSessionId=(window.crypto?.randomUUID?crypto.randomUUID():('maya-'+Date.now()+'-'+Math.random().toString(36).slice(2)));
 $('#activeName').textContent=charName(c.id);$('#activeAvatar').dataset.statusCharacter=String(c.id);setCharacterAvatar($('#activeAvatar'),c.id);updateCharacterStatusRings();$('#chatSub').textContent=tr('sub');$('#messageInput').placeholder=tr('placeholder');
 $('#homeView').classList.add('hidden');$('#mayaHomeUpdateLine')?.classList.add('hidden');$('#chatView').classList.remove('hidden');$('#messages').innerHTML='';applyWallpaper();
 try{const h=await api('/api/history/'+encodeURIComponent(uid)+'/'+c.id);if(h.length)h.forEach(m=>{bubble(m.role,m.content);if(Number.isInteger(m.image_index))bubblePhoto(m.image_character??c.id,m.image_index)});else bubble('assistant',({bn:'হ্যালো! আজ কোথায় আছো? কী করছো? 😊',hi:'हैलो! आज कहाँ हो और क्या कर रहे हो? 😊',en:'Hello! Where are you today, and what are you up to? 😊',ta:'வணக்கம்! இன்று எங்கே இருக்கிறீர்கள்? என்ன செய்கிறீர்கள்? 😊',te:'హలో! ఈరోజు ఎక్కడ ఉన్నారు? ఏమి చేస్తున్నారు? 😊',mr:'नमस्कार! आज कुठे आहात? काय करत आहात? 😊',gu:'નમસ્તે! આજે ક્યાં છો? શું કરી રહ્યા છો? 😊',kn:'ನಮಸ್ಕಾರ! ಇಂದು ಎಲ್ಲಿದ್ದೀರಿ? ಏನು ಮಾಡುತ್ತಿದ್ದೀರಿ? 😊',ml:'നമസ്കാരം! ഇന്ന് എവിടെയാണ്? എന്താണ് ചെയ്യുന്നത്? 😊',pa:'ਸਤ ਸ੍ਰੀ ਅਕਾਲ! ਅੱਜ ਕਿੱਥੇ ਹੋ? ਕੀ ਕਰ ਰਹੇ ਹੋ? 😊',ur:'السلام علیکم! آج کہاں ہیں؟ کیا کر رہے ہیں؟ 😊',or:'ନମସ୍କାର! ଆଜି କେଉଁଠି ଅଛନ୍ତି? କ’ଣ କରୁଛନ୍ତି? 😊',as:'নমস্কাৰ! আজি ক’ত আছা? কি কৰি আছা? 😊'})[language]||'Hello! What are you up to today? 😊')}
 catch(e){bubble('assistant',tr('empty'));toast(e.message)}
 startProactiveConversation();
}

/* One fixed status per character for each 10-minute active window, followed by a 5-minute break. */
const characterStatusLines=[["আজ রাতে তোমার সঙ্গে নিরিবিলি বসে গল্প করতে ইচ্ছে করছে, জানালার বাইরে বৃষ্টি পড়বে আর আমাদের ছোট্ট পৃথিবীটা ভালোবাসায় ভরে উঠবে। 💗","তোমার হাতটা আলতো করে ধরে বলতে চাই, ব্যস্ত দিনের শেষে তোমার পাশে থাকলেই আমার সব ক্লান্তি ধীরে ধীরে হারিয়ে যায়। 🌷","চাঁদের আলোয় ছাদে বসে তোমার কথা শুনতে চাই, কোনো তাড়া থাকবে না, শুধু মিষ্টি হাসি আর দুজনের গভীর অনুভূতি থাকবে। ✨","তুমি কাছে এলে সময় যেন থেমে যায়, চোখের ভাষায় কত কথা বলি, আর নীরব মুহূর্তগুলোও ভালোবাসার গল্প হয়ে ওঠে। 🌙","এক কাপ চা নিয়ে পাশাপাশি বসে থাকব, তোমার স্বপ্নের কথা শুনব, তারপর বলব—তোমার প্রতিটি ছোট্ট আনন্দ আমার কাছেও বিশেষ। 💕","বৃষ্টিভেজা সন্ধ্যায় তোমার কাঁধে মাথা রেখে গান শুনতে চাই, বাইরে যত শব্দই থাকুক আমাদের দুজনের শান্তিটুকু অটুট থাকবে। 🌧️","তোমার মিষ্টি হাসি দেখলে মন ভালো হয়ে যায়, তাই প্রতিদিন একটু সময় শুধু তোমার জন্য রেখে দিতে ইচ্ছে করে। 🥀","কখনো অভিমান হলে দূরে সরে যেও না, কাছে বসে কথা বলব, ভুল বুঝলে ক্ষমা চাইব, আর যত্ন দিয়ে মন জয় করব। 💔","রাত গভীর হলে তোমার সঙ্গে স্বপ্নের কথা বলব, আগামী দিনের পরিকল্পনা করব, আর একে অপরের পাশে থাকার প্রতিশ্রুতি দেব। 🌫️","তোমার চোখে নিজের জন্য একটু মায়া দেখলেই বুঝি, সুন্দর সম্পর্ক বড় উপহারে নয়, প্রতিদিনের ছোট যত্নে তৈরি হয়। 🍂","আজ কোনো বড় আয়োজন চাই না, শুধু তোমার সঙ্গে হাঁটতে হাঁটতে গল্প করব, হাসব, আর মুহূর্তগুলো স্মৃতিতে রেখে দেব। 😄","তোমার প্রিয় গানটা চালিয়ে জানালার পাশে বসব, তুমি গুনগুন করবে, আমি শুনব, আর সন্ধ্যাটা অজান্তেই রোমান্টিক হয়ে উঠবে। ☕","একটু দুষ্টুমি, একটু লাজুক হাসি, আর অনেক আন্তরিকতা—এভাবেই দুজনের গল্প এগোক, যেখানে সম্মান আর বিশ্বাস থাকবে সবার আগে। 😂","তোমার সঙ্গে কথা বলতে বলতে কখন যে সময় কেটে যায় বুঝি না, প্রতিটি সাধারণ মুহূর্তও তখন অসাধারণ মনে হয়। 🍕","তুমি মন খুলে নিজের কথা বলো, আমি মন দিয়ে শুনব, কারণ ভালোবাসা মানে শুধু বলা নয়, একে অপরকে বোঝাও। 😜","নরম আলোয় পাশাপাশি বসে পুরোনো স্মৃতি মনে করব, নতুন স্বপ্ন সাজাব, আর ভবিষ্যতের প্রতিটি পথে একে অপরকে সাহস দেব। 😉","তোমার ভালো লাগা আর খারাপ লাগা দুটোই আমার কাছে গুরুত্বপূর্ণ, সম্পর্ক সুন্দর হয় যখন দুজনেই যত্ন আর সম্মান দিতে জানে। 💞","আজ তোমাকে বলতে ইচ্ছে করছে, তোমার উপস্থিতি আমার দিনটাকে উজ্জ্বল করে, আর তোমার হাসি আমার সবচেয়ে প্রিয় উপহার। 🌟","চলো একদিন সব ব্যস্ততা সরিয়ে রাখি, পছন্দের জায়গায় ঘুরতে যাই, গল্প করি, ছবি তুলি, আর নতুন স্মৃতি তৈরি করি। 🌈","ভালোবাসা মানে ধীরে ধীরে কাছে আসা, নিরাপদ অনুভব করা, মনের কথা ভাগ করে নেওয়া, আর প্রতিদিন নতুন করে একে অপরকে বেছে নেওয়া। 🦋"],["আজ রাতে তোমার সঙ্গে নিরিবিলি বসে গল্প করতে ইচ্ছে করছে, জানালার বাইরে বৃষ্টি পড়বে আর আমাদের ছোট্ট পৃথিবীটা ভালোবাসায় ভরে উঠবে। 💗","তোমার হাতটা আলতো করে ধরে বলতে চাই, ব্যস্ত দিনের শেষে তোমার পাশে থাকলেই আমার সব ক্লান্তি ধীরে ধীরে হারিয়ে যায়। 🌷","চাঁদের আলোয় ছাদে বসে তোমার কথা শুনতে চাই, কোনো তাড়া থাকবে না, শুধু মিষ্টি হাসি আর দুজনের গভীর অনুভূতি থাকবে। ✨","তুমি কাছে এলে সময় যেন থেমে যায়, চোখের ভাষায় কত কথা বলি, আর নীরব মুহূর্তগুলোও ভালোবাসার গল্প হয়ে ওঠে। 🌙","এক কাপ চা নিয়ে পাশাপাশি বসে থাকব, তোমার স্বপ্নের কথা শুনব, তারপর বলব—তোমার প্রতিটি ছোট্ট আনন্দ আমার কাছেও বিশেষ। 💕","বৃষ্টিভেজা সন্ধ্যায় তোমার কাঁধে মাথা রেখে গান শুনতে চাই, বাইরে যত শব্দই থাকুক আমাদের দুজনের শান্তিটুকু অটুট থাকবে। 🌧️","তোমার মিষ্টি হাসি দেখলে মন ভালো হয়ে যায়, তাই প্রতিদিন একটু সময় শুধু তোমার জন্য রেখে দিতে ইচ্ছে করে। 🥀","কখনো অভিমান হলে দূরে সরে যেও না, কাছে বসে কথা বলব, ভুল বুঝলে ক্ষমা চাইব, আর যত্ন দিয়ে মন জয় করব। 💔","রাত গভীর হলে তোমার সঙ্গে স্বপ্নের কথা বলব, আগামী দিনের পরিকল্পনা করব, আর একে অপরের পাশে থাকার প্রতিশ্রুতি দেব। 🌫️","তোমার চোখে নিজের জন্য একটু মায়া দেখলেই বুঝি, সুন্দর সম্পর্ক বড় উপহারে নয়, প্রতিদিনের ছোট যত্নে তৈরি হয়। 🍂","আজ কোনো বড় আয়োজন চাই না, শুধু তোমার সঙ্গে হাঁটতে হাঁটতে গল্প করব, হাসব, আর মুহূর্তগুলো স্মৃতিতে রেখে দেব। 😄","তোমার প্রিয় গানটা চালিয়ে জানালার পাশে বসব, তুমি গুনগুন করবে, আমি শুনব, আর সন্ধ্যাটা অজান্তেই রোমান্টিক হয়ে উঠবে। ☕","একটু দুষ্টুমি, একটু লাজুক হাসি, আর অনেক আন্তরিকতা—এভাবেই দুজনের গল্প এগোক, যেখানে সম্মান আর বিশ্বাস থাকবে সবার আগে। 😂","তোমার সঙ্গে কথা বলতে বলতে কখন যে সময় কেটে যায় বুঝি না, প্রতিটি সাধারণ মুহূর্তও তখন অসাধারণ মনে হয়। 🍕","তুমি মন খুলে নিজের কথা বলো, আমি মন দিয়ে শুনব, কারণ ভালোবাসা মানে শুধু বলা নয়, একে অপরকে বোঝাও। 😜","নরম আলোয় পাশাপাশি বসে পুরোনো স্মৃতি মনে করব, নতুন স্বপ্ন সাজাব, আর ভবিষ্যতের প্রতিটি পথে একে অপরকে সাহস দেব। 😉","তোমার ভালো লাগা আর খারাপ লাগা দুটোই আমার কাছে গুরুত্বপূর্ণ, সম্পর্ক সুন্দর হয় যখন দুজনেই যত্ন আর সম্মান দিতে জানে। 💞","আজ তোমাকে বলতে ইচ্ছে করছে, তোমার উপস্থিতি আমার দিনটাকে উজ্জ্বল করে, আর তোমার হাসি আমার সবচেয়ে প্রিয় উপহার। 🌟","চলো একদিন সব ব্যস্ততা সরিয়ে রাখি, পছন্দের জায়গায় ঘুরতে যাই, গল্প করি, ছবি তুলি, আর নতুন স্মৃতি তৈরি করি। 🌈","ভালোবাসা মানে ধীরে ধীরে কাছে আসা, নিরাপদ অনুভব করা, মনের কথা ভাগ করে নেওয়া, আর প্রতিদিন নতুন করে একে অপরকে বেছে নেওয়া। 🦋"]];
const localizedStatusLines={
 hi:[["आज रात तुम्हारे साथ शांति से बैठकर बातें करना चाहती हूँ, बाहर बारिश हो और हमारी छोटी-सी दुनिया प्यार से भर जाए। 💗","तुम्हारा हाथ थामकर कहना चाहती हूँ कि व्यस्त दिन के बाद तुम्हारे पास रहूँ तो सारी थकान धीरे-धीरे मिट जाती है। 🌷","चाँदनी में तुम्हारे सपने सुनना चाहती हूँ, कोई जल्दी नहीं होगी, बस प्यारी मुस्कान और हम दोनों के सच्चे एहसास होंगे। ✨","तुम पास आते हो तो समय ठहर-सा जाता है, आँखें बहुत कुछ कहती हैं और खामोशी भी प्यार की कहानी बन जाती है। 🌙","चलो चाय के साथ एक-दूसरे के सपने सुनें और याद रखें कि तुम्हारी छोटी-सी खुशी भी मेरे लिए बहुत खास है। 💕","बारिश वाली शाम तुम्हारे पास बैठकर संगीत सुनना चाहती हूँ, बाहर शोर हो फिर भी हमारा छोटा-सा पल सुकून से भरा रहे। 🌧️","तुम्हारी प्यारी मुस्कान मेरा दिन अच्छा बना देती है, इसलिए हर दिन थोड़ा समय सिर्फ तुम्हारी खुशी के लिए रखना चाहती हूँ। 🥀","कभी नाराज़गी हो तो दूर मत जाना, पास बैठकर बात करेंगे, गलती मानेंगे और प्यार से एक-दूसरे का मन समझेंगे। 💔","रात शांत हो तो अपने सपने बाँटेंगे, आने वाले कल की योजना बनाएँगे और हर नए कदम पर एक-दूसरे का साथ देंगे। 🌫️","सुंदर रिश्ता बड़े तोहफों से नहीं बनता, वह भरोसे, छोटी परवाह और एक-दूसरे को समझने की कोशिश से धीरे-धीरे खिलता है। 🍂","आज कोई बड़ी योजना नहीं चाहिए, बस तुम्हारे साथ टहलना, हँसना और कुछ ऐसे पल सँजोना है जिन्हें हमेशा याद रखें। 😄","खिड़की के पास तुम्हारा पसंदीदा गीत चलाएँगे, तुम गुनगुनाना और मैं सुनूँगी, फिर साधारण शाम भी रोमांटिक बन जाएगी। ☕","थोड़ी शरारत, हल्की मुस्कान और सच्ची बातें हमारी कहानी को प्यारा बनाएँगी, बस सम्मान और भरोसा सबसे पहले रहना चाहिए। 😂","तुमसे बातें करते हुए समय का पता ही नहीं चलता, तुम्हारे साथ साधारण पल भी बहुत खास और यादगार लगने लगते हैं। 🍕","अपने मन की बात खुलकर कहना, मैं ध्यान से सुनूँगी, क्योंकि प्यार सिर्फ बोलना नहीं बल्कि एक-दूसरे को समझना भी है। 😜","शाम की हल्की रोशनी में पुरानी यादें दोहराएँगे, नए सपने सजाएँगे और आने वाले हर रास्ते पर एक-दूसरे को हिम्मत देंगे। 😉","तुम्हारी खुशी और परेशानी दोनों मेरे लिए मायने रखती हैं, रिश्ता तब सुंदर होता है जब दोनों हर दिन सम्मान और परवाह दें। 💞","आज कहना चाहती हूँ कि तुम्हारा साथ मेरा दिन रोशन कर देता है और तुम्हारी मुस्कान मेरे लिए सबसे प्यारा तोहफा है। 🌟","चलो कुछ देर सारी व्यस्तता भूलकर पसंदीदा जगह घूमने चलें, तस्वीरें लें, हँसें और साथ में एक नई याद बनाएँ। 🌈","प्यार का मतलब धीरे-धीरे करीब आना, सुरक्षित महसूस करना, दिल की बातें बाँटना और हर दिन एक-दूसरे को अपनाना है। 🦋"],["आज रात तुम्हारे साथ शांति से बैठकर बातें करना चाहती हूँ, बाहर बारिश हो और हमारी छोटी-सी दुनिया प्यार से भर जाए। 💗","तुम्हारा हाथ थामकर कहना चाहती हूँ कि व्यस्त दिन के बाद तुम्हारे पास रहूँ तो सारी थकान धीरे-धीरे मिट जाती है। 🌷","चाँदनी में तुम्हारे सपने सुनना चाहती हूँ, कोई जल्दी नहीं होगी, बस प्यारी मुस्कान और हम दोनों के सच्चे एहसास होंगे। ✨","तुम पास आते हो तो समय ठहर-सा जाता है, आँखें बहुत कुछ कहती हैं और खामोशी भी प्यार की कहानी बन जाती है। 🌙","चलो चाय के साथ एक-दूसरे के सपने सुनें और याद रखें कि तुम्हारी छोटी-सी खुशी भी मेरे लिए बहुत खास है। 💕","बारिश वाली शाम तुम्हारे पास बैठकर संगीत सुनना चाहती हूँ, बाहर शोर हो फिर भी हमारा छोटा-सा पल सुकून से भरा रहे। 🌧️","तुम्हारी प्यारी मुस्कान मेरा दिन अच्छा बना देती है, इसलिए हर दिन थोड़ा समय सिर्फ तुम्हारी खुशी के लिए रखना चाहती हूँ। 🥀","कभी नाराज़गी हो तो दूर मत जाना, पास बैठकर बात करेंगे, गलती मानेंगे और प्यार से एक-दूसरे का मन समझेंगे। 💔","रात शांत हो तो अपने सपने बाँटेंगे, आने वाले कल की योजना बनाएँगे और हर नए कदम पर एक-दूसरे का साथ देंगे। 🌫️","सुंदर रिश्ता बड़े तोहफों से नहीं बनता, वह भरोसे, छोटी परवाह और एक-दूसरे को समझने की कोशिश से धीरे-धीरे खिलता है। 🍂","आज कोई बड़ी योजना नहीं चाहिए, बस तुम्हारे साथ टहलना, हँसना और कुछ ऐसे पल सँजोना है जिन्हें हमेशा याद रखें। 😄","खिड़की के पास तुम्हारा पसंदीदा गीत चलाएँगे, तुम गुनगुनाना और मैं सुनूँगी, फिर साधारण शाम भी रोमांटिक बन जाएगी। ☕","थोड़ी शरारत, हल्की मुस्कान और सच्ची बातें हमारी कहानी को प्यारा बनाएँगी, बस सम्मान और भरोसा सबसे पहले रहना चाहिए। 😂","तुमसे बातें करते हुए समय का पता ही नहीं चलता, तुम्हारे साथ साधारण पल भी बहुत खास और यादगार लगने लगते हैं। 🍕","अपने मन की बात खुलकर कहना, मैं ध्यान से सुनूँगी, क्योंकि प्यार सिर्फ बोलना नहीं बल्कि एक-दूसरे को समझना भी है। 😜","शाम की हल्की रोशनी में पुरानी यादें दोहराएँगे, नए सपने सजाएँगे और आने वाले हर रास्ते पर एक-दूसरे को हिम्मत देंगे। 😉","तुम्हारी खुशी और परेशानी दोनों मेरे लिए मायने रखती हैं, रिश्ता तब सुंदर होता है जब दोनों हर दिन सम्मान और परवाह दें। 💞","आज कहना चाहती हूँ कि तुम्हारा साथ मेरा दिन रोशन कर देता है और तुम्हारी मुस्कान मेरे लिए सबसे प्यारा तोहफा है। 🌟","चलो कुछ देर सारी व्यस्तता भूलकर पसंदीदा जगह घूमने चलें, तस्वीरें लें, हँसें और साथ में एक नई याद बनाएँ। 🌈","प्यार का मतलब धीरे-धीरे करीब आना, सुरक्षित महसूस करना, दिल की बातें बाँटना और हर दिन एक-दूसरे को अपनाना है। 🦋"]],
 en:[["Tonight I want to sit quietly with you while rain taps the window, sharing little stories until our world feels warm and peaceful. 💗","I would gently hold your hand and tell you that being beside you after a busy day makes every tired thought slowly disappear. 🌷","Under the moonlight I want to hear about your dreams, with no rush at all, just soft smiles and honest feelings between us. ✨","When you come close, time seems to slow down; our eyes say so much, and even silence becomes a beautiful little love story. 🌙","Let’s share a cup of tea, listen to each other’s dreams, and remember that your smallest joys are special to me too. 💕","On a rainy evening I’d rest my head near your shoulder and listen to music, keeping our little moment calm and full of warmth. 🌧️","Your gentle smile makes my day brighter, so I want to save a little time every day just to make you feel cared for. 🥀","If we ever disagree, let’s sit close and talk; I’ll own my mistakes, listen carefully, and try to bring your smile back with kindness. 💔","When the night grows quiet, let’s share our dreams, plan tomorrow, and promise to encourage each other through every new beginning. 🌫️","A beautiful relationship is not built on grand gifts; it grows through small acts of care, trust, and the way we notice each other. 🍂","I don’t need a grand plan today, just a walk with you, a few laughs, and simple moments worth remembering for a long time. 😄","Let’s play your favourite song by the window; you can hum along while I listen, and an ordinary evening will turn romantic. ☕","A little teasing, a shy smile, and plenty of honesty can make our story sweet, as long as respect and trust come first. 😂","I lose track of time when we talk; somehow even the most ordinary moments feel special when I get to share them with you. 🍕","Tell me what is on your mind and I will listen with care, because love is not only about speaking but also understanding. 😜","In the soft evening light, let’s remember old memories, make new plans, and give each other courage for every road ahead. 😉","Your joys and worries both matter to me; a relationship becomes beautiful when two people offer care, patience, and respect every day. 💞","I want you to know that your presence brightens my day, and your smile is still one of the loveliest gifts I receive. 🌟","Let’s set our busy schedules aside, visit a place we both love, take pictures, laugh together, and make a fresh memory. 🌈","Love means growing closer slowly, feeling safe, sharing what is in our hearts, and choosing each other with kindness every single day. 🦋"],["Tonight I want to sit quietly with you while rain taps the window, sharing little stories until our world feels warm and peaceful. 💗","I would gently hold your hand and tell you that being beside you after a busy day makes every tired thought slowly disappear. 🌷","Under the moonlight I want to hear about your dreams, with no rush at all, just soft smiles and honest feelings between us. ✨","When you come close, time seems to slow down; our eyes say so much, and even silence becomes a beautiful little love story. 🌙","Let’s share a cup of tea, listen to each other’s dreams, and remember that your smallest joys are special to me too. 💕","On a rainy evening I’d rest my head near your shoulder and listen to music, keeping our little moment calm and full of warmth. 🌧️","Your gentle smile makes my day brighter, so I want to save a little time every day just to make you feel cared for. 🥀","If we ever disagree, let’s sit close and talk; I’ll own my mistakes, listen carefully, and try to bring your smile back with kindness. 💔","When the night grows quiet, let’s share our dreams, plan tomorrow, and promise to encourage each other through every new beginning. 🌫️","A beautiful relationship is not built on grand gifts; it grows through small acts of care, trust, and the way we notice each other. 🍂","I don’t need a grand plan today, just a walk with you, a few laughs, and simple moments worth remembering for a long time. 😄","Let’s play your favourite song by the window; you can hum along while I listen, and an ordinary evening will turn romantic. ☕","A little teasing, a shy smile, and plenty of honesty can make our story sweet, as long as respect and trust come first. 😂","I lose track of time when we talk; somehow even the most ordinary moments feel special when I get to share them with you. 🍕","Tell me what is on your mind and I will listen with care, because love is not only about speaking but also understanding. 😜","In the soft evening light, let’s remember old memories, make new plans, and give each other courage for every road ahead. 😉","Your joys and worries both matter to me; a relationship becomes beautiful when two people offer care, patience, and respect every day. 💞","I want you to know that your presence brightens my day, and your smile is still one of the loveliest gifts I receive. 🌟","Let’s set our busy schedules aside, visit a place we both love, take pictures, laugh together, and make a fresh memory. 🌈","Love means growing closer slowly, feeling safe, sharing what is in our hearts, and choosing each other with kindness every single day. 🦋"]]
};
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
let statusViewerTimer=null,statusViewerTimeout=null,statusViewerChar=null,statusViewerOpenedAt=0,statusViewerRemaining=10000,statusViewerRunStartedAt=0,statusHoldStart=null,statusHoldTriggered=false,suppressNextStatusClick=false;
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
 const lines=language==='bn'?characterStatusLines[id%2]:langLines[id%2],shift=(id*3)%30;
 return Array.from({length:30},(_,n)=>({text:lines[(n+shift)%20],icon:statusDecor[(n+id)%20],theme:(n+id)%statusPalettes.length,number:n+1}));
}
function ensureStatusViewer(){
 let viewer=$('#characterStatusViewer');if(viewer)return viewer;
 viewer=document.createElement('section');viewer.id='characterStatusViewer';viewer.className='character-status-viewer hidden';viewer.setAttribute('role','dialog');viewer.setAttribute('aria-modal','true');viewer.setAttribute('aria-label',language==='bn'?'স্ট্যাটাস':language==='hi'?'स्टेटस':'Status');
 viewer.innerHTML='<div class="status-progress"><span id="statusProgressFill"></span></div><header class="status-viewer-head"><div id="statusViewerAvatar" class="status-viewer-avatar"></div><div><b id="statusViewerName"></b><small id="statusViewerTime"></small></div><button type="button" id="statusViewerClose" aria-label="'+(language==='bn'?'বন্ধ করুন':language==='hi'?'बंद करें':'Close')+'">×</button></header><div class="status-artwork" id="statusArtwork"><div class="status-orbit status-orbit-one"></div><div class="status-orbit status-orbit-two"></div><div id="statusPortrait" class="status-portrait"></div><div class="status-art-icon" id="statusArtIcon"></div><div class="status-caption" id="statusCaption"></div><small id="statusCategory"></small></div><div class="status-hint" id="statusHint">'+statusText('hint')+'</div>';
 document.body.append(viewer);
 viewer.addEventListener('click',e=>{
  if(suppressNextStatusClick){suppressNextStatusClick=false;e.preventDefault();e.stopPropagation();return}
  closeCharacterStatus();
 });
 viewer.addEventListener('pointerdown',e=>{
  if(e.target.closest('#statusViewerClose'))return;
  statusHoldTriggered=false;clearTimeout(statusHoldStart);
  statusHoldStart=setTimeout(()=>{statusHoldTriggered=true;pauseCharacterStatus()},350);
 });
 const finishStatusPress=()=>{
  clearTimeout(statusHoldStart);statusHoldStart=null;
  if(statusHoldTriggered){suppressNextStatusClick=true;resumeCharacterStatus();statusHoldTriggered=false}
 };
 viewer.addEventListener('pointerup',finishStatusPress);viewer.addEventListener('pointercancel',finishStatusPress);
 viewer.addEventListener('contextmenu',e=>{if(e.target.closest('.status-artwork,.status-hint'))e.preventDefault()});
 $('#statusViewerClose').addEventListener('click',closeCharacterStatus);
 return viewer;
}
function renderCharacterStatus(){
 if(!statusViewerChar)return;
 const viewer=ensureStatusViewer(),id=statusViewerChar.id,state=statusCycleState(id),items=makeCharacterStatuses(id),item=items[state.index];
 viewer.classList.remove('status-break');
 $('#statusViewerName').textContent=charName(id);setCharacterAvatar($('#statusViewerAvatar'),id);setCharacterAvatar($('#statusPortrait'),id);
 $('#statusViewerTime').textContent=statusText('active',Math.ceil(state.remaining/60000));
 const elapsed=statusViewerRunStartedAt?Date.now()-statusViewerRunStartedAt:0;$('#statusProgressFill').style.width=(Math.max(0,(statusViewerRemaining-elapsed)/10000)*100)+'%';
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
 statusViewerChar=openedCharacter;statusViewerOpenedAt=Date.now();statusViewerRemaining=10000;statusViewerRunStartedAt=Date.now();
 const viewer=ensureStatusViewer();viewer.classList.remove('hidden','paused');renderCharacterStatus();
 statusViewerTimer=setInterval(()=>{if(statusViewerChar)renderCharacterStatus()},100);
 statusViewerTimeout=setTimeout(closeCharacterStatus,statusViewerRemaining);
 // Never hold the status viewer closed while a language pack is being fetched.
 if(!['bn','hi','en'].includes(openedLanguage)&&(!localizedStatusLines[openedLanguage]||localizedStatusLines[openedLanguage].some(group=>!Array.isArray(group)||group.length!==20))){
  loadLanguageSpecificContent().then(()=>{if(statusViewerChar?.id===openedCharacter.id&&language===openedLanguage)renderCharacterStatus()}).catch(e=>console.warn('Status localization unavailable:',e));
 }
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
 statusViewerTimeout=setTimeout(closeCharacterStatus,statusViewerRemaining);if('speechSynthesis'in window)window.speechSynthesis.resume();if(statusAudioContext?.state==='suspended')statusAudioContext.resume().catch(()=>{});renderCharacterStatus();
}
function closeCharacterStatus(){
 const returnTarget=statusReturnFocus;
 $('#characterStatusViewer')?.classList.add('hidden');clearInterval(statusViewerTimer);clearTimeout(statusViewerTimeout);
 statusViewerTimer=null;statusViewerTimeout=null;stopStatusSound();statusViewerChar=null;statusViewerOpenedAt=0;statusViewerRemaining=10000;statusViewerRunStartedAt=0;clearTimeout(statusHoldStart);statusHoldStart=null;statusHoldTriggered=false;suppressNextStatusClick=false;statusReturnFocus=null;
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
// Register the service worker in the browser too: Chrome requires it before it
// dispatches beforeinstallprompt. Previously this was incorrectly limited to
// already-installed standalone windows, so the Install button could never prompt.
if('serviceWorker' in navigator){
 if(mayaIsStandalone){
  navigator.serviceWorker.addEventListener('controllerchange',()=>{if(mayaUpdateReloading)return;mayaUpdateReloading=true;if(mayaUpdateBusy)return;location.reload()});
 }
 navigator.serviceWorker.register('/sw.js',{scope:'/'}).then(reg=>{
  if(mayaIsStandalone){
   watchMayaServiceWorker(reg);
   if(!mayaUpdateCooldownActive())setMayaUpdateAvailable(true);
  }
  reg.update().catch(()=>{});
  if(mayaIsStandalone)setInterval(()=>{
   reg.update().catch(()=>{});
   if(!mayaUpdateCooldownActive())setMayaUpdateAvailable(true);
  },60*60*1000);
 }).catch(err=>console.warn('MAYABANDHAN service worker registration failed:',err));
}
$('#mayaAppUpdate')?.addEventListener('click',showMayaUpdate);

$('#deleteAccount').onclick=async()=>{if(!confirm(language==='bn'?'সব চ্যাট, নাম ও সংরক্ষিত তথ্য স্থায়ীভাবে মুছে ফেলবে?':language==='hi'?'क्या आप सभी चैट, नाम और सहेजी गई जानकारी हमेशा के लिए मिटाना चाहते हैं?':'Permanently delete all chats, name and saved data?'))return;try{await api('/api/account/'+encodeURIComponent(uid),{method:'DELETE'});localStorage.removeItem('maya_name');localStorage.removeItem('maya_uid');toast(language==='bn'?'তথ্য মুছে ফেলা হয়েছে':language==='hi'?'जानकारी मिटा दी गई':'Data deleted');setTimeout(()=>location.reload(),700)}catch(e){toast(e.message)}};


$('#editName').onclick=async()=>{const prompts={bn:'তোমার নাম লিখুন',hi:'अपना नाम लिखें',en:'Enter your name'};const next=prompt(prompts[language]||prompts.bn,displayName);if(!next||!next.trim())return;try{const p=await api('/api/profile/'+encodeURIComponent(uid),{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:next.trim()})});displayName=p.name;localStorage.maya_name=displayName;toast(language==='bn'?'নাম সংরক্ষণ হয়েছে':language==='hi'?'नाम सहेज लिया गया':'Name saved')}catch(e){toast(e.message)}};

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
renderInstallGate();
const gateLanguage=$('#gateLanguage');
if(gateLanguage){gateLanguage.value=language;gateLanguage.addEventListener('change',()=>{const selected=gateLanguage.value;if(['bn','hi','en'].includes(selected)){language=selected;localStorage.maya_language=language;$('#language').value=language;renderInstallGate();applyLanguage()}else{showComingSoon(selected,'gate')}})}
const gateContinue=$('#installGateContinue');
if(gateContinue)gateContinue.addEventListener('click',()=>{const gate=$('#installGate');if(gate)gate.style.display='none'});

window.addEventListener('beforeinstallprompt',e=>{
 e.preventDefault();installPrompt=e;
 const b=$('#installApp');if(b)b.classList.remove('hidden');
 const gate=$('#installGateButton');if(gate){gate.disabled=false;gate.setAttribute('aria-disabled','false')}
});
window.addEventListener('appinstalled',()=>{
 installPrompt=null;localStorage.setItem('maya_pwa_installed','yes');
 const b=$('#installGateButton');if(b){b.disabled=true;b.textContent=language==='bn'?'ইনস্টল সম্পূর্ণ হয়েছে ✓':language==='hi'?'इंस्टॉल पूरा हुआ ✓':'Installed ✓'}
 const hint=$('#installGateHint');if(hint)hint.textContent=language==='bn'?'MAYABANDHAN ইনস্টল হয়েছে। হোম স্ক্রিন থেকে অ্যাপটি খুলুন।':language==='hi'?'MAYABANDHAN इंस्टॉल हो गया है। इसे होम स्क्रीन से खोलें।':'MAYABANDHAN is installed. Open it from your home screen.';
 const gate=$('#installGate');if(gate)gate.style.display='none';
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
 // Android in-app browsers (including ChatGPT/social apps) cannot install PWAs.
 // Open the same site in Chrome so the browser's native install flow is available.
 const embeddedAndroid=android&&(ua.includes('; wv)')||ua.includes('Version/4.0')||['FBAN','FBAV','Instagram','Line','ChatGPT'].some(x=>ua.includes(x))||(!ua.includes('Chrome/')&&!ua.includes('CriOS/')));
 if(embeddedAndroid){
  const message=language==='bn'?'Chrome ব্রাউজারে খুলছি। সেখানে “অ্যাপ ইনস্টল করুন” চাপুন।':language==='hi'?'Chrome ब्राउज़र में खोल रहे हैं। वहाँ “Install app” दबाएँ।':'Opening Chrome. Tap “Install app” there.';
  const hint=$('#installGateHint');if(hint)hint.textContent=message;
  toast(message);
  window.location.href='intent://mayabandhan.onrender.com/#Intent;scheme=https;package=com.android.chrome;S.browser_fallback_url=https%3A%2F%2Fmayabandhan.onrender.com%2F;end';
  return;
 }
 const message=ios
  ?(language==='bn'?'Safari-এর Share বোতাম চাপুন, তারপর “Add to Home Screen” বেছে নিন।':language==='hi'?'Safari में Share दबाएँ, फिर “Add to Home Screen” चुनें।':'In Safari, tap Share, then choose “Add to Home Screen”.')
  :android
   ?(language==='bn'?'Chrome-এর ⋮ মেনু খুলে “অ্যাপ ইনস্টল করুন” বা “হোম স্ক্রিনে যোগ করুন” চাপুন।':language==='hi'?'Chrome के ⋮ मेनू में “Install app” या “Add to Home screen” चुनें।':'Open Chrome ⋮ and choose “Install app” or “Add to Home screen”.')
   :(language==='bn'?'ব্রাউজারের ঠিকানা বারের Install আইকন অথবা মেনু থেকে Install MAYABANDHAN বেছে নিন।':language==='hi'?'ब्राउज़र के एड्रेस बार में Install आइकन या मेनू से MAYABANDHAN इंस्टॉल करें।':'Use the browser address-bar Install icon or browser menu to install MAYABANDHAN.');
 const hint=$('#installGateHint');if(hint)hint.textContent=message;
 toast(message);
}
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
$('#authLanguage')?.addEventListener('change',e=>{const selected=e.target.value;if(!ACTIVE_LANGUAGES.includes(selected)){showComingSoon(selected,'auth');e.target.value=language;return}language=selected;localStorage.maya_language=language;closeComingSoon();applyAuthLanguage()});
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
 // Installation is optional: always let the web app run in a supported browser.
 // The previous gate returned before auth/init, leaving users stuck when Chrome
 // did not dispatch beforeinstallprompt (or when opened inside an in-app browser).
 const gate=$('#installGate');
 const alreadyInstalled=window.matchMedia('(display-mode: standalone)').matches||window.navigator.standalone===true||localStorage.getItem('maya_pwa_installed')==='yes';
 if(gate)gate.style.display=alreadyInstalled?'none':'';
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
