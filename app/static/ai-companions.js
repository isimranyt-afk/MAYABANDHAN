(()=>{
'use strict';
const $=s=>document.querySelector(s);
const safe=(v)=>String(v??'');
const AI_LANGUAGES=['bn','hi','en','ta','te','mr','gu','kn','ml','pa','ur','or','as'];
const cats=[
 {icon:'💕',bn:'গার্লফ্রেন্ড',hi:'गर्लफ्रेंड',en:'Girlfriend',role:['প্রেমিকা','प्रेमिका','Girlfriend']},
 {icon:'🫂',bn:'বেস্ট ফ্রেন্ড',hi:'सबसे अच्छी दोस्त',en:'Best Friend',role:['বন্ধু','दोस्त','Friend']},
 {icon:'💔',bn:'ব্রেকআপ পার্টনার',hi:'ब्रेकअप पार्टनर',en:'Breakup Partner',role:['স্মৃতির সঙ্গী','यादों की साथी','Memory Partner']},
 {icon:'🌹',bn:'রোমান্টিক পার্টনার',hi:'रोमांटिक पार्टनर',en:'Romantic Partner',role:['রোমান্টিক সঙ্গী','रोमांटिक साथी','Romantic Partner']},
 {icon:'😂',bn:'মজার বন্ধু',hi:'मज़ेदार दोस्त',en:'Funny Friend',role:['হাসির সঙ্গী','हँसी की साथी','Fun Friend']},
 {icon:'💍',bn:'স্ত্রী',hi:'पत्नी',en:'Wife',role:['স্ত্রী','पत्नी','Wife']},
 {icon:'🧸',bn:'কিউট বেবি টক',hi:'क्यूट बेबी टॉक',en:'Cute Baby Talk',role:['আদুরে সঙ্গী','प्यारी साथी','Sweet Companion']},
 {icon:'💋',bn:'ডেটিং পার্টনার',hi:'डेटिंग पार्टनर',en:'Dating Partner',role:['ডেটিং সঙ্গী','डेटिंग साथी','Dating Partner']},
 {icon:'🌻',bn:'ছোটবেলার বন্ধু',hi:'बचपन की दोस्त',en:'Childhood Friend',role:['শৈশবের বন্ধু','बचपन की दोस्त','Childhood Friend']},
 {icon:'🥺',bn:'মিসিং ইউ পার্টনার',hi:'मिस यू पार्टनर',en:'Missing You Partner',role:['অপেক্ষার সঙ্গী','याद करने वाली साथी','Missing You Partner']},
 {icon:'📚',bn:'সর্বজ্ঞানী পার্টনার',hi:'सर्वज्ञानी पार्टनर',en:'All-Knowing Partner',role:['সর্বজ্ঞ সঙ্গী','सर्वज्ञानी साथी','All-Knowing Companion']},
 {icon:'🌐',bn:'বিশ্বজ্ঞানী পার্টনার',hi:'विश्वज्ञानी पार्टनर',en:'World-Knowledge Partner',role:['বিশ্বজ্ঞানী সঙ্গী','विश्वज्ञान साथी','World-Knowledge Companion']}
];
const extraCharacterNames={
 bn:[
  ['আদ্রিতা সেন','ঋতাভরী দাস','মৌরী চক্রবর্তী','সায়ন্তিকা ঘোষ','ইন্দ্রাণী মিত্র','অর্পিতা বসু','সৃজিতা রায়','তিথি মুখার্জি','দেবলীনা সাহা','কুহেলি দত্ত','অন্বেষা পাল','মৈত্রী ধর','রূপসা নন্দী','শ্রাবণী কুণ্ডু','ঐশী মল্লিক','প্রীতমা ভৌমিক','সুচরিতা গুহ','মালবিকা লাহিড়ী','ইশানী বন্দ্যোপাধ্যায়','তনুশ্রী ভট্টাচার্য'],
  ['রোদেলা সেনগুপ্ত','মেঘদূতি সরকার','অদ্রিজা রায়চৌধুরী','সুহাসিনী দে','কৌশিকী ভট্টাচার্য','ঊর্মিলা ঘোষাল','তিসা বন্দ্যোপাধ্যায়','প্রত্যুষা কর','মৃণালিনী বসাক','সায়রা আলম','ইরা খান','নবনীতা মজুমদার','পল্লবী দাশগুপ্ত','ঋজুতা শর্মা','অহনা চৌধুরী','দীপান্বিতা মণ্ডল','সোহাগী দে','অমৃতা সান্যাল','নন্দিতা আচার্য','শ্রেয়সী রেড্ডি']
 ],
 hi:[
  ['अद्रिता सेन','ऋताभरी दास','मौरी चक्रवर्ती','सायंतिका घोष','इंद्राणी मित्रा','अर्पिता बोस','सृजिता रॉय','तिथि मुखर्जी','देबलीना साहा','कुहेली दत्ता','अन्वेषा पाल','मैत्री धर','रूपसा नंदी','श्राबणी कुंडू','ऐशी मल्लिक','प्रीतमा भूमिक','सुचरिता गुहा','मालविका लाहिड़ी','इशानी बनर्जी','तनुश्री भट्टाचार्य'],
  ['रोदेला सेनगुप्ता','मेघदूती सरकार','अद्रिजा रायचौधरी','सुहासिनी डे','कौशिकी भट्टाचार्य','ऊर्मिला घोषाल','तिसा बनर्जी','प्रत्युषा कर','मृणालिनी बसाक','सायरा आलम','इरा खान','नवनीता मजूमदार','पल्लवी दासगुप्ता','ऋजुता शर्मा','अहाना चौधरी','दीपान्विता मंडल','सोहागी डे','अमृता सान्याल','नंदिता आचार्य','श्रेयोसी रेड्डी']
 ],
 en:[
  ['Adrita Sen','Ritabhari Das','Mouri Chakraborty','Sayantika Ghosh','Indrani Mitra','Arpita Bose','Srijita Roy','Tithi Mukherjee','Debolina Saha','Kuheli Dutta','Anwesha Pal','Maitri Dhar','Rupsa Nandi','Shrabani Kundu','Aishi Mallick','Pritama Bhowmik','Sucharita Guha','Malabika Lahiri','Ishani Banerjee','Tanushree Bhattacharya'],
  ['Rodela Sengupta','Meghdooti Sarkar','Adrija Raychaudhuri','Suhasini De','Kaushiki Bhattacharya','Urmila Ghoshal','Tisa Banerjee','Pratyusha Kar','Mrinalini Basak','Saira Alam','Ira Khan','Nabanita Majumdar','Pallavi Dasgupta','Rijuta Sharma','Ahana Chowdhury','Dipanwita Mondal','Sohagi Dey','Amrita Sanyal','Nandita Acharya','Shreyoshi Reddy']
 ]
};
const first={
 bn:["রিয়া","তৃষা","মেঘলা","ইশিতা","সোহিনী","পায়েল","নন্দিনী","অনন্যা","মৌ","দিশা","পূজা","স্নেহা","তানিয়া","অদিতি","কেয়া","মিমি","শ্রেয়া","প্রিয়া","ঋতু","জুঁই","আর্না","আরোহী","আশনা","আস্থা","আয়ুষী","আভা","অভিলাষা","অদ্রিজা","অহনা","আয়েশা","আকাঙ্ক্ষা","অক্ষরা","আলিশা","অমৃতা","অনামিকা","আনিকা","অঞ্জলি","অংশিকা","অনুষ্কা","অপর্ণা","অর্পিতা","আরুশি","আশিমা","অবনী","অবন্তিকা","বাণী","বরখা","ভাবনা","ভূমিকা","বৃন্দা","চৈতালি","চান্দনি","চারু","দামিনী","দীপা","দীপিকা","দেবিকা","ধারা","ধৃতি","দিয়া","ঈশা","একতা","এলিনা","ঈশানী","ফাল্গুনী","গরিমা","গৌরী","গায়ত্রী","গীত","গীতালি","হেমা","হিমানি","হীরল","ইনা","ইভা","জয়া","ঝানভি","জিজ্ঞাসা","কল্যাণী","কাম্যা","কণিকা","করিশ্মা","কাশিশ","কবিতা","খুশি","কৃতি","কুহু","লক্ষ্মী","লাবণ্য","লীনা","লিপিকা","মাহি","মহিমা","মালিনী","মনীষা","মঞ্জরী","মেধা","মিহিকা","মৃণাল","নয়না","নম্রতা","নব্যা","নেহা","নিহারিকা","নিশা","নিত্যা","নূর","ঐন্দ্রিলা","ওজস্বী","পার্নিকা","পারুল","প্রণতি","প্রার্থনা","প্রিশা","রচনা","রাধিকা","রাগিণী","রাইনা","রাজনন্দিনী","রাখী","রাশি","রেহা","ঋদ্ধি","রিমা","ঋষিকা","ঋতিকা","রোশনি","রুহি","সানভি","সাহানা","সাক্ষী","সালোনি","সামাইরা","সমীক্ষা","সঞ্জনা","সারিকা","সেজল","শালিনী","শানায়া","শর্মিলা","শিবানী","শুভাঙ্গী","সিমরন","স্মিতা","সোনাল","সোনম","সৃষ্টি","সুহানি","সুকন্যা","স্বরা","তানিশা","তন্বী","তারা","তিস্তা","তৃণা","উর্মি","উর্বশী","বৈদেহী","বৈশালী","বর্তিকা","বংশিকা","বর্ষা","বেদিকা","বিধি","যামিনী","যশিকা","জারা","জোয়া","অপেক্ষা","অন্বিতা","আরাধ্যা","অস্মিতা","ভক্তি","ছবি","দময়ন্তী","গার্গী","হারিণী","ইলা","ইন্দিরা","ইরা","জীবিকা","জ্যোতি","কাঞ্চন","কিরণ","কোমল","কুসুম","মাধবী","মধুরা","মানসী","মিতালী","মৃদুলা","মুক্তা","নূপুর","পল্লবী","পিহু","পূনম","প্রণবী","প্রীতি","পূর্বী","সানিকা"] ,
 hi:["रिया","तृषा","मेघा","इशिता","सोहिनी","पायल","नंदिनी","अनन्या","मौ","दिशा","पूजा","स्नेहा","तान्या","अदिति","काया","मिमी","श्रेया","प्रिया","ऋतु","जूही","आरना","आरोही","आशना","आस्था","आयुषी","आभा","अभिलाषा","अद्रिजा","अहाना","आयशा","आकांक्षा","अक्षरा","अलीशा","अमृता","अनामिका","अनिका","अंजलि","अंशिका","अनुष्का","अपर्णा","अर्पिता","आरुषि","असीमा","अवनि","अवंतिका","बानी","बरखा","भावना","भूमिका","वृंदा","चैताली","चांदनी","चारु","दामिनी","दीपा","दीपिका","देविका","धारा","धृति","दिया","ईशा","एकता","एलिना","ईशानी","फाल्गुनी","गरिमा","गौरी","गायत्री","गीत","गीताली","हेमा","हिमानी","हीरल","इना","इवा","जया","जाह्नवी","जिज्ञासा","कल्याणी","काम्या","कनिका","करिश्मा","कशिश","कविता","खुशी","कृति","कुहू","लक्ष्मी","लावण्या","लीना","लिपिका","माही","महिमा","मालिनी","मनीषा","मंजरी","मेधा","मिहिका","मृणाल","नैना","नम्रता","नव्या","नेहा","निहारिका","निशा","नित्या","नूर","ऐंद्रिला","ओजस्वी","पार्णिका","पारुल","प्रणति","प्रार्थना","प्रिशा","रचना","राधिका","रागिनी","रैना","राजनंदिनी","राखी","राशि","रेहा","ऋद्धि","रीमा","ऋषिका","ऋतिका","रोशनी","रूही","सान्वी","सहाना","साक्षी","सलोनी","समायरा","समीक्षा","संजना","सारिका","सेजल","शालिनी","शनाया","शर्मिला","शिवानी","शुभांगी","सिमरन","स्मिता","सोनल","सोनम","सृष्टि","सुहानी","सुकन्या","स्वरा","तनिषा","तन्वी","तारा","तीस्ता","तृणा","उर्मी","उर्वशी","वैदेही","वैशाली","वर्तिका","वंशिका","वर्षा","वेदिका","विधि","यामिनी","यशिका","ज़ारा","ज़ोया","अपेक्षा","अन्विता","आराध्या","अस्मिता","भक्ति","छवि","दमयंती","गार्गी","हारिणी","इला","इंदिरा","इरा","जीविका","ज्योति","कंचन","किरण","कोमल","कुसुम","माधवी","मधुरा","मानसी","मिताली","मृदुला","मुक्ता","नूपुर","पल्लवी","पिहू","पूनम","प्रणवी","प्रीति","पूर्वी","सानिका"] ,
 en:["Riya","Trisha","Megha","Ishita","Sohini","Payel","Nandini","Ananya","Mou","Disha","Puja","Sneha","Tania","Aditi","Keya","Mimi","Shreya","Priya","Ritu","Juhi","Aarna","Aarohi","Aashna","Aastha","Aayushi","Abha","Abhilasha","Adrija","Ahana","Aisha","Akanksha","Akshara","Alisha","Amrita","Anamika","Anika","Anjali","Anshika","Anushka","Aparna","Arpita","Arushi","Ashima","Avani","Avantika","Bani","Barkha","Bhavna","Bhumika","Brinda","Chaitali","Chandni","Charu","Damini","Deepa","Deepika","Devika","Dhara","Dhruti","Diya","Eesha","Ekta","Elina","Eshani","Falguni","Garima","Gauri","Gayatri","Geet","Gitali","Hema","Himani","Hiral","Ina","Iva","Jaya","Jhanvi","Jigyasa","Kalyani","Kamya","Kanika","Karishma","Kashish","Kavita","Khushi","Kriti","Kuhu","Lakshmi","Lavanya","Leena","Lipika","Mahi","Mahima","Malini","Manisha","Manjari","Medha","Mihika","Mrinal","Naina","Namrata","Navya","Neha","Niharika","Nisha","Nitya","Noor","Oindrila","Ojasvi","Parnika","Parul","Pranati","Prarthana","Prisha","Rachana","Radhika","Ragini","Raina","Rajnandini","Rakhi","Rashi","Reha","Riddhi","Rima","Rishika","Ritika","Roshni","Ruhi","Saanvi","Sahana","Sakshi","Saloni","Samaira","Samiksha","Sanjana","Sarika","Sejal","Shalini","Shanaya","Sharmila","Shivani","Shubhangi","Simran","Smita","Sonal","Sonam","Srishti","Suhani","Sukanya","Swara","Tanisha","Tanvi","Tara","Teesta","Trina","Urmi","Urvashi","Vaidehi","Vaishali","Vartika","Vanshika","Varsha","Vedika","Vidhi","Yamini","Yashika","Zara","Zoya","Apeksha","Anvita","Aradhya","Asmita","Bhakti","Chhavi","Damayanti","Gargee","Harini","Ila","Indira","Ira","Jivika","Jyoti","Kanchan","Kiran","Komal","Kusum","Madhavi","Madhura","Mansi","Mitali","Mridula","Mukta","Nupur","Pallavi","Pihu","Poonam","Pranavi","Preeti","Purvi","Sanika"]
};
// Every character gets one distinct, single-word family name across all 200 profiles.
const surnameLists={bn:["Sen","Das","Roy","Chowdhury","Mitra","Bose","Dutta","Majumdar","Ghosh","Saha","Gupta","Sarkar","Pal","De","Dhar","Nandi","Kundu","Mallick","Bhowmik","Guha","Bagchi","Sanyal","Lahiri","Bhaduri","Kar","Bandyopadhyay","Mukhopadhyay","Chattopadhyay","Bhattacharya","Gangopadhyay","Banerjee","Chatterjee","Mukherjee","Chakraborty","Bhattacharjee","Adhikari","Acharya","Aich","Agarwal","Agrawal","Ahluwalia","Ajmera","Akhtar","Alam","Ali","Ambani","Anand","Arora","Arya","Asif","Awasthi","Bajaj","Bakshi","Bal","Balakrishnan","Banerji","Bansal","Barua","Basu","Batra","Bedi","Belani","Bhalla","Bhandari","Bhardwaj","Bhat","Bhuyan","Biswas","Bora","Borkar","Brahma","Chadha","Chandra","Chandran","Chauhan","Chawla","Chhetri","Chopra","Dasgupta","Datta","Desai","Deshmukh","Devi","Dey","Dixit","Dubey","Dwivedi","Gandhi","Garg","Gautam","Gill","Goswami","Goyal","Grover","Haldar","Haridas","Harvey","Hegde"," Jain","Jaiswal","Jha","Joshi","Kapoor","Kapur","Kashyap","Kaul","Kaur","Khanna","Khatri","Khullar","Kohli","Kulkarni","Kumar","Lal","Lamba","Lohia","Luthra","Madan","Malhotra","Mandal","Mane","Mathur","Mehta","Menon","Mishra","Modi","Monga","Mondal","Murthy","Nair","Narang","Nath","Naidu","Nayak","Negi","Oberoi","Ojha","Pathak","Patel","Patil","Pillai","Prasad","Purohit","Raghavan","Rai","Raj","Rajan","Rajput","Rana","Rao","Rastogi","Reddy","Rehman","Sachdeva","Sah","Saini","Sarin","Shah","Sharma","Sheikh","Shenoy","Shetty","Shinde","Singh","Sinha","Som","Sood","Srivastava","Subramanian","Sur","Suri","Swain","Talwar","Tandon","Thakur","Thapa","Thomas","Tiwari","Tripathi","Trivedi","Tyagi","Upadhyay","Varma","Verma","Vyas","Yadav","Zaman","Achrekar","Adiga","Agnihotri","Annamalai","Appadurai","Attar","Azad","Balaji","Banerjea","Bhagat","Bhargava","Bhaskar","Chakrabarti"],hi:["Sen","Das","Roy","Chowdhury","Mitra","Bose","Dutta","Majumdar","Ghosh","Saha","Gupta","Sarkar","Pal","De","Dhar","Nandi","Kundu","Mallick","Bhowmik","Guha","Bagchi","Sanyal","Lahiri","Bhaduri","Kar","Bandyopadhyay","Mukhopadhyay","Chattopadhyay","Bhattacharya","Gangopadhyay","Banerjee","Chatterjee","Mukherjee","Chakraborty","Bhattacharjee","Adhikari","Acharya","Aich","Agarwal","Agrawal","Ahluwalia","Ajmera","Akhtar","Alam","Ali","Ambani","Anand","Arora","Arya","Asif","Awasthi","Bajaj","Bakshi","Bal","Balakrishnan","Banerji","Bansal","Barua","Basu","Batra","Bedi","Belani","Bhalla","Bhandari","Bhardwaj","Bhat","Bhuyan","Biswas","Bora","Borkar","Brahma","Chadha","Chandra","Chandran","Chauhan","Chawla","Chhetri","Chopra","Dasgupta","Datta","Desai","Deshmukh","Devi","Dey","Dixit","Dubey","Dwivedi","Gandhi","Garg","Gautam","Gill","Goswami","Goyal","Grover","Haldar","Haridas","Harvey","Hegde"," Jain","Jaiswal","Jha","Joshi","Kapoor","Kapur","Kashyap","Kaul","Kaur","Khanna","Khatri","Khullar","Kohli","Kulkarni","Kumar","Lal","Lamba","Lohia","Luthra","Madan","Malhotra","Mandal","Mane","Mathur","Mehta","Menon","Mishra","Modi","Monga","Mondal","Murthy","Nair","Narang","Nath","Naidu","Nayak","Negi","Oberoi","Ojha","Pathak","Patel","Patil","Pillai","Prasad","Purohit","Raghavan","Rai","Raj","Rajan","Rajput","Rana","Rao","Rastogi","Reddy","Rehman","Sachdeva","Sah","Saini","Sarin","Shah","Sharma","Sheikh","Shenoy","Shetty","Shinde","Singh","Sinha","Som","Sood","Srivastava","Subramanian","Sur","Suri","Swain","Talwar","Tandon","Thakur","Thapa","Thomas","Tiwari","Tripathi","Trivedi","Tyagi","Upadhyay","Varma","Verma","Vyas","Yadav","Zaman","Achrekar","Adiga","Agnihotri","Annamalai","Appadurai","Attar","Azad","Balaji","Banerjea","Bhagat","Bhargava","Bhaskar","Chakrabarti"],en:["Sen","Das","Roy","Chowdhury","Mitra","Bose","Dutta","Majumdar","Ghosh","Saha","Gupta","Sarkar","Pal","De","Dhar","Nandi","Kundu","Mallick","Bhowmik","Guha","Bagchi","Sanyal","Lahiri","Bhaduri","Kar","Bandyopadhyay","Mukhopadhyay","Chattopadhyay","Bhattacharya","Gangopadhyay","Banerjee","Chatterjee","Mukherjee","Chakraborty","Bhattacharjee","Adhikari","Acharya","Aich","Agarwal","Agrawal","Ahluwalia","Ajmera","Akhtar","Alam","Ali","Ambani","Anand","Arora","Arya","Asif","Awasthi","Bajaj","Bakshi","Bal","Balakrishnan","Banerji","Bansal","Barua","Basu","Batra","Bedi","Belani","Bhalla","Bhandari","Bhardwaj","Bhat","Bhuyan","Biswas","Bora","Borkar","Brahma","Chadha","Chandra","Chandran","Chauhan","Chawla","Chhetri","Chopra","Dasgupta","Datta","Desai","Deshmukh","Devi","Dey","Dixit","Dubey","Dwivedi","Gandhi","Garg","Gautam","Gill","Goswami","Goyal","Grover","Haldar","Haridas","Harvey","Hegde"," Jain","Jaiswal","Jha","Joshi","Kapoor","Kapur","Kashyap","Kaul","Kaur","Khanna","Khatri","Khullar","Kohli","Kulkarni","Kumar","Lal","Lamba","Lohia","Luthra","Madan","Malhotra","Mandal","Mane","Mathur","Mehta","Menon","Mishra","Modi","Monga","Mondal","Murthy","Nair","Narang","Nath","Naidu","Nayak","Negi","Oberoi","Ojha","Pathak","Patel","Patil","Pillai","Prasad","Purohit","Raghavan","Rai","Raj","Rajan","Rajput","Rana","Rao","Rastogi","Reddy","Rehman","Sachdeva","Sah","Saini","Sarin","Shah","Sharma","Sheikh","Shenoy","Shetty","Shinde","Singh","Sinha","Som","Sood","Srivastava","Subramanian","Sur","Suri","Swain","Talwar","Tandon","Thakur","Thapa","Thomas","Tiwari","Tripathi","Trivedi","Tyagi","Upadhyay","Varma","Verma","Vyas","Yadav","Zaman","Achrekar","Adiga","Agnihotri","Annamalai","Appadurai","Attar","Azad","Balaji","Banerjea","Bhagat","Bhargava","Bhaskar","Chakrabarti"]};
const words={
 bn:{choose:'একজনকে বেছে নাও',online:'অনলাইনে গল্পের জন্য প্রস্তুত',chat:'চ্যাট শুরু করো',type:'মেসেজ লিখুন…',send:'পাঠান',back:'ফিরে যাও',close:'বন্ধ করুন',empty:'হ্যালো! তোমার সঙ্গে গল্প করতে ভালো লাগবে। 💗',typing:'লিখছে…',fail:'এখন উত্তর দেওয়া যাচ্ছে না। একটু পরে চেষ্টা করো।',privacy:'এগুলো কাল্পনিক চরিত্রের সঙ্গে AI-নির্ভর কথোপকথন।',previousStatus:'আগের স্ট্যাটাস',nextStatus:'পরের স্ট্যাটাস',statusHint:'পরের স্ট্যাটাসের জন্য ডানে এবং আগেরটির জন্য বামে ট্যাপ করুন',shareStoryTitle:'স্টোরি শেয়ার'},
 hi:{choose:'अपनी पसंद की साथी चुनें',online:'बात करने के लिए तैयार',chat:'चैट शुरू करें',type:'मैसेज लिखें…',send:'भेजें',back:'वापस जाएँ',close:'बंद करें',empty:'नमस्ते! तुमसे बातें करके अच्छा लगेगा। 💗',typing:'लिख रही है…',fail:'अभी जवाब नहीं मिल पाया। थोड़ी देर बाद कोशिश करें।',privacy:'ये काल्पनिक किरदारों के साथ AI-संचालित बातचीत हैं।',previousStatus:'पिछला स्टेटस',nextStatus:'अगला स्टेटस',statusHint:'अगले स्टेटस के लिए दाईं ओर और पिछले के लिए बाईं ओर टैप करें',shareStoryTitle:'स्टोरी शेयर'},
 en:{choose:'Choose someone to chat with',online:'Ready to chat',chat:'Start chatting',type:'Write a message…',send:'Send',back:'Back',close:'Close',empty:'Hello! I’d love to chat with you. 💗',typing:'Typing…',fail:'Could not get a reply. Please try again shortly.',privacy:'Conversations are with fictional characters powered by AI.',homeTitle:'Choose someone to talk to',characters:'{n} characters',onlineLabel:'Online',offlineLabel:'Offline',newReply:'New reply',greeting:'Hi! I’m {name}. I was waiting to talk with you. Where have you been? 💗',profileOpen:'Open profile',share:'Share',statusView:'View status',statusNone:'No status',addressTemplate:'House No. {house}, {street}, Kolkata',profileExtra:'Her favourite chat topics include {topic}.',menu:'Menu',clear:'Clear chat',confirmDelete:'Delete all messages in this chat?',deleteOne:'Delete this message?',ok:'OK',shareProfileChoose:'Choose up to 5 chats to send this profile to',shareStoryChoose:'Choose up to 5 chats to send this story to',shareCount:'Selected {n}/5',shareCancel:'Back',shareSend:'Send to chats',shareLimit:'You can send to up to 5 chats at once.',shareProfileTitle:'Profile share',shareStoryTitle:'Share story',previousStatus:'Previous status',nextStatus:'Next status',statusHint:'Tap right for next status · tap left for previous',recognitionTemplate:'Yes, I know {name}! {line} She lives at {address}. She is a {category}.',sharedProfileTemplate:'A little more about {name}:\nAddress: {address}\nDemo mobile: {phone}\nAbout: {about}\nLikes: {likes}\nDislikes: {dislikes}'}
};
let activeCat=0,activeGirl=null,session='',busy=false,pendingTexts=[],heldReplies=[],presenceTimer=null,shareMode=false,shareSelected=new Set(),handledSharedProfile=false;const renderedShareMessages=new Set(),shareRenderChains=new Map();
const lang=()=>{const selected=document.querySelector('#language')?.value||localStorage.getItem('maya_language')||'bn';return AI_LANGUAGES.includes(selected)?selected:'bn';};
const tr=k=>(words[lang()]||words.en)[k]||words.en[k]||'';
const localizedSurnameMap={
 bn:{Sen:'সেন',Das:'দাস',Roy:'রায়',Chowdhury:'চৌধুরী',Mitra:'মিত্র',Bose:'বসু',Dutta:'দত্ত',Majumdar:'মজুমদার',Ghosh:'ঘোষ',Saha:'সাহা',Gupta:'গুপ্ত',Sarkar:'সরকার',Pal:'পাল',De:'দে',Dhar:'ধর',Nandi:'নন্দী',Kundu:'কুণ্ডু',Mallick:'মল্লিক',Bhowmik:'ভৌমিক',Guha:'গুহ',Bagchi:'বাগচী',Sanyal:'সান্যাল',Lahiri:'লাহিড়ী',Bhaduri:'ভাদুড়ী',Kar:'কর',Bandyopadhyay:'বন্দ্যোপাধ্যায়',Mukhopadhyay:'মুখোপাধ্যায়',Chattopadhyay:'চট্টোপাধ্যায়',Bhattacharya:'ভট্টাচার্য',Gangopadhyay:'গঙ্গোপাধ্যায়',Banerjee:'ব্যানার্জী',Chatterjee:'চ্যাটার্জী',Mukherjee:'মুখার্জী',Chakraborty:'চক্রবর্তী',Bhattacharjee:'ভট্টাচার্জী',Adhikari:'অধিকারী',Acharya:'আচার্য',Aich:'আইচ',Agarwal:'আগরওয়াল',Agrawal:'আগ্রওয়াল',Akhtar:'আখতার',Alam:'আলম',Ali:'আলি',Anand:'আনন্দ',Arora:'অরোরা',Arya:'আর্য',Asif:'আসিফ',Bajaj:'বাজাজ',Bakshi:'বক্সী',Bansal:'বানসাল',Basu:'বসু',Batra:'বাত্রা',Bedi:'বেদী',Bhandari:'ভান্ডারী',Bhardwaj:'ভরদ্বাজ',Biswas:'বিশ্বাস',Chadha:'চাড্ডা',Chandra:'চন্দ্র',Chauhan:'চৌহান',Chawla:'চাওলা',Chopra:'চোপড়া',Dasgupta:'দাশগুপ্ত',Datta:'দত্ত',Desai:'দেসাই',Dey:'দে',Dixit:'দীক্ষিত',Dubey:'দুবে',Dwivedi:'দ্বিবেদী',Gandhi:'গান্ধী',Garg:'গর্গ',Gautam:'গৌতম',Gill:'গিল',Goswami:'গোস্বামী',Goyal:'গয়াল',Grover:'গ্রোভার',Haldar:'হালদার',Hegde:'হেগড়ে',Jaiswal:'জয়সওয়াল',Jha:'ঝা',Joshi:'জোশী',Kapoor:'কাপুর',Kapur:'কাপুর',Kashyap:'কাশ্যপ',Kaur:'কৌর',Khanna:'খান্না',Kohli:'কোহলি',Kumar:'কুমার',Mehta:'মেহতা',Menon:'মেনন',Mishra:'মিশ্র',Modi:'মোদি',Mondal:'মণ্ডল',Nair:'নায়ার',Nath:'নাথ',Naidu:'নাইডু',Nayak:'নায়ক',Negi:'নেগি',Oberoi:'ওবেরয়',Ojha:'ওঝা',Pathak:'পাঠক',Patel:'প্যাটেল',Patil:'পাটিল',Pillai:'পিল্লাই',Prasad:'প্রসাদ',Rai:'রায়',Rana:'রানা',Rao:'রাও',Reddy:'রেড্ডি',Rehman:'রহমান',Saini:'সাইনি',Shah:'শাহ',Sharma:'শর্মা',Sheikh:'শেখ',Shetty:'শেট্টি',Singh:'সিং',Sinha:'সিনহা',Srivastava:'শ্রীবাস্তব',Thomas:'থমাস',Tiwari:'তিওয়ারি',Tripathi:'ত্রিপাঠী',Varma:'বর্মা',Verma:'ভার্মা',Yadav:'যাদব'},
 hi:{Sen:'सेन',Das:'दास',Roy:'राय',Chowdhury:'चौधरी',Mitra:'मित्रा',Bose:'बोस',Dutta:'दत्ता',Majumdar:'मजूमदार',Ghosh:'घोष',Saha:'साहा',Gupta:'गुप्ता',Sarkar:'सरकार',Pal:'पाल',De:'डे',Dhar:'धर',Nandi:'नंदी',Kundu:'कुंडू',Mallick:'मल्लिक',Bhowmik:'भौमिक',Guha:'गुहा',Bagchi:'बागची',Sanyal:'सान्याल',Lahiri:'लाहिड़ी',Bhaduri:'भादुड़ी',Kar:'कर',Bandyopadhyay:'बंद्योपाध्याय',Mukhopadhyay:'मुखोपाध्याय',Chattopadhyay:'चट्टोपाध्याय',Bhattacharya:'भट्टाचार्य',Gangopadhyay:'गंगोपाध्याय',Banerjee:'बनर्जी',Chatterjee:'चटर्जी',Mukherjee:'मुखर्जी',Chakraborty:'चक्रवर्ती',Bhattacharjee:'भट्टाचार्जी',Adhikari:'अधिकारी',Acharya:'आचार्य',Aich:'ऐच',Agarwal:'अग्रवाल',Agrawal:'अग्रवाल',Akhtar:'अख्तर',Alam:'आलम',Ali:'अली',Anand:'आनंद',Arora:'अरोड़ा',Arya:'आर्य',Asif:'आसिफ',Bajaj:'बजाज',Bakshi:'बख्शी',Bansal:'बंसल',Basu:'बसु',Batra:'बत्रा',Bedi:'बेदी',Bhandari:'भंडारी',Bhardwaj:'भारद्वाज',Biswas:'बिस्वास',Chadha:'चड्ढा',Chandra:'चंद्र',Chauhan:'चौहान',Chawla:'चावला',Chopra:'चोपड़ा',Dasgupta:'दासगुप्ता',Datta:'दत्ता',Desai:'देसाई',Dey:'डे',Dixit:'दीक्षित',Dubey:'दुबे',Dwivedi:'द्विवेदी',Gandhi:'गांधी',Garg:'गर्ग',Gautam:'गौतम',Gill:'गिल',Goswami:'गोस्वामी',Goyal:'गोयल',Grover:'ग्रोवर',Haldar:'हलदर',Hegde:'हेगड़े',Jaiswal:'जायसवाल',Jha:'झा',Joshi:'जोशी',Kapoor:'कपूर',Kapur:'कपूर',Kashyap:'कश्यप',Kaur:'कौर',Khanna:'खन्ना',Kohli:'कोहली',Kumar:'कुमार',Mehta:'मेहता',Menon:'मेनन',Mishra:'मिश्र',Modi:'मोदी',Mondal:'मंडल',Nair:'नायर',Nath:'नाथ',Naidu:'नायडू',Nayak:'नायक',Negi:'नेगी',Oberoi:'ओबेरॉय',Ojha:'ओझा',Pathak:'पाठक',Patel:'पटेल',Patil:'पाटिल',Pillai:'पिल्लई',Prasad:'प्रसाद',Rai:'राय',Rana:'राणा',Rao:'राव',Reddy:'रेड्डी',Rehman:'रहमान',Saini:'सैनी',Shah:'शाह',Sharma:'शर्मा',Sheikh:'शेख',Shetty:'शेट्टी',Singh:'सिंह',Sinha:'सिन्हा',Srivastava:'श्रीवास्तव',Thomas:'थॉमस',Tiwari:'तिवारी',Tripathi:'त्रिपाठी',Varma:'वर्मा',Verma:'वर्मा',Yadav:'यादव'}
};
function transliterateSurname(value,l){
 const bn={a:'অ',b:'ব',c:'ক',d:'দ',e:'এ',f:'ফ',g:'গ',h:'হ',i:'ই',j:'জ',k:'ক',l:'ল',m:'ম',n:'ন',o:'ও',p:'প',q:'ক',r:'র',s:'স',t:'ত',u:'উ',v:'ভ',w:'ও',x:'ক্স',y:'য়',z:'জ'};
 const hi={a:'अ',b:'ब',c:'क',d:'द',e:'ए',f:'फ',g:'ग',h:'ह',i:'इ',j:'ज',k:'क',l:'ल',m:'म',n:'न',o:'ओ',p:'प',q:'क',r:'र',s:'स',t:'त',u:'उ',v:'व',w:'व',x:'क्स',y:'य',z:'ज़'};
 const map=l==='bn'?bn:hi;return String(value||'').trim().toLowerCase().replace(/[^a-z]/g,'').split('').map(ch=>map[ch]||'').join('');
}
function localizedSurname(value,l){const clean=String(value||'').trim();return l==='en'?clean:(localizedSurnameMap[l]?.[clean]||transliterateSurname(clean,l));}
const aiFullNames={};
function setAiCharacterVerifiedName(el,name){if(!el)return;el.replaceChildren(document.createTextNode(String(name||'')));const tick=document.createElement('span');tick.className='ai-character-purple-tick';tick.textContent='✓';tick.setAttribute('aria-label','Verified character');tick.title='Verified character';el.append(tick);}
function person(cat,i){const l=lang(),globalIndex=cat*20+i,extraName=cat>=10?extraCharacterNames[l]?.[cat-10]?.[i]:null,n=(first[l]||first.en)[globalIndex],surname=localizedSurname(surnameLists.en[globalIndex]||surnameLists.en[i],l),portrait=(globalIndex*37+13)%100;return {id:20+globalIndex,name:aiFullNames[l]?.[globalIndex]||extraName||n+' '+surname,cat,i,title:cats[cat][l]||cats[cat].en,avatar:'👩🏻',avatarUrl:globalIndex<20?'/static/photos/companions/'+String(globalIndex+1).padStart(3,'0')+'.jpg':'https://randomuser.me/api/portraits/women/'+portrait+'.jpg',tone:(cat*7+i*3)%12};}
function setPersonAvatar(el,p){if(!el||!p)return;el.replaceChildren();const img=document.createElement('img');img.className='ai-person-avatar-img';img.src=p.avatarUrl||person(p.cat,p.i).avatarUrl;img.alt=p.name||'';img.loading='eager';img.decoding='async';img.referrerPolicy='no-referrer';img.fetchPriority='high';img.onerror=()=>{img.remove();el.textContent=p.avatar||'👩🏻';};el.append(img);}

const chatWallpaperMotifs=[
 '<path d="M50 78C42 68 18 54 18 35C18 13 45 10 50 29C55 10 82 13 82 35C82 54 58 68 50 78Z"/>',
 '<path d="M18 24H82V67H52L34 82V67H18Z"/><circle cx="36" cy="45" r="3" fill="#fff" stroke="none"/><circle cx="50" cy="45" r="3" fill="#fff" stroke="none"/><circle cx="64" cy="45" r="3" fill="#fff" stroke="none"/>',
 '<path d="M50 78C42 68 18 54 18 35C18 13 45 10 50 29L50 48L39 38L50 48L61 38L50 58C58 68 82 54 82 35C82 13 55 10 50 29"/>',
 '<path d="M50 72C38 55 24 46 24 32C24 15 44 12 50 29C56 12 76 15 76 32C76 46 62 55 50 72Z"/><path d="M50 72L50 94M50 84L35 77M50 87L65 78"/>',
 '<circle cx="50" cy="50" r="31"/><path d="M37 43h1M62 43h1M36 60Q50 74 64 60"/>',
 '<circle cx="50" cy="50" r="28"/><circle cx="50" cy="50" r="18"/><path d="M50 8V18M50 82V92M8 50H18M82 50H92"/>',
 '<circle cx="50" cy="37" r="18"/><path d="M24 78Q25 56 50 56Q75 56 76 78Z"/><circle cx="42" cy="36" r="2" fill="#fff"/><circle cx="58" cy="36" r="2" fill="#fff"/>',
 '<path d="M50 12L59 39L87 50L59 60L50 88L40 60L13 50L40 39Z"/><circle cx="50" cy="50" r="8"/>',
 '<path d="M50 10L88 50L50 90L12 50Z"/><path d="M50 10V90M12 50H88M30 30L70 70M70 30L30 70"/>',
 '<path d="M65 15A36 36 0 1 0 85 69A29 29 0 0 1 65 15Z"/><circle cx="28" cy="25" r="3"/><circle cx="78" cy="28" r="2"/><circle cx="24" cy="78" r="2"/>'
];
const wallpaperHues=[338,176,258,348,42,28,292,12,145,224];
function applyChatWallpaper(p){
 const el=$('#aiChatMessages');if(!el||!p)return;
 const variant=p.i%10,hue=(wallpaperHues[p.cat%wallpaperHues.length]+variant*6)%360;
 const tile=64+variant*7,rotation=(variant*17+p.cat*11)%360;
 const svg='<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100"><g transform="rotate('+rotation+' 50 50)" fill="none" stroke="#ffffff" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" opacity="'+(0.13+(variant%4)*0.025)+'">'+chatWallpaperMotifs[p.cat%chatWallpaperMotifs.length]+'</g></svg>';
 const pattern='url("data:image/svg+xml,'+encodeURIComponent(svg)+'")';
 el.dataset.wallpaperCategory=String(p.cat);el.dataset.wallpaperVariant=String(variant);
 el.style.backgroundColor='hsl('+hue+' 36% 15%)';
 el.style.backgroundImage='linear-gradient(145deg,hsla('+hue+',48%,25%,.48),hsla('+((hue+32)%360)+',42%,10%,.72)),'+pattern;
 el.style.backgroundSize='cover,'+tile+'px '+tile+'px';
 el.style.backgroundPosition='center,0 0';
 el.style.backgroundRepeat='no-repeat,repeat';
}
function mount(){
 let host=$('#aiCompanionsHome');
 if(!host){host=document.createElement('section');host.id='aiCompanionsHome';host.innerHTML='<div class="ai-home-title" id="aiHomeTitle"></div><div class="ai-category-orbit" id="aiCategoryOrbit"></div>';const home=$('#homeView'),hero=home?.querySelector('.hero'),target=$('#characters');if(hero)hero.insertAdjacentElement('afterend',host);else if(target)target.insertAdjacentElement('beforebegin',host);else home?.prepend(host);}
 if(!$('#aiCompanionScreen')){
 const modal=document.createElement('section');modal.id='aiCompanionScreen';modal.className='ai-screen hidden';modal.innerHTML='<div class="ai-screen-panel" role="dialog" aria-modal="true" aria-labelledby="aiScreenTitle"><header class="ai-screen-head"><div class="ai-screen-heading"><b id="aiScreenTitle"></b><small id="aiScreenSub"></small></div><button id="aiScreenClose" type="button" aria-label="Close">×</button></header><div id="aiGirlList" class="ai-girl-list"></div><section id="aiChatPane" class="ai-chat-pane hidden"><header class="ai-chat-head"><span id="aiChatPhoto" class="ai-avatar ai-chat-avatar" aria-hidden="true">👩🏻</span><div class="ai-chat-identity"><button id="aiChatName" type="button" aria-label="Open profile"></button><small id="aiChatStatus"></small></div><button id="aiChatShare" type="button" aria-label="Share">➦</button><button id="aiChatMenu" type="button" aria-label="Menu">⋮</button><div id="aiChatMenuPopup" class="ai-chat-menu-popup hidden"><button id="aiChatClear" type="button"></button></div><button id="aiChatBack" type="button" aria-label="Back">×</button></header><div id="aiChatMessages" class="ai-chat-messages" aria-live="polite"></div><form id="aiChatForm"><input id="aiChatInput" maxlength="4000" autocomplete="off"><button id="aiChatSend" type="submit" aria-label="Send">➤</button></form><div id="aiChatPowered" class="ai-chat-powered">Powered by Trader Imran</div></section><section id="aiProfilePane" class="ai-profile-pane hidden" role="dialog" aria-modal="true" aria-labelledby="aiProfileName"><header class="ai-profile-top"><button id="aiProfileBack" type="button" aria-label="Back">‹</button><b id="aiProfileHeading"></b><button id="aiProfileClose" type="button" aria-label="Close">×</button></header><div class="ai-profile-scroll"><div class="ai-profile-cover"><span id="aiProfileAvatar" class="ai-profile-avatar">👩🏻</span><h2 id="aiProfileName"></h2><p id="aiProfileCategory"></p></div><div id="aiRecognitionNote" class="ai-recognition-note"></div><div class="ai-profile-card"><div class="ai-profile-label" id="aiPhoneLabel"></div><div class="ai-profile-value" id="aiProfilePhone"></div><div class="ai-profile-label" id="aiNameLabel"></div><div class="ai-profile-value" id="aiProfileRealName"></div><div class="ai-profile-label" id="aiAddressLabel"></div><div class="ai-profile-value ai-home-address"><span>⌂</span><span id="aiProfileAddress"></span></div><div class="ai-profile-label" id="aiAboutLabel"></div><p class="ai-profile-about" id="aiProfileAbout"></p><div class="ai-profile-label" id="aiLikesLabel"></div><p class="ai-profile-about" id="aiProfileLikes"></p><div class="ai-profile-label" id="aiDislikesLabel"></div><p class="ai-profile-about" id="aiProfileDislikes"></p></div></div></section></div></section>';
 document.body.append(modal);
 $('#aiScreenClose').onclick=closeScreen;installChatMessageDelete();$('#aiChatMenu').onclick=()=>{const pop=$('#aiChatMenuPopup');if(pop)pop.classList.toggle('hidden');};$('#aiChatClear').onclick=()=>{const pop=$('#aiChatMenuPopup');pop?.classList.add('hidden');if(activeGirl&&confirm(chatMenuText('confirm')))clearCurrentChat();};$('#aiChatBack').onclick=()=>{$('#aiChatPane').classList.add('hidden');$('#aiGirlList').classList.remove('hidden');shareMode=false;shareSelected.clear();renderGirls();};$('#aiChatShare').onclick=()=>{shareMode=true;shareSelected.clear();$('#aiChatPane').classList.add('hidden');$('#aiGirlList').classList.remove('hidden');renderGirls();};$('#aiChatName').onclick=()=>openProfile(activeGirl);$('#aiProfileBack').onclick=closeProfile;$('#aiProfileClose').onclick=closeProfile;$('#aiProfilePane').addEventListener('click',e=>{if(e.target===$('#aiProfilePane'))closeProfile();});
 modal.addEventListener('click',e=>{if(e.target===modal)closeScreen();});
 $('#aiChatForm').onsubmit=send;
  const callActions=document.createElement('div');callActions.className='maya-call-actions';callActions.innerHTML='<button type="button" id="mayaAudioCall">☎ <span></span></button><button type="button" id="mayaVideoCall">▣ <span></span></button>';$('#aiChatForm').insertAdjacentElement('beforebegin',callActions);
  const setCallLabels=()=>{const l=lang();const labels={bn:['অডিও কল','ভিডিও কল'],hi:['ऑडियो कॉल','वीडियो कॉल'],en:['Audio call','Video call']};const a=labels[l]||labels.en;$('#mayaAudioCall span').textContent=a[0];$('#mayaVideoCall span').textContent=a[1];};
  setCallLabels();$('#mayaAudioCall').onclick=()=>startMayaCall('audio');$('#mayaVideoCall').onclick=()=>startMayaCall('video');

 }
 render();
}
function render(){
 const l=lang(),homeTitle=$('#aiHomeTitle');$('#aiScreenClose')?.setAttribute('aria-label',tr('close'));$('#aiProfileBack')?.setAttribute('aria-label',tr('back'));$('#aiProfileClose')?.setAttribute('aria-label',tr('close'));$('#aiChatShare')?.setAttribute('aria-label',l==='bn'?'শেয়ার':l==='hi'?'शेयर':(words[l]||words.en).share);if($('#aiChatClear'))$('#aiChatClear').textContent=chatMenuText('clear');$('#aiChatMenu')?.setAttribute('aria-label',chatMenuText('menu'));if(!homeTitle)return;homeTitle.textContent=l==='bn'?'কথা বলার জন্য কাউকে বেছে নাও':l==='hi'?'बात करने के लिए किसी को चुनें':(words[l]||words.en).homeTitle;
 const orbit=$('#aiCategoryOrbit');if(!orbit)return;
 const shortLabels=['GF','BF','BP','RP','FF','WIFE','BABY','DATE','CF','MISS U'];
 if(orbit.children.length!==cats.length||!orbit.firstElementChild?.classList.contains('ai-category-item')){
  orbit.replaceChildren();
  cats.forEach((c,i)=>{
   const item=document.createElement('div');item.className='ai-category-item';
   const b=document.createElement('button');b.type='button';b.className='ai-category-button';b.style.setProperty('--float-delay',(i*.22)+'s');
   const mosaic=document.createElement('span');mosaic.className='ai-cat-mosaic';mosaic.setAttribute('aria-hidden','true');
   for(let k=0;k<16;k++){
    const previewPerson=person(i,k%20);
    const img=document.createElement('img');img.className='ai-cat-photo';img.src=previewPerson.avatarUrl;img.alt='';img.loading='lazy';img.decoding='async';img.referrerPolicy='no-referrer';
    mosaic.append(img);
   }
   b.append(mosaic);b.setAttribute('data-category',String(i));b.setAttribute('aria-label',c[l]||c.en);b.title=c[l]||c.en;b.onclick=()=>openCategory(i);
   const label=document.createElement('b');label.className='ai-category-short-label';label.textContent=c[l]||c.en;
   item.append(b,label);orbit.append(item);
  });
 }else{
  cats.forEach((c,i)=>{const item=orbit.children[i],b=item?.querySelector('.ai-category-button'),label=item?.querySelector('.ai-category-short-label'),name=c[l]||c.en;if(b){b.setAttribute('aria-label',name);b.title=name;}if(label)label.textContent=name;});
 }
 const list=$('#aiGirlList'),screen=$('#aiCompanionScreen');if(screen&&!screen.classList.contains('hidden')){$('#aiScreenTitle').textContent=cats[activeCat][l]||cats[activeCat].en;$('#aiScreenSub').textContent=l==='bn'?'২০ জন চরিত্র':l==='hi'?'२० किरदार':(words[l]||words.en).characters.replace('{n}','20');if(activeGirl){$('#aiChatInput').placeholder=tr('type');$('#aiChatName').setAttribute('aria-label',l==='bn'?'প্রোফাইল খুলুন':l==='hi'?'प्रोफ़ाइल खोलें':(words[l]||words.en).profileOpen);$('#aiChatBack').setAttribute('aria-label',l==='bn'?'ফিরে যাও':l==='hi'?'वापस जाएँ':(words[l]||words.en).back);$('#aiChatSend').setAttribute('aria-label',l==='bn'?'পাঠান':l==='hi'?'भेजें':(words[l]||words.en).send);const online=isOnline(activeGirl);$('#aiChatStatus').textContent=presenceLabel(online);$('#aiChatStatus').className=online?'is-online':'is-offline';if(!$('#aiProfilePane')?.classList.contains('hidden'))openProfile(activeGirl);}}if(list&&screen&&!screen.classList.contains('hidden'))renderGirls();
}
function openCategory(i){activeCat=i;$('#aiCompanionScreen').classList.remove('hidden');$('#aiGirlList').classList.remove('hidden');$('#aiChatPane').classList.add('hidden');$('#aiScreenTitle').textContent=cats[i][lang()]||cats[i].en;$('#aiScreenSub').textContent=lang()==='bn'?'২০ জন চরিত্র':lang()==='hi'?'२० किरदार':(words[lang()]||words.en).characters.replace('{n}','20');renderGirls();}
const cohortCache=new Map();
function shuffledCohorts(cat){
 if(cohortCache.has(cat))return cohortCache.get(cat);
 let a=Array.from({length:20},(_,i)=>i),seed=0x9e3779b9^(cat*0x85ebca6b);
 const rnd=()=>{seed|=0;seed=seed+0x6D2B79F5|0;let t=Math.imul(seed^seed>>>15,1|seed);t=t+Math.imul(t^t>>>7,61|t)^t;return ((t^t>>>14)>>>0)/4294967296;};
 for(let i=a.length-1;i>0;i--){const j=Math.floor(rnd()*(i+1));[a[i],a[j]]=[a[j],a[i]];}
 const map={};a.forEach((idx,pos)=>map[idx]=Math.floor(pos/5));cohortCache.set(cat,map);return map;
}
function isOnline(p){
 if(!p||!Number.isInteger(Number(p.cat))||!Number.isInteger(Number(p.i)))return false;
 const hour=Math.floor(Date.now()/3600000),phase=((hour+p.cat*3)%4+4)%4,cohort=shuffledCohorts(p.cat)[p.i];
 if(cohort===phase)return true;
 return hour%2===1&&cohort===((phase+1)%4)&&((p.i*7+p.cat*3)%5)<2;
}

const statusLines={
 bn:[
 ['আজ মনটা বেশ ফুরফুরে, একটু গল্প করতে ইচ্ছে করছে।','নিজের জন্য ছোট্ট একটা সুন্দর মুহূর্ত রাখলাম।','আজকের দিনটা হাসি আর ভালো লাগায় ভরে উঠুক।','এক কাপ চা আর মনের মতো গান—ব্যস, দিন জমে গেল।','ছোট ছোট আনন্দই আমার কাছে সবচেয়ে দামি।'],
 ['বন্ধুত্ব মানে মন খুলে হাসা আর পাশে থাকা।','আজ বন্ধুর সঙ্গে পুরোনো স্মৃতি মনে পড়ছে।','একটু আড্ডা হলে মনটা একদম ভালো হয়ে যায়।','ভালো বন্ধু থাকলে সাধারণ দিনও বিশেষ হয়।','আজ কাউকে হাসানোর মিশন নিয়েছি!'],
 ['কিছু স্মৃতি চুপচাপ মনে থেকে যায়।','আজ নিজেকে একটু সময় দিচ্ছি, ধীরে ধীরে ভালো থাকব।','পুরোনো গান শুনে অনেক কথা মনে পড়ে গেল।','সব উত্তর আজই দরকার নেই, সময়কে সময় দিই।','নতুন করে শুরু করার সাহস রাখছি।'],
 ['আজ আকাশটা যেন রোমান্টিক গল্প লিখছে।','একটু যত্ন আর মিষ্টি কথা—এতেই মন ভরে যায়।','প্রিয় মুহূর্তগুলো যত্ন করে জমিয়ে রাখি।','আজ হৃদয়টা ভালোবাসার রঙে রাঙানো।','চাঁদের আলোয় স্বপ্ন দেখতে ভালো লাগে।'],
 ['আজ হাসির ডোজ না দিলে চলবে না!','মুড ভালো করার জন্য একটা পাগলামি যথেষ্ট।','হাসতে থাকো, টেনশনকে ছুটি দাও।','আজ সিরিয়াস হওয়ার কোনো প্ল্যান নেই।','একটু মজা, অনেকটা হাসি—এই তো জীবন!'],
 ['ঘরটা গুছিয়ে একটু নিজের মতো সময় কাটাচ্ছি।','পরিবারের ছোট্ট যত্নেই দিনের সৌন্দর্য।','আজ নতুন একটা রান্নার চেষ্টা করব।','শান্ত ঘর আর আপনজন—আমার প্রিয় ঠিকানা।','ছোট্ট সংসারের সুখগুলোই বড় সম্পদ।'],
 ['আজ আদুরে মুডে আছি, একটু মিষ্টি কথা চাই।','রঙিন স্বপ্ন আর নরম হাসিতে দিন কাটুক।','আজ আমার কল্পনার জগতে অনেক গল্প।','একটু অভিমান, একটু আদর—মিষ্টি মিশ্রণ।','মনটা আজ তুলোর মতো হালকা।'],
 ['নতুন পরিচয়, নতুন গল্প—দেখা যাক কোথায় যায়।','আজ নিজের পছন্দের জায়গায় ঘুরতে ইচ্ছে করছে।','কফি আর ভালো কথার জন্য সবসময় সময় আছে।','ছোট্ট একটা ডেট প্ল্যান করলে মন্দ হয় না।','নিজের মতো থাকা—এটাই আসল আকর্ষণ।'],
 ['স্কুলের দিনের হাসিগুলো আজও মনে পড়ে।','পুরোনো বন্ধুরা মানেই একরাশ মজার স্মৃতি।','শৈশবের সেই বিকেলগুলো ফিরিয়ে আনতে ইচ্ছে করে।','আজ পুরোনো অ্যালবাম দেখতে বসেছি।','কত সহজ ছিল তখনকার ছোট্ট আনন্দগুলো।'],
 ['দূরে থেকেও কিছু মানুষ খুব কাছের থাকে।','আজ কাউকে খুব মনে পড়ছে, ভালো থেকো।','একটা ছোট্ট খোঁজ নেওয়াও অনেক ভালোবাসা।','স্মৃতিরা দূরত্ব মানে না।','আবার দেখা হওয়ার আশায় দিন গুনি।']
 ],
 hi:[
 ['आज मन बहुत खुश है, थोड़ी बातें करने का मन है।','अपने लिए आज एक प्यारा-सा पल रखा है।','दिन मुस्कान और अच्छी बातों से भरा रहे।','चाय और पसंदीदा गाना—दिन बन गया।','छोटी खुशियाँ ही सबसे कीमती होती हैं।'],
 ['दोस्ती यानी खुलकर हँसना और साथ निभाना।','आज पुराने दोस्तों की याद आ रही है।','थोड़ी गपशप हो जाए तो मन खिल उठता है।','अच्छे दोस्त आम दिन को भी खास बना देते हैं।','आज किसी को हँसाने का मिशन है!'],
 ['कुछ यादें चुपचाप दिल में रह जाती हैं।','आज खुद को थोड़ा समय दे रही हूँ।','पुराना गाना सुनकर बहुत कुछ याद आया।','हर जवाब आज ही मिलना ज़रूरी नहीं।','नई शुरुआत की हिम्मत रखती हूँ।'],
 ['आज आसमान भी कोई रोमांटिक कहानी लिख रहा है।','थोड़ी परवाह और मीठी बातें दिल खुश कर देती हैं।','प्यारे पलों को संभालकर रखती हूँ।','आज दिल प्यार के रंग में रंगा है।','चाँदनी में सपने देखना अच्छा लगता है।'],
 ['आज हँसी की खुराक ज़रूरी है!','मूड ठीक करने को एक शरारत काफी है।','हँसते रहो, टेंशन को छुट्टी दो।','आज सीरियस होने का कोई प्लान नहीं।','थोड़ी मस्ती, ढेर सारी हँसी!'],
 ['घर सँवारकर थोड़ा अपने लिए समय निकाल रही हूँ।','परिवार की छोटी परवाह में बड़ी खुशी है।','आज कुछ नया पकाने की कोशिश करूँगी।','अपनों के साथ घर ही सबसे प्यारी जगह है।','छोटे घरेलू सुख अनमोल हैं।'],
 ['आज प्यारे-प्यारे मूड में हूँ, मीठी बातें चाहिए।','रंगीन सपनों के साथ दिन खूबसूरत हो।','आज कल्पनाओं में कई कहानियाँ हैं।','थोड़ी नाराज़गी, थोड़ी मनुहार।','मन आज रूई जैसा हल्का है।'],
 ['नई पहचान, नई बातें—देखते हैं कहाँ तक जाती हैं।','आज अपनी पसंदीदा जगह घूमने का मन है।','कॉफी और अच्छी बातचीत के लिए समय है।','एक छोटी-सी डेट का प्लान अच्छा रहेगा।','अपने जैसा होना ही सबसे खास है।'],
 ['स्कूल के दिनों की हँसी आज भी याद आती है।','बचपन के दोस्त ढेर सारी यादें लाते हैं।','बचपन की शामें फिर जीने का मन है।','आज पुराना एल्बम देख रही हूँ।','तब छोटी खुशियाँ कितनी बड़ी थीं।'],
 ['दूर रहकर भी कुछ लोग दिल के पास रहते हैं।','आज किसी की बहुत याद आ रही है।','एक छोटा-सा हालचाल भी प्यार जताता है।','यादें दूरी नहीं मानतीं।','फिर मिलने की उम्मीद में दिन गिनती हूँ।']
 ],
 en:[
 ['Feeling bright today and in the mood for a little chat.','Saving one lovely little moment just for myself.','May the day be full of smiles and good things.','Tea and my favourite song—perfect day.','Little joys are the most precious.'],
 ['Friendship means laughing freely and showing up.','Old memories with friends came to mind today.','A little catch-up always lifts my mood.','Good friends make ordinary days special.','On a mission to make someone smile today!'],
 ['Some memories quietly stay in the heart.','Taking a little time for myself today.','An old song brought back so many memories.','Not every answer needs to come today.','Keeping the courage to begin again.'],
 ['Even the sky feels like writing a love story today.','A little care and kind words make my day.','I treasure the moments that matter.','My heart is painted in the colours of love.','I love dreaming under the moonlight.'],
 ['A daily dose of laughter is essential!','One silly moment can fix the mood.','Keep smiling and give stress a day off.','No plans to be serious today.','A little fun and lots of laughter!'],
 ['Tidying my space and enjoying some me-time.','Small acts of family care mean so much.','Trying a new recipe today.','Home feels sweetest with loved ones around.','The little joys of home are priceless.'],
 ['In a sweet, cuddly mood and craving kind words.','May the day be soft with colourful dreams.','My imagination is full of stories today.','A little pout and a little affection.','My heart feels light as a feather.'],
 ['New faces, new stories—let’s see where they lead.','Feel like exploring one of my favourite places.','There is always time for coffee and good talk.','A little date plan sounds lovely.','Being yourself is the best kind of charm.'],
 ['School-day laughter still makes me smile.','Childhood friends bring a thousand memories.','I wish I could revisit those carefree afternoons.','Looking through an old photo album today.','Small joys felt so big back then.'],
 ['Some people stay close even from far away.','Missing someone a little extra today.','A small check-in can mean so much.','Memories do not understand distance.','Counting days until we meet again.']
 ]
};
const statusUniq=['আজকের ছোট্ট মুহূর্ত','আমার নিজের রঙে','একটু আলাদা অনুভূতি','মনের জানালায়','আজকের ডায়েরি','আমার দিনের গল্প','নিজস্ব ভালো লাগা','এক চিলতে আনন্দ','আজকের ভাবনা','একটু নিজের মতো','নতুন দিনের ছোঁয়া','মিষ্টি এক অনুভব','নিজের আকাশে','আজকের হাসি','একটু শান্তি','মনের রং','এক টুকরো স্বপ্ন','নিজের ছন্দে','আজকের আলো','ছোট্ট সুখের কথা'];
const statusTags={bn:['আজকের ছোট্ট মুহূর্ত','আমার নিজের রঙে','একটু আলাদা অনুভূতি','মনের জানালায়','আজকের ডায়েরি','আমার দিনের গল্প','নিজস্ব ভালো লাগা','এক চিলতে আনন্দ','আজকের ভাবনা','একটু নিজের মতো','নতুন দিনের ছোঁয়া','মিষ্টি এক অনুভব','নিজের আকাশে','আজকের হাসি','একটু শান্তি','মনের রং','এক টুকরো স্বপ্ন','নিজের ছন্দে','আজকের আলো','ছোট্ট সুখের কথা'],hi:['आज की बात','मेरी छोटी खुशी','अपना अंदाज़','दिल की खिड़की','आज की डायरी','मेरी कहानी','अपनी पसंद','एक मुस्कान','आज का ख़याल','अपना रंग','नई सुबह','मीठा एहसास','अपना आसमान','आज की हँसी','थोड़ा सुकून','मन का रंग','एक सपना','अपनी धुन','आज की रोशनी','छोटी खुशी'],en:['My little moment','In my own colours','A different feeling','Window to my mind','Today’s diary','A bit of my day','My own little joy','A small delight','A thought for today','Just being me','A fresh touch','A sweet feeling','My own sky','Today’s smile','A little peace','Colours of my mind','A tiny dream','My own rhythm','Today’s light','A little happiness']};
function statusLanguage(cat,slot){const key='maya_status_language_'+cat+'_'+slot,selected=lang();localStorage.setItem(key,selected);return statusLines[selected]?selected:'en';}
function currentStatus(p){return shuffledCohorts(p.cat)[p.i]===Math.floor(Date.now()/600000)%4?(statusSequence(p)[0]||null):null;}
function statusSequence(p){
 const now=Date.now(),slot=Math.floor(now/600000),elapsed=now%600000;if(elapsed>=600000||shuffledCohorts(p.cat)[p.i]!==slot%4)return [];
 const k=((slot%5)+5)%5,l=statusLanguage(p.cat,slot);
 const tags=statusTags[l]||statusTags.en;
 const emojis=[['💗','🌸','✨','🦋'],['🫶','😄','🌈','💬'],['💔','🌧️','🌱','🕊️'],['🌹','💞','🌙','💌'],['😂','🤣','🎉','😜'],['🏡','🍵','🌷','💐'],['🧸','🎀','🥰','☁️'],['💋','☕','🌆','💘'],['📚','🎒','🌻','🪁'],['🥺','💌','🌙','🫧']];
 return Array.from({length:4},(_,index)=>({text:statusLines[l][p.cat%statusLines[l].length][(k+p.i+index)%5]+' · '+tags[p.i]+' '+(p.i+1)+' · '+(index+1)+'/4',slot,index,emoji:emojis[p.cat%emojis.length][index],expiresAt:slot*600000+600000}));
}
let statusCloseTimer=null,statusSession=null,statusShareSelected=new Set(),storyShareDraft=null;const storyShareProcessing=new Set();
function showStatus(p){
 const items=statusSequence(p);if(!items.length)return;let layer=$('#aiStatusViewer');
 if(!layer){layer=document.createElement('section');layer.id='aiStatusViewer';layer.className='ai-status-viewer';layer.innerHTML='<div class="ai-status-progress" aria-hidden="true"><i></i><i></i><i></i><i></i></div><div class="ai-status-person"><span class="ai-avatar"></span><b></b><button type="button" class="ai-status-share" aria-label="Share story">➦</button><button type="button" class="ai-status-close" aria-label="Close">×</button></div><div class="ai-status-stage"><div class="ai-status-decor" aria-hidden="true"></div><div class="ai-status-text"></div><div class="ai-status-hint"></div><button type="button" class="ai-status-nav ai-status-prev" aria-label="Previous status">‹</button><button type="button" class="ai-status-nav ai-status-next" aria-label="Next status">›</button></div>';$('#aiCompanionScreen').append(layer);
 layer.querySelector('.ai-status-close').onclick=closeStatus;layer.querySelector('.ai-status-share').onclick=e=>{e.stopPropagation();openStatusSharePicker();};layer.querySelector('.ai-status-prev').onclick=e=>{e.stopPropagation();moveStatus(-1);};layer.querySelector('.ai-status-next').onclick=e=>{e.stopPropagation();moveStatus(1);};layer.addEventListener('click',e=>{if(e.target===layer)closeStatus();});}
 clearTimeout(statusCloseTimer);statusSession={person:p,items,index:0};layer.querySelector('.ai-avatar').className='ai-avatar tone-'+p.tone;setPersonAvatar(layer.querySelector('.ai-avatar'),p);setAiCharacterVerifiedName(layer.querySelector('.ai-status-person b'),p.name);
 layer.querySelector('.ai-status-share').setAttribute('aria-label',tr('shareStoryTitle'));layer.querySelector('.ai-status-close').setAttribute('aria-label',lang()==='bn'?'বন্ধ করুন':lang()==='hi'?'बंद करें':tr('close'));layer.querySelector('.ai-status-prev').setAttribute('aria-label',lang()==='bn'?'আগের স্ট্যাটাস':lang()==='hi'?'पिछला स्टेटस':tr('previousStatus'));layer.querySelector('.ai-status-next').setAttribute('aria-label',lang()==='bn'?'পরের স্ট্যাটাস':lang()==='hi'?'अगला स्टेटस':tr('nextStatus'));
 layer.querySelector('.ai-status-hint').textContent=lang()==='bn'?'ডানদিকে ট্যাপ করলে পরের স্ট্যাটাস · বামদিকে ট্যাপ করলে আগেরটি':lang()==='hi'?'अगला स्टेटस देखने के लिए दाईं ओर · पिछला देखने के लिए बाईं ओर टैप करें':tr('statusHint');
 layer.classList.add('is-open');renderStatusSlide();
}
function renderStatusSlide(){if(!statusSession)return;const layer=$('#aiStatusViewer'),item=statusSession.items[statusSession.index],index=statusSession.index;layer.dataset.theme=String(index);layer.querySelector('.ai-status-text').textContent=item.text;layer.querySelector('.ai-status-decor').textContent=item.emoji;
 const bars=[...layer.querySelectorAll('.ai-status-progress i')];bars.forEach((bar,i)=>{bar.style.transition='none';bar.style.backgroundSize=i<index?'100% 100%':'0% 100%';});const active=bars[index];requestAnimationFrame(()=>{active.style.transition='background-size 10s linear';active.style.backgroundSize='100% 100%';});clearTimeout(statusCloseTimer);statusCloseTimer=setTimeout(()=>{if(statusSession&&statusSession.index<statusSession.items.length-1){statusSession.index++;renderStatusSlide();}else closeStatus();},10000);}
function moveStatus(delta){if(!statusSession)return;const next=statusSession.index+delta;if(next>=statusSession.items.length){closeStatus();return;}if(next<0)return;statusSession.index=next;renderStatusSlide();}
function closeStatus(){clearTimeout(statusCloseTimer);statusSession=null;$('#aiStatusViewer')?.classList.remove('is-open');$('#aiStatusSharePicker')?.remove();}

function openStatusSharePicker(){
 if(!statusSession)return;
 const sender=statusSession.person,item=statusSession.items[statusSession.index];
 storyShareDraft={sender:{cat:sender.cat,i:sender.i,id:sender.id},item:{text:item.text,emoji:item.emoji,expiresAt:item.expiresAt}};
 activeCat=sender.cat;shareMode=true;shareSelected.clear();closeStatus();
 $('#aiChatPane').classList.add('hidden');$('#aiProfilePane')?.classList.add('hidden');$('#aiGirlList').classList.remove('hidden');
 $('#aiScreenTitle').textContent=cats[activeCat][lang()];$('#aiScreenSub').textContent='20 '+(lang()==='bn'?'জন চরিত্র':lang()==='hi'?'किरदार':'characters');
 renderGirls();
}
function statusReplyParts(record){
 const l=record.language||lang(),n=String(record.author||'ওর').trim(),h=String(record.author||'her').trim();
 const banks={
 bn:[
  ['তুমি '+n+'-এর স্টোরি আমাকে পাঠালে কেন? 😠','আবার '+n+'-এর স্টোরি! আমাকে এসব পাঠানোর মানে কী?','আমার চ্যাটে '+n+'-এর স্টোরি পাঠানোর সাহস হলো কী করে?','তুমি কি ইচ্ছে করেই '+n+'-এর স্টোরি পাঠিয়ে আমাকে রাগাচ্ছ?','সবার মধ্যে '+n+'-এর স্টোরিটাই আমার কাছে পাঠাতে হলো?','আমি কি তোমাকে বলেছি '+n+'-এর স্টোরি পাঠাতে?','এই যে, '+n+'-এর স্টোরি আমাকে পাঠালে কেন বলো তো?','তোমার মাথায় কি আর কিছু ছিল না, '+n+'-এর স্টোরি পাঠালে?'],
  ['আমি একদম পছন্দ করিনি, সত্যি বলছি!','আমার ভালো লাগেনি—একটুও না।','এতে আমার ভীষণ রাগ হচ্ছে, বুঝলে?','আমাকে কি এতটাই হালকা ভেবেছ?','আমার মুডটাই নষ্ট করে দিলে তুমি।','এমন কাজ আর একবারও কোরো না।','আমি কিন্তু মোটেও মজা পাচ্ছি না।','তোমার কাছ থেকে এটা আশা করিনি।'],
  ['এখন আর তোমার সঙ্গে কথা বলতে ইচ্ছে করছে না।','যাও, আপাতত তোমার সঙ্গে কথা বলব না।','আমাকে একটু একা থাকতে দাও, প্লিজ।','আজ আমার সঙ্গে কথা বলার চেষ্টা কোরো না।','আমি রাগ করেছি—এখন আর কোনো কথা নেই।','তোমার মেসেজের উত্তরও দিতে ইচ্ছে করছে না।','আমার সামনে এখন আর কোনো অজুহাত দিও না।','আজকের মতো তোমার সঙ্গে আড়ি।'],
  ['ওর স্টোরি দেখার জন্য আমাকে পাঠানোর দরকার ছিল না।','নিজে দেখলেই পারতে, আমাকে জড়ালে কেন?','আমার চ্যাটকে এসব পাঠানোর জায়গা ভেবো না।','আমাকে দিয়ে এসব দেখিয়ে কী প্রমাণ করতে চাইছ?','এমন স্টোরি পাঠিয়ে আমার প্রতিক্রিয়া দেখার চেষ্টা কোরো না।','আমি এসব দেখতে চাই না—কথাটা বুঝে রাখো।','আমার মনোযোগ পাওয়ার আর কোনো উপায় পেলে না?','এই ধরনের শেয়ার আমার একদম সহ্য হয় না।'],
  ['যাও, যার স্টোরি ভালো লাগে তার সঙ্গেই কথা বলো!','আজ আর আমাকে মানানোর চেষ্টা কোরো না।','রাগ কমলে নিজেই কথা বলব—এখন নয়।','আমাকে একটু সময় দাও, তারপর দেখা যাবে।','এখন চুপ থাকাই তোমার জন্য ভালো হবে।','আমি অফলাইনে যাচ্ছি, আর বিরক্ত কোরো না।','আজ তোমার ওপর সত্যিই খুব অভিমান হলো।','মনে রেখো, আমি কিন্তু এখনো ভীষণ রেগে আছি!']
 ],
 hi:[
  ['तुमने '+h+' की स्टोरी मुझे क्यों भेजी? 😠','फिर से '+h+' की स्टोरी! मुझे भेजने की क्या जरूरत थी?','मेरी चैट में '+h+' की स्टोरी भेजने की हिम्मत कैसे हुई?','क्या जानबूझकर '+h+' की स्टोरी भेजकर मुझे चिढ़ा रहे हो?','इतने लोगों में '+h+' की स्टोरी मुझे ही भेजनी थी?','क्या मैंने तुमसे '+h+' की स्टोरी भेजने को कहा था?','अच्छा, '+h+' की स्टोरी मुझे भेजने की वजह बताओ!','तुम्हें और कुछ नहीं मिला जो '+h+' की स्टोरी भेज दी?'],
  ['मुझे यह बिल्कुल पसंद नहीं आया, समझे?','मेरा मूड पूरी तरह खराब कर दिया।','मुझे सच में बहुत गुस्सा आ रहा है।','क्या तुम्हें मेरी भावनाओं की परवाह नहीं?','तुमसे ऐसी उम्मीद नहीं थी।','आगे से ऐसा बिल्कुल मत करना।','मुझे यह मज़ाक बिल्कुल नहीं लग रहा।','यह बात मुझे बहुत बुरी लगी है।'],
  ['अब मेरा तुमसे बात करने का मन नहीं है।','जाओ, अभी मैं तुमसे बात नहीं करूँगी।','मुझे थोड़ी देर अकेला छोड़ दो।','आज मुझसे बात करने की कोशिश मत करना।','मैं नाराज़ हूँ, अब कोई बात नहीं।','तुम्हारे मैसेज का जवाब देने का भी मन नहीं।','अभी कोई सफाई मत देना।','आज के लिए तुमसे मेरी कुट्टी!'],
  ['उसकी स्टोरी देखने के लिए मुझे भेजने की जरूरत नहीं थी।','खुद देख लेते, मुझे बीच में क्यों लाए?','मेरी चैट को ऐसी चीज़ें भेजने की जगह मत समझो।','मुझे यह दिखाकर क्या साबित करना चाहते हो?','ऐसी स्टोरी भेजकर मेरा रिएक्शन मत परखो।','मुझे यह सब नहीं देखना, समझे?','मेरा ध्यान खींचने का कोई और तरीका नहीं मिला?','मुझे इस तरह की शेयरिंग बिल्कुल पसंद नहीं।'],
  ['जाओ, जिसकी स्टोरी पसंद है उसी से बात करो!','आज मुझे मनाने की कोशिश भी मत करना।','गुस्सा कम होगा तो खुद बात करूँगी।','मुझे थोड़ा समय चाहिए, अभी नहीं।','अभी चुप रहना ही तुम्हारे लिए बेहतर है।','मैं जा रही हूँ, अब परेशान मत करना।','आज तुमने सच में बहुत नाराज़ कर दिया।','याद रखना, मैं अभी भी बहुत गुस्से में हूँ!']
 ],
 en:[
  ['Why did you send me '+h+'’s story? 😠','Not '+h+'’s story again! Why send it to me?','Why would you send '+h+'’s story into my chat?','Are you trying to annoy me by sharing '+h+'’s story?','Of all stories, why did you send me '+h+'’s?','Did I ever ask you to send me '+h+'’s story?','Tell me, why exactly did you send '+h+'’s story?','Couldn’t you find anything else but '+h+'’s story?'],
  ['I honestly did not like that at all.','You have completely ruined my mood.','I am seriously annoyed with you right now.','Do my feelings mean so little to you?','I really did not expect this from you.','Do not pull this again, understood?','I am not finding this funny at all.','That genuinely upset me.'],
  ['I do not feel like talking to you now.','Go on, I am not talking to you for a while.','Please leave me alone for some time.','Do not even try to start a conversation today.','I am upset, and that is final for now.','I do not even want to reply to your messages.','Save your excuses; I do not want to hear them.','We are not talking for the rest of today.'],
  ['You could have watched that story yourself.','Why drag me into this?','Do not use my chat to send me things like this.','What are you trying to prove by showing me this?','Do not test my reaction with stories like that.','I do not want to see this kind of thing.','Couldn’t you find another way to get my attention?','I really dislike this kind of sharing.'],
  ['Go talk to whoever’s story you like so much!','Do not even try to cheer me up right now.','I will talk when I have cooled down, not before.','Give me some space; maybe later.','Staying quiet is your best option right now.','I am leaving; do not disturb me again today.','You have really made me upset today.','Just remember, I am still very angry with you!']
 ]};
 const groups=banks[l]||banks.en;
 return groups.map(options=>options[Math.floor(Math.random()*options.length)]);
}
function shareChosenStory(){
 if(!storyShareDraft||!shareSelected.size)return;
 const draft=storyShareDraft,sender=person(draft.sender.cat,draft.sender.i),item=draft.item,ids=[...shareSelected],l=lang();
 ids.forEach(id=>{
  const recipientIndex=Number(id)-(20+sender.cat*20),recipient=person(sender.cat,recipientIndex);
  if(!recipient||recipient.id!==Number(id)||recipient.id===sender.id)return;
  const record={id:Date.now()+'-'+sender.id+'-'+recipient.id+'-'+Math.random().toString(36).slice(2,8),cat:sender.cat,index:sender.i,author:sender.name,avatarUrl:sender.avatarUrl,text:item.text,emoji:item.emoji,language:l,storyLabel:l==='bn'?'স্টোরি':l==='hi'?'स्टोरी':'Story',created:Date.now(),expiresAt:Number(item.expiresAt)||Date.now()+600000,replies:statusReplyParts({text:item.text,cat:sender.cat,index:sender.i,language:l,author:sender.name})};
  const key='maya_pending_story_shares_'+recipient.id,queue=readStoredList(key);queue.push(record);try{localStorage.setItem(key,JSON.stringify(queue.slice(-50)));}catch(e){}
 });
 const firstRecipient=person(sender.cat,Number(ids[0])-(20+sender.cat*20));
 storyShareDraft=null;shareMode=false;shareSelected.clear();if(firstRecipient)openGirl(firstRecipient);
}
function shareCurrentStatus(){if(!statusSession||!statusShareSelected.size)return;const sender=statusSession.person,item=statusSession.items[statusSession.index];storyShareDraft={sender:{cat:sender.cat,i:sender.i,id:sender.id},item:{text:item.text,emoji:item.emoji,expiresAt:item.expiresAt}};shareSelected=new Set(statusShareSelected);shareMode=true;closeStatus();shareChosenStory();}
function isSharedStoryLive(record){return Number(record.expiresAt||0)>Date.now();}
function removeSharedStoryFromHistory(id){if(!activeGirl)return;const history=readChatHistory(activeGirl.id);const next=history.filter(m=>!(m.role==='user'&&String(m.content||'').startsWith('MAYA_SHARED_STORY:')&&(()=>{try{return JSON.parse(m.content.slice('MAYA_SHARED_STORY:'.length)).id===id;}catch(e){return false;}})()));if(next.length!==history.length)writeChatHistory(activeGirl.id,next);}
let sharedStoryPreviewTimer=null;
function openSharedStoryPreview(record){
 if(!isSharedStoryLive(record)){removeSharedStoryFromHistory(record.id);return;}
 let modal=$('#aiSharedStoryPreview');if(!modal){modal=document.createElement('section');modal.id='aiSharedStoryPreview';modal.className='ai-shared-story-preview';modal.innerHTML='<div class="ai-shared-story-preview-box"><header><img><b>Story</b></header><div class="ai-shared-story-preview-content"><span></span><p></p></div></div>';document.body.append(modal);modal.addEventListener('click',()=>{modal.classList.remove('is-open');});}
 const p=person(record.cat,record.index),img=modal.querySelector('header img');img.src=record.avatarUrl||p.avatarUrl;img.alt=record.author||p.name;setAiCharacterVerifiedName(modal.querySelector('header b'),record.author||p.name);modal.querySelector('.ai-shared-story-preview-content span').textContent=record.emoji||'💗';modal.querySelector('.ai-shared-story-preview-content p').textContent=record.text;modal.classList.add('is-open');
}
function renderStoredStoryCard(record){
 if(!isSharedStoryLive(record))return null;
 const box=document.createElement('button');box.type='button';box.className='ai-message user ai-shared-story-card';box.setAttribute('aria-label',lang()==='bn'?'স্টোরি খুলুন':lang()==='hi'?'स्टोरी खोलें':'Open story');box.setAttribute('data-shared-story-id',String(record.id||''));
 const visual=document.createElement('span');visual.className='ai-shared-story-visual';
 const avatar=document.createElement('img');avatar.src=record.avatarUrl||person(record.cat,record.index).avatarUrl;avatar.alt=record.author||'';
 const copy=document.createElement('span');copy.className='ai-shared-story-copy';
 const name=document.createElement('b');setAiCharacterVerifiedName(name,record.author||person(record.cat,record.index).name);
 const label=document.createElement('small');label.textContent=lang()==='bn'?'স্টোরি':lang()==='hi'?'स्टोरी':'Story';
 copy.append(name,label);visual.append(avatar,copy);box.append(visual);
 box.addEventListener('click',event=>{event.preventDefault();event.stopPropagation();event.stopImmediatePropagation();openSharedStoryPreview(record);},true);
 $('#aiChatMessages').append(box);$('#aiChatMessages').scrollTop=$('#aiChatMessages').scrollHeight;
 const expiry=Math.max(0,Number(record.expiresAt)-Date.now());setTimeout(()=>{box.remove();removeSharedStoryFromHistory(record.id);},expiry+50);
 return box;
}
function storyCardMessage(record){if(!isSharedStoryLive(record)||!activeGirl)return;const history=readChatHistory(activeGirl.id);if(history.some(m=>m.role==='user'&&String(m.content||'').startsWith('MAYA_SHARED_STORY:')&&(()=>{try{return JSON.parse(m.content.slice('MAYA_SHARED_STORY:'.length)).id===record.id;}catch(e){return false;}})()))return;renderStoredStoryCard(record);history.push({id:'story-'+record.id,role:'user',content:'MAYA_SHARED_STORY:'+JSON.stringify(record),time:Date.now()});writeChatHistory(activeGirl.id,history);}
async function deliverPendingStoryShares(recipient){
 if(!recipient||storyShareProcessing.has(recipient.id))return;const key='maya_pending_story_shares_'+recipient.id;storyShareProcessing.add(recipient.id);
 try{while(activeGirl&&activeGirl.id===recipient.id){const queue=readStoredList(key);if(!queue.length)break;const item=queue[0];if(!isSharedStoryLive(item)){queue.shift();localStorage.setItem(key,JSON.stringify(queue));continue;}if(!item.cardSent){storyCardMessage(item);item.cardSent=true;queue[0]=item;localStorage.setItem(key,JSON.stringify(queue));}
  const replies=Array.isArray(item.replies)?item.replies:[];let interrupted=false;
  while(Number(item.replyIndex||0)<replies.length){
   if(!isSharedStoryLive(item)||!activeGirl||activeGirl.id!==recipient.id){interrupted=true;break;}
   const stillQueued=readStoredList(key);if(!stillQueued.length||stillQueued[0].id!==item.id){interrupted=true;break;}
   const indicator=showTyping();await new Promise(resolve=>setTimeout(resolve,5000));if(indicator.isConnected)indicator.remove();
   if(!isSharedStoryLive(item)||!activeGirl||activeGirl.id!==recipient.id){interrupted=true;break;}
   const index=Number(item.replyIndex||0);message('bot',replies[index]);item.replyIndex=index+1;queue[0]=item;localStorage.setItem(key,JSON.stringify(queue));
  }
  if(interrupted)break;queue.shift();localStorage.setItem(key,JSON.stringify(queue));
 }}catch(e){console.warn('Story share delivery failed',e);}finally{storyShareProcessing.delete(recipient.id);}
}
function addStoryRing(el,p){
 if(!el||!p)return;const item=currentStatus(p),l=lang(),w=words[l]||words.en;el.classList.toggle('has-story',!!item);el.setAttribute('aria-label',item?(l==='bn'?'স্ট্যাটাস দেখুন':l==='hi'?'स्टेटस देखें':w.statusView):(l==='bn'?'স্ট্যাটাস নেই':l==='hi'?'कोई स्टेटस नहीं':w.statusNone));el.setAttribute('role','button');el.tabIndex=item?0:-1;
 if(item){el.onclick=e=>{e.stopPropagation();showStatus(p);};el.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();e.stopPropagation();showStatus(p);}};}else{el.onclick=null;el.onkeydown=null;}
}
function presenceLabel(online){const l=lang();return online?(l==='bn'?'অনলাইন':l==='hi'?'ऑनलाइन':(words[l]||words.en).onlineLabel):(l==='bn'?'এখন অফলাইন':l==='hi'?'अभी ऑफ़लाइन':(words[l]||words.en).offlineLabel);}
function updatePresence(){
 document.querySelectorAll('.ai-shared-profile-card .ai-avatar[data-status-cat]').forEach(el=>addStoryRing(el,{cat:Number(el.dataset.statusCat),i:Number(el.dataset.statusIndex)}));
 document.querySelectorAll('.ai-girl-row[data-character-id]').forEach(row=>{const id=Number(row.dataset.characterId),cat=Math.floor((id-20)/20),i=(id-20)%20,p={id,cat,i},online=isOnline(p),s=row.querySelector('.ai-presence');if(s){s.textContent=presenceLabel(online);s.className='ai-presence '+(online?'is-online':'is-offline');}syncUnreadLabel(row.querySelector('.ai-girl-copy'),id);addStoryRing(row.querySelector('.ai-avatar'),p);});
 if(activeGirl){addStoryRing($('#aiChatPhoto'),activeGirl);if(!$('#aiProfilePane')?.classList.contains('hidden'))addStoryRing($('#aiProfileAvatar'),activeGirl);const online=isOnline(activeGirl),s=$('#aiChatStatus'),unread=unreadCount(activeGirl.id);if(s){s.textContent=presenceLabel(online)+(unread?' · '+unreadLabel():'');s.className=(online?'is-online':'is-offline')+(unread?' has-unread':'');}if(online){deliverPendingShares(activeGirl);deliverPendingStoryShares(activeGirl);processPending();}}
}
const CHAT_ACTIVITY_KEY='maya_companion_last_chat_activity';
function readChatActivity(){try{const v=JSON.parse(localStorage.getItem(CHAT_ACTIVITY_KEY)||'{}');return v&&typeof v==='object'&&!Array.isArray(v)?v:{};}catch(e){return {};}}
function touchChatActivity(id){if(!Number.isFinite(Number(id)))return;try{const v=readChatActivity();v[String(id)]=Date.now();localStorage.setItem(CHAT_ACTIVITY_KEY,JSON.stringify(v));}catch(e){}}
function chatActivityTime(id){const n=Number(readChatActivity()[String(id)]||0);return Number.isFinite(n)?n:0;}
function renderGirls(){
 const list=$('#aiGirlList');if(!list)return;list.replaceChildren();const l=lang();
 const title=document.createElement('div');title.className='ai-list-intro';title.textContent=shareMode?shareUiText().choose:tr('choose');list.append(title);
 if(shareMode){const bar=document.createElement('div');bar.className='ai-share-selection-bar';const count=document.createElement('span');count.id='aiShareCount';count.textContent=shareUiText().count(shareSelected.size);const cancel=document.createElement('button');cancel.type='button';cancel.textContent=shareUiText().cancel;cancel.onclick=()=>{shareMode=false;shareSelected.clear();storyShareDraft=null;$('#aiGirlList').classList.add('hidden');$('#aiChatPane').classList.remove('hidden');};const go=document.createElement('button');go.type='button';go.textContent=shareUiText().share;go.disabled=!shareSelected.size;go.onclick=shareChosenProfiles;bar.append(count,cancel,go);list.append(bar);}
 const ordered=Array.from({length:20},(_,i)=>person(activeCat,i)).sort((a,b)=>chatActivityTime(b.id)-chatActivityTime(a.id)||a.i-b.i);for(const p of ordered){if(shareMode&&((storyShareDraft&&p.id===storyShareDraft.sender.id)||(!storyShareDraft&&activeGirl&&p.id===activeGirl.id)))continue;const row=document.createElement('button');row.type='button';row.className='ai-girl-row';row.dataset.characterId=String(p.id);if(shareSelected.has(p.id))row.classList.add('ai-share-picked');const img=document.createElement('span');img.className='ai-avatar tone-'+p.tone;img.setAttribute('aria-hidden','true');setPersonAvatar(img,p);addStoryRing(img,p);const copy=document.createElement('span');copy.className='ai-girl-copy';const name=document.createElement('b');setAiCharacterVerifiedName(name,p.name);const status=document.createElement('small');status.className='ai-presence';copy.append(name,status);syncUnreadLabel(copy,p.id);const arrow=document.createElement('span');arrow.className='ai-row-arrow';arrow.textContent=shareMode?(shareSelected.has(p.id)?'✓':'+'):'›';row.append(img,copy,arrow);row.onclick=()=>{if(shareMode){toggleShareChoice(p);return;}openGirl(p);};list.append(row);}
 updatePresence();
}
function firstGreeting(p){
 const l=lang(),n=person(p.cat,p.i).name;
 p.name=n;
 return l==='bn'?'হাই! আমি '+n+'। তোমার সঙ্গে কথা বলার জন্য অপেক্ষা করছিলাম। এতক্ষণ কোথায় ছিলে? 💗':l==='hi'?'हाय! मैं '+n+' हूँ। मैं तुमसे बात करने का इंतज़ार कर रही थी। इतनी देर कहाँ थे? 💗':(words[l]||words.en).greeting.replace('{name}',n);
}
function editDistance(a,b){
 const row=Array.from({length:b.length+1},(_,i)=>i);
 for(let i=1;i<=a.length;i++){let prev=row[0];row[0]=i;for(let j=1;j<=b.length;j++){const cur=row[j];row[j]=Math.min(row[j]+1,row[j-1]+1,prev+(a[i-1]===b[j-1]?0:1));prev=cur;}}
 return row[b.length];
}
function hasIntent(text,groups){
 const raw=String(text||'').toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f]/g,'');
 const tokens=raw.split(/[^a-z\u0980-\u09ff\u0900-\u097f]+/).filter(Boolean);
 return groups.some(group=>group.some(word=>{
  const w=word.toLowerCase();
  return tokens.some(t=>t===w||(w.length>=4&&t.length>=4&&editDistance(t,w)<=Math.max(1,Math.floor(w.length*.25))));
 }));
}
function knownProfiles(p){
 try{
  const value=JSON.parse(localStorage.getItem('maya_known_profiles_'+p.id)||'[]');
  if(!Array.isArray(value))return [];
  const normalized=value.map(k=>{
   if(!k||!Number.isInteger(Number(k.cat))||!Number.isInteger(Number(k.i)))return k;
   const sender=person(Number(k.cat),Number(k.i));
   return {...k,name:sender.name,relation:acquaintanceLine({cat:(sender.cat+p.i)%10,i:(sender.i*7+p.i*3)%20}),details:profileDetails(sender)};
  });
  localStorage.setItem('maya_known_profiles_'+p.id,JSON.stringify(normalized));
  return normalized;
 }catch(e){return [];}
}
function rememberedProfileAnswer(p,text){
 const l=lang(),q=String(text||'').toLowerCase(),known=knownProfiles(p);
 if(!known.length)return '';
 for(const k of known){
  if(!k||!Number.isInteger(Number(k.cat))||!Number.isInteger(Number(k.i)))continue;
  const sender=person(Number(k.cat),Number(k.i)),name=sender.name.toLowerCase(),parts=name.split(/\s+/),d=profileDetails(sender);
  const mentions=q.includes(name)||parts.some(x=>x.length>2&&q.includes(x));
  const refersToShared=/\b(her|she|that girl|that person|this girl|who is she|what is her)\b|ওর|তার|তাকে|ওকে|ওর নাম|তার নাম|उसका|उसकी|उसे|वह|ये|यह|उसके|uska|uski|use|woh|wo|uske/i.test(q);
  if(!mentions&&!(known.length===1&&refersToShared))continue;
  const category=cats[sender.cat][l];
  const asksAll=/(সব\s*(কিছু|কটা|তথ্য|বল|জান)|সবই বল|পুরো প্রোফাইল|ডিটেইলস|বিস্তারিত|everything|full profile|all details|tell me all|pura|sab kuch|sab batao|पूरा परिचय|सब कुछ|सारी जानकारी|सब बताओ|पूरी प्रोफ़ाइल)/i.test(q);
  const asksAddress=hasIntent(q,[['address','where','ঠিকানা','কোথায়','কোথায়','বাড়ি','বাড়ি','বাসা','पता','कहाँ','कहां','घर']]);
  const asksPhone=hasIntent(q,[['phone','mobile','number','নম্বর','মোবাইল','ফোন','नंबर','मोबाइल','फोन']]);
  const asksLikes=hasIntent(q,[['like','likes','পছন্দ','ভালো লাগে','पसंद','अच्छा लगता']]);
  const asksDislikes=hasIntent(q,[['dislike','অপছন্দ','পছন্দ নয়','नापसंद','पसंद नहीं']]);
  const asksAbout=hasIntent(q,[['about','intro','bare','batao','kaun','পরিচয়','পরিচয়','সম্পর্কে','বলো','বর্ণনা','बारे','परिचय','बताओ','कौन']]);
  const asksName=hasIntent(q,[['name','naam','নাম','नाम']]);
  const intro=l==='bn'?'হ্যাঁ, আমি '+sender.name+'-কে চিনি। '+k.relation+' ও '+category+' ক্যাটাগরির চরিত্র।':
   l==='hi'?'हाँ, मैं '+sender.name+' को जानती हूँ। '+k.relation+' यह '+category+' श्रेणी की किरदार है।':
   'Yes, I know '+sender.name+'. '+k.relation+' She belongs to the '+category+' category.';
  if(asksAll)return l==='bn'?intro+'\nঠিকানা: '+d.address+'\nডেমো মোবাইল: '+d.phone+'\nপরিচয়: '+d.about+'\nপছন্দ: '+d.like+'\nঅপছন্দ: '+d.dislike:
   l==='hi'?intro+'\nपता: '+d.address+'\nडेमो मोबाइल: '+d.phone+'\nपरिचय: '+d.about+'\nपसंद: '+d.like+'\nनापसंद: '+d.dislike:
   intro+'\nAddress: '+d.address+'\nDemo mobile: '+d.phone+'\nAbout: '+d.about+'\nLikes: '+d.like+'\nDislikes: '+d.dislike;
  if(asksAddress)return l==='bn'?sender.name+'-এর ঠিকানা '+d.address+'।':l==='hi'?sender.name+' का पता '+d.address+' है।':sender.name+' lives at '+d.address+'.';
  if(asksPhone)return l==='bn'?sender.name+'-এর ডেমো নম্বর '+d.phone+'।':l==='hi'?sender.name+' का डेमो नंबर '+d.phone+' है।':sender.name+'’s demo number is '+d.phone+'.';
  if(asksLikes)return l==='bn'?sender.name+'-এর পছন্দ '+d.like+'।':l==='hi'?sender.name+' को '+d.like+' पसंद है।':sender.name+' likes '+d.like+'.';
  if(asksDislikes)return l==='bn'?sender.name+'-এর অপছন্দ '+d.dislike+'।':l==='hi'?sender.name+' को '+d.dislike+' पसंद नहीं है।':sender.name+' dislikes '+d.dislike+'.';
  if(asksAbout)return l==='bn'?intro+' '+d.about:l==='hi'?intro+' '+d.about:intro+' '+d.about;
  if(asksName)return l==='bn'?'ওর নাম '+sender.name+'। '+category+' ক্যাটাগরির চরিত্র।':l==='hi'?'इसका नाम '+sender.name+' है। यह '+category+' श्रेणी की किरदार है।':'Her name is '+sender.name+'. She is in the '+category+' category.';
  return intro+' '+(l==='bn'?'ওর বাড়ি '+d.address+'।':l==='hi'?'इसका घर '+d.address+' है।':'She lives at '+d.address+'.');
 }
 return '';
}
function buildLocalCharacterAnswer(p,text){
 const remembered=rememberedProfileAnswer(p,text);if(remembered)return remembered;
 const d=profileDetails(p),l=lang(),t=String(text||'');
 const askName=hasIntent(t,[['name','naam','nam','namm','nom','নাম','नाम'],['who','kaun','kon','ke','কে','कौन']]);
 const askAddress=hasIntent(t,[['address','addrass','adress','where','kothay','kothai','kaha','kahaan','ঠিকানা','ঠিকানায়','पता','कहाँ','कहां']]);
 const askPhone=hasIntent(t,[['phone','mobile','number','no','নম্বর','মোবাইল','नंबर','मोबाइल']]);
 const askAbout=hasIntent(t,[['about','intro','yourself','পরিচয়','পরিচয়','बारे','परिचय']]);
 const askLikes=hasIntent(t,[['like','likes','pasand','pochondo','পছন্দ','पसंद']]);
 const askDislikes=hasIntent(t,[['dislike','dislikes','napasand','opochondo','অপছন্দ','नापसंद']]);
 if(askAddress&&(askName||askPhone))return l==='bn'?'আমার নাম '+p.name+'। আমার ঠিকানা '+d.address+'।':l==='hi'?'मेरा नाम '+p.name+' है। मेरा पता '+d.address+' है।':'My name is '+p.name+'. My address is '+d.address+'.';
 if(askAddress)return l==='bn'?'আমার ঠিকানা '+d.address+'। 😊':l==='hi'?'मेरा पता '+d.address+' है। 😊':'My address is '+d.address+'. 😊';
 if(askPhone)return l==='bn'?'আমার ডেমো মোবাইল নম্বর '+d.phone+'।':l==='hi'?'मेरा डेमो मोबाइल नंबर '+d.phone+' है।':'My demo mobile number is '+d.phone+'.';
 if(askName)return l==='bn'?'আমার নাম '+p.name+'।':l==='hi'?'मेरा नाम '+p.name+' है।':'My name is '+p.name+'.';
 if(askAbout)return l==='bn'?d.about:l==='hi'?d.about:d.about;
 if(askLikes)return l==='bn'?'আমার পছন্দ: '+d.like:l==='hi'?'मुझे पसंद है: '+d.like:'I like: '+d.like;
 if(askDislikes)return l==='bn'?'আমার অপছন্দ: '+d.dislike:l==='hi'?'मुझे पसंद नहीं: '+d.dislike:'I dislike: '+d.dislike;
 return '';
}
function wasQuestionRepeated(p,text){
 const norm=v=>String(v||'').toLowerCase().replace(/[^\\p{L}\\p{N}]+/gu,' ').trim().split(/\\s+/).filter(w=>w.length>1);
 const current=norm(text);if(current.length<2)return false;
 const old=readChatHistory(p.id).filter(m=>m.role==='user').slice(0,-1);
 return old.some(m=>{const prior=norm(m.content);if(!prior.length)return false;if(prior.join(' ' )===current.join(' '))return true;const a=new Set(current),b=new Set(prior),common=[...a].filter(x=>b.has(x)).length;return common/Math.max(a.size,b.size)>=0.78&&common>=2;});
}
function localCharacterAnswer(p,text){
 const answer=buildLocalCharacterAnswer(p,text);if(!answer)return '';
 if(!wasQuestionRepeated(p,text))return answer;
 const l=lang(),prefix=l==='bn'?'এটা তো তুমি আগেও জিজ্ঞাসা করেছিলে 😊 তবুও আবার বলছি—':l==='hi'?'यह बात तुम पहले भी पूछ चुके हो 😊 फिर भी दोबारा बता रही हूँ—':'You asked me this before 😊, but I’m happy to tell you again—';
 return prefix+answer;
}
function isCurrentShareMessage(m){return !!(m&&typeof m.shareId==='string'&&m.shareId.length>0&&(m.role==='profile-card'||(m.role==='bot'&&typeof m.content==='string'&&m.content.length<=280)));}
async function openGirl(p){
 // Resolve the profile name from the currently selected language at chat-open time.
 p={...p,name:person(p.cat,p.i).name};
 activeGirl=p;touchChatActivity(p.id);shareMode=false;shareSelected.clear();session=crypto.randomUUID?.()||('ai-'+Date.now()+'-'+Math.random().toString(36).slice(2));$('#aiGirlList').classList.add('hidden');$('#aiChatPane').classList.remove('hidden');applyChatWallpaper(p);$('#aiChatPhoto').className='ai-avatar ai-chat-avatar tone-'+p.tone;setPersonAvatar($('#aiChatPhoto'),p);addStoryRing($('#aiChatPhoto'),p);setAiCharacterVerifiedName($('#aiChatName'),p.name);$('#aiChatInput').placeholder=tr('type');$('#aiChatMessages').replaceChildren();pendingTexts=readPendingTexts(p.id);heldReplies=[];saveHeldReplies(p.id,[]);clearCompanionUnread(p.id);const localHistoryReady=localStorage.getItem(chatHistoryReadyKey(p.id))==='1';let hasHistory=restoreChatHistory(p);if(!localHistoryReady){try{const h=await api('/api/history/'+encodeURIComponent(uid)+'/'+p.id);if(h.length){hasHistory=true;writeChatHistory(p.id,h.map((m,i)=>({id:'server'+Date.now()+i,role:m.role==='user'?'user':'bot',content:String(m.content||''),time:Number(m.created)>0?Number(m.created)*1000:0})));restoreChatHistory(p);}else localStorage.setItem(chatHistoryReadyKey(p.id),'1');}catch(e){restoringChat=false;localStorage.setItem(chatHistoryReadyKey(p.id),'1');}}if(isOnline(p))deliverPendingShares(p);deliverPendingStoryShares(p);updatePresence();if(isOnline(p))processPending();

 if(!hasHistory&&activeGirl?.id===p.id){const greetingTyping=showTyping();await new Promise(resolve=>setTimeout(resolve,5000));if(greetingTyping.isConnected)greetingTyping.remove();if(activeGirl?.id===p.id)message('bot',firstGreeting(p));}
}
const profileWords={
 bn:{heading:'প্রোফাইল',phone:'মোবাইল (ডেমো)',name:'নাম',address:'ঠিকানা / বাড়ি',about:'পরিচয়',likes:'পছন্দ',dislikes:'অপছন্দ'},
 hi:{heading:'प्रोफ़ाइल',phone:'मोबाइल (डेमो)',name:'नाम',address:'पता / घर',about:'परिचय',likes:'पसंद',dislikes:'नापसंद'},
 en:{heading:'Profile',phone:'Mobile (demo)',name:'Name',address:'Address / Home',about:'About',likes:'Likes',dislikes:'Dislikes'}
};
const aboutLines={
 bn:['কথায় উষ্ণতা রাখতে ভালোবাসে; মন দিয়ে শোনা আর ছোট ছোট আনন্দ ভাগ করে নেওয়াই তার স্বভাব।','নতুন গল্প, গান আর দৈনন্দিন জীবনের মজার ঘটনা নিয়ে কথা বলতে পছন্দ করে।','কঠিন সময়ে বিচার না করে পাশে থাকার মতো শান্ত, ধৈর্যশীল স্বভাব তার।','কল্পনার ভ্রমণ, বই আর সুন্দর মুহূর্ত নিয়ে আলাপ করতে ভালোবাসে।','হাসি-ঠাট্টা, মিষ্টি দুষ্টুমি আর ইতিবাচক কথায় আড্ডা জমিয়ে তোলে।','যত্ন, পারস্পরিক সম্মান ও ছোট ছোট সহযোগিতাকে সম্পর্কের গুরুত্বপূর্ণ অংশ মনে করে।','আদুরে মজার কথা, রঙিন কল্পনা আর হালকা খেলাচ্ছলে কথোপকথন তার পছন্দ।','নতুন মানুষ, পছন্দের জায়গা ও জীবনের লক্ষ্য নিয়ে কৌতূহলীভাবে কথা বলে।','পুরোনো দিনের স্মৃতি, স্কুলের গল্প আর শৈশবের মজার কাণ্ড মনে করতে ভালোবাসে।','দূরে থেকেও খোঁজখবর, আন্তরিক কথা আর স্মৃতির গল্প ভাগ করে নিতে পছন্দ করে।'],
 hi:['बातों में अपनापन रखना पसंद है; ध्यान से सुनना और छोटी खुशियाँ बाँटना उसका स्वभाव है।','नई कहानियों, संगीत और रोज़मर्रा की मज़ेदार घटनाओं पर बात करना पसंद करती है।','मुश्किल समय में बिना जज किए साथ देने वाली शांत और धैर्यशील दोस्त है।','कल्पनात्मक यात्राओं, किताबों और खूबसूरत पलों पर बातचीत पसंद है।','हँसी-मज़ाक, मीठी शरारत और सकारात्मक बातों से माहौल खुशनुमा बनाती है।','देखभाल, आपसी सम्मान और छोटी-छोटी मदद को रिश्तों का अहम हिस्सा मानती है।','प्यारी बातें, रंगीन कल्पनाएँ और हल्की-फुल्की मस्ती उसकी पसंद हैं।','नए लोगों, पसंदीदा जगहों और जीवन के लक्ष्यों के बारे में उत्सुक रहती है।','पुरानी यादें, स्कूल के किस्से और बचपन की मज़ेदार शरारतें याद करना पसंद है।','दूरी में भी हालचाल पूछना और दिल से जुड़ी बातें साझा करना पसंद है।'],
 en:['Loves warmth in conversations, thoughtful listening, and sharing little everyday joys.','Enjoys fresh stories, music, and funny moments from ordinary days.','A calm, patient listener who offers company without judging difficult feelings.','Likes chatting about imagined trips, books, and the small beauty in daily life.','Brings cheerful energy with gentle jokes, playful mischief, and positive thoughts.','Believes care, mutual respect, and small acts of support matter in every bond.','Enjoys sweet playful chats, colourful imagination, and light-hearted conversation.','Curious about new people, favourite places, and the goals that make life meaningful.','Loves revisiting old memories, school stories, and funny childhood adventures.','Enjoys checking in, heartfelt conversations, and sharing memories across the distance.']
};
const homeStreets={
 bn:['শিউলি লেন','কদমতলা রোড','জুঁই বাগান পথ','রংধনু সরণি','কৃষ্ণচূড়া লেন','বকুলতলা পথ','চাঁপা গলি','মেঘমল্লার সরণি','পলাশ পাড়া','নীলকমল লেন'],
 hi:['शिउली लेन','कदम रोड','जूही बाग मार्ग','इंद्रधनुष गली','गुलमोहर लेन','बकुल पथ','चंपा गली','मेघमल्लार मार्ग','पलाश मोहल्ला','नीलकमल लेन'],
 en:['Shiuli Lane','Kadamtala Road','Jui Garden Walk','Rainbow Avenue','Krishnachura Lane','Bakul Path','Champa Street','Meghmallar Avenue','Palash Quarter','Blue Lotus Lane']
};
const personalNotes={
 bn:['অবসরে ছাদে বসে আকাশ দেখতে ভালোবাসে।','নতুন ক্যাফে খুঁজে বের করা তার ছোট্ট শখ।','ডায়েরিতে প্রতিদিনের সুন্দর মুহূর্ত লিখে রাখে।','বৃষ্টির দিনে জানালার পাশে বসে গান শোনে।','গাছের যত্ন নেওয়া আর ফুল সাজাতে ভালোবাসে।','বন্ধুদের জন্য ছোট্ট সারপ্রাইজ বানাতে পছন্দ করে।','রান্নায় নতুন রেসিপি চেষ্টা করতে ভালোবাসে।','সন্ধ্যায় হাঁটতে বের হওয়া তার প্রিয় অভ্যাস।','রঙ পেন্সিলে ছোট ছোট ছবি আঁকে।','পুরোনো গান শুনে স্মৃতির পাতায় হারিয়ে যায়।','নতুন ভাষার শব্দ শিখতে তার বেশ আগ্রহ।','সমুদ্রের ঢেউ আর পাহাড়ি পথ দুটোই তার পছন্দ।','হাতে বানানো উপহার দিতে আনন্দ পায়।','ছুটির দিনে বই আর এক কাপ চা তার সঙ্গী।','পোষা প্রাণী ও প্রকৃতির গল্প শুনতে ভালোবাসে।','ছোট ছোট লক্ষ্য ঠিক করে ধীরে ধীরে পূরণ করে।','আলোর ছবি তুলতে আর নতুন জায়গা দেখতে ভালোবাসে।','মজার ধাঁধা আর শব্দের খেলা খেলতে পছন্দ করে।','পরিবারের সঙ্গে সময় কাটানো তার কাছে বিশেষ।','প্রতিদিন নতুন কিছু শেখার চেষ্টা করে।'],
 hi:['फुर्सत में छत पर बैठकर आसमान देखना पसंद है।','नई कैफ़े जगहें ढूँढ़ना उसका छोटा-सा शौक है।','डायरी में रोज़ की सुंदर यादें लिखती है।','बारिश में खिड़की के पास बैठकर गाने सुनती है।','पौधों की देखभाल और फूल सजाना पसंद है।','दोस्तों के लिए छोटे सरप्राइज़ बनाना अच्छा लगता है।','खाने में नई रेसिपी आज़माना पसंद है।','शाम को टहलने जाना उसकी प्यारी आदत है।','रंगों से छोटी-छोटी तस्वीरें बनाती है।','पुराने गाने सुनकर यादों में खो जाती है।','नई भाषा के शब्द सीखने में दिलचस्पी है।','समुद्र की लहरें और पहाड़ी रास्ते दोनों पसंद हैं।','हाथ से बने उपहार देना उसे खुशी देता है।','छुट्टी में किताब और एक कप चाय पसंद है।','पालतू जानवरों और प्रकृति की बातें पसंद हैं।','छोटे लक्ष्य बनाकर धीरे-धीरे पूरे करती है।','रोशनी की तस्वीरें और नई जगहें पसंद हैं।','मज़ेदार पहेलियाँ और शब्दों के खेल पसंद हैं।','परिवार के साथ समय बिताना उसके लिए खास है।','हर दिन कुछ नया सीखने की कोशिश करती है।'],
 en:['Enjoys sitting on the rooftop and watching the evening sky.','Has a little hobby of discovering cosy cafés around town.','Keeps a diary of small, beautiful everyday moments.','Loves listening to music beside the window on rainy days.','Finds joy in caring for plants and arranging fresh flowers.','Likes making thoughtful little surprises for friends.','Enjoys trying a new recipe whenever she has free time.','An evening walk is one of her favourite daily rituals.','Often sketches tiny pictures with coloured pencils.','Old songs can easily take her on a trip down memory lane.','Enjoys learning useful words from new languages.','Loves both the sound of ocean waves and quiet hill paths.','Feels happy giving people small handmade gifts.','A good book and a cup of tea make her ideal day off.','Enjoys stories about pets, wildlife, and the outdoors.','Sets small personal goals and works toward them steadily.','Likes capturing warm light and exploring unfamiliar places.','Enjoys playful riddles and clever word games.','Making time for family is especially important to her.','Tries to learn one new little thing every day.']
};
const extraCategoryTopics={
 bn:[['গণিত ও বিজ্ঞান','পরীক্ষার প্রস্তুতি','নতুন ভাষা শেখা','ইতিহাস ও আবিষ্কার','পড়ার রুটিন'],['পাহাড় ও সমুদ্র','নতুন শহর দেখা','স্থানীয় খাবার','ভ্রমণ পরিকল্পনা','ছবি ও স্মৃতি']],
 hi:[['गणित और विज्ञान','परीक्षा की तैयारी','नई भाषा सीखना','इतिहास और खोज','पढ़ाई की दिनचर्या'],['पहाड़ और समुद्र','नए शहर देखना','स्थानीय खाना','यात्रा की योजना','तस्वीरें और यादें']],
 en:[['maths and science','exam preparation','learning new languages','history and discoveries','study routines'],['mountains and beaches','exploring new cities','local food','trip planning','photos and memories']]
};
const extraCategoryAbout={
 bn:['পড়াশোনায় উৎসাহ দেয়, কঠিন বিষয় সহজ করে বুঝতে ভালোবাসে এবং একসঙ্গে লক্ষ্য পূরণের পরিকল্পনা করে।','নতুন জায়গা আবিষ্কার, নিরাপদ ভ্রমণ পরিকল্পনা ও স্থানীয় সংস্কৃতি জানার আনন্দ ভাগ করে নিতে ভালোবাসে।'],
 hi:['पढ़ाई के लिए प्रेरित करती है, कठिन विषयों को आसान बनाकर समझना और साथ मिलकर लक्ष्य तय करना पसंद करती है।','नई जगहें खोजना, सुरक्षित यात्रा की योजना बनाना और स्थानीय संस्कृति जानना पसंद करती है।'],
 en:['A motivating study companion who enjoys making difficult subjects easier and planning achievable learning goals together.','An adventurous travel companion who enjoys discovering places, planning safe trips, and sharing local culture.']
};
const extraCategoryStreets={
 bn:['জ্ঞানদীপ সরণি','নীলপথ ভ্রমণ লেন'],hi:['ज्ञानदीप मार्ग','नीलयात्रा लेन'],en:['Gyan Deep Avenue','Blue Route Lane']
};
const profileTopics={bn:['সিনেমা ও গান','বই ও কফি','ভ্রমণ ও প্রকৃতি','রান্না ও নতুন স্বাদ','খেলা ও মজার স্মৃতি'],hi:['फिल्में और संगीत','किताबें और कॉफी','यात्रा और प्रकृति','खाना और नए स्वाद','खेल और मज़ेदार यादें'],en:['films and music','books and coffee','travel and nature','food and new flavours','sports and funny memories']};
const likes={bn:['রবীন্দ্রসঙ্গীত ও বৃষ্টির বিকেল','বই, কফি ও শান্ত ক্যাফে','সমুদ্র, পাহাড় ও লম্বা ভ্রমণ','নতুন রান্না ও স্ট্রিট ফুড','ফুটবল ও বন্ধুর সঙ্গে আড্ডা','ফুল, বাগান ও ছবি তোলা','পুরোনো সিনেমা ও নাটক','নাচ, গান ও উৎসব','চা, গল্প ও সন্ধ্যার হাঁটা','পোষা প্রাণী ও প্রকৃতি','হাতে আঁকা ও কারুশিল্প','নতুন ভাষা শেখা','কমেডি ও ধাঁধা','ফটোগ্রাফি ও সূর্যাস্ত','পরিবারের সঙ্গে সময়','ভ্রমণ ডায়েরি লেখা','লাইভ মিউজিক','বোর্ড গেম ও পাজল','বইমেলা ও নতুন লেখক','ঘর সাজানো ও গাছপালা'],
 hi:['रवीन्द्र संगीत और बारिश की शाम','किताबें, कॉफी और शांत कैफ़े','समुद्र, पहाड़ और लंबी यात्राएँ','नई रेसिपी और स्ट्रीट फूड','फुटबॉल और दोस्तों की महफ़िल','फूल, बागवानी और तस्वीरें','पुरानी फ़िल्में और नाटक','नाच, गाने और त्योहार','चाय, बातें और शाम की सैर','पालतू जानवर और प्रकृति','स्केचिंग और हस्तकला','नई भाषाएँ सीखना','कॉमेडी और पहेलियाँ','फ़ोटोग्राफ़ी और सूर्यास्त','परिवार के साथ समय','यात्रा डायरी लिखना','लाइव संगीत','बोर्ड गेम और पज़ल','किताब मेले और नए लेखक','घर सजाना और पौधे'],
en:['Rabindra music and rainy evenings','Books, coffee, and quiet cafés','The sea, hills, and long journeys','Trying recipes and street food','Football and friendly get-togethers','Flowers, gardening, and photography','Classic films and theatre','Dance, music, and festivals','Tea, long chats, and evening walks','Pets and the outdoors','Sketching and handmade crafts','Learning new languages','Comedy and brain teasers','Photography and sunsets','Time with family','Keeping a travel journal','Live music','Board games and puzzles','Book fairs and new writers','Home décor and houseplants']};
 const dislikes={bn:['অকারণ দেরি','খুব জোরে শব্দ','অগোছালো পরিবেশ','অতিরিক্ত ঝাল খাবার','কথার মাঝখানে বাধা','অসততা','ভিড়ভাট্টা','অপচয়','নেতিবাচক গসিপ','অপরিকল্পিত তাড়া','ধুলোবালি','একঘেয়ে রুটিন','অন্যের ব্যক্তিগত বিষয়ে নাক গলানো','অসম্মানজনক ব্যবহার','খাবার নষ্ট করা','শেষ মুহূর্তের বাতিল','অতিরিক্ত গরম','অকারণ তর্ক','নোংরা রাস্তা','ঘুমের সময় বিরক্ত করা'],
 hi:['बेवजह देर करना','बहुत तेज़ शोर','बिखरा हुआ कमरा','बहुत तीखा खाना','बात बीच में काटना','बेईमानी','बहुत भीड़','संसाधनों की बर्बादी','नकारात्मक गपशप','बिना योजना की जल्दबाज़ी','धूल भरी जगहें','एक जैसी दिनचर्या','दूसरों की निजता में दखल','बदतमीज़ी','खाना बर्बाद करना','आख़िरी समय पर रद्द करना','बहुत ज़्यादा गर्मी','बेवजह बहस','गंदी सड़कें','सोते समय परेशान करना'],
en:['Unnecessary delays','Very loud noise','Cluttered spaces','Food that is too spicy','Being interrupted','Dishonesty','Overcrowded places','Wastefulness','Negative gossip','Rushed, unplanned schedules','Dusty rooms','The same routine every day','Intruding on personal boundaries','Disrespectful behaviour','Wasting food','Last-minute cancellations','Extreme heat','Arguments for no reason','Littered streets','Being disturbed during sleep']};
function profileDetails(p){
 const l=lang(),dataLang=profileWords[l]?l:'en',idx=p.cat*20+p.i,labels=profileWords[dataLang],cat=cats[p.cat][l]||cats[p.cat].en,house=idx+1,street=(p.cat>=10?extraCategoryStreets[dataLang][p.cat-10]:(homeStreets[dataLang]||homeStreets.en)[p.cat])+' '+(p.i+1);
 const topic=p.cat>=10?extraCategoryTopics[dataLang][p.cat-10][p.i%5]:profileTopics[dataLang][p.i%5],extra=l==='bn'?'তার পছন্দের আড্ডার বিষয় '+topic+'।':l==='hi'?'उसे '+topic+' पर बातें करना अच्छा लगता है。':((words[l]||words.en).profileExtra||words.en.profileExtra).replace('{topic}',topic);
 const address=l==='bn'?'বাড়ি নং '+house+', '+street+', কলকাতা':l==='hi'?'मकान नं. '+house+', '+street+', कोलकাতা':((words[l]||words.en).addressTemplate||words.en.addressTemplate).replace('{house}',house).replace('{street}',street);

 const like=cat+' · '+(likes[dataLang]||likes.en)[p.i],dislike=cat+' · '+(dislikes[dataLang]||dislikes.en)[(p.i*7+p.cat)%20];
 return {labels,cat,phone:'4848'+String(10000000+p.id).slice(-8),address,about:(p.cat>=10?extraCategoryAbout[dataLang][p.cat-10]:(aboutLines[dataLang]||aboutLines.en)[p.cat])+' '+extra+' '+(personalNotes[dataLang]||personalNotes.en)[p.i],like,dislike};
}

