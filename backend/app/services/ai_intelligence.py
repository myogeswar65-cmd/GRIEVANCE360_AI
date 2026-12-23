"""Grievance Intelligence Engine (MVP).

Provides:
- Language identification (Telugu, Hindi, English, including Unicode script and
  common transliteration detection).
- Multilingual understanding into concise English summary & extracted signals.
- 8-category grievance classification with per-category score breakdown and
  explainability.
- Cross-lingual semantic similarity detection against existing complaints
  without automatically merging records.

IMPORTANT: This MVP uses a deterministic, transparent heuristic + lexical /
concept-vector similarity engine so it runs reliably with zero external API keys.
It is explicitly flagged with `is_simulated_mvp = True` and must NOT be
represented as a deployed LLM or verified deep-learning model.
"""

from __future__ import annotations

import math
import re
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.grievance import ComplaintAnalysis, Grievance
from app.services.semantic_lexicon import (
    CATEGORIES_16,
    CATEGORY_AUTHORITY_CODE,
    CATEGORY_LABELS_16,
    NEW_CATEGORY_LEXICON,
    OVERLAP_AUTHORITY_RULES,
    semantic_similarity_scores,
)

ANALYSIS_ENGINE_NAME = "MVP Hybrid Multilingual Semantic + Concept/TF-IDF Engine (16 categories, not a deployed LLM)"

CATEGORIES = CATEGORIES_16
CATEGORY_LABELS: dict[str, str] = CATEGORY_LABELS_16

