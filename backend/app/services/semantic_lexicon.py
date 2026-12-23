"""Expanded 16-category multilingual concept lexicon and TF-IDF semantic prototypes.

Covers all 13 supported languages:
English (en), Telugu (te), Hindi (hi), Tamil (ta), Kannada (kn), Malayalam (ml),
Marathi (mr), Bengali (bn), Gujarati (gu), Punjabi (pa), Urdu (ur), Odia (or),
and Assamese (as).

Combines:
1. Multilingual phrase & root-concept lexicon (weighted concepts)
2. In-memory scikit-learn TF-IDF (word + char_wb n-gram) semantic similarity
   for paraphrased, inflected, and mixed-language complaints.

NOTE: Explicitly a deterministic local MVP engine (zero paid APIs) — not a
deployed LLM. Swap behind the same service interface when a transformer or LLM
endpoint is deployed.
"""

from __future__ import annotations

from typing import Any

CATEGORIES_16: list[str] = [
    "water_supply",
    "roads",
    "electricity",
    "sanitation",
    "drainage",
    "public_health",
    "street_lighting",
    "railways",
    "public_transport",
    "traffic_safety",
    "government_services",
    "public_infrastructure",
    "environmental",
    "public_safety",
    "parks_public_spaces",
    "other",
]

CATEGORY_LABELS_16: dict[str, str] = {
    "water_supply": "Water Supply",
    "roads": "Roads",
    "electricity": "Electricity",
    "sanitation": "Sanitation",
    "drainage": "Drainage",
    "public_health": "Public Health",
    "street_lighting": "Street Lighting",
    "railways": "Railways & Railway Services",
    "public_transport": "Public Transport",
    "traffic_safety": "Traffic & Road Safety",
    "government_services": "Government Service Issues",
    "public_infrastructure": "Public Infrastructure",
    "environmental": "Environmental Issues",
    "public_safety": "Public Safety",
    "parks_public_spaces": "Parks & Public Spaces",
    "other": "Other",
}

# Authority hints for cross-jurisdiction safeguards
CATEGORY_AUTHORITY_CODE: dict[str, str] = {
    "water_supply": "WATER_SUPPLY",
    "roads": "ROADS",
    "electricity": "ELECTRICITY",
    "sanitation": "SANITATION",
    "drainage": "DRAINAGE",
    "public_health": "PUBLIC_HEALTH",
    "street_lighting": "STREET_LIGHTING",
    "railways": "RAILWAYS",
    "public_transport": "PUBLIC_TRANSPORT",
    "traffic_safety": "TRAFFIC_POLICE",
    "government_services": "GOVT_SERVICES",
    "public_infrastructure": "PUBLIC_INFRASTRUCTURE",
    "environmental": "ENVIRONMENT",
    "public_safety": "PUBLIC_SAFETY",
    "parks_public_spaces": "PARKS_RECREATION",
    "other": "GENERAL_ADMIN",
}