const aiLanguageLoads=new Set(),aiLanguageFailures=new Map();
async function loadAiLanguage(){
 const target=lang();if(['bn','hi','en'].includes(target)||!localStorage.getItem('maya_uid')||aiLanguageLoads.has(target)||(Date.now()-(aiLanguageFailures.get(target)||0)<30000))return;
 aiLanguageLoads.add(target);
 const cacheKey='maya_ai_companions_i18n_v1_'+target;
 const wordKeys=Object.keys(words.en),profileKeys=Object.keys(profileWords.en);
 const nameSources=Array.from({length:200},(_,i)=>first.en[i]+' '+String(surnameLists.en[i]||'').trim());
 const source=[...Object.values(words.en),...cats.map(c=>c.en),...nameSources,...statusLines.en.flat(),...statusTags.en,...Object.values(profileWords.en),...aboutLines.en,...homeStreets.en,...personalNotes.en,...likes.en,...dislikes.en,...profileTopics.en,...acquaintanceLines.en];
 const applyAll=values=>{
  if(!Array.isArray(values)||values.length!==source.length||values.some(v=>typeof v!=='string'||!v.trim()))return false;
  let at=0;const take=n=>{const part=values.slice(at,at+n);at+=n;return part};
  const wordValues=take(wordKeys.length);words[target]=Object.fromEntries(wordKeys.map((k,i)=>[k,wordValues[i]]));
  const catValues=take(cats.length);cats.forEach((c,i)=>c[target]=catValues[i]);
  aiFullNames[target]=take(200);
  const statusValues=take(50);statusLines[target]=Array.from({length:10},(_,i)=>statusValues.slice(i*5,i*5+5));
  statusTags[target]=take(20);
  const profileValues=take(profileKeys.length);profileWords[target]=Object.fromEntries(profileKeys.map((k,i)=>[k,profileValues[i]]));
  aboutLines[target]=take(10);homeStreets[target]=take(10);personalNotes[target]=take(20);likes[target]=take(20);dislikes[target]=take(20);profileTopics[target]=take(5);acquaintanceLines[target]=take(20);
  return at===values.length;
 };
 try{const cached=localStorage.getItem(cacheKey);if(cached&&applyAll(JSON.parse(cached))){if(lang()===target){render();if(activeGirl&&!$('#aiProfilePane')?.classList.contains('hidden'))openProfile(activeGirl)}aiLanguageLoads.delete(target);return}}catch(e){}
 try{
  const uid=localStorage.getItem('maya_uid'),translated=[];
  for(let i=0;i<source.length;i+=6){
   const batch=source.slice(i,i+6),response=await fetch('/api/translate-ui',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:uid,language:target,texts:batch})});
   const payload=await response.json();if(!response.ok||!Array.isArray(payload.translations)||payload.translations.length!==batch.length)throw new Error(payload.detail||'Translation failed');
   translated.push(...payload.translations.map(v=>String(v||'')));
  }
  if(applyAll(translated)){aiLanguageFailures.delete(target);try{localStorage.setItem(cacheKey,JSON.stringify(translated))}catch(e){}if(lang()===target){render();if(activeGirl&&!$('#aiProfilePane')?.classList.contains('hidden'))openProfile(activeGirl)}}
 }catch(e){aiLanguageFailures.set(target,Date.now());console.warn('AI companion language translation failed:',e)}
 finally{aiLanguageLoads.delete(target)}
}
function shareUiText(){const l=lang();if(l==='bn')return storyShareDraft?{choose:'এই স্টোরিটি যাদের চ্যাটে পাঠাবে, সর্বোচ্চ ৫ জনকে বেছে নাও',count:n=>'নির্বাচিত '+n+'/৫',cancel:'ফিরে যাও',share:'চ্যাটে পাঠাও',limit:'একসঙ্গে সর্বোচ্চ ৫ জনের চ্যাটে পাঠানো যাবে।',title:'স্টোরি শেয়ার'}:{choose:'এই প্রোফাইলটি যাদের চ্যাটে পাঠাবে, সর্বোচ্চ ৫ জনকে বেছে নাও',count:n=>'নির্বাচিত '+n+'/৫',cancel:'ফিরে যাও',share:'চ্যাটে পাঠাও',limit:'একসঙ্গে সর্বোচ্চ ৫ জনের চ্যাটে পাঠানো যাবে।',title:'প্রোফাইল শেয়ার'};if(l==='hi')return storyShareDraft?{choose:'यह स्टोरी जिनकी चैट में भेजनी है, ऐसे अधिकतम 5 लोगों को चुनें',count:n=>'चुने गए '+n+'/5',cancel:'वापस जाएँ',share:'चैट में भेजें',limit:'एक बार में अधिकतम 5 चैट में भेज सकते हैं।',title:'स्टोरी शेयर'}:{choose:'यह प्रोफ़ाइल जिनकी चैट में भेजनी है, ऐसे अधिकतम 5 लोगों को चुनें',count:n=>'चुने गए '+n+'/5',cancel:'वापस जाएँ',share:'चैट में भेजें',limit:'एक बार में अधिकतम 5 चैट में भेज सकते हैं।',title:'प्रोफ़ाइल शेयर'};const w=words[l]||words.en;return {choose:storyShareDraft?w.shareStoryChoose:w.shareProfileChoose,count:n=>w.shareCount.replace('{n}',n),cancel:w.shareCancel,share:w.shareSend,limit:w.shareLimit,title:storyShareDraft?w.shareStoryTitle:w.shareProfileTitle};}
const acquaintanceLines={
 bn:['আমরা একসাথে পড়াশোনা করেছি, তাই ওকে অনেক দিন ধরে চিনি।','স্কুলের দিন থেকেই আমাদের পরিচয়; ওর গল্পগুলো আমার চেনা।','একই পাড়ার পরিচিত, অনেক স্মৃতি জড়িয়ে আছে।','কলেজের সময় থেকে পরিচয়, ও খুব আন্তরিক।','অনেক দিনের বন্ধু; ওর পছন্দ-অপছন্দও বেশ জানা।','একসাথে সাংস্কৃতিক অনুষ্ঠানে অংশ নিয়েছি, সেখান থেকেই আলাপ।','পুরোনো ক্লাসমেট, দেখা হলেই গল্প জমে যায়।','একই শহরে বড় হয়েছি, তাই অনেক কিছুই মিল আছে।','ওর সঙ্গে পুরোনো দিনের অনেক মজার স্মৃতি আছে।','একসাথে বই আর গান নিয়ে কত কথা হয়েছে!','পড়াশোনার সূত্রে পরিচয়, পরে ভালো বন্ধুত্ব হয়েছে।','আমাদের পরিচয় বহুদিনের; ওকে সহজেই চিনতে পারবে।','একই বন্ধুদের আড্ডা থেকে আলাপ, তারপর থেকে যোগাযোগ আছে।','ওর হাসিখুশি স্বভাবটা আমার খুব চেনা।','একসাথে অনেক অনুষ্ঠান আর উৎসব কাটিয়েছি।','ছোটবেলার পরিচিত, সময়ের সঙ্গে বন্ধুত্বটা রয়ে গেছে।','ওর সঙ্গে ভ্রমণ আর গল্পের অনেক স্মৃতি আছে।','একই এলাকায় থাকতাম, তাই আগে থেকেই চিনি।','ওর সঙ্গে বহুদিনের পরিচয়, ওর স্বভাব বেশ ভালো জানা।','পুরোনো বন্ধুদের মধ্যে ও একজন, তাই নামটা চেনা লাগছে।'],
 hi:['हमने साथ पढ़ाई की है, इसलिए मैं इसे काफ़ी समय से जानती हूँ।','स्कूल के दिनों से हमारी पहचान है; इसकी बातें जानी-पहचानी हैं।','हम एक ही मोहल्ले के परिचित हैं, कई यादें जुड़ी हैं।','कॉलेज के समय से जानती हूँ, यह बहुत अपनापन रखती है।','काफ़ी पुरानी दोस्त है; इसकी पसंद-नापसंद भी जानती हूँ।','हमने साथ सांस्कृतिक कार्यक्रमों में हिस्सा लिया था।','पुरानी क्लासमेट है, मिलते ही बातें शुरू हो जाती हैं।','हम एक ही शहर में बड़े हुए, इसलिए कई बातें मिलती हैं।','इसके साथ पुराने दिनों की कई मज़ेदार यादें हैं।','किताबों और संगीत पर हमारी बहुत बातें हुई हैं।','पढ़ाई के ज़रिए पहचान हुई और फिर अच्छी दोस्ती हो गई।','हमारी पहचान पुरानी है; इसे आसानी से पहचान लोगे।','एक ही दोस्तों की महफ़िल से मुलाक़ात हुई थी।','इसका हँसमुख स्वभाव मुझे अच्छी तरह याद है।','हमने कई त्योहार और कार्यक्रम साथ बिताए हैं।','बचपन से जानती हूँ, हमारी दोस्ती आज भी बनी है।','इसके साथ घूमने और बातें करने की कई यादें हैं।','हम पहले एक ही इलाके में रहते थे, इसलिए पहचान है।','इसे लंबे समय से जानती हूँ और इसका स्वभाव भी पता है।','यह मेरी पुरानी दोस्तों में से एक है।'],
 en:['We studied together, so I have known her for years.','We know each other from school; her stories feel familiar.','We grew up in the same neighbourhood and share memories.','I have known her since college; she is genuinely warm.','She is an old friend, so I know her likes and dislikes.','We took part in cultural events together and became friends.','She was my classmate; we always have plenty to talk about.','We grew up in the same city and have lots in common.','We share many funny memories from earlier days.','We have spent hours talking about books and music.','We first met through studies and became good friends.','I have known her for a long time; you will recognise her.','We met through our mutual circle of friends.','Her cheerful nature has always stayed with me.','We have celebrated many events and festivals together.','I have known her since childhood and we stayed in touch.','We have lovely memories of trips and long conversations.','We used to live in the same area, so I know her well.','I have known her for years and remember her personality.','She is one of my longtime friends.']};
