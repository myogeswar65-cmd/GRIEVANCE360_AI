"""Built-in real-world labelled regression dataset for AI Classification Testing.

Covers all 14 required real-world scenarios across Telugu, Hindi, and English,
plus additional samples in Tamil, Kannada, Malayalam, Marathi, Bengali,
Gujarati, Punjabi, Urdu, Odia, and Assamese.
"""

from __future__ import annotations

from typing import Any

BUILTIN_TEST_CASES: list[dict[str, Any]] = [
    # 1. Railways — Trains not stopping at a station
    {"case_code": "TC-RLW-EN", "text": "Express trains are not stopping at our railway station since last month causing severe trouble for commuters.", "expected_language": "en", "expected_category": "railways", "expected_department_code": "RAILWAYS", "input_mode": "text", "notes": "Railway halt issue (English)"},
    {"case_code": "TC-RLW-TE", "text": "మా రైల్వే స్టేషన్‌లో ఎక్స్‌ప్రెస్ రైళ్లు ఆగడం లేదు, ప్రయాణికులు తీవ్ర ఇబ్బంది పడుతున్నారు.", "expected_language": "te", "expected_category": "railways", "expected_department_code": "RAILWAYS", "input_mode": "text", "notes": "Railway halt issue (Telugu)"},
    {"case_code": "TC-RLW-HI", "text": "हमारे रेलवे स्टेशन पर एक्सप्रेस ट्रेनें नहीं रुक रही हैं और यात्रियों को बहुत परेशानी हो रही है।", "expected_language": "hi", "expected_category": "railways", "expected_department_code": "RAILWAYS", "input_mode": "text", "notes": "Railway halt issue (Hindi)"},
    {"case_code": "TC-RLW-TA", "text": "எங்கள் ரயில் நிலையத்தில் விரைவு ரயில்கள் நிற்பதில்லை, உடனடியாக நடவடிக்கை எடுக்க வேண்டும்.", "expected_language": "ta", "expected_category": "railways", "expected_department_code": "RAILWAYS", "input_mode": "text", "notes": "Railway halt issue (Tamil)"},

    # 2. Roads — Potholes and damaged roads
    {"case_code": "TC-RDS-EN", "text": "There are deep potholes and damaged road surface on the main street causing accidents.", "expected_language": "en", "expected_category": "roads", "expected_department_code": "ROADS", "input_mode": "text", "notes": "Road potholes (English)"},
    {"case_code": "TC-RDS-TE", "text": "మా వీధిలో రోడ్డు మొత్తం పెద్ద గుంతలు పడి చాలా దెబ్బతింది.", "expected_language": "te", "expected_category": "roads", "expected_department_code": "ROADS", "input_mode": "text", "notes": "Road potholes (Telugu)"},
    {"case_code": "TC-RDS-HI", "text": "हमारे इलाके में मुख्य सड़क पर बहुत बड़े गड्ढे हैं और सड़क टूटी हुई है।", "expected_language": "hi", "expected_category": "roads", "expected_department_code": "ROADS", "input_mode": "text", "notes": "Road potholes (Hindi)"},
    {"case_code": "TC-RDS-TA", "text": "எங்கள் பகுதியில் சாலையில் பெரிய குழிகள் உள்ளன, உடனடியாக சீரமைக்க வேண்டும்.", "expected_language": "ta", "expected_category": "roads", "expected_department_code": "ROADS", "input_mode": "text", "notes": "Road potholes (Tamil)"},

    # 3. Water Supply — No water supply
    {"case_code": "TC-WTR-EN", "text": "There has been no drinking water supply in our locality for three days.", "expected_language": "en", "expected_category": "water_supply", "expected_department_code": "WATER_SUPPLY", "input_mode": "text", "notes": "Water outage (English)"},
    {"case_code": "TC-WTR-TE", "text": "మా ప్రాంతంలో మూడు రోజులుగా నీటి సరఫరా లేదు, తాగునీటి సమస్య తీవ్రంగా ఉంది.", "expected_language": "te", "expected_category": "water_supply", "expected_department_code": "WATER_SUPPLY", "input_mode": "text", "notes": "Water outage (Telugu)"},
    {"case_code": "TC-WTR-HI", "text": "हमारे इलाके में तीन दिन से पीने के पानी की आपूर्ति नहीं हो रही है।", "expected_language": "hi", "expected_category": "water_supply", "expected_department_code": "WATER_SUPPLY", "input_mode": "text", "notes": "Water outage (Hindi)"},
    {"case_code": "TC-WTR-TA", "text": "எங்கள் தெருவில் மூன்று நாட்களாக குடிநீர் வரவில்லை, தண்ணீர் கடுமையான தட்டுப்பாடு.", "expected_language": "ta", "expected_category": "water_supply", "expected_department_code": "WATER_SUPPLY", "input_mode": "text", "notes": "Water outage (Tamil)"},
    {"case_code": "TC-WTR-KN", "text": "ನಮ್ಮ ಪ್ರದೇಶದಲ್ಲಿ ಮೂರು ದಿನಗಳಿಂದ ಕುಡಿಯುವ ನೀರು ಬರುತ್ತಿಲ್ಲ.", "expected_language": "kn", "expected_category": "water_supply", "expected_department_code": "WATER_SUPPLY", "input_mode": "text", "notes": "Water outage (Kannada)"},
    {"case_code": "TC-WTR-ML", "text": "ഞങ്ങളുടെ പ്രദേശത്ത് മൂന്ന് ദിവസമായി കുടിവെള്ളം ലഭിക്കുന്നില്ല.", "expected_language": "ml", "expected_category": "water_supply", "expected_department_code": "WATER_SUPPLY", "input_mode": "text", "notes": "Water outage (Malayalam)"},
    {"case_code": "TC-WTR-MR", "text": "आमच्या भागात तीन दिवसांपासून पाणीपुरवठा नाही आहे.", "expected_language": "mr", "expected_category": "water_supply", "expected_department_code": "WATER_SUPPLY", "input_mode": "text", "notes": "Water outage (Marathi)"},
    {"case_code": "TC-WTR-BN", "text": "আমাদের এলাকায় তিন দিন ধরে পানীয় জল সরবরাহ নেই।", "expected_language": "bn", "expected_category": "water_supply", "expected_department_code": "WATER_SUPPLY", "input_mode": "text", "notes": "Water outage (Bengali)"},
    {"case_code": "TC-WTR-GU", "text": "અમારા વિસ્તારમાં ત્રણ દિવસથી પીવાનું પાણી આવતું નથી.", "expected_language": "gu", "expected_category": "water_supply", "expected_department_code": "WATER_SUPPLY", "input_mode": "text", "notes": "Water outage (Gujarati)"},
    {"case_code": "TC-WTR-PA", "text": "ਸਾਡੇ ਇਲਾਕੇ ਵਿੱਚ ਤਿੰਨ ਦਿਨਾਂ ਤੋਂ ਪਾਣੀ ਨਹੀਂ ਆ ਰਿਹਾ।", "expected_language": "pa", "expected_category": "water_supply", "expected_department_code": "WATER_SUPPLY", "input_mode": "text", "notes": "Water outage (Punjabi)"},
    {"case_code": "TC-WTR-UR", "text": "ہمارے علاقے میں تین دن سے پانی نہیں آ رہا ہے۔", "expected_language": "ur", "expected_category": "water_supply", "expected_department_code": "WATER_SUPPLY", "input_mode": "text", "notes": "Water outage (Urdu)"},
    {"case_code": "TC-WTR-OR", "text": "ଆମ ଅଞ୍ଚଳରେ ତିନି ଦିନ ହେଲା ପାନୀୟ ଜଳ ଆସୁନାହିଁ।", "expected_language": "or", "expected_category": "water_supply", "expected_department_code": "WATER_SUPPLY", "input_mode": "text", "notes": "Water outage (Odia)"},
    {"case_code": "TC-WTR-AS", "text": "আমাৰ অঞ্চলত তিনি দিন ধৰি পানী সৰবৰাহ নাই।", "expected_language": "as", "expected_category": "water_supply", "expected_department_code": "WATER_SUPPLY", "input_mode": "text", "notes": "Water outage (Assamese)"},

    # 4. Electricity — Frequent power cuts
    {"case_code": "TC-ELC-EN", "text": "Frequent power cuts and electricity outages are happening daily due to a faulty transformer.", "expected_language": "en", "expected_category": "electricity", "expected_department_code": "ELECTRICITY", "input_mode": "text", "notes": "Power cuts (English)"},
    {"case_code": "TC-ELC-TE", "text": "మా వీధిలో రోజుకు నాలుగు సార్లు కరెంట్ పోతోంది, విద్యుత్ ట్రాన్స్ఫార్మర్ పాడైపోయింది.", "expected_language": "te", "expected_category": "electricity", "expected_department_code": "ELECTRICITY", "input_mode": "text", "notes": "Power cuts (Telugu)"},
    {"case_code": "TC-ELC-HI", "text": "हमारे मोहल्ले में बार-बार बिजली कटौती हो रही है और ट्रांसफार्मर खराब है।", "expected_language": "hi", "expected_category": "electricity", "expected_department_code": "ELECTRICITY", "input_mode": "text", "notes": "Power cuts (Hindi)"},

    # 5. Sanitation — Garbage collection failure
    {"case_code": "TC-SAN-EN", "text": "Garbage has not been collected for four days and overflowing dustbins cause foul smell.", "expected_language": "en", "expected_category": "sanitation", "expected_department_code": "SANITATION", "input_mode": "text", "notes": "Garbage failure (English)"},
    {"case_code": "TC-SAN-TE", "text": "మా వీధిలో నాలుగు రోజులుగా చెత్త ఎత్తడం లేదు, దుర్వాసన భరించలేకపోతున్నాము.", "expected_language": "te", "expected_category": "sanitation", "expected_department_code": "SANITATION", "input_mode": "text", "notes": "Garbage failure (Telugu)"},
    {"case_code": "TC-SAN-HI", "text": "हमारे इलाके में तीन दिन से कचरा नहीं उठाया गया है और बहुत बदबू आ रही है।", "expected_language": "hi", "expected_category": "sanitation", "expected_department_code": "SANITATION", "input_mode": "text", "notes": "Garbage failure (Hindi)"},

    # 6. Drainage — Overflowing drainage
    {"case_code": "TC-DRN-EN", "text": "Sewage drainage is overflowing onto the road with an open manhole near the junction.", "expected_language": "en", "expected_category": "drainage", "expected_department_code": "DRAINAGE", "input_mode": "text", "notes": "Overflowing drainage (English)"},
    {"case_code": "TC-DRN-TE", "text": "డ్రైనేజీ పొంగి మురుగునీరు రోడ్డుపైకి వస్తోంది, మ్యాన్‌హోల్ తెరిచి ఉంది.", "expected_language": "te", "expected_category": "drainage", "expected_department_code": "DRAINAGE", "input_mode": "text", "notes": "Overflowing drainage (Telugu)"},
    {"case_code": "TC-DRN-HI", "text": "नाली जाम होने से सीवेज ओवरफ्लो हो रहा है और खुला मैनहोल खतरनाक है।", "expected_language": "hi", "expected_category": "drainage", "expected_department_code": "DRAINAGE", "input_mode": "text", "notes": "Overflowing drainage (Hindi)"},

    # 7. Public Health — Public health facility problems
    {"case_code": "TC-HLT-EN", "text": "Severe mosquito breeding and rising dengue fever cases near the local public health clinic.", "expected_language": "en", "expected_category": "public_health", "expected_department_code": "PUBLIC_HEALTH", "input_mode": "text", "notes": "Public health issue (English)"},
    {"case_code": "TC-HLT-TE", "text": "మా ప్రాంతంలో దోమలు పెరిగి డెంగ్యూ జ్వరం కేసులు వస్తున్నాయి, ఆరోగ్య కేంద్రంలో మందులు లేవు.", "expected_language": "te", "expected_category": "public_health", "expected_category_alt": "public_health", "expected_department_code": "PUBLIC_HEALTH", "input_mode": "text", "notes": "Public health issue (Telugu)"},
    {"case_code": "TC-HLT-HI", "text": "हमारे क्षेत्र में मच्छर बहुत बढ़ गए हैं और डेंगू बुखार फैल रहा है, स्वास्थ्य केंद्र में डॉक्टर नहीं हैं।", "expected_language": "hi", "expected_category": "public_health", "expected_department_code": "PUBLIC_HEALTH", "input_mode": "text", "notes": "Public health issue (Hindi)"},

    # 8. Street Lighting — Non-functional streetlights
    {"case_code": "TC-STL-EN", "text": "Street lights are not working along the dark street lane for five days.", "expected_language": "en", "expected_category": "street_lighting", "expected_department_code": "STREET_LIGHTING", "input_mode": "text", "notes": "Streetlight outage (English)"},
    {"case_code": "TC-STL-TE", "text": "మా వీధిలో వీధి దీపాలు వెలగడం లేదు, రాత్రి వేళల్లో చాలా చీకటిగా ఉంటోంది.", "expected_language": "te", "expected_category": "street_lighting", "expected_department_code": "STREET_LIGHTING", "input_mode": "text", "notes": "Streetlight outage (Telugu)"},
    {"case_code": "TC-STL-HI", "text": "हमारी गली में स्ट्रीट लाइट खराब है और रात में पूरा अंधेरा रहता है।", "expected_language": "hi", "expected_category": "street_lighting", "expected_department_code": "STREET_LIGHTING", "input_mode": "text", "notes": "Streetlight outage (Hindi)"},

    # 9. Public Transport — Buses not arriving
    {"case_code": "TC-TRN-EN", "text": "City RTC buses are not arriving on schedule at the bus stop leaving office commuters stranded.", "expected_language": "en", "expected_category": "public_transport", "expected_department_code": "PUBLIC_TRANSPORT", "input_mode": "text", "notes": "Bus service failure (English)"},
    {"case_code": "TC-TRN-TE", "text": "మా రూట్‌లో ఆర్టీసీ బస్సులు సమయానికి రావడం లేదు, బస్ స్టాప్‌లో గంటల తరబడి వేచి ఉంటున్నాము.", "expected_language": "te", "expected_category": "public_transport", "expected_department_code": "PUBLIC_TRANSPORT", "input_mode": "text", "notes": "Bus service failure (Telugu)"},
    {"case_code": "TC-TRN-HI", "text": "हमारे इलाके में सिटी बस समय पर नहीं आ रही है और बस स्टॉप पर लंबी भीड़ लग रही है।", "expected_language": "hi", "expected_category": "public_transport", "expected_department_code": "PUBLIC_TRANSPORT", "input_mode": "text", "notes": "Bus service failure (Hindi)"},

    # 10. Traffic & Road Safety — Dangerous traffic conditions
    {"case_code": "TC-TRF-EN", "text": "Dangerous traffic conditions with a broken traffic signal and wrong side driving at the crossing.", "expected_language": "en", "expected_category": "traffic_safety", "expected_department_code": "TRAFFIC_POLICE", "input_mode": "text", "notes": "Traffic safety (English)"},
    {"case_code": "TC-TRF-TE", "text": "కూడలిలో ట్రాఫిక్ సిగ్నల్ పనిచేయడం లేదు, ప్రమాదకరమైన ట్రాఫిక్ వల్ల ప్రమాదాలు జరుగుతున్నాయి.", "expected_language": "te", "expected_category": "traffic_safety", "expected_department_code": "TRAFFIC_POLICE", "input_mode": "text", "notes": "Traffic safety (Telugu)"},
    {"case_code": "TC-TRF-HI", "text": "चौराहे पर ट्रैफिक सिग्नल खराब है और तेज रफ्तार के कारण खतरनाक ट्रैफिक की स्थिति है।", "expected_language": "hi", "expected_category": "traffic_safety", "expected_department_code": "TRAFFIC_POLICE", "input_mode": "text", "notes": "Traffic safety (Hindi)"},

    # 11. Government Service Issues — Delays in public services
    {"case_code": "TC-GOV-EN", "text": "My ration card and birth certificate application is pending for three months due to delay in government services.", "expected_language": "en", "expected_category": "government_services", "expected_department_code": "GOVT_SERVICES", "input_mode": "text", "notes": "Govt service delay (English)"},
    {"case_code": "TC-GOV-TE", "text": "ప్రభుత్వ సేవలలో తీవ్ర ఆలస్యం జరుగుతోంది, రేషన్ కార్డ్ మరియు పెన్షన్ దరఖాస్తు పెండింగ్‌లో ఉంది.", "expected_language": "te", "expected_category": "government_services", "expected_department_code": "GOVT_SERVICES", "input_mode": "text", "notes": "Govt service delay (Telugu)"},
    {"case_code": "TC-GOV-HI", "text": "सरकारी सेवाओं में बहुत देरी हो रही है, मेरा राशन कार्ड और पेंशन आवेदन लंबित है।", "expected_language": "hi", "expected_category": "government_services", "expected_department_code": "GOVT_SERVICES", "input_mode": "text", "notes": "Govt service delay (Hindi)"},

    # 12. Environmental Issues — Pollution and environmental complaints
    {"case_code": "TC-ENV-EN", "text": "Severe air pollution caused by toxic factory smoke and illegal waste burning near residential blocks.", "expected_language": "en", "expected_category": "environmental", "expected_department_code": "ENVIRONMENT", "input_mode": "text", "notes": "Air pollution (English)"},
    {"case_code": "TC-ENV-TE", "text": "ఫ్యాక్టరీ వ్యర్థాలు మరియు పొగ వల్ల తీవ్రమైన వాయు కాలుష్యం ఏర్పడింది.", "expected_language": "te", "expected_category": "environmental", "expected_department_code": "ENVIRONMENT", "input_mode": "text", "notes": "Air pollution (Telugu)"},
    {"case_code": "TC-ENV-HI", "text": "फैक्ट्री के धुएं और कचरा जलाने से हमारे क्षेत्र में भारी वायु प्रदूषण फैल रहा है।", "expected_language": "hi", "expected_category": "environmental", "expected_department_code": "ENVIRONMENT", "input_mode": "text", "notes": "Air pollution (Hindi)"},

    # 13. Public Safety — Unsafe public infrastructure
    {"case_code": "TC-SAF-EN", "text": "Unsafe public building structure poses a collapse danger to citizens and requires immediate police safety action.", "expected_language": "en", "expected_category": "public_safety", "expected_department_code": "PUBLIC_SAFETY", "input_mode": "text", "notes": "Public safety hazard (English)"},
    {"case_code": "TC-SAF-TE", "text": "అసురక్షిత నిర్మాణం కూలిపోయే ప్రమాదం ఉంది, ప్రజా భద్రత కోసం వెంటనే పోలీసు గస్తీ ఏర్పాటు చేయాలి.", "expected_language": "te", "expected_category": "public_safety", "expected_department_code": "PUBLIC_SAFETY", "input_mode": "text", "notes": "Public safety hazard (Telugu)"},
    {"case_code": "TC-SAF-HI", "text": "असुरक्षित इमारत के गिरने का खतरा है और चोरी की घटनाएं बढ़ रही हैं, सार्वजनिक सुरक्षा जरूरी है।", "expected_language": "hi", "expected_category": "public_safety", "expected_department_code": "PUBLIC_SAFETY", "input_mode": "text", "notes": "Public safety hazard (Hindi)"},

    # 14. Parks & Public Spaces — Poor maintenance of public parks
    {"case_code": "TC-PRK-EN", "text": "Poor maintenance of the public park with broken benches, overgrown grass, and damaged playground swings.", "expected_language": "en", "expected_category": "parks_public_spaces", "expected_department_code": "PARKS_RECREATION", "input_mode": "text", "notes": "Park maintenance (English)"},
    {"case_code": "TC-PRK-TE", "text": "మా ప్రాంతంలోని ప్రజా పార్కు నిర్వహణ సరిగా లేదు, బెంచీలు మరియు ఆటస్థలం పాడయ్యాయి.", "expected_language": "te", "expected_category": "parks_public_spaces", "expected_department_code": "PARKS_RECREATION", "input_mode": "text", "notes": "Park maintenance (Telugu)"},
    {"case_code": "TC-PRK-HI", "text": "सार्वजनिक पार्क की देखभाल नहीं हो रही है, झूले टूटे हैं और वॉकिंग ट्रैक खराब है।", "expected_language": "hi", "expected_category": "parks_public_spaces", "expected_department_code": "PARKS_RECREATION", "input_mode": "text", "notes": "Park maintenance (Hindi)"},
]