# Cross-lingual concept lexicon: (term, concept_tag, weight)
CATEGORY_LEXICON: dict[str, list[tuple[str, str, float]]] = {
    "water_supply": [
        # English
        ("water supply", "no_water_supply", 3.2),
        ("no water", "no_water_supply", 3.0),
        ("drinking water", "drinking_water", 2.8),
        ("water shortage", "no_water_supply", 2.8),
        ("water pipeline", "pipeline_leak", 2.6),
        ("pipe leak", "pipeline_leak", 2.6),
        ("pipeline burst", "pipeline_leak", 3.0),
        ("water leakage", "pipeline_leak", 2.8),
        ("low pressure", "low_water_pressure", 2.2),
        ("dirty water", "contaminated_water", 2.9),
        ("contaminated water", "contaminated_water", 3.1),
        ("borewell", "borewell_issue", 2.2),
        ("tanker", "tanker_needed", 2.2),
        ("water", "water_general", 1.3),
        # Telugu
        ("నీటి సరఫరా", "no_water_supply", 3.5),
        ("నీళ్ళు రావడం లేదు", "no_water_supply", 3.4),
        ("నీరు రావడం లేదు", "no_water_supply", 3.4),
        ("నీరు లేదు", "no_water_supply", 3.2),
        ("తాగునీరు", "drinking_water", 2.9),
        ("తాగునీటి", "drinking_water", 2.9),
        ("పైపులైన్", "pipeline_leak", 2.7),
        ("నీటి లీకేజీ", "pipeline_leak", 2.9),
        ("నీరు", "water_general", 1.6),
        ("నీటి", "water_general", 1.6),
        ("neeti sarafara", "no_water_supply", 3.4),
        ("neellu ravatledu", "no_water_supply", 3.2),
        ("neeru ledu", "no_water_supply", 3.0),
        ("taguneeru", "drinking_water", 2.6),
        # Hindi
        ("पानी की आपूर्ति", "no_water_supply", 3.5),
        ("पानी नहीं", "no_water_supply", 3.3),
        ("पेयजल", "drinking_water", 2.9),
        ("पीने का पानी", "drinking_water", 3.0),
        ("पाइपलाइन", "pipeline_leak", 2.7),
        ("पानी", "water_general", 1.6),
        ("pani nahi", "no_water_supply", 3.2),
        ("paani ki supply", "no_water_supply", 3.3),
        # Tamil
        ("குடிநீர் வரவில்லை", "no_water_supply", 3.6),
        ("தண்ணீர் வரவில்லை", "no_water_supply", 3.6),
        ("தண்ணீர் இல்லை", "no_water_supply", 3.4),
        ("நீர் விநியோகம்", "no_water_supply", 3.5),
        ("குடிநீர்", "drinking_water", 3.1),
        ("தண்ணீர்", "water_general", 2.4),
        ("நீர் கசிவு", "pipeline_leak", 3.1),
        ("குழாய் உடைப்பு", "pipeline_leak", 3.2),
        ("குழாய்", "pipeline_leak", 2.3),
        ("குடிநீர் பற்றாக்குறை", "no_water_supply", 3.4),
        ("thanni illa", "no_water_supply", 3.2),
        ("thanni varala", "no_water_supply", 3.3),
        # Kannada
        ("ಕುಡಿಯುವ ನೀರು", "drinking_water", 3.1),
        ("ನೀರು ಬರುತ್ತಿಲ್ಲ", "no_water_supply", 3.5),
        ("ನೀರು ಇಲ್ಲ", "no_water_supply", 3.3),
        ("ನೀರಿನ ಪೂರೈಕೆ", "no_water_supply", 3.4),
        ("ನೀರು", "water_general", 2.2),
        # Malayalam
        ("കുടിവെള്ളം", "drinking_water", 3.1),
        ("വെള്ളം വരുന്നില്ല", "no_water_supply", 3.5),
        ("വെള്ളം ഇല്ല", "no_water_supply", 3.3),
        ("ജലവിതരണം", "no_water_supply", 3.4),
        ("വെള്ളം", "water_general", 2.2),
        # Marathi
        ("पाणीपुरवठा", "no_water_supply", 3.4),
        ("पाणी नाही", "no_water_supply", 3.3),
        ("पिण्याचे पाणी", "drinking_water", 3.0),
        ("पाणी येत नाही", "no_water_supply", 3.4),
        ("पाणी", "water_general", 2.1),
        # Bengali
        ("পানীয় জল", "drinking_water", 3.1),
        ("জল সরবরাহ", "no_water_supply", 3.4),
        ("জল নেই", "no_water_supply", 3.3),
        ("জল আসছে না", "no_water_supply", 3.4),
        ("জল", "water_general", 2.0),
        ("পানি", "water_general", 2.0),
        # Gujarati
        ("પીવાનું પાણી", "drinking_water", 3.1),
        ("પાણી આવતું નથી", "no_water_supply", 3.5),
        ("પાણી નથી", "no_water_supply", 3.3),
        ("પાણી", "water_general", 2.2),
        # Punjabi
        ("ਪੀਣ ਵਾਲਾ ਪਾਣੀ", "drinking_water", 3.1),
        ("ਪਾਣੀ ਨਹੀਂ", "no_water_supply", 3.4),
        ("ਪਾਣੀ", "water_general", 2.2),
        # Urdu
        ("پینے کا پانی", "drinking_water", 3.1),
        ("پانی نہیں", "no_water_supply", 3.4),
        ("پانی کی فراہمی", "no_water_supply", 3.4),
        ("پانی", "water_general", 2.2),
        # Odia
        ("ପାନୀୟ ଜଳ", "drinking_water", 3.1),
        ("ପାଣି ଆସୁନାହିଁ", "no_water_supply", 3.5),
        ("ପାଣି ନାହିଁ", "no_water_supply", 3.3),
        ("ପାଣି", "water_general", 2.2),
        # Assamese
        ("পানী সৰবৰাহ", "no_water_supply", 3.4),
        ("পানী নাই", "no_water_supply", 3.3),
        ("পানী", "water_general", 2.2),
    ],
    "roads": [
        ("pothole", "pothole", 3.1),
        ("potholes", "pothole", 3.1),
        ("damaged road", "damaged_road", 3.1),
        ("broken road", "damaged_road", 2.9),
        ("road repair", "damaged_road", 2.8),
        ("bad road", "damaged_road", 2.7),
        ("road dug", "road_excavation", 2.6),
        ("footpath", "footpath_damage", 2.2),
        ("speed breaker", "speed_breaker", 1.9),
        ("road", "road_general", 1.5),
        # Telugu
        ("రోడ్డు", "road_general", 2.1),
        ("గుంతలు", "pothole", 3.3),
        ("గుంత", "pothole", 3.0),
        ("దెబ్బతిన్న రోడ్డు", "damaged_road", 3.5),
        ("రోడ్", "road_general", 1.9),
        # Hindi
        ("गड्ढे", "pothole", 3.3),
        ("गड्ढा", "pothole", 3.0),
        ("सड़क", "road_general", 2.1),
        ("टूटी सड़क", "damaged_road", 3.5),
        ("खराब सड़क", "damaged_road", 3.3),
        # Tamil
        ("சாலை", "road_general", 2.5),
        ("குழிகள்", "pothole", 3.4),
        ("குழி", "pothole", 3.1),
        ("பள்ளம்", "pothole", 3.0),
        ("பள்ளங்கள்", "pothole", 3.2),
        ("சேதமடைந்த சாலை", "damaged_road", 3.6),
        ("உடைந்த சாலை", "damaged_road", 3.5),
        ("ரோடு", "road_general", 2.3),
        ("சாலை பழுது", "damaged_road", 3.5),
        ("நடைபாதை", "footpath_damage", 2.4),
        # Kannada
        ("ರಸ್ತೆ", "road_general", 2.4),
        ("ಗುಂಡಿ", "pothole", 3.1),
        ("ಗುಂಡಿಗಳು", "pothole", 3.3),
        # Malayalam
        ("റോഡ്", "road_general", 2.4),
        ("കുഴി", "pothole", 3.1),
        ("കുഴികൾ", "pothole", 3.3),
        # Marathi
        ("रस्ता", "road_general", 2.3),
        ("रस्त्यावर", "road_general", 2.3),
        ("खड्डे", "pothole", 3.4),
        ("खड्डा", "pothole", 3.1),
        # Bengali
        ("রাস্তা", "road_general", 2.3),
        ("রাস্তায়", "road_general", 2.3),
        ("গর্ত", "pothole", 3.1),
        # Gujarati
        ("રસ્તો", "road_general", 2.3),
        ("ખાડા", "pothole", 3.3),
        # Punjabi
        ("ਸੜਕ", "road_general", 2.3),
        ("ਟੋਏ", "pothole", 3.2),
        # Urdu
        ("سڑک", "road_general", 2.3),
        ("گڑھے", "pothole", 3.3),
        # Odia
        ("ରାସ୍ତା", "road_general", 2.3),
        ("ଖାଲ", "pothole", 3.0),
        # Assamese
        ("ৰাস্তা", "road_general", 2.4),
        ("গাঁত", "pothole", 3.1),
    ],
    "electricity": [
        ("power cut", "power_outage", 3.2),
        ("power outage", "power_outage", 3.2),
        ("no electricity", "power_outage", 3.2),
        ("no power", "power_outage", 3.0),
        ("electricity", "electricity_general", 2.2),
        ("transformer", "transformer_fault", 3.1),
        ("voltage", "voltage_fluctuation", 2.6),
        ("live wire", "live_wire_hazard", 3.6),
        ("electric pole", "electric_pole_hazard", 2.9),
        ("current", "power_outage", 1.5),
        ("short circuit", "short_circuit", 3.2),
        # Telugu
        ("విద్యుత్", "electricity_general", 2.6),
        ("విద్యుత్ సరఫరా", "power_outage", 3.4),
        ("కరెంట్", "power_outage", 2.9),
        ("కరెంటు", "power_outage", 2.9),
        ("ట్రాన్స్ఫార్మర్", "transformer_fault", 3.2),
        ("తీగలు", "live_wire_hazard", 2.8),
        ("విద్యుత్ అంతరాయం", "power_outage", 3.5),
        # Hindi
        ("बिजली", "electricity_general", 2.5),
        ("बिजली नहीं", "power_outage", 3.4),
        ("बिजली कटौती", "power_outage", 3.4),
        ("ट्रांसफार्मर", "transformer_fault", 3.1),
        ("तार", "live_wire_hazard", 2.1),
        # Tamil
        ("மின்சாரம்", "electricity_general", 2.9),
        ("மின்சாரம் இல்லை", "power_outage", 3.6),
        ("மின் தடை", "power_outage", 3.6),
        ("மின்தடை", "power_outage", 3.6),
        ("கரண்ட்", "power_outage", 3.0),
        ("கரண்ட் இல்லை", "power_outage", 3.5),
        ("டிரான்ஸ்பார்மர்", "transformer_fault", 3.3),
        ("மின்கம்பி", "live_wire_hazard", 3.4),
        ("மின் கம்பம்", "electric_pole_hazard", 3.1),
        # Kannada / Malayalam / Marathi / Bengali / Gujarati / Punjabi / Urdu / Odia / Assamese
        ("ವಿದ್ಯುತ್", "electricity_general", 2.6),
        ("ಕರೆಂಟ್", "power_outage", 2.8),
        ("വൈദ്യുതി", "electricity_general", 2.6),
        ("കറന്റ്", "power_outage", 2.8),
        ("वीज", "electricity_general", 2.6),
        ("विद्युत", "electricity_general", 2.5),
        ("বিদ্যুৎ", "electricity_general", 2.6),
        ("વીજળી", "electricity_general", 2.6),
        ("ਬਿਜਲੀ", "electricity_general", 2.6),
        ("بجلی", "electricity_general", 2.6),
        ("ବିଦ୍ୟୁତ୍", "electricity_general", 2.6),
    ],
    "sanitation": [
        ("garbage", "garbage_collection", 3.1),
        ("waste", "garbage_collection", 2.4),
        ("trash", "garbage_collection", 2.7),
        ("dustbin", "overflowing_bin", 2.7),
        ("sweeping", "street_sweeping", 2.5),
        ("dumping", "illegal_dumping", 2.8),
        ("foul smell", "foul_odor", 2.2),
        ("sanitation", "sanitation_general", 2.4),
        ("unhygienic", "unhygienic_area", 2.3),
        # Telugu
        ("చెత్త", "garbage_collection", 3.3),
        ("పారిశుధ్యం", "sanitation_general", 2.9),
        ("దుర్వాసన", "foul_odor", 2.5),
        # Hindi
        ("कचरा", "garbage_collection", 3.3),
        ("कूड़ा", "garbage_collection", 3.1),
        ("सफाई", "street_sweeping", 2.5),
        ("स्वच्छता", "sanitation_general", 2.6),
        ("बदबू", "foul_odor", 2.5),
        # Tamil
        ("குப்பை", "garbage_collection", 3.4),
        ("குப்பைகள்", "garbage_collection", 3.4),
        ("குப்பை தொட்டி", "overflowing_bin", 3.3),
        ("துப்புரவு", "sanitation_general", 3.0),
        ("துர்நாற்றம்", "foul_odor", 2.8),
        ("அசுத்தம்", "unhygienic_area", 2.7),
        ("சுகாதாரம்", "sanitation_general", 2.5),
        # Kannada / Malayalam / Marathi / Bengali / Gujarati / Punjabi / Urdu / Odia / Assamese
        ("ಕಸ", "garbage_collection", 3.2),
        ("മാലിന്യം", "garbage_collection", 3.2),
        ("कचरा उचलला", "garbage_collection", 3.5),
        ("আবর্জনা", "garbage_collection", 3.2),
        ("કચરો", "garbage_collection", 3.2),
        ("ਕੂੜਾ", "garbage_collection", 3.2),
        ("کچرا", "garbage_collection", 3.2),
        ("ଆବର୍ଜନା", "garbage_collection", 3.2),
        ("আৱৰ্জনা", "garbage_collection", 3.2),
    ],
    "drainage": [
        ("drainage", "drainage_blockage", 3.1),
        ("sewage", "sewage_overflow", 3.2),
        ("sewer", "sewage_overflow", 3.0),
        ("manhole", "open_manhole", 3.5),
        ("overflow", "sewage_overflow", 2.4),
        ("waterlogging", "waterlogging", 3.0),
        ("blocked drain", "drainage_blockage", 3.2),
        ("storm water", "waterlogging", 2.5),
        ("drain", "drainage_blockage", 2.5),
        # Telugu
        ("డ్రైనేజీ", "drainage_blockage", 3.4),
        ("మురుగునీరు", "sewage_overflow", 3.4),
        ("మ్యాన్‌హోల్", "open_manhole", 3.5),
        ("నీటి నిల్వ", "waterlogging", 2.9),
        # Hindi
        ("नाली", "drainage_blockage", 3.2),
        ("सीवेज", "sewage_overflow", 3.3),
        ("मैनहोल", "open_manhole", 3.5),
        ("जलभराव", "waterlogging", 3.1),
        # Tamil
        ("சாக்கடை", "sewage_overflow", 3.5),
        ("கழிவுநீர்", "sewage_overflow", 3.5),
        ("வடிகால்", "drainage_blockage", 3.4),
        ("ஆள்நுழைவு", "open_manhole", 3.5),
        ("நீர் தேக்கம்", "waterlogging", 3.1),
        ("தண்ணீர் தேக்கம்", "waterlogging", 3.1),
        # Kannada / Malayalam / Marathi / Bengali / Gujarati / Punjabi / Urdu / Odia
        ("ಚರಂಡಿ", "drainage_blockage", 3.3),
        ("ഓട", "drainage_blockage", 3.1),
        ("ಮ್ಯಾನ್‌ಹೋಲ್", "open_manhole", 3.5),
        ("गटार", "drainage_blockage", 3.3),
        ("নর্দমা", "drainage_blockage", 3.3),
        ("ગટર", "drainage_blockage", 3.3),
        ("ਨਾਲੀ", "drainage_blockage", 3.2),
        ("نالی", "drainage_blockage", 3.2),
        ("ନାଳ", "drainage_blockage", 3.2),
    ],
    "public_health": [
        ("mosquito", "mosquito_breeding", 3.1),
        ("dengue", "disease_risk", 3.4),
        ("malaria", "disease_risk", 3.4),
        ("fever", "disease_risk", 2.4),
        ("epidemic", "disease_risk", 3.2),
        ("public health", "health_general", 2.7),
        ("clinic", "health_facility", 2.5),
        ("hospital", "health_facility", 2.5),
        ("stray dog", "stray_animal_risk", 2.8),
        ("fogging", "mosquito_breeding", 2.9),
        # Telugu
        ("దోమలు", "mosquito_breeding", 3.3),
        ("డెంగ్యూ", "disease_risk", 3.4),
        ("జ్వరం", "disease_risk", 2.4),
        ("ఆరోగ్య", "health_general", 2.6),
        ("వీధి కుక్కలు", "stray_animal_risk", 3.0),
        # Hindi
        ("मच्छर", "mosquito_breeding", 3.3),
        ("डेंगू", "disease_risk", 3.4),
        ("बुखार", "disease_risk", 2.4),
        ("स्वास्थ्य", "health_general", 2.6),
        ("आवारा कुत्ते", "stray_animal_risk", 3.0),
        # Tamil
        ("கொசு", "mosquito_breeding", 3.4),
        ("கொசுக்கள்", "mosquito_breeding", 3.4),
        ("டெங்கு", "disease_risk", 3.5),
        ("மலேரியா", "disease_risk", 3.5),
        ("காய்ச்சல்", "disease_risk", 2.6),
        ("நோய்", "disease_risk", 2.5),
        ("தெருநாய்", "stray_animal_risk", 3.1),
        ("மருத்துவமனை", "health_facility", 2.6),
        # Kannada / Malayalam / Marathi / Bengali / Gujarati / Urdu
        ("ಸೊಳ್ಳೆ", "mosquito_breeding", 3.2),
        ("കൊതുക്", "mosquito_breeding", 3.2),
        ("डास", "mosquito_breeding", 3.2),
        ("মশা", "mosquito_breeding", 3.2),
        ("મચ્છર", "mosquito_breeding", 3.2),
        ("مچھر", "mosquito_breeding", 3.2),
    ],
    "street_lighting": [
        ("street light", "streetlight_outage", 3.4),
        ("streetlight", "streetlight_outage", 3.4),
        ("street lamp", "streetlight_outage", 3.2),
        ("dark street", "dark_road_safety", 2.9),
        ("no light", "streetlight_outage", 2.7),
        ("lamp post", "streetlight_outage", 3.0),
        ("lights not working", "streetlight_outage", 3.3),
        ("led light", "streetlight_outage", 2.5),
        # Telugu
        ("వీధి దీపాలు", "streetlight_outage", 3.5),
        ("వీధి దీపం", "streetlight_outage", 3.4),
        ("చీకటి", "dark_road_safety", 2.7),
        # Hindi
        ("स्ट्रीट लाइट", "streetlight_outage", 3.5),
        ("बत्ती", "streetlight_outage", 2.6),
        ("अंधेरा", "dark_road_safety", 2.7),
        # Tamil
        ("தெரு விளக்கு", "streetlight_outage", 3.6),
        ("தெருவிளக்கு", "streetlight_outage", 3.6),
        ("தெரு விளக்குகள்", "streetlight_outage", 3.6),
        ("விளக்கு எரியவில்லை", "streetlight_outage", 3.6),
        ("இருட்டு", "dark_road_safety", 2.9),
        # Kannada / Malayalam / Marathi / Bengali / Gujarati / Urdu
        ("ಬೀದಿ ದೀಪ", "streetlight_outage", 3.5),
        ("തെരുവ് വിളക്ക്", "streetlight_outage", 3.5),
        ("पथदिवे", "streetlight_outage", 3.4),
        ("স্ট্রিট লাইট", "streetlight_outage", 3.5),
        ("સ્ટ્રીટ લાઈટ", "streetlight_outage", 3.5),
        ("اسٹریٹ لائٹ", "streetlight_outage", 3.5),
    ],
    "other": [
        ("encroachment", "encroachment", 2.6),
        ("noise", "noise_nuisance", 2.4),
        ("tree fallen", "fallen_tree", 2.8),
        ("parking", "parking_issue", 2.2),
        ("general", "general_issue", 1.0),
    ],
}