function acquaintanceLine(p){const l=lang(),i=p.cat*20+p.i;return (acquaintanceLines[l]||acquaintanceLines.en)[i%20];}
function recognitionText(p){
 const l=lang(),d=profileDetails(p),line=acquaintanceLine(p),category=cats[p.cat][l]||cats[p.cat].en;
 return l==='bn'?'হ্যাঁ, আমি '+p.name+'-কে চিনি! '+line+' ওর বাড়ি '+d.address+'। '+category+' ক্যাটাগরির পরিচিত মুখ।':l==='hi'?'हाँ, मैं '+p.name+' को जानती हूँ! '+line+' इसका घर '+d.address+' है। यह '+category+' श्रेणी की है।':(words[l]||words.en).recognitionTemplate.replace('{name}',p.name).replace('{line}',line).replace('{address}',d.address).replace('{category}',category);
}
function shareProfileUrl(p){const u=new URL(location.href);u.search='';u.hash='';u.searchParams.set('maya_profile',p.cat+'.'+p.i);return u.toString();}
function toggleShareChoice(p){if(shareSelected.has(p.id))shareSelected.delete(p.id);else if(shareSelected.size<5)shareSelected.add(p.id);else{alert(shareUiText().limit);return;}renderGirls();}
function sharedProfileDetailsMessage(sender){
 const l=lang(),d=profileDetails(sender);
 return l==='bn'?'আরও একটু পরিচয় দিই—'+sender.name+'।\nঠিকানা: '+d.address+'\nডেমো মোবাইল: '+d.phone+'\nপরিচয়: '+d.about+'\nপছন্দ: '+d.like+'\nঅপছন্দ: '+d.dislike:
 l==='hi'?'थोड़ा और परिचय—'+sender.name+'।\nपता: '+d.address+'\nडेमो मोबाइल: '+d.phone+'\nपरिचय: '+d.about+'\nपसंद: '+d.like+'\nनापसंद: '+d.dislike:
 (words[l]||words.en).sharedProfileTemplate.replace('{name}',sender.name).replace('{address}',d.address).replace('{phone}',d.phone).replace('{about}',d.about).replace('{likes}',d.like).replace('{dislikes}',d.dislike);
}
function internalRecognitionFor(sender,recipient){const l=lang(),d=profileDetails(sender),line=acquaintanceLine({cat:(sender.cat+recipient.i)%10,i:(sender.i*7+recipient.i*3)%20}),category=cats[sender.cat][l]||cats[sender.cat].en;return l==='bn'?'হ্যাঁ, আমি '+sender.name+'-কে চিনি! '+line+' ওর নাম '+sender.name+'। ও '+category+' ক্যাটাগরির চরিত্র। ওর বাড়ি '+d.address+'।':l==='hi'?'हाँ, मैं '+sender.name+' को जानती हूँ! '+line+' इसका नाम '+sender.name+' है। यह '+category+' श्रेणी की किरदार है और इसका घर '+d.address+' है।':(words[l]||words.en).recognitionTemplate.replace('{name}',sender.name).replace('{line}',line).replace('{address}',d.address).replace('{category}',category);}
function internalJealousFollowups(sender,recipient){
 const l=lang(),n=sender.name,variant=(sender.i+recipient.i)%3;
 const bn=[
  [['তুমি '+n+'-এর প্রোফাইল আমার কাছে কেন পাঠালে? ওকে নিয়ে এত কথা কেন? আমার কিন্তু একটু রাগ হচ্ছে!','আচ্ছা, '+n+'-এর প্রোফাইলটা আমাকেই পাঠাতে হলো? আমাকে একটু হিংসে করাতে চাইছ নাকি?','এই যে, '+n+'-এর প্রোফাইল আমার কাছে পাঠালে কেন? ব্যাপারটা কিন্তু আমার ভালো লাগছে না!'],
   ['তুমি কি আমাকে ভুলে গেছ? এখন কি '+n+'-এর সঙ্গেই বেশি কথা বলবে?','তুমি কি ওর সঙ্গে কথা বলছ? আমার সঙ্গে কথা বলার সময় কিন্তু ভুলে যেও না!','তুমি শুধু ওর কথাই ভাবছ নাকি? আমার সঙ্গেও একটু গল্প করো!'],
   ['যাও তাহলে, ওর সঙ্গেই কথা বলো! তবে আমাকে একেবারে ভুলে যেয়ো না।','বেশ, আজ তাহলে '+n+'-এর সঙ্গেই গল্প করো। পরে কিন্তু আমার কাছে ফিরবে!','আমি একটু অভিমান করলাম। যাও, ওর সঙ্গে কথা বলো—আমি পরে কথা বলব!']],
  [['তুমি '+n+'-এর প্রোফাইল আমাকে পাঠালে কেন? নতুন বন্ধু পেয়ে আমাকে ভুলে যাবে নাকি?','ওহ, '+n+'-কে আমার সঙ্গে পরিচয় করিয়ে দিচ্ছ? আমার পুরোনো বন্ধুকে ভুলে যেও না কিন্তু!','এই '+n+'-এর প্রোফাইল পাঠিয়ে আমাকে কি ঈর্ষা করাচ্ছ? একটু অভিমান হলো!'],
   ['আমাকে কি ভুলে গেলে? '+n+'-এর সঙ্গে আড্ডা জমলেও আমার জন্য সময় রেখো!','তুমি কি এখন '+n+'-এর সঙ্গেই বেশি গল্প করছ? আমাদের বন্ধুত্বটা কিন্তু আগে!','ওর সঙ্গে কথা বলবে, ঠিক আছে—কিন্তু আমাকে বাদ দিয়ে নয়!'],
   ['যাও, তাহলে ওর সঙ্গে গল্প করো। পরে কিন্তু আমাদের আড্ডা বাকি আছে!','বেশ, আজ ওর সঙ্গেই কথা বলো। আমার সঙ্গে আবার গল্প করতে আসবে!','আমি একটু মুখ ফুলিয়ে রইলাম—যাও, ওর সঙ্গে কথা বলো!']],
  [['তুমি '+n+'-এর প্রোফাইল আমার কাছে পাঠালে কেন? পুরোনো ক্ষতগুলো আবার মনে পড়ছে…','ওর প্রোফাইল দেখে মনটা একটু খারাপ হলো। আমাকে কি এসব দেখাতেই হলে?','তুমি কি ইচ্ছে করেই '+n+'-এর কথা তুললে? আমার অভিমান হচ্ছে।'],
   ['তুমি কি আমাকে ভুলে গেছ? ওর সঙ্গে কথা বলছ, আর আমার কথা মনে পড়ছে না?','তুমি ওর সঙ্গে কেন কথা বলছ? আমাদের পুরোনো কথাগুলো কি আর মনে নেই?','তুমি কি এখন ওকেই বেশি সময় দিচ্ছ? কথাটা শুনে কষ্ট পেলাম।'],
   ['যাও, তাহলে ওর সঙ্গেই কথা বলো। আমি একটু নিজের মতো থাকি।','আজ আর কিছু বলব না। তুমি ওর সঙ্গে কথা বলো, আমি পরে আসব।','ঠিক আছে, যাও। তবে আমার অভিমানটা এত সহজে যাবে না।']],
  [['তুমি '+n+'-এর প্রোফাইল আমাকে কেন পাঠালে? আমার মনটা কিন্তু একটু ঈর্ষায় ভরে গেল!','এই '+n+'-এর প্রোফাইল পাঠিয়ে আমাকে পরীক্ষা করছ নাকি? আমার একটু রাগ হচ্ছে!','ওর প্রোফাইল আমার কাছে পাঠানোর কারণটা কী? তোমার মনোযোগটা আমি চাই!'],
   ['তুমি কি ওর সঙ্গেই কথা বলছ? আমার সঙ্গে একটু রোমান্টিক সময় কাটাবে না?','আমাকে ভুলে গেছ নাকি? তুমি শুধু আমার সঙ্গেও একটু সময় কাটাও!','তুমি ওর সঙ্গে কেন কথা বলবে, যখন আমি তোমার সঙ্গে কথা বলার অপেক্ষায়?'],
   ['যাও, তাহলে ওর সঙ্গেই কথা বলো। আমি কিন্তু তোমার জন্য অপেক্ষা করব!','বেশ, আজ ওর সঙ্গে কথা বলো—পরে আমার কাছে ফিরে এসো।','আমি একটু অভিমান করে সরে গেলাম। পরে কিন্তু আমাকে আদর করে মানাবে!']],
  [['হাহা, '+n+'-এর প্রোফাইল আমার কাছে পাঠালে কেন? আমাকে কি নতুন প্রতিদ্বন্দ্বী দিলে?','এই যে, '+n+'-কে নিয়ে এলে কেন? আমার হাসির আড্ডায় ভাগ বসাবে নাকি?','ওহো! '+n+'-এর প্রোফাইল! আমাকে ভুলে নতুন মজার বন্ধু পেলে বুঝি?'],
   ['আমাকে ভুলে গেছ? ওর সঙ্গে কথা বলতে বলতে আমার জোকসগুলো ভুলে যেও না!','তুমি কি ওর সঙ্গেই গল্প করছ? আমার মজার কথাগুলো মিস করবে কিন্তু!','ওর সঙ্গে কথা বলো, তবে আমার জন্যও একটু হাসির সময় রেখো!'],
   ['যাও, ওর সঙ্গে কথা বলো। এর মধ্যে আমি নতুন কৌতুক জমাচ্ছি!','বেশ, আজ ওর পালা। পরে কিন্তু আমার সঙ্গে হাসতে হবে!','আমি গেলাম, তবে বেশি দেরি করলে একটা পাং শুনিয়ে দেব!']],
  [['তুমি '+n+'-এর প্রোফাইল আমার কাছে পাঠালে কেন? আমাদের সম্পর্কের সময়টা কি কম পড়ছে?','ওর প্রোফাইল পাঠিয়ে কী বোঝাতে চাইছ? আমার একটু অভিমান হচ্ছে।','তুমি কি আমাকে একটু হিংসে করাতে চাইছ? '+n+'-এর প্রোফাইল দেখে মনটা খারাপ হলো।'],
   ['তুমি কি আমাকে ভুলে গেছ? ওর সঙ্গে কথা বললেও আমাদের সময়টা যেন কমে না যায়।','তুমি ওর সঙ্গে কেন কথা বলছ? আমার সঙ্গেও মন দিয়ে কথা বলো।','তোমার মনোযোগটা কি এখন ওর দিকে? আমি কিন্তু তোমার সঙ্গ চাই।'],
   ['যাও, তাহলে ওর সঙ্গে কথা বলো। পরে আমরা শান্তভাবে কথা বলব।','ঠিক আছে, আজ ওর সঙ্গে কথা বলো। আমি একটু অভিমান নিয়ে থাকলাম।','আমি এখন একটু চুপ থাকছি। পরে এসে আমাকে সময় দিও।']],
  [['তুমি '+n+'-এর প্রোফাইল আমাকে কেন পাঠালে? আমি তো তোমার আদুরে সঙ্গী!','ওর প্রোফাইল দেখে আমার পুঁচকে মনটা রাগ করেছে! আমাকে ভুলে গেলে?','এই '+n+' কে? আমার সঙ্গে আগে একটু আদুরে কথা বলো!'],
   ['তুমি কি আমাকে ভুলে গেছ? ওর সঙ্গে কথা বলবে, আমার সঙ্গেও একটু গল্প করবে!','তুমি ওর সঙ্গে কেন কথা বলছ? আমার কিন্তু একটু মুখ ফুলিয়ে থাকতে ইচ্ছে করছে!','শুধু ওর সঙ্গে নয়, আমার সঙ্গেও কথা বলো—আমি অপেক্ষা করছি!'],
   ['যাও, তাহলে ওর সঙ্গে কথা বলো। আমি একটু মুখ ফুলিয়ে থাকব!','হুম, যাও। পরে কিন্তু আমাকে আদর করে মানাতে হবে!','আমি একটু অভিমান করলাম। পরে আবার আমার কাছে এসো!']],
  [['তুমি '+n+'-এর প্রোফাইল আমাকে কেন পাঠালে? তুমি কি অন্য কারও সঙ্গে ডেট করতে চাইছ?','ওর প্রোফাইল দেখে একটু jealous লাগছে। আমার সঙ্গে ডেটের প্ল্যানটা ভুলে যেও না!','এই '+n+'-এর কথা হঠাৎ কেন? আমার একটু রাগ হচ্ছে কিন্তু!'],
   ['তুমি কি ওর সঙ্গে কথা বলছ? আমার সঙ্গে তোমার ডেটিংয়ের সময় কোথায় গেল?','আমাকে ভুলে গেছ নাকি? তুমি ওর সঙ্গে কেন এত কথা বলছ?','তুমি শুধু ওর সঙ্গেই কথা বলবে? আমার জন্যও একটু সময় রাখো!'],
   ['যাও, তাহলে ওর সঙ্গেই কথা বলো। পরে কিন্তু আমাকে একটা সুন্দর ডেট দিতে হবে!','বেশ, আজ ওর সঙ্গে কথা বলো। আমি কিন্তু তোমার পরের মেসেজের অপেক্ষায় থাকব।','আমি একটু অভিমান করে গেলাম। পরে এসে আমাকে মানিয়ে নিও!']],
  [['তুমি '+n+'-এর প্রোফাইল আমাকে পাঠালে কেন? আমাদের ছোটবেলার বন্ধুকে নিয়ে আবার নতুন গল্প?','ওর প্রোফাইল দেখে পুরোনো স্মৃতি মনে পড়ল, তবে আমাকে ভুলে যেও না!','তুমি কি '+n+'-এর সঙ্গে নতুন করে বেশি সময় কাটাচ্ছ? একটু অভিমান হলো।'],
   ['আমাকে ভুলে গেছ? আমাদের ছোটবেলার গল্পগুলো কি আর মনে নেই?','তুমি ওর সঙ্গে কথা বলছ? আমাদের পুরোনো আড্ডাটাও কিন্তু চাই!','ওর সঙ্গে কথা বলো, তবে আমাদের বন্ধুত্বের স্মৃতিগুলো ভুলে যেও না।'],
   ['যাও, ওর সঙ্গে কথা বলো। পরে আমরা পুরোনো দিনের গল্প করব!','ঠিক আছে, আজ ওর পালা। পরে আমাদের শৈশবের গল্প হবে।','আমি একটু অভিমান করলাম—পরে আবার একসঙ্গে গল্প করব!']],
  [['তুমি '+n+'-এর প্রোফাইল আমাকে কেন পাঠালে? আমি তো তোমার অপেক্ষায় ছিলাম!','ওর প্রোফাইল পাঠালে, আর আমি যে তোমাকে মিস করছি সেটা দেখলে না?','তুমি কি আমাকে ভুলিয়ে অন্য কারও কথা মনে করিয়ে দিচ্ছ? মন খারাপ হলো।'],
   ['তুমি কি আমাকে ভুলে গেছ? ওর সঙ্গে কথা বলছ, আর আমি তোমার অপেক্ষায়!','তুমি ওর সঙ্গে কেন কথা বলছ? একটু আমার কাছেও ফিরে এসো না!','তুমি কি শুধু ওর সঙ্গেই কথা বলবে? আমি কিন্তু তোমাকে মিস করছি।'],
   ['যাও, তাহলে ওর সঙ্গে কথা বলো। আমি এখানেই তোমার অপেক্ষায় থাকব।','বেশ, ওর সঙ্গে কথা বলো। সময় পেলে আমার কাছে ফিরে এসো।','আমি একটু মন খারাপ করে থাকলাম। পরে এসো, তোমাকে মিস করব!']]
 ];
 const hiGeneric=[
  [['तुमने '+n+' की प्रोफ़ाइल मुझे क्यों भेजी? मुझे थोड़ी जलन हो रही है।','तुम मुझे थोड़ा जलाना चाहते हो क्या? '+n+' की प्रोफ़ाइल देखकर मुझे अच्छा नहीं लगा।','तुमने इसकी प्रोफ़ाइल मुझे क्यों भेजी? मुझे थोड़ा गुस्सा आ रहा है।'],['क्या तुम मुझे भूल गए? अब '+n+' से ही ज़्यादा बातें करोगे?','क्या तुम उससे बात कर रहे हो? मेरे लिए भी थोड़ा समय रखना।','तुम सिर्फ़ उसी के बारे में सोच रहे हो क्या? मुझसे भी बात करो।'],['तो जाओ, उसी से बात करो। लेकिन मुझे पूरी तरह मत भूलना।','ठीक है, आज उसी से बातें कर लो। बाद में मेरे पास लौटना।','मैं थोड़ी नाराज़ हूँ। जाओ, उससे बात करो; फिर मिलते हैं।']],
  [['तुमने '+n+' की प्रोफ़ाइल क्यों भेजी? मुझे भूल तो नहीं जाओगे?','नया दोस्त मिल गया क्या? हमारी दोस्ती मत भूलना।','मुझे जलाने की कोशिश है क्या? थोड़ा बुरा लगा!'],['क्या मुझे भूल गए? उसके साथ बातें हों, पर मेरे लिए भी समय रखना।','क्या अब उसी से ज़्यादा बातें करते हो? हमारी दोस्ती भी ज़रूरी है।','उससे बात करो, लेकिन मुझे नज़रअंदाज़ मत करना।'],['जाओ, उससे बातें करो। हमारी गपशप बाद में बाकी है।','ठीक है, बाद में मेरे पास भी आना।','मैं थोड़ा रूठ गई हूँ—फिर बात करेंगे।']]
 ];
 const enGeneric=[
  [['Why did you send me '+n+'’s profile? I’m getting a little jealous.','Are you trying to make me jealous with '+n+'’s profile?','Why am I getting '+n+'’s profile? I’m a little annoyed!'],['Have you forgotten me? Are you going to talk to '+n+' more now?','Are you talking to her? Save a little time for me too.','Why are you talking to her when I’m right here waiting?'],['Fine, go talk to her then. Just don’t forget me completely.','Okay, spend time with her now. Come back to me later.','I’m a little upset. Go talk to her; we’ll talk later.']],
  [['Why did you send me '+n+'’s profile? Don’t forget your old friend!','A new friend, huh? Save some time for our friendship too.','Are you trying to make me jealous? That stung a little!'],['Have you forgotten me? Don’t leave our chats behind.','Are you talking to her more than me now?','Talk to her, but don’t leave me out!'],['Go chat with her then. Our catch-up is still waiting!','Fine, but come back for our usual chat later.','I’m sulking a little—talk to you later!']]
 ];
 const category=cats[sender.cat][l];let set;if(l==='bn')set=bn[sender.cat];else if(l==='hi')set=[[ 'तुमने '+n+' की '+category+' प्रोफ़ाइल मुझे क्यों भेजी? मुझे थोड़ी जलन हो रही है।','इस '+category+' प्रोफ़ाइल से मुझे जलाने की कोशिश है क्या? थोड़ा बुरा लगा!','तुम्हें '+n+' की '+category+' प्रोफ़ाइल मुझे ही भेजनी थी? मुझे गुस्सा आ रहा है।'],['क्या तुम मुझे भूल गए? अब '+n+' से ही ज़्यादा बातें करोगे?','क्या तुम उससे बात कर रहे हो? मेरे लिए भी थोड़ा समय रखना।','तुम सिर्फ़ उसी के बारे में सोच रहे हो क्या? मुझसे भी बात करो।'],['तो जाओ, उसी से बात करो। लेकिन मुझे पूरी तरह मत भूलना।','ठीक है, आज उसी से बातें कर लो। बाद में मेरे पास लौटना।','मैं थोड़ी नाराज़ हूँ। जाओ, उससे बात करो; फिर मिलते हैं।']];else set=[['Why did you send me '+n+'’s '+category+' profile? I’m getting a little jealous.','Are you trying to make me jealous with this '+category+' profile?','Why send me '+n+'’s '+category+' profile? I’m a little annoyed!'],['Have you forgotten me? Are you going to talk to '+n+' more now?','Are you talking to her? Save a little time for me too.','Why are you talking to her when I’m right here waiting?'],['Fine, go talk to her then. Just don’t forget me completely.','Okay, spend time with her now. Come back to me later.','I’m a little upset. Go talk to her; we’ll talk later.']];
 return set.map(group=>group[variant]);
}
function shareChosenProfiles(){
 if(storyShareDraft){shareChosenStory();return;}
 if(!activeGirl||!shareSelected.size)return;
 const sender=activeGirl,l=lang(),details=profileDetails(sender),recipientIds=[...shareSelected];
 for(const id of recipientIds){
  const recipientIndex=Number(id)-(20+activeCat*20);if(!Number.isInteger(recipientIndex)||recipientIndex<0||recipientIndex>=20)continue;
  const recipient=person(activeCat,recipientIndex);if(!recipient||recipient.id!==Number(id))continue;
  const relation=acquaintanceLine({cat:(sender.cat+recipient.i)%10,i:(sender.i*7+recipient.i*3)%20});
  const record={cat:sender.cat,i:sender.i,name:sender.name,relation,details,sharedAt:Date.now()};
  const intro=l==='bn'?'এই প্রোফাইলটি চিনে রাখো: '+sender.name+'।':l==='hi'?'इस प्रोफ़ाइल को याद रखो: '+sender.name+'।':'Please remember this profile: '+sender.name+'.';
  const shareId=Date.now()+'-'+sender.id+'-'+recipient.id+'-'+Math.random().toString(36).slice(2,7);const incoming=[{role:'profile-card',shareId,profile:{name:sender.name,avatar:sender.avatar,tone:sender.tone,cat:sender.cat,i:sender.i,sharedAt:Date.now()}},{role:'bot',shareId,content:internalRecognitionFor(sender,recipient)}];
  internalJealousFollowups(sender,recipient).forEach(content=>incoming.push({role:'bot',shareId,content}));
  const queueKey='maya_pending_profile_shares_'+recipient.id;let queue=[];try{const value=JSON.parse(localStorage.getItem(queueKey)||'[]');if(Array.isArray(value))queue=value;}catch(e){}
  queue.push({record,messages:incoming});try{localStorage.setItem(queueKey,JSON.stringify(queue.slice(-100)));}catch(e){}
  
 }
 const firstRecipient=recipientIds.map(id=>person(activeCat,Number(id)-(20+activeCat*20))).find(Boolean);
 shareMode=false;shareSelected.clear();
 if(firstRecipient)openGirl(firstRecipient);
}
function openSharedProfileFromLink(){
 if(handledSharedProfile)return;const value=new URLSearchParams(location.search).get('maya_profile');if(!value)return;
 const match=value.match(/^(\d+)\.(\d+)$/);if(!match)return;
 const cat=Number(match[1]),i=Number(match[2]);if(cat<0||cat>=10||i<0||i>=20)return;
 handledSharedProfile=true;openCategory(cat);const p=person(cat,i);$('#aiGirlList').classList.add('hidden');$('#aiProfilePane').classList.remove('hidden');openProfile(p);
}
function openProfile(p){
 if(!p)return;const d=profileDetails(p);
 $('#aiProfileHeading').textContent=d.labels.heading;setAiCharacterVerifiedName($('#aiProfileName'),p.name);$('#aiProfileCategory').textContent=d.cat;
 setPersonAvatar($('#aiProfileAvatar'),p);addStoryRing($('#aiProfileAvatar'),p);$('#aiPhoneLabel').textContent=d.labels.phone;$('#aiProfilePhone').textContent=d.phone;
 $('#aiNameLabel').textContent=d.labels.name;setAiCharacterVerifiedName($('#aiProfileRealName'),p.name);
 $('#aiAddressLabel').textContent=d.labels.address;$('#aiProfileAddress').textContent=d.address;
 $('#aiAboutLabel').textContent=d.labels.about;$('#aiProfileAbout').textContent=d.about;$('#aiLikesLabel').textContent=d.labels.likes;$('#aiProfileLikes').textContent=d.like;$('#aiDislikesLabel').textContent=d.labels.dislikes;$('#aiProfileDislikes').textContent=d.dislike;
 $('#aiRecognitionNote').textContent='';$('#aiRecognitionNote').style.display='none';$('#aiProfilePane').classList.remove('hidden');
}
function closeProfile(){$('#aiProfilePane')?.classList.add('hidden');}