# Concept entries for the 8 new categories across all 13 languages
NEW_CATEGORY_LEXICON: dict[str, list[tuple[str, str, float]]] = {
    "railways": [
        # English
        ("railway", "railway_service", 3.6),
        ("railways", "railway_service", 3.6),
        ("train not stopping", "train_halt_issue", 4.0),
        ("trains not stopping", "train_halt_issue", 4.0),
        ("train halt", "train_halt_issue", 3.8),
        ("express train", "train_service", 3.5),
        ("passenger train", "train_service", 3.5),
        ("train delay", "train_delay", 3.5),
        ("train", "railway_service", 3.0),
        ("trains", "railway_service", 3.0),
        ("railway station", "railway_station", 3.9),
        ("platform", "railway_station", 2.4),
        ("rail track", "railway_safety", 3.6),
        ("level crossing", "railway_safety", 3.6),
        ("irctc", "railway_ticketing", 3.2),
        ("ticket counter", "railway_ticketing", 2.8),
        ("coach", "railway_coach", 2.2),
        ("loco", "railway_service", 2.2),
        # Telugu
        ("రైలు", "railway_service", 3.6),
        ("రైళ్లు", "railway_service", 3.6),
        ("రైల్వే", "railway_service", 3.8),
        ("రైల్వే స్టేషన్", "railway_station", 4.0),
        ("ఆగడం లేదు", "train_halt_issue", 2.6),
        ("స్టాపింగ్ లేదు", "train_halt_issue", 3.2),
        ("రైలు ఆలస్యం", "train_delay", 3.8),
        ("ప్లాట్‌ఫాం", "railway_station", 2.9),
        ("రైలు పట్టాలు", "railway_safety", 3.8),
        # Hindi
        ("रेलवे", "railway_service", 3.8),
        ("रेलवे स्टेशन", "railway_station", 4.0),
        ("ट्रेन", "railway_service", 3.6),
        ("ट्रेनें", "railway_service", 3.6),
        ("रेलगाड़ी", "railway_service", 3.6),
        ("रुक नहीं रही", "train_halt_issue", 3.0),
        ("स्टॉप नहीं", "train_halt_issue", 3.2),
        ("ठहराव", "train_halt_issue", 3.1),
        ("प्लेटफार्म", "railway_station", 2.9),
        ("पटरी", "railway_safety", 3.4),
        # Tamil
        ("ரயில்", "railway_service", 3.6),
        ("ரயில்கள்", "railway_service", 3.6),
        ("ரயில்வே", "railway_service", 3.8),
        ("ரயில் நிலையம்", "railway_station", 4.0),
        ("நிற்பதில்லை", "train_halt_issue", 3.0),
        ("தாமதம்", "train_delay", 2.0),
        # Kannada / Malayalam / Marathi / Bengali / Gujarati / Punjabi / Urdu / Odia / Assamese
        ("ರೈಲು", "railway_service", 3.6),
        ("ರೈಲ್ವೆ", "railway_service", 3.8),
        ("ട്രെയിൻ", "railway_service", 3.6),
        ("റെയിൽവേ", "railway_service", 3.8),
        ("रेल्वे", "railway_service", 3.8),
        ("ट्रेन थांबत", "train_halt_issue", 3.8),
        ("ট্রেন", "railway_service", 3.6),
        ("রেলওয়ে", "railway_service", 3.8),
        ("ટ્રેન", "railway_service", 3.6),
        ("રેલવે", "railway_service", 3.8),
        ("ਰੇਲ", "railway_service", 3.6),
        ("ਟਰੇਨ", "railway_service", 3.6),
        ("ٹرین", "railway_service", 3.6),
        ("ریلوے", "railway_service", 3.8),
        ("ରେଳ", "railway_service", 3.6),
        ("ଟ୍ରେନ", "railway_service", 3.6),
        ("ৰেল", "railway_service", 3.6),
        ("ৰেলৱে", "railway_service", 3.8),
    ],
    "public_transport": [
        # English
        ("bus not arriving", "bus_service_failure", 3.9),
        ("buses not arriving", "bus_service_failure", 3.9),
        ("bus service", "bus_service_failure", 3.6),
        ("bus delay", "bus_service_failure", 3.6),
        ("bus stop", "bus_stop_issue", 3.3),
        ("bus stand", "bus_stop_issue", 3.3),
        ("city bus", "bus_service_failure", 3.6),
        ("rtc bus", "bus_service_failure", 3.8),
        ("metro rail", "metro_service", 3.6),
        ("metro delay", "metro_service", 3.6),
        ("public transport", "public_transit", 3.6),
        ("cancelled bus", "bus_service_failure", 3.8),
        ("no buses", "bus_service_failure", 3.8),
        ("buses", "bus_service_failure", 2.9),
        ("bus", "bus_service_failure", 2.6),
        ("auto stand", "public_transit", 2.5),
        # Telugu
        ("బస్సు", "bus_service_failure", 3.4),
        ("బస్సులు", "bus_service_failure", 3.6),
        ("బస్సు రావడం లేదు", "bus_service_failure", 3.9),
        ("బస్ స్టాప్", "bus_stop_issue", 3.5),
        ("ఆర్టీసీ", "bus_service_failure", 3.6),
        ("మెట్రో", "metro_service", 3.3),
        ("ప్రజా రవాణా", "public_transit", 3.7),
        # Hindi
        ("बस", "bus_service_failure", 3.2),
        ("बसें", "bus_service_failure", 3.4),
        ("बस नहीं आ रही", "bus_service_failure", 3.9),
        ("बस स्टॉप", "bus_stop_issue", 3.5),
        ("सिटी बस", "bus_service_failure", 3.7),
        ("सार्वजनिक परिवहन", "public_transit", 3.7),
        ("मेट्रो", "metro_service", 3.3),
        # Tamil
        ("பேருந்து", "bus_service_failure", 3.5),
        ("பஸ்", "bus_service_failure", 3.2),
        ("பேருந்து வரவில்லை", "bus_service_failure", 3.9),
        ("பேருந்து நிறுத்தம்", "bus_stop_issue", 3.5),
        # Kannada / Malayalam / Marathi / Bengali / Gujarati / Punjabi / Urdu / Odia / Assamese
        ("ಬಸ್", "bus_service_failure", 3.3),
        ("ബസ്", "bus_service_failure", 3.3),
        ("बस सेवा", "bus_service_failure", 3.6),
        ("বাস", "bus_service_failure", 3.3),
        ("બસ", "bus_service_failure", 3.3),
        ("ਬੱਸ", "bus_service_failure", 3.3),
        ("بس", "bus_service_failure", 3.3),
        ("ବସ୍", "bus_service_failure", 3.3),
        ("বাছ", "bus_service_failure", 3.2),
    ],
    "traffic_safety": [
        # English
        ("traffic signal", "traffic_signal_fault", 3.8),
        ("traffic light", "traffic_signal_fault", 3.8),
        ("traffic jam", "traffic_congestion", 3.6),
        ("dangerous traffic", "traffic_hazard", 3.9),
        ("wrong side", "rash_driving", 3.5),
        ("rash driving", "rash_driving", 3.7),
        ("overspeeding", "rash_driving", 3.6),
        ("zebra crossing", "pedestrian_safety", 3.5),
        ("accident prone", "traffic_hazard", 3.6),
        ("traffic police", "traffic_enforcement", 3.5),
        ("signal not working", "traffic_signal_fault", 3.8),
        ("traffic", "traffic_hazard", 2.9),
        # Telugu
        ("ట్రాఫిక్", "traffic_hazard", 3.5),
        ("ట్రాఫిక్ సిగ్నల్", "traffic_signal_fault", 3.9),
        ("ప్రమాదకరమైన ట్రాఫిక్", "traffic_hazard", 4.0),
        ("ట్రాఫిక్ జామ్", "traffic_congestion", 3.7),
        ("అతివేగం", "rash_driving", 3.5),
        ("రాంగ్ రూట్", "rash_driving", 3.4),
        # Hindi
        ("ट्रैफिक", "traffic_hazard", 3.5),
        ("ट्रैफिक सिग्नल", "traffic_signal_fault", 3.9),
        ("खतरनाक ट्रैफिक", "traffic_hazard", 4.0),
        ("ट्रैफिक जाम", "traffic_congestion", 3.7),
        ("तेज रफ्तार", "rash_driving", 3.5),
        ("रॉन्ग साइड", "rash_driving", 3.5),
        # Tamil
        ("போக்குவரத்து", "traffic_hazard", 3.6),
        ("சிக்னல்", "traffic_signal_fault", 3.3),
        ("டிராஃபிக்", "traffic_hazard", 3.4),
        # Kannada / Malayalam / Marathi / Bengali / Gujarati / Punjabi / Urdu / Odia / Assamese
        ("ಟ್ರಾಫಿಕ್", "traffic_hazard", 3.5),
        ("ട്രാഫിക്", "traffic_hazard", 3.5),
        ("वाहतूक", "traffic_hazard", 3.6),
        ("যানজট", "traffic_congestion", 3.6),
        ("ট্রাফিক", "traffic_hazard", 3.5),
        ("ટ્રાફિક", "traffic_hazard", 3.5),
        ("ਟ੍ਰੈਫਿਕ", "traffic_hazard", 3.5),
        ("ٹریفک", "traffic_hazard", 3.5),
        ("ଟ୍ରାଫିକ୍", "traffic_hazard", 3.5),
        ("যান-জঁট", "traffic_congestion", 3.6),
    ],
    "government_services": [
        # English
        ("ration card", "govt_document_delay", 3.8),
        ("birth certificate", "govt_document_delay", 3.8),
        ("death certificate", "govt_document_delay", 3.8),
        ("caste certificate", "govt_document_delay", 3.8),
        ("income certificate", "govt_document_delay", 3.8),
        ("pension delay", "welfare_delay", 3.8),
        ("pension", "welfare_delay", 3.3),
        ("e-seva", "govt_portal_issue", 3.7),
        ("meeseva", "govt_portal_issue", 3.7),
        ("government service", "govt_service_delay", 3.8),
        ("government office", "govt_service_delay", 3.4),
        ("application pending", "govt_service_delay", 3.6),
        ("certificate delay", "govt_document_delay", 3.8),
        ("delay in public service", "govt_service_delay", 3.9),
        ("aadhaar", "govt_document_delay", 3.3),
        ("passport", "govt_document_delay", 3.2),
        # Telugu
        ("రేషన్ కార్డ్", "govt_document_delay", 3.9),
        ("పెన్షన్", "welfare_delay", 3.6),
        ("మీసేవ", "govt_portal_issue", 3.8),
        ("ప్రభుత్వ సేవ", "govt_service_delay", 3.8),
        ("ప్రభుత్వ సేవలలో ఆలస్యం", "govt_service_delay", 4.0),
        ("సర్టిఫికేట్", "govt_document_delay", 3.6),
        ("ధృవీకరణ పత్రం", "govt_document_delay", 3.7),
        ("దరఖాస్తు పెండింగ్", "govt_service_delay", 3.7),
        # Hindi
        ("राशन कार्ड", "govt_document_delay", 3.9),
        ("पेंशन", "welfare_delay", 3.6),
        ("जन्म प्रमाण पत्र", "govt_document_delay", 3.9),
        ("प्रमाण पत्र", "govt_document_delay", 3.6),
        ("सरकारी सेवा", "govt_service_delay", 3.8),
        ("सरकारी दफ्तर", "govt_service_delay", 3.5),
        ("देरी", "govt_service_delay", 2.1),
        ("आवेदन लंबित", "govt_service_delay", 3.8),
        # Tamil
        ("ரேஷன் கார்டு", "govt_document_delay", 3.9),
        ("ஓய்வூதியம்", "welfare_delay", 3.6),
        ("அரசு சேவை", "govt_service_delay", 3.8),
        ("சான்றிதழ்", "govt_document_delay", 3.6),
        # Kannada / Malayalam / Marathi / Bengali / Gujarati / Punjabi / Urdu / Odia / Assamese
        ("ರೇಷನ್ ಕಾರ್ಡ್", "govt_document_delay", 3.8),
        ("റേഷൻ കാർഡ്", "govt_document_delay", 3.8),
        ("रेशन कार्ड", "govt_document_delay", 3.8),
        ("সরকারি সেবা", "govt_service_delay", 3.8),
        ("রেশন কার্ড", "govt_document_delay", 3.8),
        ("રેશન કાર્ડ", "govt_document_delay", 3.8),
        ("ਰਾਸ਼ਨ ਕਾਰਡ", "govt_document_delay", 3.8),
        ("راشن کارڈ", "govt_document_delay", 3.8),
        ("ସରକାରୀ ସେବା", "govt_service_delay", 3.8),
        ("চৰকাৰী সেৱা", "govt_service_delay", 3.8),
    ],
    "public_infrastructure": [
        # English
        ("flyover", "bridge_infrastructure", 3.6),
        ("bridge", "bridge_infrastructure", 3.4),
        ("foot over bridge", "bridge_infrastructure", 3.7),
        ("public building", "civic_building_issue", 3.5),
        ("government building", "civic_building_issue", 3.5),
        ("retaining wall", "structural_damage", 3.6),
        ("cracked wall", "structural_damage", 3.5),
        ("culvert", "structural_damage", 3.4),
        ("community hall", "civic_building_issue", 3.4),
        ("public infrastructure", "structural_damage", 3.8),
        ("building crack", "structural_damage", 3.5),
        ("construction hazard", "structural_damage", 3.4),
        # Telugu
        ("వంతెన", "bridge_infrastructure", 3.6),
        ("ఫ్లైఓవర్", "bridge_infrastructure", 3.7),
        ("ప్రభుత్వ భవనం", "civic_building_issue", 3.6),
        ("మౌలిక సదుపాయాలు", "structural_damage", 3.7),
        ("గోడ పగుళ్లు", "structural_damage", 3.6),
        # Hindi
        ("पुल", "bridge_infrastructure", 3.5),
        ("फ्लाईओवर", "bridge_infrastructure", 3.7),
        ("सरकारी भवन", "civic_building_issue", 3.6),
        ("सार्वजनिक ढांचा", "structural_damage", 3.8),
        ("दीवार में दरार", "structural_damage", 3.6),
        # Tamil / Kannada / Malayalam / Marathi / Bengali / Gujarati / Urdu
        ("பாலம்", "bridge_infrastructure", 3.6),
        ("மேம்பாலம்", "bridge_infrastructure", 3.7),
        ("ಸೇತುವೆ", "bridge_infrastructure", 3.6),
        ("പാലം", "bridge_infrastructure", 3.6),
        ("पूल", "bridge_infrastructure", 3.5),
        ("সেতু", "bridge_infrastructure", 3.5),
        ("પુલ", "bridge_infrastructure", 3.5),
        ("پل", "bridge_infrastructure", 3.4),
    ],
    "environmental": [
        # English
        ("air pollution", "air_pollution", 3.9),
        ("water pollution", "water_pollution", 3.9),
        ("noise pollution", "noise_pollution", 3.8),
        ("pollution", "pollution_general", 3.6),
        ("factory smoke", "industrial_emission", 3.9),
        ("industrial waste", "industrial_emission", 3.9),
        ("chemical waste", "industrial_emission", 3.9),
        ("toxic smoke", "air_pollution", 3.8),
        ("burning garbage", "waste_burning", 3.7),
        ("burning waste", "waste_burning", 3.7),
        ("lake pollution", "water_pollution", 3.8),
        ("deforestation", "tree_cutting", 3.6),
        ("illegal tree cutting", "tree_cutting", 3.7),
        ("smoke", "air_pollution", 2.9),
        ("emission", "industrial_emission", 3.2),
        # Telugu
        ("కాలుష్యం", "pollution_general", 3.8),
        ("వాయు కాలుష్యం", "air_pollution", 4.0),
        ("నీటి కాలుష్యం", "water_pollution", 4.0),
        ("శబ్ద కాలుష్యం", "noise_pollution", 3.9),
        ("పొగ", "air_pollution", 3.1),
        ("ఫ్యాక్టరీ వ్యర్థాలు", "industrial_emission", 3.9),
        ("చెట్లను నరకడం", "tree_cutting", 3.8),
        # Hindi
        ("प्रदूषण", "pollution_general", 3.8),
        ("वायु प्रदूषण", "air_pollution", 4.0),
        ("जल प्रदूषण", "water_pollution", 4.0),
        ("ध्वनि प्रदूषण", "noise_pollution", 3.9),
        ("धुआं", "air_pollution", 3.1),
        ("फैक्ट्री का धुआं", "industrial_emission", 3.9),
        ("कचरा जलाना", "waste_burning", 3.8),
        ("पर्यावरण", "pollution_general", 3.5),
        # Tamil
        ("மாசுபாடு", "pollution_general", 3.8),
        ("காற்று மாசு", "air_pollution", 3.9),
        ("புகை", "air_pollution", 3.1),
        ("சுற்றுச்சூழல்", "pollution_general", 3.6),
        # Kannada / Malayalam / Marathi / Bengali / Gujarati / Punjabi / Urdu / Odia / Assamese
        ("ಮಾಲಿನ್ಯ", "pollution_general", 3.8),
        ("മലിനീകരണം", "pollution_general", 3.8),
        ("प्रदूषण", "pollution_general", 3.8),
        ("দূষণ", "pollution_general", 3.8),
        ("પ્રદૂષણ", "pollution_general", 3.8),
        ("ਪ੍ਰਦੂਸ਼ਣ", "pollution_general", 3.8),
        ("آلودگی", "pollution_general", 3.8),
        ("ପ୍ରଦୂଷଣ", "pollution_general", 3.8),
        ("প্ৰদূষণ", "pollution_general", 3.8),
    ],
    "public_safety": [
        # English
        ("public safety", "public_safety_hazard", 3.8),
        ("unsafe", "unsafe_condition", 3.4),
        ("unsafe structure", "unsafe_structure", 3.9),
        ("unsafe building", "unsafe_structure", 3.9),
        ("building collapse", "unsafe_structure", 4.0),
        ("collapse risk", "unsafe_structure", 3.9),
        ("harassment", "security_risk", 3.7),
        ("eve teasing", "security_risk", 3.8),
        ("robbery", "security_risk", 3.8),
        ("theft", "security_risk", 3.6),
        ("crime", "security_risk", 3.6),
        ("police patrol", "security_risk", 3.7),
        ("anti-social", "security_risk", 3.5),
        ("fire hazard", "fire_safety", 3.9),
        ("emergency", "public_safety_hazard", 2.9),
        ("danger to life", "public_safety_hazard", 3.8),
        # Telugu
        ("ప్రజా భద్రత", "public_safety_hazard", 3.9),
        ("అసురక్షిత", "unsafe_condition", 3.6),
        ("కూలిపోయే ప్రమాదం", "unsafe_structure", 4.0),
        ("భద్రత లేదు", "security_risk", 3.7),
        ("దొంగతనం", "security_risk", 3.7),
        ("వేధింపులు", "security_risk", 3.7),
        ("పోలీసు గస్తీ", "security_risk", 3.8),
        # Hindi
        ("सार्वजनिक सुरक्षा", "public_safety_hazard", 3.9),
        ("असुरक्षित", "unsafe_condition", 3.6),
        ("असुरक्षित इमारत", "unsafe_structure", 4.0),
        ("गिरने का खतरा", "unsafe_structure", 3.9),
        ("चोरी", "security_risk", 3.7),
        ("छेड़छाड़", "security_risk", 3.8),
        ("पुलिस गश्त", "security_risk", 3.8),
        ("सुरक्षा खतरा", "public_safety_hazard", 3.9),
        # Tamil
        ("பொது பாதுகாப்பு", "public_safety_hazard", 3.9),
        ("பாதுகாப்பற்ற", "unsafe_condition", 3.6),
        ("திருட்டு", "security_risk", 3.7),
        ("காவல்துறை", "security_risk", 3.5),
        # Kannada / Malayalam / Marathi / Bengali / Gujarati / Urdu
        ("ಸಾರ್ವಜನಿಕ ಸುರಕ್ಷತೆ", "public_safety_hazard", 3.9),
        ("പൊതു സുരക്ഷ", "public_safety_hazard", 3.9),
        ("असुरक्षित इमारत", "unsafe_structure", 4.0),
        ("নিরাপত্তা", "security_risk", 3.4),
        ("સુરક્ષા", "security_risk", 3.4),
        ("سیکیورٹی", "security_risk", 3.5),
        ("غیر محفوظ", "unsafe_condition", 3.6),
    ],
    "parks_public_spaces": [
        # English
        ("public park", "park_maintenance", 3.9),
        ("park maintenance", "park_maintenance", 3.9),
        ("playground", "playground_issue", 3.8),
        ("broken bench", "park_maintenance", 3.7),
        ("benches", "park_maintenance", 3.3),
        ("walking track", "park_maintenance", 3.7),
        ("children play area", "playground_issue", 3.8),
        ("garden", "park_maintenance", 3.2),
        ("swings", "playground_issue", 3.4),
        ("overgrown grass", "park_maintenance", 3.6),
        ("park", "park_maintenance", 3.3),
        # Telugu
        ("పార్క్", "park_maintenance", 3.6),
        ("ఉద్యానవనం", "park_maintenance", 3.7),
        ("ఆటస్థలం", "playground_issue", 3.8),
        ("వాకింగ్ ట్రాక్", "park_maintenance", 3.7),
        ("బెంచీలు", "park_maintenance", 3.4),
        ("పార్కు నిర్వహణ", "park_maintenance", 3.9),
        # Hindi
        ("पार्क", "park_maintenance", 3.6),
        ("सार्वजनिक पार्क", "park_maintenance", 3.9),
        ("खेल का मैदान", "playground_issue", 3.8),
        ("बगीचा", "park_maintenance", 3.5),
        ("वॉकिंग ट्रैक", "park_maintenance", 3.7),
        ("झूले", "playground_issue", 3.5),
        ("पार्क की देखभाल", "park_maintenance", 3.9),
        # Tamil
        ("பூங்கா", "park_maintenance", 3.7),
        ("விளையாட்டு மைதானம்", "playground_issue", 3.8),
        # Kannada / Malayalam / Marathi / Bengali / Gujarati / Punjabi / Urdu / Odia / Assamese
        ("ಉದ್ಯಾನವನ", "park_maintenance", 3.7),
        ("പാർക്ക്", "park_maintenance", 3.6),
        ("उद्यान", "park_maintenance", 3.6),
        ("পার্ক", "park_maintenance", 3.6),
        ("બગીચો", "park_maintenance", 3.6),
        ("ਪਾਰਕ", "park_maintenance", 3.6),
        ("پارک", "park_maintenance", 3.6),
        ("ପାର୍କ", "park_maintenance", 3.6),
        ("উদ্যান", "park_maintenance", 3.6),
    ],
}