# Merge in the 8 newly added civic & non-municipal authority categories (total: 16 categories)
CATEGORY_LEXICON.update(NEW_CATEGORY_LEXICON)

SAFETY_TERMS = [
    "open manhole",
    "live wire",
    "electric shock",
    "spark",
    "accident",
    "hospital",
    "school",
    "children",
    "pregnant",
    "elderly",
    "dengue",
    "disease",
    "contaminated",
    "dirty water",
    "dark street",
    "emergency",
    "hazard",
    "danger",
    "collapsed",
    "short circuit",
    "మ్యాన్‌హోల్",
    "తీగలు",
    "డెంగ్యూ",
    "ప్రమాదం",
    "చిన్నపిల్లలు",
    "मैनहोल",
    "खतरा",
    "दुर्घटना",
    "डेंगू",
]

NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "మూడు": 3,
    "రెండు": 2,
    "నాలుగు": 4,
    "ఐదు": 5,
    "వారం": 7,
    "तीन": 3,
    "दो": 2,
    "चार": 4,
    "पांच": 5,
    "हफ्ते": 7,
    "सप्ताह": 7,
}

# Known municipal localities for automatic demo geocoding when coordinates are omitted
LOCALITY_COORDS: dict[str, tuple[float, float]] = {
    "kukatpally": (17.4849, 78.4138),
    "ameerpet": (17.4375, 78.4483),
    "dilsukhnagar": (17.3688, 78.5247),
    "madhapur": (17.4483, 78.3915),
    "banjara hills": (17.4156, 78.4347),
    "secunderabad": (17.4399, 78.4983),
    "lb nagar": (17.3457, 78.5522),
    "gachibowli": (17.4401, 78.3489),
    "mehdipatnam": (17.3951, 78.4400),
    "begumpet": (17.4440, 78.4660),
    "miyapur": (17.4969, 78.3548),
    "uppal": (17.4058, 78.5591),
    "charminar": (17.3616, 78.4747),
    "jubilee hills": (17.4326, 78.4071),
    "malakpet": (17.3728, 78.4986),
    "tarnaka": (17.4282, 78.5326),
    "somajiguda": (17.4265, 78.4586),
    "abids": (17.3895, 78.4750),
}