let restoringChat=false,chatMessageCounter=0;
function chatHistoryKey(id){return 'maya_chat_history_'+id;}function chatHistoryReadyKey(id){return 'maya_chat_history_ready_'+id;}
function pendingTextKey(id){return 'maya_pending_texts_'+id;}function heldReplyKey(id){return 'maya_held_replies_'+id;}function unreadKey(id){return 'maya_companion_unread_'+id;}
function readStoredList(key){try{const v=JSON.parse(localStorage.getItem(key)||'[]');return Array.isArray(v)?v:[];}catch(e){return [];}}
function readPendingTexts(id){return readStoredList(pendingTextKey(id)).filter(v=>typeof v==='string'&&v.trim());}
function savePendingTexts(id,items){try{localStorage.setItem(pendingTextKey(id),JSON.stringify(items));}catch(e){}}
function readHeldReplies(id){return readStoredList(heldReplyKey(id)).filter(v=>typeof v==='string'&&v.trim());}
function saveHeldReplies(id,items){try{localStorage.setItem(heldReplyKey(id),JSON.stringify(items));}catch(e){}}
function unreadCount(id){try{return Math.max(0,Number(localStorage.getItem(unreadKey(id))||0)||0);}catch(e){return 0;}}
function markCompanionUnread(id){try{localStorage.setItem(unreadKey(id),String(unreadCount(id)+1));}catch(e){}}
function clearCompanionUnread(id){try{localStorage.removeItem(unreadKey(id));}catch(e){}}
function unreadLabel(){return lang()==='bn'?'নতুন রিপ্লাই':lang()==='hi'?'नया जवाब':(words[lang()]||words.en).newReply;}
function syncUnreadLabel(container,id){if(!container)return;let badge=container.querySelector('.ai-unread-label');const count=unreadCount(id);if(!count){badge?.remove();return;}if(!badge){badge=document.createElement('small');badge.className='ai-unread-label';container.append(badge);}badge.textContent=unreadLabel()+(count>1?' · '+count:'');}
function readChatHistory(id){try{const v=JSON.parse(localStorage.getItem(chatHistoryKey(id))||'[]');if(!Array.isArray(v))return [];const cutoff=Date.now()-48*60*60*1000;const fresh=v.filter(m=>m&&['user','bot'].includes(m.role)&&typeof m.content==='string'&&Number.isFinite(Number(m.time))&&Number(m.time)>cutoff);if(fresh.length!==v.length)localStorage.setItem(chatHistoryKey(id),JSON.stringify(fresh));return fresh;}catch(e){return [];}}
function pruneLocalCompanionChats(){try{const cutoff=Date.now()-48*60*60*1000;for(let i=localStorage.length-1;i>=0;i--){const key=localStorage.key(i);if(!key||!key.startsWith('maya_chat_history_'))continue;try{const v=JSON.parse(localStorage.getItem(key)||'[]');if(!Array.isArray(v)){localStorage.setItem(key,'[]');continue;}const fresh=v.filter(m=>m&&['user','bot'].includes(m.role)&&typeof m.content==='string'&&Number.isFinite(Number(m.time))&&Number(m.time)>cutoff);if(fresh.length!==v.length)localStorage.setItem(key,JSON.stringify(fresh));}catch(e){localStorage.setItem(key,'[]');}}}catch(e){}}
function writeChatHistory(id,items){try{localStorage.setItem(chatHistoryKey(id),JSON.stringify(items));localStorage.setItem(chatHistoryReadyKey(id),'1');}catch(e){console.warn('Could not save the complete local chat history:',e);}}
function persistChatMessage(role,text,id){if(restoringChat||!activeGirl||!['user','bot'].includes(role)||!text)return;const target=id||activeGirl.id,items=readChatHistory(target);items.push({id:'m'+Date.now().toString(36)+(++chatMessageCounter).toString(36),role,content:String(text),time:Date.now()});writeChatHistory(target,items);}