# Multilingual semantic prototype sentences for TF-IDF char/word cosine fallback & boosting
SEMANTIC_PROTOTYPES: dict[str, list[str]] = {
    "water_supply": [
        "no drinking water supply in locality for three days pipeline dry low pressure tanker",
        "మా ప్రాంతంలో మూడు రోజులుగా నీటి సరఫరా లేదు తాగునీరు రావడం లేదు",
        "हमारे इलाके में पीने का पानी नहीं आ रहा है पाइपलाइन सूखी है",
        "எங்கள் பகுதியில் குடிநீர் வரவில்லை தண்ணீர் தட்டுப்பாடு",
    ],
    "roads": [
        "deep potholes broken damaged road resurfacing needed footpath cracked",
        "మా వీధిలో రోడ్డు మొత్తం గుంతలు పడి ప్రయాణించడం కష్టంగా ఉంది",
        "सड़क टूटी हुई है और बड़े गड्ढे हो गए हैं मरम्मत चाहिए",
        "எங்கள் பகுதியில் சாலையில் பெரிய குழிகள் உள்ளன",
    ],
    "electricity": [
        "frequent power cuts electricity outage transformer fault live wire hazard voltage drop",
        "మా ప్రాంతంలో తరచుగా కరెంట్ పోతోంది విద్యుత్ సరఫరా లేదు ట్రాన్స్ఫార్మర్ సమస్య",
        "इलाके में बार बार बिजली कट रही है ट्रांसफार्मर खराब है",
        "மின்சாரம் அடிக்கடி துண்டிக்கப்படுகிறது மின் தடை",
    ],
    "sanitation": [
        "garbage not collected overflowing dustbin waste dumped foul smell street sweeping",
        "మా వీధిలో చెత్త ఎత్తడం లేదు దుర్వాసన వస్తోంది పారిశుధ్యం లోపం",
        "कई दिनों से कचरा नहीं उठाया गया कूड़ा फैला है बदबू आ रही है",
        "குப்பைகள் அகற்றப்படாமல் துர்நாற்றம் வீசுகிறது",
    ],
    "drainage": [
        "overflowing drainage blocked sewer line open manhole stagnant sewage waterlogging",
        "డ్రైనేజీ పొంగి మురుగునీరు రోడ్డుపైకి వస్తోంది మ్యాన్‌హోల్ తెరిచి ఉంది",
        "नाली जाम है सीवेज ओवरफ्लो हो रहा है खुला मैनहोल खतरनाक है",
        "சாக்கடை அடைப்பு கழிவுநீர் வழிந்தோடுகிறது",
    ],
    "public_health": [
        "public health clinic hospital shortage mosquito breeding dengue malaria fever fogging",
        "ప్రభుత్వ ఆసుపత్రి లో వైద్య సదుపాయాలు లేవు దోమలు పెరిగి డెంగ్యూ జ్వరాలు",
        "प्राथमिक स्वास्थ्य केंद्र में डॉक्टर नहीं हैं मच्छर और डेंगू बढ़ रहा है",
        "கொசு தொல்லை டெங்கு காய்ச்சல் அரசு மருத்துவமனை సమస్య",
    ],
    "street_lighting": [
        "street lights not working dark street lamp post led bulbs dead night safety",
        "వీధి దీపాలు వెలగడం లేదు రాత్రి చీకటిగా ఉండి భయంగా ఉంది",
        "सड़क की स्ट्रीट लाइट खराब है रात में पूरा अंधेरा रहता है",
        "தெரு விளக்குகள் எரியவில்லை இரவில் இருட்டாக உள்ளது",
    ],
    "railways": [
        "trains not stopping at railway station express train halt cancelled delay platform track",
        "మా స్టేషన్లో రైళ్లు ఆగడం లేదు రైల్వే సేవలలో తీవ్ర ఆలస్యం",
        "हमारे स्टेशन पर ट्रेनें नहीं रुक रही हैं रेलवे प्लेटफार्म पर असुविधा है",
        "எங்கள் ரயில் நிலையத்தில் ரயில்கள் நிற்பதில்லை ரயில்வே சேவை",
    ],
    "public_transport": [
        "city buses not arriving cancelled rtc bus route bus stop overcrowded metro delay",
        "మా రూట్‌లో ఆర్టీసీ బస్సులు సమయానికి రావడం లేదు ప్రయాణికులు ఇబ్బంది పడుతున్నారు",
        "सिटी बस समय पर नहीं आ रही है बस स्टॉप पर लंबी भीड़ है",
        "நகரப் பேருந்துகள் நேரத்திற்கு வருவதில்லை பஸ் நிறுத்தம்",
    ],
    "traffic_safety": [
        "dangerous traffic conditions broken traffic signal wrong side rash driving congestion pedestrian",
        "కూడలిలో ప్రమాదకరమైన ట్రాఫిక్ సిగ్నల్ పనిచేయడం లేదు ప్రమాదాలు జరుగుతున్నాయి",
        "चौराहे पर खतरनाक ट्रैफिक है सिग्नल खराब है और जाम लगता है",
        "போக்குவரத்து சிக்னல் வேலை செய்யவில்லை ஆபத்தான போக்குவரத்து",
    ],
    "government_services": [
        "delay in government services pending ration card birth certificate pension office meeseva",
        "ప్రభుత్వ సేవలలో తీవ్ర ఆలస్యం రేషన్ కార్డ్ పెన్షన్ దరఖాస్తు పెండింగ్",
        "सरकारी सेवाओं में देरी राशन कार्ड और पेंशन आवेदन महीनों से लंबित है",
        "அரசு சேவைகளில் தாமதம் ரேஷன் கார்டு ஓய்வூதியம் நிலுவையில் உள்ளது",
    ],
    "public_infrastructure": [
        "cracked flyover bridge culvert retaining wall damaged public building civic infrastructure",
        "ఫ్లైఓవర్ వంతెన పై పగుళ్లు ప్రభుత్వ భవనం మౌలిక సదుపాయాలు దెబ్బతిన్నాయి",
        "पुल और फ्लाईओवर में दरारें हैं सरकारी भवन की हालत खराब है",
        "மேம்பாலம் மற்றும் பொது கட்டிடத்தில் விரிசல்",
    ],
    "environmental": [
        "severe air pollution toxic factory smoke industrial waste burning garbage lake contamination",
        "ఫ్యాక్టరీ పొగ వల్ల తీవ్రమైన వాయు కాలుష్యం పర్యావరణ సమస్యలు",
        "फैक्ट्री के धुएं और कचरा जलाने से वायु प्रदूषण और पर्यावरण को नुकसान",
        "தொழிற்சாலை புகையால் காற்று மாசுபாடு சுற்றுச்சூழல் பாதிப்பு",
    ],
    "public_safety": [
        "unsafe public infrastructure collapse danger crime theft harassment police patrol needed",
        "ప్రమాదకర అసురక్షిత నిర్మాణం కూలిపోయే ప్రమాదం ప్రజా భద్రత కోసం పోలీసు గస్తీ",
        "असुरक्षित सार्वजनिक इमारत गिरने का खतरा चोरी और सुरक्षा की समस्या",
        "பாதுகாப்பற்ற பொது கட்டிடம் இடியும் அபாயம் பொது பாதுகாப்பு",
    ],
    "parks_public_spaces": [
        "poor maintenance of public park broken benches playground swings overgrown grass walking track",
        "ప్రజా పార్క్ నిర్వహణ సరిగా లేదు బెంచీలు విరిగిపోయి ఆటస్థలం పాడైంది",
        "सार्वजनिक पार्क की देखभाल नहीं हो रही झूले टूटे हैं और घास बढ़ गई है",
        "பொது பூங்கா பராமரிப்பு மோசமாக உள்ளது விளையாட்டு மைதானம்",
    ],
}