CONCEPT_ENGLISH_LABELS: dict[str, str] = {
    "no_water_supply": "no water supply / outage",
    "drinking_water": "drinking water access",
    "pipeline_leak": "water pipeline leak or burst",
    "low_water_pressure": "low water pressure",
    "contaminated_water": "contaminated or dirty water",
    "borewell_issue": "borewell issue",
    "tanker_needed": "water tanker request",
    "pothole": "potholes on road",
    "damaged_road": "damaged or broken road surface",
    "road_excavation": "dug-up road",
    "footpath_damage": "damaged footpath",
    "power_outage": "electricity power outage",
    "transformer_fault": "transformer fault",
    "voltage_fluctuation": "voltage fluctuation",
    "live_wire_hazard": "exposed live electrical wire",
    "short_circuit": "short circuit hazard",
    "garbage_collection": "uncollected garbage / waste",
    "overflowing_bin": "overflowing dustbin",
    "street_sweeping": "street sweeping issue",
    "illegal_dumping": "illegal waste dumping",
    "foul_odor": "foul odor / sanitation issue",
    "drainage_blockage": "blocked drainage line",
    "sewage_overflow": "sewage overflow",
    "open_manhole": "open manhole hazard",
    "waterlogging": "waterlogging / stagnation",
    "mosquito_breeding": "mosquito breeding / fogging need",
    "disease_risk": "disease / public health risk",
    "stray_animal_risk": "stray animal safety concern",
    "streetlight_outage": "non-functional street lights",
    "dark_road_safety": "dark road night safety concern",
}