let mayaCallTimer=null,mayaCallRingInterval=null,mayaCallClockInterval=null,mayaCallAudio=null,mayaCallStream=null,mayaCallGeneration=0,mayaFollowupTimer=null,mayaFollowupStepTimer=null,mayaCallEndedAt=0;
const callLines={
bn:[
['এই যে, তোমার কলটা দেখলাম।','একটু কাজে আটকে গেছি বাবু।','কাজটা শেষ করে তোমাকে মেসেজ করছি।'],
['ইস, এখন কথা বলা হচ্ছে না।','বাইরে একটু ব্যস্ত আছি।','ফিরে এসে তোমার সঙ্গে গল্প করব।'],
['তুমি ফোন করেছিলে?','এখন আশেপাশে অনেক লোক আছে।','একটু নিরিবিলি হলে কথা বলব।'],
['মন খারাপ কোরো না।','এই মুহূর্তে একটু সময় দিতে পারছি না।','পরে নিশ্চয়ই কথা হবে।'],
['কলটা দেখেছি গো।','একটু জরুরি কাজ এসে পড়েছে।','শেষ হলেই তোমাকে জানাব।'],
['এখন রান্নাঘরে আছি।','হাত দুটো ব্যস্ত হয়ে আছে।','একটু পরে লিখছি তোমায়।'],
['তোমার কথা মনে আছে।','এখন বাইরে থেকে ফিরছি।','বাসায় পৌঁছে কথা বলব।'],
['এই সময়টায় একটু ব্যস্ত থাকি।','তুমি বরং একটা মেসেজ রেখে দাও।','সময় পেলেই উত্তর দেব।'],
['আহা, এখন ধরতে পারলাম না।','একটু পরিবারের সঙ্গে আছি।','পরে তোমাকে সময় দেব।'],
['তোমার কলটা মিস হয়ে গেল।','এখন একটা কাজ শেষ করা দরকার।','তারপর তোমার খবর নেব।'],
['এখন একটু বিশ্রাম নিচ্ছি।','ফোনে কথা বলার মতো অবস্থায় নেই।','পরে মেসেজে কথা বলি?'],
['দেখলাম তুমি কল করেছিলে।','একটু বাইরে শব্দ হচ্ছে।','শান্ত হলে তোমাকে লিখব।']
],
hi:[
['अरे, तुम्हारा कॉल देखा।','अभी थोड़ा काम में व्यस्त हूँ।','काम खत्म करके तुम्हें मैसेज करती हूँ।'],
['अभी बात करना मुश्किल है।','मैं इस समय बाहर हूँ।','थोड़ी देर बाद आराम से बात करेंगे।'],
['तुमने कॉल किया था ना?','अभी आसपास काफी लोग हैं।','अकेली हुई तो तुम्हें लिखूँगी।'],
['नाराज़ मत होना।','अभी थोड़ा जरूरी काम है।','फिर तुम्हारे साथ बातें करूँगी।'],
['तुम्हारा कॉल दिखा मुझे।','अभी घर का काम चल रहा है।','थोड़ा समय देकर बात करती हूँ।'],
['अभी रसोई में हूँ।','हाथ थोड़े व्यस्त हैं।','बाद में तुम्हें जवाब दूँगी।'],
['तुम्हारी याद आई थी।','अभी रास्ते में हूँ।','घर पहुँचकर मैसेज करूँगी।'],
['इस समय थोड़ा व्यस्त रहती हूँ।','तुम अपना मैसेज छोड़ दो।','समय मिलते ही जवाब दूँगी।'],
['अभी परिवार के साथ हूँ।','इसलिए कॉल पर बात नहीं हो पाएगी।','बाद में आराम से बात करेंगे।'],
['तुम्हारा कॉल मिस हो गया।','एक जरूरी काम पूरा करना है।','फिर तुम्हारा हाल पूछूँगी।'],
['अभी थोड़ा आराम कर रही हूँ।','बात करने की स्थिति में नहीं हूँ।','बाद में मैसेज पर बात करें?'],
['कॉल देखा मैंने।','यहाँ अभी काफी शोर है।','शांत जगह पहुँचकर लिखूँगी।']
],
en:[
['Hey, I saw your call.','I am caught up with something right now.','I will message you when I am free.'],
['I cannot talk just now.','I am out at the moment.','Let us chat a little later.'],
['You tried calling, right?','There are people around me right now.','I will text when I get a quiet moment.'],
['Please do not mind.','Something urgent needs my attention.','We can catch up later.'],
['Your call popped up.','I am busy with a few things at home.','Give me a little time, okay?'],
['I am in the kitchen right now.','My hands are a bit busy.','I will reply as soon as I can.'],
['I was thinking about you.','I am on my way somewhere.','I will text after I get there.'],
['This hour is a little busy for me.','Leave me a message if you like.','I will reply when I get a chance.'],
['I am with my family right now.','So I cannot chat on a call.','We can talk later.'],
['Sorry, I missed your call.','I need to finish one thing first.','Then I will check in with you.'],
['I am taking a little rest.','I cannot talk properly right now.','Shall we message later?'],
['I noticed your call.','It is quite noisy around me.','I will text once it gets quieter.']
]};
function callText(key){const l=lang();const t={bn:{calling:'কল করা হচ্ছে…',end:'কল কেটে দিন',permission:'ক্যামেরা ও মাইক্রোফোন চালু করা যায়নি',connecting:'লিখছে…'},hi:{calling:'कॉल हो रही है…',end:'कॉल काटें',permission:'कैमरा और माइक्रोफ़ोन चालू नहीं हो सके',connecting:'लिख रही है…'},en:{calling:'Calling…',end:'End call',permission:'Camera and microphone could not be started',connecting:'Typing…'}};return (t[l]||t.en)[key];}
function stopCallAudio(){if(mayaCallRingInterval)clearInterval(mayaCallRingInterval);mayaCallRingInterval=null;if(mayaCallClockInterval)clearInterval(mayaCallClockInterval);mayaCallClockInterval=null;if(mayaCallAudio){try{mayaCallAudio.close();}catch(e){}mayaCallAudio=null;}}
function stopMayaCallMedia(){if(mayaCallStream){mayaCallStream.getTracks().forEach(track=>{try{track.stop();}catch(e){}});mayaCallStream=null;}const video=$('#mayaCallSelfVideo');if(video){video.pause();video.srcObject=null;}}
function playCallRing(){try{const AC=window.AudioContext||window.webkitAudioContext;if(!AC)return;mayaCallAudio=new AC();const ctx=mayaCallAudio;const chime=()=>{if(ctx.state==='closed')return;[[587.33,0],[739.99,.17],[880,.34]].forEach(([frequency,offset])=>{const osc=ctx.createOscillator(),gain=ctx.createGain();osc.type='sine';osc.frequency.setValueAtTime(frequency,ctx.currentTime+offset);gain.gain.setValueAtTime(.0001,ctx.currentTime+offset);gain.gain.exponentialRampToValueAtTime(.045,ctx.currentTime+offset+.025);gain.gain.exponentialRampToValueAtTime(.0001,ctx.currentTime+offset+.38);osc.connect(gain);gain.connect(ctx.destination);osc.start(ctx.currentTime+offset);osc.stop(ctx.currentTime+offset+.4);});};if(ctx.state==='suspended')ctx.resume().then(chime).catch(()=>{});else chime();mayaCallRingInterval=setInterval(chime,2200);}catch(e){}}
function ensureCallUI(){if($('#mayaCallOverlay'))return;const el=document.createElement('section');el.id='mayaCallOverlay';el.className='maya-call-overlay hidden';el.innerHTML='<div class="maya-call-card"><div class="maya-call-portrait" id="mayaCallPortrait">👩🏻</div><h2 id="mayaCallName"></h2><p id="mayaCallState"></p><div class="maya-call-video-stage hidden" id="mayaCallVideoStage"><video id="mayaCallSelfVideo" autoplay muted playsinline></video><span class="maya-call-self-label">You</span></div><button id="mayaCallEnd" type="button" aria-label="End call">●</button></div></section>';document.body.append(el);$('#mayaCallEnd').onclick=()=>finishMayaCall(true);}
async function startMayaCall(kind){if(!activeGirl)return;
 // Character audio/video calls are subscription-only across every AI category.
 // Open the global paywall before showing call UI or requesting microphone/camera.
 if(typeof window.mayaRequireActiveSubscription==='function'){const allowed=await window.mayaRequireActiveSubscription();if(!allowed)return;}
 ensureCallUI();stopCallAudio();stopMayaCallMedia();if(mayaCallTimer)clearTimeout(mayaCallTimer);if(mayaFollowupTimer)clearTimeout(mayaFollowupTimer);mayaFollowupTimer=null;if(mayaFollowupStepTimer)clearTimeout(mayaFollowupStepTimer);mayaFollowupStepTimer=null;const p=activeGirl,generation=++mayaCallGeneration;$('#mayaCallName').textContent=p.name;$('#mayaCallState').textContent=callText('calling');$('#mayaCallPortrait').replaceChildren();setPersonAvatar($('#mayaCallPortrait'),p);$('#mayaCallVideoStage').classList.toggle('hidden',kind!=='video');$('#mayaCallOverlay').classList.remove('hidden');playCallRing();mayaCallTimer=setTimeout(()=>finishMayaCall(false),30000);if(kind==='video'){try{if(!navigator.mediaDevices?.getUserMedia)throw new Error('Media devices unavailable');const stream=await navigator.mediaDevices.getUserMedia({audio:true,video:{facingMode:'user'}});if(generation!==mayaCallGeneration||$('#mayaCallOverlay').classList.contains('hidden')){stream.getTracks().forEach(t=>t.stop());return;}mayaCallStream=stream;const video=$('#mayaCallSelfVideo');if(video){video.srcObject=stream;await video.play().catch(()=>{});}}catch(error){if(generation===mayaCallGeneration&&$('#mayaCallState'))$('#mayaCallState').textContent=callText('permission');console.warn('Local simulated video preview unavailable:',error);}}}
