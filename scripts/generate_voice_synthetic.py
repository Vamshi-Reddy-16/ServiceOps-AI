"""Generate original appliance-service utterances with local macOS voices."""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
from pathlib import Path

UTTERANCES = {
    "en": [
        ("confirm", "Please confirm my refrigerator visit tomorrow morning."),
        ("confirm", "I will be home for the washing machine appointment."),
        ("cancel", "Please cancel my microwave repair visit."),
        ("cancel", "I cannot attend, cancel the appliance appointment."),
        ("reschedule", "Can you move my air conditioner visit to the afternoon?"),
        ("reschedule", "I need to reschedule the refrigerator service."),
        ("detail", "The fridge is not cooling and the landmark is near Metro station."),
        ("detail", "My washing machine leaks near the blue school gate."),
        ("urgent", "There is a burning smell from the microwave; stop the visit and escalate."),
        ("question", "How much is the inspection charge for a refrigerator?"),
        ("confirm", "Yes, I accept the two hour technician slot."),
        ("cancel", "Do not call me again about this appointment."),
        ("reschedule", "I am available after lunch, please offer another slot."),
        ("detail", "The AC makes a loud noise at my apartment landmark."),
        ("urgent", "The appliance is sparking, I have stopped using it."),
        ("question", "Do you service dishwashers in Hyderabad?"),
        ("confirm", "The technician can visit at ten in the morning."),
        ("detail", "The oven is not heating near the main road landmark."),
        ("cancel", "I will not be home, please cancel today's visit."),
        ("reschedule", "Move my purifier appointment to tomorrow evening."),
    ],
    "hi": [
        ("confirm", "कृपया मेरी फ्रिज़ विज़िट कल सुबह पक्की करें।"),
        ("confirm", "मैं वॉशिंग मशीन के समय घर पर रहूंगा।"),
        ("cancel", "मेरी माइक्रोवेव रिपेयर विज़िट रद्द करें।"),
        ("cancel", "मैं उपलब्ध नहीं हूं, अपॉइंटमेंट रद्द कर दें।"),
        ("reschedule", "एसी की विज़िट दोपहर के बाद कर सकते हैं?"),
        ("reschedule", "फ्रिज़ सर्विस का समय बदलना है।"),
        ("detail", "फ्रिज़ ठंडा नहीं कर रहा और लैंडमार्क मेट्रो स्टेशन है।"),
        ("detail", "वॉशिंग मशीन स्कूल गेट के पास पानी लीक करती है।"),
        ("urgent", "माइक्रोवेव से जलने की गंध आ रही है, तुरंत मदद चाहिए।"),
        ("question", "फ्रिज़ के निरीक्षण का शुल्क कितना है?"),
        ("confirm", "हां, दो घंटे का टेक्नीशियन स्लॉट स्वीकार है।"),
        ("cancel", "मुझे फिर से कॉल मत करना।"),
        ("reschedule", "मैं लंच के बाद उपलब्ध हूं, दूसरा स्लॉट दें।"),
        ("detail", "एसी में तेज़ आवाज़ आती है, घर मुख्य सड़क के पास है।"),
        ("urgent", "उपकरण से चिंगारी निकल रही है, मैंने उसे बंद कर दिया है।"),
        ("question", "क्या आप हैदराबाद में डिशवॉशर ठीक करते हैं?"),
        ("confirm", "टेक्नीशियन दस बजे सुबह आ सकता है।"),
        ("detail", "ओवन गर्म नहीं हो रहा, लैंडमार्क मुख्य रोड है।"),
        ("cancel", "मैं घर पर नहीं रहूंगा, आज की विज़िट रद्द करें।"),
        ("reschedule", "प्यूरिफायर की विज़िट कल शाम कर दें।"),
    ],
    "te": [
        ("confirm", "దయచేసి నా ఫ్రిజ్ సందర్శనను రేపు ఉదయం నిర్ధారించండి."),
        ("confirm", "వాషింగ్ మెషీన్ అపాయింట్మెంట్ సమయంలో నేను ఇంట్లో ఉంటాను."),
        ("cancel", "నా మైక్రోవేవ్ మరమ్మత్తు సందర్శనను రద్దు చేయండి."),
        ("cancel", "నేను అందుబాటులో లేను, అపాయింట్మెంట్ రద్దు చేయండి."),
        ("reschedule", "ఏసీ సందర్శనను మధ్యాహ్నం తర్వాత మార్చగలరా?"),
        ("reschedule", "ఫ్రిజ్ సర్వీస్ సమయాన్ని మార్చాలి."),
        ("detail", "ఫ్రిజ్ చల్లగా చేయడం లేదు, ల్యాండ్‌మార్క్ మెట్రో స్టేషన్."),
        ("detail", "వాషింగ్ మెషీన్ స్కూల్ గేట్ దగ్గర నీరు కారుతోంది."),
        ("urgent", "మైక్రోవేవ్ నుండి కాలిన వాసన వస్తోంది, వెంటనే సహాయం కావాలి."),
        ("question", "ఫ్రిజ్ తనిఖీ ఛార్జీ ఎంత?"),
        ("confirm", "రెండు గంటల టెక్నీషియన్ స్లాట్ నాకు సరిపోతుంది."),
        ("cancel", "ఇకపై నాకు కాల్ చేయవద్దు."),
        ("reschedule", "లంచ్ తర్వాత అందుబాటులో ఉంటాను, మరో స్లాట్ ఇవ్వండి."),
        ("detail", "ఏసీ పెద్ద శబ్దం చేస్తోంది, ఇల్లు మెయిన్ రోడ్ దగ్గర ఉంది."),
        ("urgent", "పరికరం నుండి స్పార్క్ వస్తోంది, నేను ఆపేశాను."),
        ("question", "హైదరాబాద్‌లో డిష్‌వాషర్ సర్వీస్ చేస్తారా?"),
        ("confirm", "టెక్నీషియన్ ఉదయం పది గంటలకు రావచ్చు."),
        ("detail", "ఓవెన్ వేడెక్కడం లేదు, ల్యాండ్‌మార్క్ మెయిన్ రోడ్."),
        ("cancel", "నేను ఇంట్లో ఉండను, ఈరోజు సందర్శన రద్దు చేయండి."),
        ("reschedule", "ప్యూరిఫైయర్ సందర్శనను రేపు సాయంత్రానికి మార్చండి."),
    ],
    "hinglish": [
        ("confirm", "Please meri fridge visit kal morning confirm kar do."),
        ("confirm", "Washing machine appointment ke time main ghar par rahunga."),
        ("cancel", "Meri microwave repair visit cancel kar do."),
        ("cancel", "Main available nahi hoon, appointment cancel please."),
        ("reschedule", "AC visit ko afternoon ke baad reschedule kar sakte ho?"),
        ("reschedule", "Fridge service ka time change karna hai."),
        ("detail", "Fridge cool nahi kar raha, landmark Metro station ke paas hai."),
        ("detail", "Washing machine school gate ke near leak kar rahi hai."),
        ("urgent", "Microwave se burning smell aa rahi hai, urgent help chahiye."),
        ("question", "Fridge inspection charge kitna hai?"),
        ("confirm", "Haan, two hour technician slot accept hai."),
        ("cancel", "Mujhe dobara call mat karna."),
        ("reschedule", "Lunch ke baad available hoon, another slot offer karo."),
        ("detail", "AC loud noise kar raha hai, ghar main road ke paas hai."),
        ("urgent", "Appliance spark kar raha hai, maine use band kar diya."),
        ("question", "Hyderabad mein dishwasher service karte ho?"),
        ("confirm", "Technician ten AM par aa sakta hai."),
        ("detail", "Oven heat nahi kar raha, landmark main road hai."),
        ("cancel", "Main ghar par nahi rahunga, aaj ki visit cancel karo."),
        ("reschedule", "Purifier appointment ko kal evening shift kar do."),
    ],
}


def main() -> None:
    if platform.system() != "Darwin":
        raise SystemExit("This original speech-synthesis fixture requires macOS say")
    root = Path("data/voice_cache/synthetic")
    root.mkdir(parents=True, exist_ok=True)
    manifest = []
    voices = {"en": "Aman", "hi": "Lekha", "te": "Geeta", "hinglish": "Aman"}
    for language, rows in UTTERANCES.items():
        for index, (intent, text) in enumerate(rows, 1):
            path = root / f"{language}-{index:02d}.aiff"
            subprocess.run(["say", "-v", voices[language], "-o", str(path), text], check=True)
            manifest.append(
                {
                    "id": path.stem,
                    "language": language,
                    "intent": intent,
                    "text": text,
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
            )
    output = Path("docs/evidence/voice-synthetic-manifest.json")
    output.write_text(
        json.dumps(
            {
                "license": "original local synthesis",
                "voice_engine": "macOS say",
                "samples": manifest,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    print(f"generated {len(manifest)} original synthesized samples")


if __name__ == "__main__":
    main()