def resolve_coordinates(
    locality: str, latitude: Optional[float], longitude: Optional[float]
) -> tuple[float, float]:
    if latitude is not None and longitude is not None:
        return round(latitude, 6), round(longitude, 6)
    key = locality.strip().lower()
    for known, coords in LOCALITY_COORDS.items():
        if known in key or key in known:
            return coords
    # Deterministic slight offset around Hyderabad city center based on locality name
    digest = sum(ord(ch) for ch in key)
    lat = 17.3850 + ((digest % 60) - 30) * 0.0022
    lng = 78.4867 + (((digest // 7) % 60) - 30) * 0.0022
    return round(lat, 6), round(lng, 6)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    )
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


LANGUAGE_NAMES: dict[str, str] = {
    "en": "English",
    "te": "Telugu",
    "hi": "Hindi",
    "ta": "Tamil",
    "kn": "Kannada",
    "ml": "Malayalam",
    "mr": "Marathi",
    "bn": "Bengali",
    "gu": "Gujarati",
    "pa": "Punjabi",
    "ur": "Urdu",
    "or": "Odia",
    "as": "Assamese",
}

# Language registry with honest browser Web Speech API (SpeechRecognition) support metadata.
# Note: Browser speech recognition is vendor/OS-dependent and requires a BCP-47 locale hint;
# it does NOT perform universal automatic multilingual language identification.
SUPPORTED_LANGUAGES: list[dict[str, Any]] = [
    {"code": "en", "name": "English", "native_name": "English", "speech_locale": "en-IN", "voice_support": "standard", "voice_note": "Widely supported in Chromium-based browsers and Edge."},
    {"code": "te", "name": "Telugu", "native_name": "తెలుగు", "speech_locale": "te-IN", "voice_support": "browser_dependent", "voice_note": "Supported in Chrome/Edge on most devices via te-IN hint; availability varies by browser."},
    {"code": "hi", "name": "Hindi", "native_name": "हिन्दी", "speech_locale": "hi-IN", "voice_support": "standard", "voice_note": "Widely supported in Chrome/Edge via hi-IN hint."},
    {"code": "ta", "name": "Tamil", "native_name": "தமிழ்", "speech_locale": "ta-IN", "voice_support": "browser_dependent", "voice_note": "Supported in Chrome/Edge via ta-IN hint; availability varies by browser."},
    {"code": "kn", "name": "Kannada", "native_name": "ಕನ್ನಡ", "speech_locale": "kn-IN", "voice_support": "browser_dependent", "voice_note": "Supported in Chrome/Edge via kn-IN hint; availability varies by browser."},
    {"code": "ml", "name": "Malayalam", "native_name": "മലയാളം", "speech_locale": "ml-IN", "voice_support": "browser_dependent", "voice_note": "Supported in Chrome/Edge via ml-IN hint; availability varies by browser."},
    {"code": "mr", "name": "Marathi", "native_name": "मराठी", "speech_locale": "mr-IN", "voice_support": "browser_dependent", "voice_note": "Supported in Chrome/Edge via mr-IN hint; shares Devanagari script with Hindi."},
    {"code": "bn", "name": "Bengali", "native_name": "বাংলা", "speech_locale": "bn-IN", "voice_support": "browser_dependent", "voice_note": "Supported in Chrome/Edge via bn-IN hint; shares script with Assamese."},
    {"code": "gu", "name": "Gujarati", "native_name": "ગુજરાતી", "speech_locale": "gu-IN", "voice_support": "browser_dependent", "voice_note": "Supported in Chrome/Edge via gu-IN hint; availability varies by browser."},
    {"code": "pa", "name": "Punjabi", "native_name": "ਪੰਜਾਬੀ", "speech_locale": "pa-IN", "voice_support": "limited", "voice_note": "Limited browser support; depends on OS/browser Gurmukhi speech pack (pa-IN)."},
    {"code": "ur", "name": "Urdu", "native_name": "اردو", "speech_locale": "ur-IN", "voice_support": "limited", "voice_note": "Limited browser support; ur-IN recognition may vary or be unavailable in some browsers."},
    {"code": "or", "name": "Odia", "native_name": "ଓଡ଼ିଆ", "speech_locale": "or-IN", "voice_support": "limited", "voice_note": "Browser speech recognition for Odia (or-IN) is frequently unsupported; typed input recommended."},
    {"code": "as", "name": "Assamese", "native_name": "অসমীয়া", "speech_locale": "as-IN", "voice_support": "limited", "voice_note": "Browser speech recognition for Assamese (as-IN) is frequently unsupported; typed input recommended."},
]

# Distinctive markers for shared scripts (Devanagari: hi vs mr; Bengali-Assamese: bn vs as)
_MARATHI_MARKERS = [
    "आहे", "आहेत", "नाही", "नाहीत", "आमच्या", "आमच्याकडे", "माझ्या", "मध्ये", "येथे",
    "झाले", "झाला", "झाली", "दिवसांपासून", "भागात", "रस्त्यावर", "पाणीपुरवठा", "पुरवठा",
    "कृपया", "तातडीने", "तक्रार", "उचलला", "तुंबले", "मराठी",
]
_HINDI_MARKERS = [
    "है", "हैं", "नहीं", "हमारे", "इलाके", "में", "से", "को", "का", "की", "के",
    "हो", "रहा", "रही", "रहे", "दिनों", "दिन से", "सड़क", "बिजली", "पानी की",
    "कृपया", "शिकायत", "समस्या", "आ रही", "उठाया",
]
_ASSAMESE_MARKERS = [
    "আমাৰ", "নাই", "পানী", "ৰাস্তা", "দিন ধৰি", "হৈছে", "অসম", "অঞ্চলত", "অনুগ্ৰহ",
    "সমস্যা হৈছে", "সৰবৰাহ", "বিদ্যুৎ নাই", "আৱৰ্জনা",
]
_BENGALI_MARKERS = [
    "আমাদের", "নেই", "এলাকায়", "রাস্তায়", "রাস্তা", "দিন ধরে", "হচ্ছে", "জল",
    "পানির", "বাংলা", "অনুগ্রহ", "অভিযোগ", "সমস্যা হচ্ছে", "সরবরাহ", "আবর্জনা",
]

# Word-boundary-safe transliteration markers when complaint uses Latin script
_TRANSLIT_MARKERS: dict[str, list[str]] = {
    "te": ["neeti", "sarafara", "neellu", "neeru", "prantham", "rojuluga", "chetha", "vidyut", "manalo", "raavatledu"],
    "hi": ["paani", "pani", "nahi", "sadak", "kachra", "bijli", "naali", "dinon", "humare", "ilaake"],
    "ta": ["thanni", "tanni", "illa", "varala", "saalai", "kuppai", "minsaaram", "engal", "naatkal"],
    "kn": ["neeru", "neerina", "illa", "raste", "kasa", "vidyuth", "namma", "dinagalu"],
    "ml": ["vellam", "vellar", "illa", "vazhi", "malinyam", "vaidyuthi", "njangal", "divasam"],
    "mr": ["aahe", "ahet", "ahe", "amchya", "rastyavar", "divsanpasun", "takrar", "panipurvatha"],
    "bn": ["amader", "jol", "nei", "rastay", "elakay", "obhijog", "shomossa", "kora"],
    "gu": ["paani", "nathi", "amara", "rasta", "kachro", "vijli", "divasthi"],
    "pa": ["paani", "nahi", "saade", "sadak", "koora", "bijli", "dinaan"],
    "ur": ["paani", "nahin", "hamare", "ilaqay", "sadak", "kachra", "bijli", "shikayat"],
    "or": ["paani", "nahi", "amara", "rasta", "abojana", "bijuli", "dinara"],
    "as": ["amar", "nai", "raasta", "apani", "obhijog", "din dhori"],
}


def detect_language(text: str, _ignored_preference: str = "auto") -> tuple[str, float, str]:
    """Independently identify the actual language of the complaint text.

    IMPORTANT: Never copies or falls back to the citizen's selected/preferred language.
    `_ignored_preference` is accepted solely for signature compatibility and is not used
    in determining the detected language.
    """
    if not text or not text.strip():
        return ("en", 0.0, "Empty complaint text; unable to detect language.")

    # Count alphabetic characters per Unicode script block
    script_counts: dict[str, int] = {
        "te": len(re.findall(r"[\u0C00-\u0C7F]", text)),  # Telugu
        "ta": len(re.findall(r"[\u0B80-\u0BFF]", text)),  # Tamil
        "kn": len(re.findall(r"[\u0C80-\u0CFF]", text)),  # Kannada
        "ml": len(re.findall(r"[\u0D00-\u0D7F]", text)),  # Malayalam
        "gu": len(re.findall(r"[\u0A80-\u0AFF]", text)),  # Gujarati
        "pa": len(re.findall(r"[\u0A00-\u0A7F]", text)),  # Gurmukhi (Punjabi)
        "or": len(re.findall(r"[\u0B00-\u0B7F]", text)),  # Odia
        "ur": len(re.findall(r"[\u0600-\u06FF]", text)),  # Arabic/Nastaliq (Urdu)
        "deva": len(re.findall(r"[\u0900-\u097F]", text)),  # Devanagari (Hindi / Marathi)
        "bnas": len(re.findall(r"[\u0980-\u09FF]", text)),  # Bengali-Assamese
    }
    latin_count = len(re.findall(r"[A-Za-z]", text))
    total_alpha = max(sum(script_counts.values()) + latin_count, 1)

    non_latin_max_key, non_latin_max_val = max(script_counts.items(), key=lambda kv: kv[1])

    # Identify mixed secondary scripts for transparent explanation
    active_scripts = [
        (k, v) for k, v in script_counts.items() if v >= 2
    ]
    if latin_count >= 4:
        active_scripts.append(("en", latin_count))
    secondary_scripts = [
        k for k, v in script_counts.items() if k != non_latin_max_key and v >= 2
    ]
    mixed_note = ""
    if secondary_scripts:
        labels = [
            "Devanagari" if s == "deva" else "Bengali/Assamese" if s == "bnas" else LANGUAGE_NAMES.get(s, s)
            for s in secondary_scripts
        ]
        mixed_note = f" Mixed script also present ({', '.join(labels)})."
    elif non_latin_max_val >= 2 and latin_count >= 4:
        mixed_note = f" Code-mixed with Latin/English ({latin_count} chars)."

    if non_latin_max_val >= 2 and non_latin_max_val >= latin_count * 0.25:
        ratio = non_latin_max_val / total_alpha
        base_conf = min(0.98, 0.72 + ratio * 0.26)

        # Disambiguate Devanagari: Marathi vs Hindi
        if non_latin_max_key == "deva":
            has_mr_la = "ळ" in text
            mr_hits = [m for m in _MARATHI_MARKERS if m in text]
            hi_hits = [m for m in _HINDI_MARKERS if m in text]
            mr_score = len(mr_hits) + (2 if has_mr_la else 0)
            hi_score = len(hi_hits)
            if mr_score > hi_score:
                extra = " including Marathi-specific letter 'ळ'" if has_mr_la else ""
                markers = f" ({', '.join(mr_hits[:3])})" if mr_hits else ""
                return (
                    "mr",
                    round(min(0.96, base_conf - 0.02), 2),
                    f"Detected {non_latin_max_val} Devanagari characters ({round(ratio * 100)}% of text) with Marathi markers{extra}{markers}.{mixed_note}",
                )
            if hi_score > 0:
                return (
                    "hi",
                    round(base_conf, 2),
                    f"Detected {non_latin_max_val} Devanagari characters ({round(ratio * 100)}% of text) with Hindi markers ({', '.join(hi_hits[:3])}).{mixed_note}",
                )
            return (
                "hi",
                round(max(0.58, base_conf - 0.22), 2),
                f"Detected {non_latin_max_val} Devanagari characters ({round(ratio * 100)}% of text); script shared by Hindi and Marathi with no decisive lexical marker (defaulting to Hindi at reduced confidence).{mixed_note}",
            )

        # Disambiguate Bengali-Assamese script: Assamese vs Bengali
        if non_latin_max_key == "bnas":
            as_char_hits = ("ৰ" in text) or ("ৱ" in text)
            as_hits = [m for m in _ASSAMESE_MARKERS if m in text]
            bn_hits = [m for m in _BENGALI_MARKERS if m in text]
            as_score = len(as_hits) + (3 if as_char_hits else 0)
            bn_score = len(bn_hits)
            if as_score > bn_score:
                extra = " including Assamese-specific letters (ৰ/ৱ)" if as_char_hits else ""
                markers = f" ({', '.join(as_hits[:3])})" if as_hits else ""
                return (
                    "as",
                    round(min(0.96, base_conf - 0.02), 2),
                    f"Detected {non_latin_max_val} Bengali-Assamese script characters ({round(ratio * 100)}% of text) with Assamese indicators{extra}{markers}.{mixed_note}",
                )
            if bn_score > 0:
                return (
                    "bn",
                    round(base_conf, 2),
                    f"Detected {non_latin_max_val} Bengali-Assamese script characters ({round(ratio * 100)}% of text) with Bengali markers ({', '.join(bn_hits[:3])}).{mixed_note}",
                )
            return (
                "bn",
                round(max(0.58, base_conf - 0.22), 2),
                f"Detected {non_latin_max_val} Bengali-Assamese script characters ({round(ratio * 100)}% of text); script shared by Bengali and Assamese with no decisive lexical marker (defaulting to Bengali at reduced confidence).{mixed_note}",
            )

        # Direct unique-script match (te, ta, kn, ml, gu, pa, or, ur)
        lang_label = LANGUAGE_NAMES.get(non_latin_max_key, non_latin_max_key)
        script_extra = ""
        if non_latin_max_key == "ur":
            urdu_chars = [ch for ch in ("پ", "چ", "ژ", "گ", "ٹ", "ڈ", "ڑ", "ں", "ے", "ھ") if ch in text]
            if urdu_chars:
                script_extra = f" including Urdu-specific letters ({''.join(urdu_chars[:4])})"
        return (
            non_latin_max_key,
            round(base_conf, 2),
            f"Detected {non_latin_max_val} {lang_label} script characters ({round(ratio * 100)}% of alphabetic content){script_extra}.{mixed_note}",
        )

    # Latin script: check word-boundary romanized markers before concluding English
    lower = text.lower()
    best_translit_lang = None
    best_translit_hits: list[str] = []
    for code, words in _TRANSLIT_MARKERS.items():
        hits = [w for w in words if re.search(rf"\b{re.escape(w)}\b", lower)]
        if len(hits) > len(best_translit_hits):
            best_translit_lang = code
            best_translit_hits = hits

    # Require at least 2 markers (or 1 highly distinctive Telugu/Hindi marker) to avoid false positives on English text
    english_civic_hits = [
        w
        for w in ("the", "and", "for", "our", "in", "has", "have", "been", "no", "not", "water", "road", "electricity", "supply", "days", "street", "drainage", "garbage")
        if re.search(rf"\b{w}\b", lower)
    ]
    if best_translit_lang and (len(best_translit_hits) >= 2 or (len(best_translit_hits) >= 1 and len(english_civic_hits) <= 2)):
        lang_label = LANGUAGE_NAMES.get(best_translit_lang, best_translit_lang)
        return (
            best_translit_lang,
            round(min(0.82, 0.66 + len(best_translit_hits) * 0.06), 2),
            f"Detected romanized {lang_label} markers ({', '.join(best_translit_hits[:3])}) in Latin script.",
        )

    # Pure Latin script without romanized non-English markers => English, regardless of selected preference
    ratio = latin_count / total_alpha
    conf = round(min(0.95, 0.78 + ratio * 0.16), 2)
    return (
        "en",
        conf,
        f"Text uses Latin script ({round(ratio * 100)}% of alphabetic content) with English vocabulary. Detected independently of preferred language selection.",
    )


def extract_duration_hours(text: str, explicit_hours: Optional[int] = None) -> tuple[Optional[int], str]:
    if explicit_hours is not None and explicit_hours > 0:
        return explicit_hours, f"Explicit duration provided by citizen ({explicit_hours} hours)."

    lower = text.lower()
    # Numeric patterns across English, Telugu, Hindi, Tamil
    m = re.search(r"(\d+)\s*(day|days|రోజులు|రోజులుగా|दिन|दिनों|நாள்|நாட்கள்|நாட்களாக)", lower)
    if m:
        days = int(m.group(1))
        return days * 24, f"Extracted duration of {days} day(s) ({days * 24} hours) from complaint text."

    m = re.search(r"(\d+)\s*(week|weeks|వారం|हफ्ते|सप्ताह|வாரம்|வாரமாக)", lower)
    if m:
        weeks = int(m.group(1))
        return weeks * 168, f"Extracted duration of {weeks} week(s) ({weeks * 168} hours) from complaint text."

    m = re.search(r"(\d+)\s*(hour|hours|hr|hrs|గంటలు|గంటలుగా|घंटे|घंटों|மணி|மணிநேரம்)", lower)
    if m:
        hours = int(m.group(1))
        return hours, f"Extracted duration of {hours} hour(s) from complaint text."

    # Word numbers
    for word, value in NUMBER_WORDS.items():
        if word in lower:
            if any(u in lower for u in ("week", "వారం", "हफ्ते", "सप्ताह")):
                return value * 168, f"Inferred ~{value} week(s) ({value * 168} hours) from text term '{word}'."
            if any(u in lower for u in ("day", "రోజు", "दिन")):
                return value * 24, f"Inferred ~{value} day(s) ({value * 24} hours) from text term '{word}'."
            if any(u in lower for u in ("hour", "గంట", "घंट")):
                return value, f"Inferred ~{value} hour(s) from text term '{word}'."

    if any(k in lower for k in ("since yesterday", "నిన్నటి నుండి", "कल से")):
        return 24, "Inferred ~24 hours ('since yesterday')."
    if any(k in lower for k in ("since morning", "ఉదయం నుండి", "सुबह से")):
        return 6, "Inferred ~6 hours ('since morning')."

    return None, "No explicit outage duration detected in complaint text."


def extract_safety_flags(text: str) -> list[str]:
    lower = text.lower()
    return [term for term in SAFETY_TERMS if term in lower]


MANUAL_REVIEW_CONFIDENCE_THRESHOLD = 0.50


def detect_authority_overlap(
    raw_scores: dict[str, float],
    top_cat: str,
) -> tuple[bool, Optional[str]]:
    """Flag manual routing review when category is identifiable but authority overlaps."""
    ranked = sorted(
        [(c, s) for c, s in raw_scores.items() if c != "other" and s > 0],
        key=lambda kv: kv[1],
        reverse=True,
    )
    if len(ranked) < 2:
        return False, None
    c1, s1 = ranked[0]
    c2, s2 = ranked[1]
    if s2 >= 2.5 and s2 >= s1 * 0.45:
        pair = {c1, c2}
        for rule_pair, reason in OVERLAP_AUTHORITY_RULES:
            if pair == rule_pair:
                return True, reason
    return False, None


def classify_text(text: str, citizen_hint: Optional[str] = None) -> tuple[str, float, dict[str, float], list[str], list[str]]:
    lower = text.lower()
    raw_scores: dict[str, float] = {cat: 0.0 for cat in CATEGORIES}
    matched_terms: dict[str, list[str]] = {cat: [] for cat in CATEGORIES}
    matched_concepts: dict[str, set[str]] = {cat: set() for cat in CATEGORIES}

    # 1. Multilingual concept & phrase lexicon scoring
    for cat, lexicon in CATEGORY_LEXICON.items():
        for term, concept, weight in lexicon:
            if term in lower:
                raw_scores[cat] += weight
                matched_terms[cat].append(term)
                matched_concepts[cat].add(concept)

    # 2. Semantic TF-IDF (char_wb n-gram cosine similarity) boost across paraphrases/inflections.
    # Safeguard: only let TF-IDF stand alone when similarity is strong (>= 0.34) so generic words
    # like "service" or shared script n-grams never fabricate an unrelated category (e.g., railways).
    sem_scores = semantic_similarity_scores(text)
    max_sem = max(sem_scores.values()) if sem_scores else 0.0
    for cat, sim in sem_scores.items():
        if cat not in raw_scores:
            continue
        if matched_terms[cat] and sim >= 0.18:
            raw_scores[cat] += sim * 3.5
        elif not matched_terms[cat] and sim >= 0.34:
            raw_scores[cat] += sim * 4.0
            matched_terms[cat].append(f"semantic_match:{sim:.2f}")

    # Gentle prior boost only if text has weak signal and citizen explicitly chose a category
    if citizen_hint in raw_scores and max(raw_scores.values()) < 2.0:
        raw_scores[citizen_hint] += 1.2
        matched_terms[citizen_hint].append(f"citizen_category_hint:{citizen_hint}")

    total_score = sum(raw_scores.values())
    # Safeguard: require meaningful semantic or concept evidence; never guess 'roads' or 'railways'
    if total_score <= 0.0 or (max(raw_scores.values()) < 1.5 and max_sem < 0.34):
        predicted = citizen_hint if citizen_hint in CATEGORIES else "other"
        normalized = {cat: round(1.0 / len(CATEGORIES), 3) for cat in CATEGORIES}
        return predicted, 0.26, normalized, [], []

    sorted_cats = sorted(raw_scores.items(), key=lambda item: item[1], reverse=True)
    top_cat, top_score = sorted_cats[0]
    runner_up_score = sorted_cats[1][1] if len(sorted_cats) > 1 else 0.0

    # Confidence reflects semantic strength + separation margin (strictly separate from priority!)
    margin = top_score - runner_up_score
    base_conf = top_score / max(total_score, 1.0)
    confidence = min(0.97, max(0.35, 0.44 + 0.36 * base_conf + 0.05 * min(margin, 4.0)))
    confidence = round(confidence, 2)

    normalized_scores = {
        cat: round(score / total_score, 3) for cat, score in sorted_cats
    }
    return (
        top_cat,
        confidence,
        normalized_scores,
        matched_terms[top_cat],
        sorted(matched_concepts[top_cat]),
    )


def classify_with_safeguards(text: str, citizen_hint: Optional[str] = None) -> dict[str, Any]:
    """Full classification output including authority-overlap & manual-review safeguards."""
    pred_cat, conf, norm_scores, terms, concepts = classify_text(text, citizen_hint)
    # Recompute raw concept scores purely for cross-authority overlap detection
    lower = text.lower()
    raw_concept: dict[str, float] = {cat: 0.0 for cat in CATEGORIES}
    for cat, lexicon in CATEGORY_LEXICON.items():
        for term, _concept, weight in lexicon:
            if term in lower:
                raw_concept[cat] += weight

    needs_manual_review = (not terms) or conf < MANUAL_REVIEW_CONFIDENCE_THRESHOLD
    needs_manual_routing, manual_routing_reason = detect_authority_overlap(raw_concept, pred_cat)
    if needs_manual_review:
        recommended_code = "GENERAL_ADMIN"
        needs_manual_routing = True
        manual_routing_reason = (
            manual_routing_reason
            or "Evidence is insufficient to auto-assign a specific authority — routed to Manual Triage."
        )
    else:
        recommended_code = CATEGORY_AUTHORITY_CODE.get(pred_cat, "GENERAL_ADMIN")

    return {
        "predicted_category": pred_cat,
        "classification_confidence": conf,
        "category_scores": norm_scores,
        "matched_terms": terms,
        "concepts": concepts,
        "needs_manual_review": needs_manual_review,
        "manual_review_reason": (
            "Insufficient semantic or concept evidence to auto-assign a category. Marked for manual review."
            if needs_manual_review
            else None
        ),
        "needs_manual_routing_review": needs_manual_routing,
        "manual_routing_reason": manual_routing_reason,
        "recommended_department_code": recommended_code,
    }


def build_concept_vector(text: str, category: str, concepts: list[str]) -> dict[str, float]:
    vec: dict[str, float] = {}
    vec[f"cat:{category}"] = 2.0
    for c in concepts:
        vec[f"concept:{c}"] = 2.5
    # Add English/ASCII tokens (ignoring tiny stopwords)
    stop = {"the", "and", "for", "has", "been", "our", "in", "of", "to", "is", "are", "not", "no", "with", "this", "from", "there", "have", "since", "very"}
    for tok in re.findall(r"[a-z0-9]{3,}", text.lower()):
        if tok not in stop:
            vec[f"tok:{tok}"] = vec.get(f"tok:{tok}", 0.0) + 0.6
    # Character 3-grams for Indic & Urdu Unicode script overlap
    for script_tok in re.findall(r"[\u0600-\u06FF\u0900-\u0DFF]{2,}", text):
        if len(script_tok) >= 3:
            for i in range(len(script_tok) - 2):
                gram = script_tok[i : i + 3]
                vec[f"g3:{gram}"] = vec.get(f"g3:{gram}", 0.0) + 0.45
    return vec


def cosine_similarity(v1: dict[str, float], v2: dict[str, float]) -> float:
    if not v1 or not v2:
        return 0.0
    common = set(v1.keys()) & set(v2.keys())
    if not common:
        return 0.0
    dot = sum(v1[k] * v2[k] for k in common)
    n1 = math.sqrt(sum(v * v for v in v1.values()))
    n2 = math.sqrt(sum(v * v for v in v2.values()))
    if n1 == 0 or n2 == 0:
        return 0.0
    return round(dot / (n1 * n2), 3)


def build_english_understanding(
    original_text: str,
    detected_lang: str,
    predicted_category: str,
    concepts: list[str],
    locality: str,
    duration_hours: Optional[int],
) -> str:
    cat_label = CATEGORY_LABELS.get(predicted_category, predicted_category)
    concept_phrases = [CONCEPT_ENGLISH_LABELS.get(c, c.replace("_", " ")) for c in concepts if c in CONCEPT_ENGLISH_LABELS]
    issue_desc = ", ".join(concept_phrases[:3]) if concept_phrases else cat_label.lower()

    duration_phrase = ""
    if duration_hours:
        if duration_hours % 24 == 0 and duration_hours >= 24:
            days = duration_hours // 24
            duration_phrase = f" persisting for approximately {days} day(s)"
        else:
            duration_phrase = f" persisting for approximately {duration_hours} hour(s)"

    if detected_lang == "en":
        return f"Civic complaint in {locality} concerning {issue_desc}{duration_phrase} (category: {cat_label})."

    lang_name = LANGUAGE_NAMES.get(detected_lang, detected_lang.upper())
    return (
        f"[MVP {lang_name}→EN concept summary] Citizen in {locality} reports {issue_desc}"
        f"{duration_phrase}. Classified under {cat_label}."
    )


def find_similar_complaints(
    db: Session,
    grievance: Grievance,
    predicted_category: str,
    concepts: list[str],
    threshold: Optional[float] = None,
    limit: int = 5,
) -> list[dict[str, Any]]:
    settings = get_settings()
    min_sim = threshold if threshold is not None else settings.similarity_threshold
    target_vec = build_concept_vector(grievance.original_text, predicted_category, concepts)

    candidates = (
        db.query(Grievance)
        .filter(Grievance.id != grievance.id)
        .all()
    )

    matches: list[dict[str, Any]] = []
    for cand in candidates:
        cand_analysis = cand.analysis
        cand_cat = (
            cand_analysis.predicted_category
            if cand_analysis
            else (cand.citizen_selected_category or "other")
        )
        cand_concepts = (
            cand_analysis.extracted_signals_json.get("concepts", [])
            if cand_analysis and cand_analysis.extracted_signals_json
            else []
        )
        cand_vec = build_concept_vector(cand.original_text, cand_cat, cand_concepts)
        sim = cosine_similarity(target_vec, cand_vec)
        dist = haversine_km(grievance.latitude, grievance.longitude, cand.latitude, cand.longitude)

        # Mild geographic proximity bonus only when there is already semantic/category similarity
        if cand_cat == predicted_category and dist <= settings.cluster_radius_km:
            sim = min(0.99, round(sim + 0.08, 3))

        if sim >= min_sim:
            shared = sorted(set(concepts) & set(cand_concepts))
            matches.append(
                {
                    "grievance_id": cand.id,
                    "tracking_id": cand.tracking_id,
                    "locality": cand.locality,
                    "category": cand_cat,
                    "status": cand.status,
                    "similarity_score": sim,
                    "distance_km": dist,
                    "shared_concepts": [CONCEPT_ENGLISH_LABELS.get(c, c.replace("_", " ")) for c in shared],
                    "excerpt": (cand.english_summary or cand.original_text)[:140],
                    "note": "Related signal only — not automatically merged.",
                }
            )

    matches.sort(key=lambda item: (item["similarity_score"], -(item["distance_km"] or 999)), reverse=True)
    return matches[:limit]


def analyze_grievance(
    db: Session,
    grievance: Grievance,
    transcription_language: Optional[str] = None,
    spoken_language: Optional[str] = None,
    spoken_language_probability: Optional[float] = None,
) -> ComplaintAnalysis:
    """Run independent language identification, classification, similarity search, and save analysis."""
    existing = db.query(ComplaintAnalysis).filter(ComplaintAnalysis.grievance_id == grievance.id).first()
    if existing and existing.extracted_signals_json:
        if transcription_language is None:
            transcription_language = existing.extracted_signals_json.get("transcription_language")
        if spoken_language is None:
            spoken_language = existing.extracted_signals_json.get("spoken_language")
        if spoken_language_probability is None:
            spoken_language_probability = existing.extracted_signals_json.get("spoken_language_probability")

    # Independent text-based detection strictly from original_text (NEVER copies selected_language).
    text_detected_lang, text_lang_conf, text_lang_reason = detect_language(grievance.original_text)

    # For voice input, Whisper's auto-detected spoken_language is primary when available & confident;
    # text-based detection acts as an independent cross-check.
    spoken_code = (spoken_language or "").split("-")[0].lower() if spoken_language else None
    language_consistent: Optional[bool] = None
    language_warning: Optional[str] = None

    if grievance.input_mode == "voice" and spoken_code and spoken_code in LANGUAGE_NAMES:
        detected_lang = spoken_code
        lang_conf = round(spoken_language_probability if spoken_language_probability is not None else text_lang_conf, 2)
        language_consistent = (spoken_code == text_detected_lang)
        lang_reason = (
            f"Spoken language identified as {LANGUAGE_NAMES[spoken_code]} ({int(lang_conf * 100)}%) "
            f"by automatic speech recognition. Independent transcript check: "
            f"{LANGUAGE_NAMES.get(text_detected_lang, text_detected_lang)} ({int(text_lang_conf * 100)}%)."
        )
        if not language_consistent:
            language_warning = (
                f"Audio speech detector identified {LANGUAGE_NAMES[spoken_code]}, whereas transcript script "
                f"indicates {LANGUAGE_NAMES.get(text_detected_lang, text_detected_lang)} "
                "(possible mixed-language speech or ASR script mismatch)."
            )
    else:
        detected_lang = text_detected_lang
        lang_conf = text_lang_conf
        lang_reason = text_lang_reason

    cls_out = classify_with_safeguards(grievance.original_text, grievance.citizen_selected_category)
    predicted_cat = cls_out["predicted_category"]
    cls_conf = cls_out["classification_confidence"]
    cat_scores = cls_out["category_scores"]
    matched_terms = cls_out["matched_terms"]
    concepts = cls_out["concepts"]
    needs_manual_review = cls_out["needs_manual_review"]
    manual_review_reason = cls_out["manual_review_reason"]
    needs_manual_routing_review = cls_out["needs_manual_routing_review"]
    manual_routing_reason = cls_out["manual_routing_reason"]

    duration_hours, duration_reason = extract_duration_hours(
        grievance.original_text, grievance.duration_hours
    )
    safety_flags = extract_safety_flags(grievance.original_text)

    if grievance.duration_hours is None and duration_hours is not None:
        grievance.duration_hours = duration_hours

    english_understanding = build_english_understanding(
        grievance.original_text,
        detected_lang,
        predicted_cat,
        concepts,
        grievance.locality,
        duration_hours,
    )
    grievance.english_summary = english_understanding

    similar = find_similar_complaints(db, grievance, predicted_cat, concepts)

    cat_label = CATEGORY_LABELS.get(predicted_cat, predicted_cat)
    if needs_manual_review:
        explanation = (
            f"Flagged for Manual Review ({int(cls_conf * 100)}% confidence): no strong category-specific "
            "civic terms were matched from the complaint meaning. Please review manually rather than "
            "relying on 'Other'."
        )
    else:
        terms_display = ", ".join(matched_terms[:5])
        explanation = (
            f"Classified as {cat_label} ({int(cls_conf * 100)}% confidence) based on complaint "
            f"meaning indicators: [{terms_display}]."
        )
    if grievance.citizen_selected_category and grievance.citizen_selected_category != predicted_cat:
        selected_label = CATEGORY_LABELS.get(
            grievance.citizen_selected_category, grievance.citizen_selected_category
        )
        explanation += (
            f" Note: AI suggestion differs from citizen-selected category '{selected_label}'."
        )
    if similar:
        explanation += f" Found {len(similar)} related complaint(s) (kept separate, not auto-merged)."

    preferred_lang = grievance.selected_language
    preferred_differs = bool(preferred_lang and preferred_lang != "auto" and preferred_lang != detected_lang)
    trans_base = (transcription_language or "").split("-")[0].lower() if transcription_language else None
    transcription_differs = bool(trans_base and trans_base != detected_lang)

    signals = {
        "matched_terms": matched_terms[:10],
        "concepts": concepts,
        "safety_flags": safety_flags,
        "duration_hours": duration_hours,
        "duration_reason": duration_reason,
        "locality": grievance.locality,
        "similar_count": len(similar),
        "nearby_similar_count": sum(
            1 for s in similar if (s.get("distance_km") or 99) <= get_settings().cluster_radius_km
        ),
        "preferred_language": preferred_lang,
        "preferred_language_differs": preferred_differs,
        "spoken_language": spoken_code if grievance.input_mode == "voice" else None,
        "spoken_language_probability": spoken_language_probability if grievance.input_mode == "voice" else None,
        "text_detected_language": text_detected_lang,
        "language_consistent": language_consistent,
        "language_warning": language_warning,
        "transcription_language": transcription_language if grievance.input_mode == "voice" else None,
        "transcription_language_differs": transcription_differs if grievance.input_mode == "voice" else False,
        "needs_manual_review": needs_manual_review,
        "manual_review_reason": manual_review_reason,
        "needs_manual_routing_review": needs_manual_routing_review,
        "manual_routing_reason": manual_routing_reason,
        "recommended_department_code": cls_out["recommended_department_code"],
    }

    if existing:
        existing.detected_language = detected_lang
        existing.language_confidence = lang_conf
        existing.language_explanation = lang_reason
        existing.predicted_category = predicted_cat
        existing.classification_confidence = cls_conf
        existing.english_understanding = english_understanding
        existing.classification_explanation = explanation
        existing.extracted_signals_json = signals
        existing.category_scores_json = cat_scores
        existing.similar_complaints_json = similar
        existing.analysis_engine = ANALYSIS_ENGINE_NAME
        existing.is_simulated_mvp = True
        analysis = existing
    else:
        analysis = ComplaintAnalysis(
            grievance_id=grievance.id,
            detected_language=detected_lang,
            language_confidence=lang_conf,
            language_explanation=lang_reason,
            predicted_category=predicted_cat,
            classification_confidence=cls_conf,
            english_understanding=english_understanding,
            classification_explanation=explanation,
            extracted_signals_json=signals,
            category_scores_json=cat_scores,
            similar_complaints_json=similar,
            analysis_engine=ANALYSIS_ENGINE_NAME,
            is_simulated_mvp=True,
        )
        db.add(analysis)

    db.flush()
    return analysis