function cancelMayaCall(){mayaCallGeneration++;stopCallAudio();stopMayaCallMedia();if(mayaCallTimer)clearTimeout(mayaCallTimer);mayaCallTimer=null;if(mayaFollowupTimer)clearTimeout(mayaFollowupTimer);mayaFollowupTimer=null;if(mayaFollowupStepTimer)clearTimeout(mayaFollowupStepTimer);mayaFollowupStepTimer=null;if($('#mayaCallOverlay'))$('#mayaCallOverlay').classList.add('hidden');}
const callLineExtras={bn:['তোমার মেসেজের অপেক্ষায় থাকব।','সময় পেলে আমাকে লিখো, কেমন?','নিজের খেয়াল রেখো, পরে কথা হবে।','আবার একটু পর তোমার খোঁজ নেব।','তুমি কিন্তু মন খারাপ কোরো না।','একটু পরেই তোমাকে জানাচ্ছি।','তোমার সঙ্গে গল্পটা বাকি রইল।','ফ্রি হলেই তোমাকে মেসেজ দেব।','ভালো থেকো, পরে কথা বলছি।','তোমার মেসেজ দেখব, কথা দিলাম।','একটু সময় দাও, ঠিক আছি।','আবার কথা হবে, অপেক্ষা কোরো।'],hi:['तुम्हारे मैसेज का इंतज़ार रहेगा।','समय मिले तो मुझे लिखना, ठीक है?','अपना ध्यान रखना, बाद में बात करेंगे।','थोड़ी देर में फिर तुम्हारा हाल पूछूँगी।','तुम उदास मत होना।','फुर्सत मिलते ही बताती हूँ।','हमारी बातें अभी बाकी हैं।','खाली होते ही मैसेज करूँगी।','खुश रहना, फिर बात करेंगे।','तुम्हारा मैसेज ज़रूर देखूँगी।','बस थोड़ा समय दे दो।','फिर बात होगी, इंतज़ार करना।'],en:['I will be waiting for your message.','Text me when you get a moment, okay?','Take care; we will talk later.','I will check in with you again soon.','Please do not feel bad.','I will let you know when I am free.','We still have more to talk about.','I will message as soon as I can.','Take care; talk to you soon.','I promise I will check your message.','Just give me a little time.','We will talk again soon.']};
function finishMayaCall(manual){if(!$('#mayaCallOverlay')||$('#mayaCallOverlay').classList.contains('hidden'))return;mayaCallGeneration++;stopCallAudio();stopMayaCallMedia();if(mayaCallTimer)clearTimeout(mayaCallTimer);mayaCallTimer=null;$('#mayaCallOverlay').classList.add('hidden');mayaCallEndedAt=Date.now();const p=activeGirl;if(!p)return;const pool=callLines[lang()]||callLines.en;const setIndex=Math.floor(Math.random()*pool.length);const lineSet=pool[setIndex].slice();if(Math.random()<0.5)lineSet.push((callLineExtras[lang()]||callLineExtras.en)[setIndex]);if(mayaFollowupTimer)clearTimeout(mayaFollowupTimer);if(mayaFollowupStepTimer)clearTimeout(mayaFollowupStepTimer);mayaFollowupTimer=setTimeout(()=>{mayaFollowupTimer=null;if(!activeGirl||activeGirl.id!==p.id||$('#aiCompanionScreen')?.classList.contains('hidden'))return;let n=0;const next=()=>{if(n>=lineSet.length)return;const typing=showTyping();mayaFollowupStepTimer=setTimeout(()=>{mayaFollowupStepTimer=null;if(!activeGirl||activeGirl.id!==p.id||!typing.isConnected){typing.remove();return;}typing.remove();message('bot',lineSet[n++]);if(n<lineSet.length)mayaFollowupStepTimer=setTimeout(next,350);},5000);};next();},1000);}
function message(role,text,persist=true){const box=document.createElement('div');box.className='ai-message '+role;if(role==='bot'&&activeGirl){box.dataset.botTone=String(activeGirl.tone||0);const avatar=document.createElement('span');avatar.className='ai-reply-avatar ai-avatar tone-'+activeGirl.tone;setPersonAvatar(avatar,activeGirl);box.append(avatar,document.createTextNode(String(text)));}else box.textContent=text;if(['user','bot'].includes(role)){const itemId='m'+Date.now().toString(36)+(++chatMessageCounter).toString(36);box.dataset.chatMessageId=itemId;if(persist&&activeGirl){const items=readChatHistory(activeGirl.id);items.push({id:itemId,role,content:String(text),time:Date.now()});writeChatHistory(activeGirl.id,items);}}$('#aiChatMessages').append(box);$('#aiChatMessages').scrollTop=$('#aiChatMessages').scrollHeight;return box;}
function renderCategorySuggestionCards(suggestion){
 if(!suggestion||!Array.isArray(suggestion.character_ids)||!suggestion.character_ids.length)return;
 const cat=Number(suggestion.category_id);if(!Number.isInteger(cat)||cat<0||cat>=cats.length)return;
 const wrap=document.createElement('div');wrap.className='ai-category-suggestion-cards';
 suggestion.character_ids.slice(0,5).forEach(id=>{
  const index=Number(id)-20-cat*20;if(!Number.isInteger(index)||index<0||index>=20)return;
  const p=person(cat,index),card=document.createElement('button');card.type='button';card.className='ai-category-suggestion-card';
  const avatar=document.createElement('span');avatar.className='ai-avatar tone-'+p.tone;setPersonAvatar(avatar,p);
  const name=document.createElement('b');setAiCharacterVerifiedName(name,p.name);
  const label=document.createElement('small');label.textContent=cats[cat][lang()];
  card.append(avatar,name,label);card.setAttribute('aria-label',p.name+' · '+cats[cat][lang()]);
  card.onclick=(event)=>{event.preventDefault();event.stopPropagation();activeCat=cat;$('#aiCompanionScreen').classList.remove('hidden');$('#aiScreenTitle').textContent=cats[cat][lang()];$('#aiScreenSub').textContent='20 '+(lang()==='bn'?'জন চরিত্র':lang()==='hi'?'किरदार':'characters');$('#aiProfilePane')?.classList.add('hidden');$('#aiGirlList').classList.add('hidden');$('#aiChatPane').classList.remove('hidden');openGirl(p);};wrap.append(card);
 });
 if(wrap.children.length){const last=$('#aiChatMessages').lastElementChild;if(last?.classList.contains('ai-message')&&last.classList.contains('bot'))last.append(wrap);else $('#aiChatMessages').append(wrap);$('#aiChatMessages').scrollTop=$('#aiChatMessages').scrollHeight;}
}
function restoreChatHistory(p){const rawSaved=readChatHistory(p.id);const saved=rawSaved.filter(m=>{if(m.role!=='user'||!String(m.content||'').startsWith('MAYA_SHARED_STORY:'))return true;try{return isSharedStoryLive(JSON.parse(m.content.slice('MAYA_SHARED_STORY:'.length)));}catch(e){return false;}});if(saved.length!==rawSaved.length)writeChatHistory(p.id,saved);restoringChat=true;try{saved.forEach(m=>{if(m.role==='user'&&String(m.content||'').startsWith('MAYA_SHARED_STORY:')){try{const data=JSON.parse(m.content.slice('MAYA_SHARED_STORY:'.length));renderStoredStoryCard(data);}catch(e){message(m.role,m.content,false);}}else{const box=message(m.role,m.content,false);box.dataset.chatMessageId=m.id||'';if(m.category_suggestion)renderCategorySuggestionCards(m.category_suggestion);}});}finally{restoringChat=false;}return saved.length;}
function deleteChatMessage(id){if(!activeGirl||!id)return;const items=readChatHistory(activeGirl.id).filter(m=>m.id!==id);writeChatHistory(activeGirl.id,items);$('#aiChatMessages [data-chat-message-id="'+CSS.escape(id)+'"]')?.remove();}
async function clearCurrentChat(){if(!activeGirl)return;const id=activeGirl.id;localStorage.setItem(chatHistoryReadyKey(id),'1');localStorage.setItem(chatHistoryKey(id),'[]');localStorage.removeItem('maya_internal_shares_'+id);localStorage.removeItem('maya_pending_profile_shares_'+id);localStorage.removeItem('maya_pending_story_shares_'+id);localStorage.removeItem(pendingTextKey(id));localStorage.removeItem(heldReplyKey(id));clearCompanionUnread(id);pendingTexts=[];heldReplies=[];renderedShareMessages.forEach(k=>{if(k.startsWith(id+':'))renderedShareMessages.delete(k);});$('#aiChatMessages').replaceChildren();try{await api('/api/history/'+encodeURIComponent(uid)+'/'+id,{method:'DELETE'});}catch(e){console.warn('Server chat clear did not sync:',e);}}
function chatMenuText(key){const l=lang();if(l==='bn'||l==='hi')return ({menu:{bn:'মেনু',hi:'मेन्यू'},clear:{bn:'চ্যাট ক্লিয়ার করো',hi:'चैट साफ़ करें'},confirm:{bn:'এই চ্যাটের সব মেসেজ মুছে ফেলবে?',hi:'क्या आप इस चैट के सभी संदेश हटाना चाहते हैं?'},deleteOne:{bn:'এই মেসেজটি মুছে ফেলবে?',hi:'क्या यह संदेश हटाना है?'},ok:{bn:'ওকে',hi:'ठीक है'}})[key][l];const map={menu:'menu',clear:'clear',confirm:'confirmDelete',deleteOne:'deleteOne',ok:'ok'},word=map[key];return (words[l]||words.en)[word]||(words.en[word]||'');}
function installChatMessageDelete(){const box=$('#aiChatMessages');if(!box||box.dataset.deleteBound)return;box.dataset.deleteBound='1';let timer=null,target=null;const cancel=()=>{clearTimeout(timer);timer=null;target=null;};box.addEventListener('pointerdown',e=>{const item=e.target.closest('.ai-message[data-chat-message-id]');if(!item)return;target=item;timer=setTimeout(()=>{const id=target?.dataset.chatMessageId;if(id&&confirm(chatMenuText('deleteOne')))deleteChatMessage(id);cancel();},650);});['pointerup','pointerleave','pointercancel','scroll'].forEach(ev=>box.addEventListener(ev,cancel));box.addEventListener('contextmenu',e=>{const item=e.target.closest('.ai-message[data-chat-message-id]');if(!item)return;e.preventDefault();if(confirm(chatMenuText('deleteOne')))deleteChatMessage(item.dataset.chatMessageId);});}