# Lazy in-memory TF-IDF semantic index
_VECTORIZER: Any = None
_PROTO_MATRIX: Any = None
_PROTO_CATS: list[str] = []


def semantic_similarity_scores(text: str) -> dict[str, float]:
    """Compute TF-IDF (word + char_wb n-gram) semantic similarity against 15 category prototypes."""
    global _VECTORIZER, _PROTO_MATRIX, _PROTO_CATS
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity as sk_cosine
        import numpy as np

        if _VECTORIZER is None:
            docs: list[str] = []
            cats: list[str] = []
            for cat, samples in SEMANTIC_PROTOTYPES.items():
                for s in samples:
                    docs.append(s)
                    cats.append(cat)
            _VECTORIZER = TfidfVectorizer(
                analyzer="char_wb",
                ngram_range=(3, 5),
                sublinear_tf=True,
                min_df=1,
            )
            _PROTO_MATRIX = _VECTORIZER.fit_transform(docs)
            _PROTO_CATS = cats

        q_vec = _VECTORIZER.transform([text.lower()])
        sims = sk_cosine(q_vec, _PROTO_MATRIX)[0]

        best_by_cat: dict[str, float] = {cat: 0.0 for cat in SEMANTIC_PROTOTYPES}
        for sim_val, cat in zip(sims, _PROTO_CATS):
            if float(sim_val) > best_by_cat[cat]:
                best_by_cat[cat] = float(sim_val)

        return {k: round(float(np.clip(v, 0.0, 1.0)), 4) for k, v in best_by_cat.items()}
    except Exception:
        return {}