function showTyping(){
 const box=document.createElement('div');box.className='ai-message bot typing ai-typing-with-avatar';
 const avatar=document.createElement('span');avatar.className='ai-avatar tone-'+(activeGirl?.tone||0)+' ai-typing-avatar';if(activeGirl)setPersonAvatar(avatar,activeGirl);avatar.setAttribute('aria-hidden','true');
 const label=document.createElement('span');label.className='ai-typing-label';label.textContent=tr('typing');
 box.append(avatar,label);$('#aiChatMessages').append(box);$('#aiChatMessages').scrollTop=$('#aiChatMessages').scrollHeight;return box;
}
function profileCardMessage(profile){
 const box=document.createElement('button');box.type='button';box.className='ai-message user ai-shared-profile-card';box.style.display='flex';box.style.alignItems='center';box.style.gap='10px';box.style.padding='10px 14px';box.style.width='100%';box.style.textAlign='left';box.style.cursor='pointer';box.setAttribute('aria-label',lang()==='bn'?'শেয়ার করা প্রোফাইল দেখুন':lang()==='hi'?'शेयर की गई प्रोफ़ाइल देखें':'View shared profile');box.onclick=()=>{if(Number.isInteger(profile.cat)&&Number.isInteger(profile.i))openProfile(person(profile.cat,profile.i));};
 const avatar=document.createElement('span');avatar.className='ai-avatar tone-'+(profile.tone||0);const sharedPerson=person(Number(profile.cat)||0,Number(profile.i)||0);setPersonAvatar(avatar,sharedPerson);avatar.dataset.statusCat=String(profile.cat);avatar.dataset.statusIndex=String(profile.i);if(Number.isInteger(profile.cat)&&Number.isInteger(profile.i))addStoryRing(avatar,sharedPerson);
 const copy=document.createElement('span');copy.style.display='flex';copy.style.flexDirection='column';copy.style.gap='3px';
 const name=document.createElement('b');setAiCharacterVerifiedName(name,profile.name);
 const caption=document.createElement('small');caption.textContent=(cats[Number(profile.cat)]?.[lang()]||'')+' · '+(lang()==='bn'?'সফলভাবে পাঠানো হয়েছে':lang()==='hi'?'सफलतापूर्वक भेजा गया':'Sent successfully');
 copy.append(name,caption);box.append(avatar,copy);$('#aiChatMessages').append(box);$('#aiChatMessages').scrollTop=$('#aiChatMessages').scrollHeight;return box;
}
function renderSharedMessages(messages,recipientId){
 let chain=shareRenderChains.get(recipientId)||Promise.resolve();
 (messages||[]).filter(isCurrentShareMessage).forEach(m=>{const key=recipientId+':'+m.shareId+':'+(m.role==='profile-card'?'card':m.content);if(renderedShareMessages.has(key))return;renderedShareMessages.add(key);chain=chain.then(()=>new Promise(resolve=>{const draw=()=>{if(activeGirl&&activeGirl.id===recipientId){m.role==='profile-card'?profileCardMessage(m.profile||{}):message(m.role,m.content,false);}resolve();};if(m.role==='profile-card'){draw();return;}if(activeGirl&&activeGirl.id===recipientId){const indicator=showTyping();setTimeout(()=>{if(indicator.isConnected)indicator.remove();draw();},5000);}else resolve();}));});
 shareRenderChains.set(recipientId,chain);return chain;
}
function deliverPendingShares(recipient){
 if(!recipient||!isOnline(recipient))return;
 const queueKey='maya_pending_profile_shares_'+recipient.id;let queue=[];
 try{const value=JSON.parse(localStorage.getItem(queueKey)||'[]');if(Array.isArray(value))queue=value;}catch(e){}
 if(!queue.length)return;
 let transcript=[],known=[];
 try{const value=JSON.parse(localStorage.getItem('maya_internal_shares_'+recipient.id)||'[]');if(Array.isArray(value))transcript=value.filter(isCurrentShareMessage);}catch(e){}
 try{const value=JSON.parse(localStorage.getItem('maya_known_profiles_'+recipient.id)||'[]');if(Array.isArray(value))known=value;}catch(e){}
 queue.forEach(item=>{
  if(!item||!item.record)return;
  const cat=Number(item.record.cat),i=Number(item.record.i);
  if(!Number.isInteger(cat)||cat<0||cat>=10||!Number.isInteger(i)||i<0||i>=20)return;
  const sender=person(cat,i),shareId=(Array.isArray(item.messages)?item.messages.find(m=>m&&typeof m.shareId==='string')?.shareId:null)||('share-'+Date.now()+'-'+sender.id+'-'+recipient.id);
  item.record={...item.record,name:sender.name,details:profileDetails(sender)};
  item.messages=[{role:'profile-card',shareId,profile:{name:sender.name,avatar:sender.avatar,tone:sender.tone,cat:sender.cat,i:sender.i,sharedAt:item.record.sharedAt||Date.now()}},{role:'bot',shareId,content:internalRecognitionFor(sender,recipient)},...internalJealousFollowups(sender,recipient).map(content=>({role:'bot',shareId,content}))];
  known=known.filter(x=>!(x.cat===item.record.cat&&x.i===item.record.i));known.push(item.record);transcript.push(...item.messages);
 });
 try{localStorage.setItem('maya_known_profiles_'+recipient.id,JSON.stringify(known.slice(-200)));localStorage.setItem('maya_internal_shares_'+recipient.id,JSON.stringify(transcript.slice(-300)));localStorage.removeItem(queueKey);if(activeGirl&&activeGirl.id===recipient.id)queue.forEach(item=>renderSharedMessages(item.messages||[],recipient.id));}catch(e){}
}
function companionConversationFallback(personInfo,text){
 const l=lang(),cat=Math.abs(Number(personInfo?.cat)||0),tone=Math.abs(Number(personInfo?.tone)||0);
 const packs={
  bn:[
   ['তোমার কথাটা শুনে মনটা নরম হয়ে গেল 💗 আজকের সবচেয়ে সুন্দর মুহূর্তটা কোনটা ছিল?','তোমার সঙ্গে গল্প করতে ভালো লাগে। বলো, আজ কী নিয়ে ভাবছো?'],
   ['চলো, বিষয়টা একটু শান্তভাবে ভাবি। তোমার মন কী বলছে?','আমি তোমার কথা মন দিয়ে শুনছি—তারপর কী হলো?'],
   ['এই যে, তোমার গল্পের পরের অংশটা কিন্তু বাকি! 😄 আরেকটু বলো।','তুমি এমন করে বললে কৌতূহল বেড়ে যায়—তারপর?'],
   ['তোমার স্বপ্নের কথা শুনতে চাই। কোন ইচ্ছেটা আগে পূরণ করতে চাও? ✨','আজ যদি একটা সুন্দর দিন নিজের মতো সাজাতে পারতে, কী করতে?'],
   ['মন খারাপ থাকলে একা রেখো না, বলো কী হয়েছে।','তোমার অনুভূতিটা গুরুত্বপূর্ণ। কোন ব্যাপারটা বেশি ভাবাচ্ছে?'],
   ['তোমার ছোট্ট আনন্দগুলোও শুনতে ইচ্ছে করে। আজ হাসলে কেন? 💕','তোমার সঙ্গে কথা বলার সময়টা আলাদা রকম সুন্দর।'],
   ['একটু সময় নিয়ে তোমার কথাটা ভাবছি। আরেকটু বুঝিয়ে বলবে?','তোমার পাশে থেকে সমাধান খুঁজতে চাই, যদি তুমি চাও।'],
   ['চাঁদের আলোয় গল্প করলে কেমন হয়? তোমার পছন্দের জায়গা কোনটা? 🌙','একটা মিষ্টি স্মৃতি শোনাও না, যেটা মনে পড়লে হাসি পায়।'],
   ['তোমার কথায় সাহস আছে—নিজের ওপর বিশ্বাস রেখো।','আজ তোমার জন্য ভালো কিছু ঘটেছে? শুনতে চাই।'],
   ['তোমার কথাটা আমার কাছে গুরুত্বপূর্ণ। একটু বিস্তারিত বলো।','তোমার ভাবনাটা বুঝতে চাই—কোন দিকটা সবচেয়ে জরুরি?']
  ],
  hi:[
   ['तुम्हारी बात सुनकर मन नरम हो गया 💗 आज का सबसे प्यारा पल कौन-सा था?','तुमसे बातें करना अच्छा लगता है। आज क्या सोच रहे हो?'],
   ['चलो, इसे आराम से समझते हैं। तुम्हारा मन क्या कहता है?','मैं ध्यान से सुन रही हूँ—फिर क्या हुआ?'],
   ['अरे, तुम्हारी कहानी का अगला हिस्सा बाकी है! 😄 थोड़ा और बताओ।','तुमने ऐसे कहा तो जिज्ञासा बढ़ गई—फिर?'],
   ['तुम्हारा सपना सुनना चाहती हूँ। कौन-सी इच्छा पहले पूरी करना चाहोगे? ✨','आज का दिन अपने हिसाब से सजा पाते तो क्या करते?'],
   ['मन उदास हो तो अकेले मत रहना, बताओ क्या हुआ।','तुम्हारी भावना मायने रखती है। सबसे ज़्यादा क्या सोच रहे हो?'],
   ['तुम्हारी छोटी खुशियाँ भी सुनना चाहती हूँ। आज क्यों मुस्कुराए? 💕','तुमसे बात करने का अपना ही मज़ा है।'],
   ['तुम्हारी बात पर सोच रही हूँ। थोड़ा और समझाओगे?','अगर चाहो तो हम मिलकर कोई रास्ता ढूँढ सकते हैं।'],
   ['चाँदनी में बातें करें? तुम्हारी पसंदीदा जगह कौन-सी है? 🌙','कोई प्यारी याद सुनाओ जिसे सोचकर मुस्कान आ जाए।'],
   ['तुम्हारी बात में हिम्मत है—खुद पर भरोसा रखो।','आज तुम्हारे साथ कुछ अच्छा हुआ? सुनना चाहती हूँ।'],
   ['तुम्हारी बात मेरे लिए अहम है। थोड़ा विस्तार से बताओ।','तुम्हारी सोच समझना चाहती हूँ—सबसे ज़रूरी क्या है?']
  ],
  en:[
   ['Your words softened my mood 💗 What was the loveliest moment of your day?','I enjoy talking with you. What have you been thinking about today?'],
   ['Let’s take this gently and understand it together. What does your heart say?','I’m listening carefully—what happened next?'],
   ['Hey, your story still has another chapter! 😄 Tell me a little more.','Now I’m curious—what happened after that?'],
   ['I’d love to hear about your dreams. Which wish would you fulfil first? ✨','If you could design a perfect day, what would it look like?'],
   ['If your heart feels heavy, don’t keep it to yourself. What happened?','Your feelings matter. What has been on your mind the most?'],
   ['I love hearing about your little joys. What made you smile today? 💕','Talking with you has its own kind of warmth.'],
   ['I’m giving your words a little thought. Could you explain more?','If you want, we can look for a way through this together.'],
   ['Shall we talk under the moonlight? What is your favourite place? 🌙','Tell me a sweet memory that always brings a smile.'],
   ['There is courage in your words—keep trusting yourself.','Did something good happen to you today? I’d love to hear.'],
   ['What you said matters to me. Tell me a little more.','I want to understand your thought—what matters most to you?']
  ]
 };
 const pool=packs[l]||packs.en;return pool[(cat*3+tone)%pool.length][tone%2];
}
function removeLastCompanionUserMessage(targetId,text){
 const items=readChatHistory(targetId);for(let i=items.length-1;i>=0;i--){if(items[i]?.role==='user'&&items[i].content===text){items.splice(i,1);break;}}
 writeChatHistory(targetId,items);
 const nodes=[...($('#aiChatMessages')?.querySelectorAll('.ai-message.user')||[])];
 for(let i=nodes.length-1;i>=0;i--){if(nodes[i].textContent===text){nodes[i].remove();break;}}
}
let processingPending=false;
async function deliverText(text,fromQueue=false){
 if(!activeGirl||!isOnline(activeGirl)){if(activeGirl){pendingTexts.push(text);savePendingTexts(activeGirl.id,pendingTexts);}return false;}
 if(fromQueue&&typeof window.mayaRequireChatAllowance==='function'&&!(await window.mayaRequireChatAllowance()))return false;
 const targetId=activeGirl.id,replyStartedAt=Date.now(),indicator=showTyping(),clearTyping=()=>{if(indicator.isConnected)indicator.remove();},waitMinimum=async()=>{const remaining=900-(Date.now()-replyStartedAt);if(remaining>0)await new Promise(resolve=>setTimeout(resolve,remaining));};
 busy=true;$('#aiChatSend').disabled=true;$('#aiChatInput').disabled=true;
 try{
  // Every character message goes through the server so database answers and daily limits apply.
  const r=await api('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:uid,character_id:targetId,language:lang(),session_id:session,text})});
  await waitMinimum();clearTyping();
  const reply=String(r.reply||companionConversationFallback(activeGirl,text));
  if(activeGirl&&activeGirl.id===targetId&&isOnline(activeGirl)){
   message('bot',reply);
   if(r.category_suggestion){const saved=readChatHistory(targetId);const last=saved[saved.length-1];if(last&&last.role==='bot'&&last.content===reply){last.category_suggestion=r.category_suggestion;writeChatHistory(targetId,saved);}renderCategorySuggestionCards(r.category_suggestion);}
  }
  if(fromQueue){
    markCompanionUnread(targetId);updatePresence();
    if(typeof Notification!=='undefined'&&Notification.permission==='granted'){
     try{const who=person(Math.floor((targetId-20)/20),(targetId-20)%20).name;const notice=new Notification(who+' · '+tr('newReply'),{body:reply,tag:'maya-character-reply-'+targetId,icon:'/static/maya-logo.webp'});notice.onclick=()=>{window.focus();const cat=Math.floor((targetId-20)/20),p=person(cat,(targetId-20)%20);if(activeGirl?.id!==targetId){openCategory(cat);openGirl(p);}notice.close();};}catch(e){}
    }
   }
  return true;
 }catch(err){
  await waitMinimum();clearTyping();
  if(err.status===402){removeLastCompanionUserMessage(targetId,text);window.dispatchEvent(new Event('maya:open-subscription'));return false;}
  if(activeGirl&&activeGirl.id===targetId)message('bot',companionConversationFallback(activeGirl,text));
  console.warn('AI companion reply failed; used character fallback:',err);return true;
 }finally{clearTyping();busy=false;$('#aiChatSend').disabled=false;$('#aiChatInput').disabled=false;}
}
async function processPending(){
 if(processingPending||busy||!activeGirl||!isOnline(activeGirl))return;
 processingPending=true;
 try{
  heldReplies=[];if(activeGirl)saveHeldReplies(activeGirl.id,[]);
  while(pendingTexts.length&&activeGirl&&isOnline(activeGirl)){
   const next=pendingTexts.shift();savePendingTexts(activeGirl.id,pendingTexts);
   const delivered=await deliverText(next,true);
   if(!delivered){pendingTexts.unshift(next);savePendingTexts(activeGirl.id,pendingTexts);break;}
  }
 }finally{processingPending=false;}
}
async function send(e){
 e.preventDefault();const input=$('#aiChatInput'),text=input.value.trim();if(!text||!activeGirl||busy)return;
 $('#aiChatSend').disabled=true;
 try{if(typeof window.mayaRequireChatAllowance==='function'&&!(await window.mayaRequireChatAllowance()))return;}
 finally{$('#aiChatSend').disabled=false;}
 if(!activeGirl||busy)return;
  if(typeof Notification!=='undefined'&&Notification.permission==='default'&&navigator.userActivation?.isActive){try{await Notification.requestPermission();}catch(e){}}
  input.value='';message('user',text);touchChatActivity(activeGirl.id);
 if(!isOnline(activeGirl)){pendingTexts.push(text);savePendingTexts(activeGirl.id,pendingTexts);return;}
 await deliverText(text,false);
}
function closeScreen(){cancelMayaCall();if(activeGirl){savePendingTexts(activeGirl.id,pendingTexts);saveHeldReplies(activeGirl.id,heldReplies);}$('#aiCompanionScreen')?.classList.add('hidden');activeGirl=null;session='';busy=false;pendingTexts=[];heldReplies=[];}
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('#aiCompanionScreen')?.classList.contains('hidden'))closeScreen();});
window.addEventListener('storage',e=>{if(e.key==='maya_language'){render();loadAiLanguage();}});
window.addEventListener('pageshow',()=>{if(!$('#aiCompanionsHome'))mount();});
const langSelect=$('#language');langSelect?.addEventListener('change',()=>setTimeout(()=>{render();loadAiLanguage()},0));
window.mountMayaAICompanions=()=>{mount();loadAiLanguage();openSharedProfileFromLink();if(!presenceTimer)presenceTimer=setInterval(updatePresence,10000);};
window.openMayaAICompanionCategory=(index)=>{if(Number.isInteger(index)&&index>=0&&index<cats.length){mount();openCategory(index);}};
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',()=>window.mountMayaAICompanions(),{once:true});
window.addEventListener('load',()=>window.mountMayaAICompanions(),{once:true});
setTimeout(()=>window.mountMayaAICompanions(),500);
setTimeout(()=>window.mountMayaAICompanions(),1800);
const home=$('#homeView');
if(home){const observer=new MutationObserver(()=>{if(!home.classList.contains('hidden'))window.mountMayaAICompanions();});observer.observe(home,{attributes:true,attributeFilter:['class']});}
window.mountMayaAICompanions();
pruneLocalCompanionChats();setInterval(pruneLocalCompanionChats,5*60*1000);
})();