# Cross-jurisdiction pairs where category is identifiable but authority may need manual routing review
OVERLAP_AUTHORITY_RULES: list[tuple[set[str], str]] = [
    ({"railways", "roads"}, "Complaint references both railway and road domains — verify DRM Railway vs. Roads & Buildings jurisdiction."),
    ({"railways", "public_transport"}, "Involves both railway and public bus/metro transit — verify Indian Railways (DRM) vs. RTC/Metro Authority."),
    ({"railways", "public_safety"}, "Involves both railway services and public safety — verify Railway Protection Force (RPF) vs. local Police."),
    ({"roads", "traffic_safety"}, "Spans road surface condition and traffic enforcement — verify Roads & Buildings Dept. vs. City Traffic Police."),
    ({"roads", "public_infrastructure"}, "Spans ordinary road maintenance and major civic structure — verify Roads Dept. vs. PWD Engineering."),
    ({"public_infrastructure", "public_safety"}, "Unsafe public infrastructure reported — route review advised between PWD structural engineering and Emergency Safety Authority."),
    ({"environmental", "sanitation"}, "Complaint spans waste and pollution — review between Pollution Control Board and Sanitation Dept."),
    ({"environmental", "water_supply"}, "Water contamination/pollution overlaps municipal supply and environmental regulation — verify Water Supply vs. Pollution Control Board."),
    ({"public_safety", "public_health"}, "Involves both public safety and health hazards — verify Police/Safety Authority vs. Public Health Dept."),
    ({"public_transport", "traffic_safety"}, "Involves both transit and road traffic safety — verify RTC/Metro vs. Traffic Police jurisdiction."),
    ({"water_supply", "drainage"}, "Cross-domain water and drainage issue — verify Water Supply Dept. vs. Drainage & Sewerage."),
    ({"parks_public_spaces", "sanitation"}, "Park upkeep and waste collection overlap — verify Parks & Horticulture vs. Sanitation Dept."),
]
