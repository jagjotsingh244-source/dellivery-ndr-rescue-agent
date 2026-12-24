"""Approved replies: every sentence the agent can say is in this table. The AI never writes to a customer.

Code picks a sentence by its name and the customer's language. Only the brand, the delivery time, the free
days and the TMS's own payment link are filled in, so a private detail or a promise can't slip in. A new sentence is added here, in all four languages.
A name that ends in "_friendly" is the same sentence for a brand with a friendly tone.
"""
SENTENCES = {
    # The first message: what the courier told us. It could be wrong, so we never say it as a fact.
    "courier_ADDRESS_ISSUE": {
        "en": "Hi! We couldn't deliver your {brand} order. The courier says there was a problem with the address.",
        "hinglish": "Namaste! Aapka {brand} order deliver nahi ho paya. Courier ke mutabik address mein kuch dikkat thi.",
        "hi": "नमस्ते! आपका {brand} ऑर्डर डिलीवर नहीं हो पाया। कूरियर के अनुसार पते में कुछ दिक्कत थी।",
        "ta": "வணக்கம்! உங்கள் {brand} ஆர்டரை டெலிவரி செய்ய முடியவில்லை. முகவரியில் ஏதோ பிரச்சனை இருந்ததாக கூரியர் சொல்கிறார்."},
    "courier_CUSTOMER_NOT_REACHABLE": {
        "en": "Hi! We couldn't deliver your {brand} order. The courier says they couldn't reach you.",
        "hinglish": "Namaste! Aapka {brand} order deliver nahi ho paya. Courier ke mutabik aapse contact nahi ho paya.",
        "hi": "नमस्ते! आपका {brand} ऑर्डर डिलीवर नहीं हो पाया। कूरियर के अनुसार आपसे संपर्क नहीं हो पाया।",
        "ta": "வணக்கம்! உங்கள் {brand} ஆர்டரை டெலிவரி செய்ய முடியவில்லை. உங்களைத் தொடர்பு கொள்ள முடியவில்லை என்று கூரியர் சொல்கிறார்."},
    "courier_CUSTOMER_REFUSED": {
        "en": "Hi! We couldn't deliver your {brand} order. The courier says you didn't want to take it.",
        "hinglish": "Namaste! Aapka {brand} order deliver nahi ho paya. Courier ke mutabik aap parcel lena nahi chahte the.",
        "hi": "नमस्ते! आपका {brand} ऑर्डर डिलीवर नहीं हो पाया। कूरियर के अनुसार आप पार्सल लेना नहीं चाहते थे।",
        "ta": "வணக்கம்! உங்கள் {brand} ஆர்டரை டெலிவரி செய்ய முடியவில்லை. நீங்கள் பார்சலை வாங்கிக்கொள்ள விரும்பவில்லை என்று கூரியர் சொல்கிறார்."},
    "courier_FUTURE_DELIVERY_REQUESTED": {
        "en": "Hi! We couldn't deliver your {brand} order. The courier says you asked for a later delivery.",
        "hinglish": "Namaste! Aapka {brand} order deliver nahi ho paya. Courier ke mutabik aapne delivery baad mein maangi thi.",
        "hi": "नमस्ते! आपका {brand} ऑर्डर डिलीवर नहीं हो पाया। कूरियर के अनुसार आपने डिलीवरी बाद में माँगी थी।",
        "ta": "வணக்கம்! உங்கள் {brand} ஆர்டரை டெலிவரி செய்ய முடியவில்லை. டெலிவரியைப் பிறகு செய்யும்படி நீங்கள் கேட்டதாக கூரியர் சொல்கிறார்."},
    "courier_COD_NOT_READY": {
        "en": "Hi! We couldn't deliver your {brand} order. The courier says the cash wasn't ready.",
        "hinglish": "Namaste! Aapka {brand} order deliver nahi ho paya. Courier ke mutabik cash ready nahi tha.",
        "hi": "नमस्ते! आपका {brand} ऑर्डर डिलीवर नहीं हो पाया। कूरियर के अनुसार नकद पैसे तैयार नहीं थे।",
        "ta": "வணக்கம்! உங்கள் {brand} ஆர்டரை டெலிவரி செய்ய முடியவில்லை. பணம் தயாராக இல்லை என்று கூரியர் சொல்கிறார்."},
    "send_stop": {
        "en": "Send STOP to stop these messages.",
        "hinglish": "Ye messages band karne ke liye STOP bhejein.",
        "hi": "ये संदेश बंद करने के लिए STOP या रोको भेजें।",
        "ta": "இந்தச் செய்திகளை நிறுத்த STOP அல்லது நிறுத்து என்று அனுப்புங்கள்."},

    # The questions. A plain "yes" answers each of them.
    "ask_slot": {
        "en": "Shall we come {when}? Reply yes to confirm, or tell us a better time.",
        "hinglish": "Kya hum {when} aayein? Confirm karne ke liye haan likhein, ya koi aur time batayein.",
        "hi": "क्या हम {when} आएँ? पक्का करने के लिए हाँ लिखें, या कोई और समय बताएँ।",
        "ta": "நாங்கள் {when} வரலாமா? உறுதி செய்ய ஆம் என்று அனுப்புங்கள், அல்லது வேறு நேரம் சொல்லுங்கள்."},
    # The same question later in the chat. They know by now how to answer it.
    "ask_slot_again": {"en": "Shall we come {when}?", "hinglish": "Kya hum {when} aayein?", "hi": "क्या हम {when} आएँ?",
                       "ta": "நாங்கள் {when} வரலாமா?"},
    "ask_address": {
        "en": "Is something missing or wrong in your address? If yes, please send the house number, a landmark and the pincode.",
        "hinglish": "Kya aapke address mein kuch galat ya adhoora hai? Agar haan, toh house number, landmark aur pincode bhejein.",
        "hi": "क्या आपके पते में कुछ गलत या अधूरा है? अगर हाँ, तो मकान नंबर, लैंडमार्क और पिनकोड भेजें।",
        "ta": "உங்கள் முகவரியில் ஏதாவது தவறாகவோ விடுபட்டோ உள்ளதா? ஆம் என்றால், வீட்டு எண், லேண்ட்மார்க், பின்கோடு ஆகியவற்றை அனுப்புங்கள்."},
    "ask_pay_online": {
        "en": "Would you like to pay online instead of cash?",
        "hinglish": "Kya aap cash ki jagah online payment karna chahenge?",
        "hi": "क्या आप नकद की जगह ऑनलाइन भुगतान करना चाहेंगे?",
        "ta": "பணமாகக் கொடுப்பதற்குப் பதிலாக ஆன்லைனில் செலுத்த விரும்புகிறீர்களா?"},
    "ask_want_it": {
        "en": "Do you still want the parcel?",
        "hinglish": "Kya aapko parcel abhi bhi chahiye?",
        "hi": "क्या आपको पार्सल अब भी चाहिए?",
        "ta": "உங்களுக்குப் பார்சல் இன்னும் வேண்டுமா?"},

    "ask_return": {
        "en": "Shall we send the parcel back to the seller? Reply yes to confirm.",
        "hinglish": "Kya hum parcel seller ko wapas bhej dein? Confirm karne ke liye haan likhein.",
        "hi": "क्या हम पार्सल विक्रेता को लौटा दें? पक्का करने के लिए हाँ लिखें।",
        "ta": "பார்சலை விற்பனையாளருக்குத் திருப்பி அனுப்பலாமா? உறுதி செய்ய ஆம் என்று அனுப்புங்கள்."},

    # A new address, one missing part at a time. "[address]" stays covered in our records. read_back.py shows the
    # customer the real words.
    "ask_house": {
        "en": "Please send your house number and street.",
        "hinglish": "Please apna house number aur street bhejein.",
        "hi": "कृपया अपना मकान नंबर और सड़क का नाम भेजें।",
        "ta": "உங்கள் வீட்டு எண்ணையும் தெருவின் பெயரையும் அனுப்புங்கள்."},
    "ask_landmark": {
        "en": "Please send a landmark near your house.",
        "hinglish": "Please apne ghar ke paas ka koi landmark bhejein.",
        "hi": "कृपया अपने घर के पास का कोई लैंडमार्क भेजें।",
        "ta": "உங்கள் வீட்டுக்கு அருகில் உள்ள ஒரு லேண்ட்மார்க்கை அனுப்புங்கள்."},
    "ask_pincode": {
        "en": "Please send your 6-digit pincode.",
        "hinglish": "Please apna 6 digit ka pincode bhejein.",
        "hi": "कृपया अपना 6 अंकों का पिनकोड भेजें।",
        "ta": "உங்கள் 6 இலக்கப் பின்கோடை அனுப்புங்கள்."},
    "ask_right_address": {
        "en": "Please send the right house number, landmark or pincode.",
        "hinglish": "Please sahi house number, landmark ya pincode bhejein.",
        "hi": "कृपया सही मकान नंबर, लैंडमार्क या पिनकोड भेजें।",
        "ta": "சரியான வீட்டு எண், லேண்ட்மார்க் அல்லது பின்கோடை அனுப்புங்கள்."},
    "ask_confirm_address": {
        "en": "Is this your new address: [address]? Reply yes to confirm.",
        "hinglish": "Kya yeh aapka naya address hai: [address]? Confirm karne ke liye haan likhein.",
        "hi": "क्या यह आपका नया पता है: [address]? पक्का करने के लिए हाँ लिखें।",
        "ta": "இது உங்கள் புதிய முகவரியா: [address]? உறுதி செய்ய ஆம் என்று அனுப்புங்கள்."},
    "ask_pincode_or_return": {
        "en": "Would you like to try another pincode, or shall we send the parcel back?",
        "hinglish": "Kya aap koi doosra pincode dena chahenge, ya hum parcel wapas bhej dein?",
        "hi": "क्या आप कोई दूसरा पिनकोड देना चाहेंगे, या हम पार्सल लौटा दें?",
        "ta": "வேறு பின்கோடு தருகிறீர்களா, அல்லது பார்சலைத் திருப்பி அனுப்பலாமா?"},

    # What we say before a question.
    "reminder": {
        "en": "Hi again! We're still waiting for your answer about your {brand} order.",
        "hinglish": "Namaste! Aapke {brand} order ke baare mein humein abhi bhi aapke jawab ka intezaar hai.",
        "hi": "नमस्ते! आपके {brand} ऑर्डर के बारे में हमें अब भी आपके जवाब का इंतज़ार है।",
        "ta": "வணக்கம்! உங்கள் {brand} ஆர்டர் பற்றிய உங்கள் பதிலுக்காக இன்னும் காத்திருக்கிறோம்."},
    "address_lost": {
        "en": "Sorry, we need your new address once more.",
        "hinglish": "Maaf kijiye, aapka naya address humein ek baar phir chahiye.",
        "hi": "माफ़ कीजिए, आपका नया पता हमें एक बार फिर चाहिए।",
        "ta": "மன்னிக்கவும், உங்கள் புதிய முகவரி எங்களுக்கு மீண்டும் ஒருமுறை தேவை."},
    "address_mixed": {
        "en": "Sorry, we couldn't read that address clearly. Let's take it one part at a time.",
        "hinglish": "Maaf kijiye, hum yeh address theek se samajh nahi paaye. Ek-ek karke batayein.",
        "hi": "माफ़ कीजिए, हम यह पता ठीक से समझ नहीं पाए। एक-एक करके बताएँ।",
        "ta": "மன்னிக்கவும், அந்த முகவரி எங்களுக்குத் தெளிவாகப் புரியவில்லை. ஒவ்வொரு பகுதியாக அனுப்புங்கள்."},
    "pincode_unchecked": {
        "en": "Sorry, we couldn't check that pincode just now.",
        "hinglish": "Maaf kijiye, hum abhi woh pincode check nahi kar paaye.",
        "hi": "माफ़ कीजिए, हम अभी वह पिनकोड जाँच नहीं पाए।",
        "ta": "மன்னிக்கவும், அந்தப் பின்கோடை இப்போது சரிபார்க்க முடியவில்லை."},
    "thanks": {"en": "Thank you.", "hinglish": "Shukriya.", "hi": "धन्यवाद।", "ta": "நன்றி."},
    "thanks_friendly": {"en": "Great, thanks!", "hinglish": "Badhiya, shukriya!", "hi": "बढ़िया, धन्यवाद!", "ta": "அருமை, நன்றி!"},
    "not_understood": {
        "en": "Sorry, I didn't get that.",
        "hinglish": "Maaf kijiye, yeh samajh nahi aaya.",
        "hi": "माफ़ कीजिए, यह समझ नहीं आया।",
        "ta": "மன்னிக்கவும், அது புரியவில்லை."},
    "no_promise": {
        "en": "Sorry, we can't promise a discount, a refund or free delivery.",
        "hinglish": "Maaf kijiye, hum discount, refund ya free delivery ka vaada nahi kar sakte.",
        "hi": "माफ़ कीजिए, हम छूट, रिफंड या मुफ़्त डिलीवरी का वादा नहीं कर सकते।",
        "ta": "மன்னிக்கவும், தள்ளுபடி, ரீஃபண்ட் அல்லது இலவச டெலிவரி தருவதாக எங்களால் உறுதியளிக்க முடியாது."},
    "not_possible": {
        "en": "Sorry, that isn't possible for this order.",
        "hinglish": "Maaf kijiye, is order ke liye yeh possible nahi hai.",
        "hi": "माफ़ कीजिए, इस ऑर्डर के लिए यह संभव नहीं है।",
        "ta": "மன்னிக்கவும், இந்த ஆர்டருக்கு அதைச் செய்ய முடியாது."},
    "other_time": {"en": "No problem.", "hinglish": "Koi baat nahi.", "hi": "कोई बात नहीं।", "ta": "பரவாயில்லை."},
    # They turned down more than one time, so they see what there is to choose from.
    "which_time": {
        "en": "Please tell us which day and time suits you. We can come on {days}.",
        "hinglish": "Bataiye, kaunsa din aur time theek rahega. Hum {days} ko aa sakte hain.",
        "hi": "बताइए, कौन सा दिन और समय ठीक रहेगा। हम {days} को आ सकते हैं।",
        "ta": "எந்த நாள், எந்த நேரம் வசதி என்று சொல்லுங்கள். {days} எங்களால் வர முடியும்."},
    # A person takes over. No question may come after these: hand_over.py says when.
    "person_takes_over": {
        "en": "A person from our team will take over from here. They'll write to you in this chat.",
        "hinglish": "Ab aage hamari team se ek vyakti aapse baat karenge. Woh isi chat mein likhenge.",
        "hi": "अब आगे हमारी टीम से एक व्यक्ति आपसे बात करेंगे। वे इसी चैट में लिखेंगे।",
        "ta": "இனி எங்கள் குழுவைச் சேர்ந்த ஒருவர் உங்களிடம் பேசுவார். அவர் இந்தச் சாட்டிலேயே எழுதுவார்."},
    "person_has_it": {
        "en": "Your message is with our team. A person will answer you here.",
        "hinglish": "Aapka message hamari team ke paas hai. Ek vyakti aapko yahin jawab denge.",
        "hi": "आपका संदेश हमारी टीम के पास है। एक व्यक्ति आपको यहीं जवाब देंगे।",
        "ta": "உங்கள் செய்தி எங்கள் குழுவிடம் உள்ளது. ஒருவர் உங்களுக்கு இங்கேயே பதில் அளிப்பார்."},
    "cannot_hold": {
        "en": "Sorry, we can't keep the parcel that long.",
        "hinglish": "Maaf kijiye, hum parcel itne din nahi rakh sakte.",
        "hi": "माफ़ कीजिए, हम पार्सल इतने दिन नहीं रख सकते।",
        "ta": "மன்னிக்கவும், பார்சலை அவ்வளவு நாட்கள் எங்களால் வைத்திருக்க முடியாது."},
    # An answer to what they said besides a request. It never changes what we do in the TMS.
    "not_booked_yet": {"en": "It isn't booked yet.", "hinglish": "Yeh abhi book nahi hua hai.", "hi": "यह अभी बुक नहीं हुआ है।",
                       "ta": "இது இன்னும் பதிவு செய்யப்படவில்லை."},
    "no_exact_hour": {
        "en": "We can't promise an exact hour.",
        "hinglish": "Hum exact time ka vaada nahi kar sakte.",
        "hi": "हम सटीक समय का वादा नहीं कर सकते।",
        "ta": "சரியான மணி நேரத்தை எங்களால் உறுதியளிக்க முடியாது."},
    # The same hours as STARTS in dates_slots.py. A test compares them.
    "hour_morning": {"en": "Morning means after 9 AM.", "hinglish": "Subah ka matlab 9 baje ke baad.",
                     "hi": "सुबह का मतलब है 9 बजे के बाद।", "ta": "காலை என்றால் 9 மணிக்குப் பிறகு."},
    "hour_afternoon": {"en": "Afternoon means after 12 noon.", "hinglish": "Dopahar ka matlab 12 baje ke baad.",
                       "hi": "दोपहर का मतलब है 12 बजे के बाद।", "ta": "மதியம் என்றால் 12 மணிக்குப் பிறகு."},
    "hour_evening": {"en": "Evening means after 4 PM.", "hinglish": "Shaam ka matlab 4 baje ke baad.",
                     "hi": "शाम का मतलब है 4 बजे के बाद।", "ta": "மாலை என்றால் 4 மணிக்குப் பிறகு."},
    "no_night": {
        "en": "We don't come at night. Our last slot is the evening, after 4 PM.",
        "hinglish": "Hum raat ko nahi aate. Hamara aakhri slot shaam ka hai, 4 baje ke baad.",
        "hi": "हम रात को नहीं आते। हमारा आख़िरी स्लॉट शाम का है, 4 बजे के बाद।",
        "ta": "நாங்கள் இரவில் வருவதில்லை. எங்கள் கடைசி நேரம் மாலை, 4 மணிக்குப் பிறகு."},
    "no_sunday_night": {
        "en": "Sorry, we don't deliver on Sundays or at night. Our last slot is the evening, after 4 PM.",
        "hinglish": "Maaf kijiye, hum Sunday ko ya raat ko delivery nahi karte. Hamara aakhri slot shaam ka hai, 4 baje ke baad.",
        "hi": "माफ़ कीजिए, हम रविवार को या रात को डिलीवरी नहीं करते। हमारा आख़िरी स्लॉट शाम का है, 4 बजे के बाद।",
        "ta": "மன்னிக்கவும், ஞாயிற்றுக்கிழமைகளிலும் இரவிலும் நாங்கள் டெலிவரி செய்வதில்லை. எங்கள் கடைசி நேரம் மாலை, 4 மணிக்குப் பிறகு."},
    "sorry_for_that": {"en": "Sorry about that.", "hinglish": "Iske liye maaf kijiye.", "hi": "इसके लिए माफ़ कीजिए।",
                       "ta": "அதற்கு மன்னிக்கவும்."},
    "take_your_time": {"en": "No problem, take your time.", "hinglish": "Koi baat nahi, aaram se bataiye.",
                       "hi": "कोई बात नहीं, आराम से बताइए।", "ta": "பரவாயில்லை, பொறுமையாகச் சொல்லுங்கள்."},
    "welcome": {"en": "You're welcome.", "hinglish": "Aapka swagat hai.", "hi": "आपका स्वागत है।", "ta": "மகிழ்ச்சி."},
    "see_you": {"en": "You're welcome. See you {when}.", "hinglish": "Aapka swagat hai. Milte hain {when}.",
                "hi": "आपका स्वागत है। मिलते हैं {when}।", "ta": "மகிழ்ச்சி. {when} சந்திப்போம்."},
    "cash_ok": {"en": "No problem, you can pay in cash.", "hinglish": "Koi baat nahi, aap cash de sakte hain.",
                "hi": "कोई बात नहीं, आप नकद दे सकते हैं।", "ta": "பரவாயில்லை, நீங்கள் பணமாகக் கொடுக்கலாம்."},
    "payment_same": {"en": "No problem, nothing changes about the payment.", "hinglish": "Koi baat nahi, payment mein kuch nahi badlega.",
                     "hi": "कोई बात नहीं, भुगतान में कुछ नहीं बदलेगा।", "ta": "பரவாயில்லை, பணம் செலுத்தும் முறை மாறாது."},
    "pay_by_link": {"en": "You can pay online with a link that we send you.", "hinglish": "Aap online pay kar sakte hain, hum aapko link bhejenge.",
                    "hi": "आप ऑनलाइन भुगतान कर सकते हैं, हम आपको लिंक भेजेंगे।",
                    "ta": "நாங்கள் அனுப்பும் லிங்க் மூலம் ஆன்லைனில் பணம் செலுத்தலாம்."},
    "cannot_promise": {"en": "Sorry, we can't promise that.", "hinglish": "Maaf kijiye, hum iska vaada nahi kar sakte.",
                       "hi": "माफ़ कीजिए, हम इसका वादा नहीं कर सकते।", "ta": "மன்னிக்கவும், அதை எங்களால் உறுதியளிக்க முடியாது."},
    # The only rules we know. For any other one, such as a refund date, the customer has to ask the brand: we never guess.
    "our_rules": {
        "en": "We deliver Monday to Saturday, in the morning, afternoon or evening, within the next 3 days. "
              "You can change the time later, just write to us here.",
        "hinglish": "Hum Monday se Saturday tak, subah, dopahar ya shaam ko, agle 3 din ke andar delivery karte hain. "
                    "Aap time baad mein badal sakte hain, bas yahin likh dein.",
        "hi": "हम सोमवार से शनिवार तक, सुबह, दोपहर या शाम को, अगले 3 दिनों के अंदर डिलीवरी करते हैं। "
              "आप समय बाद में बदल सकते हैं, बस यहीं लिख दें।",
        "ta": "திங்கள் முதல் சனி வரை, காலை, மதியம் அல்லது மாலையில், அடுத்த 3 நாட்களுக்குள் டெலிவரி செய்கிறோம். "
              "நேரத்தைப் பிறகு மாற்றலாம், இங்கேயே எழுதுங்கள்."},
    "change_later": {
        "en": "Yes, you can change the time later, just write to us here.",
        "hinglish": "Haan, aap time baad mein badal sakte hain, bas yahin likh dein.",
        "hi": "हाँ, आप समय बाद में बदल सकते हैं, बस यहीं लिख दें।",
        "ta": "ஆம், நேரத்தைப் பிறகு மாற்றலாம், இங்கேயே எழுதுங்கள்."},
    "ask_brand": {
        "en": "Sorry, we don't know that. Please ask {brand}.",
        "hinglish": "Maaf kijiye, yeh humein nahi pata. Please {brand} se poochhein.",
        "hi": "माफ़ कीजिए, यह हमें नहीं पता। कृपया {brand} से पूछें।",
        "ta": "மன்னிக்கவும், அது எங்களுக்குத் தெரியாது. {brand} நிறுவனத்திடம் கேளுங்கள்."},
    "keep_address": {
        "en": "Thank you, we'll keep your address as it is.",
        "hinglish": "Shukriya, hum aapka address waisa hi rakhenge.",
        "hi": "धन्यवाद, हम आपका पता वैसा ही रखेंगे।",
        "ta": "நன்றி, உங்கள் முகவரியை அப்படியே வைத்திருப்போம்."},
    # "Who is this, and what is in the parcel?" The brand is all we know.
    "about_parcel": {
        "en": "We're the delivery team for your {brand} order. We can't see what is inside the parcel.",
        "hinglish": "Hum aapke {brand} order ki delivery team hain. Parcel ke andar kya hai, yeh hum nahi dekh sakte.",
        "hi": "हम आपके {brand} ऑर्डर की डिलीवरी टीम हैं। पार्सल के अंदर क्या है, यह हम नहीं देख सकते।",
        "ta": "நாங்கள் உங்கள் {brand} ஆர்டரின் டெலிவரி குழு. பார்சலுக்குள் என்ன இருக்கிறது என்று எங்களால் பார்க்க முடியாது."},
    "off_topic": {
        "en": "Good question, but we can only help with your delivery here.",
        "hinglish": "Achha sawaal hai, par hum yahan sirf aapki delivery mein madad kar sakte hain.",
        "hi": "अच्छा सवाल है, पर हम यहाँ केवल आपकी डिलीवरी में मदद कर सकते हैं।",
        "ta": "நல்ல கேள்வி, ஆனால் இங்கே உங்கள் டெலிவரிக்கு மட்டுமே எங்களால் உதவ முடியும்."},
    "upset": {
        "en": "We're sorry for the trouble. If you like, a person from our team can help you.",
        "hinglish": "Takleef ke liye maaf kijiye. Aap chahein toh hamari team se koi aapki madad kar sakta hai.",
        "hi": "परेशानी के लिए माफ़ कीजिए। आप चाहें तो हमारी टीम का कोई व्यक्ति आपकी मदद कर सकता है।",
        "ta": "சிரமத்திற்கு மன்னிக்கவும். நீங்கள் விரும்பினால், எங்கள் குழுவைச் சேர்ந்த ஒருவர் உங்களுக்கு உதவ முடியும்."},
    "already_prepaid": {
        "en": "We've already sent you the link to pay online.",
        "hinglish": "Online payment ka link hum pehle hi bhej chuke hain.",
        "hi": "ऑनलाइन भुगतान का लिंक हम पहले ही भेज चुके हैं।",
        "ta": "ஆன்லைனில் பணம் செலுத்துவதற்கான இணைப்பை ஏற்கனவே அனுப்பிவிட்டோம்."},
    "no_cash_now": {
        "en": "Your order is already set to online payment, and we can't change that here.",
        "hinglish": "Aapka order pehle hi online payment par hai, aur hum ise yahan badal nahi sakte.",
        "hi": "आपका ऑर्डर पहले ही ऑनलाइन भुगतान पर है, और हम इसे यहाँ बदल नहीं सकते।",
        "ta": "உங்கள் ஆர்டர் ஏற்கனவே ஆன்லைன் கட்டணத்தில் உள்ளது, அதை இங்கே மாற்ற முடியாது."},
    "pay_link": {
        "en": "You can pay online here: {link}",
        "hinglish": "Aap yahan online payment kar sakte hain: {link}",
        "hi": "आप यहाँ ऑनलाइन भुगतान कर सकते हैं: {link}",
        "ta": "நீங்கள் இங்கே ஆன்லைனில் பணம் செலுத்தலாம்: {link}"},
    "slot_sunday": {
        "en": "Sorry, we don't deliver on Sundays. We can come on {days}.",
        "hinglish": "Maaf kijiye, hum Sunday ko delivery nahi karte. Hum {days} ko aa sakte hain.",
        "hi": "माफ़ कीजिए, हम रविवार को डिलीवरी नहीं करते। हम {days} को आ सकते हैं।",
        "ta": "மன்னிக்கவும், ஞாயிற்றுக்கிழமைகளில் நாங்கள் டெலிவரி செய்வதில்லை. {days} எங்களால் வர முடியும்."},
    "slot_too_far": {
        "en": "Sorry, we can only come within the next 3 days: on {days}.",
        "hinglish": "Maaf kijiye, hum sirf agle 3 din mein aa sakte hain: {days} ko.",
        "hi": "माफ़ कीजिए, हम केवल अगले 3 दिनों में आ सकते हैं: {days} को।",
        "ta": "மன்னிக்கவும், அடுத்த 3 நாட்களுக்குள் மட்டுமே எங்களால் வர முடியும்: {days}."},
    "slot_gone": {
        "en": "Sorry, that time is no longer available.",
        "hinglish": "Maaf kijiye, woh time ab available nahi hai.",
        "hi": "माफ़ कीजिए, वह समय अब उपलब्ध नहीं है।",
        "ta": "மன்னிக்கவும், அந்த நேரத்திற்கு இனி பதிவு செய்ய முடியாது."},

    # How it ended.
    "address_saved": {
        "en": "Thank you, your new address is saved.",
        "hinglish": "Shukriya, aapka naya address save ho gaya hai.",
        "hi": "धन्यवाद, आपका नया पता सेव हो गया है।",
        "ta": "நன்றி, உங்கள் புதிய முகவரி சேமிக்கப்பட்டது."},
    "booked": {
        "en": "Done! Your delivery is booked for {when}.",
        "hinglish": "Ho gaya! Aapki delivery {when} ke liye book ho gayi hai.",
        "hi": "हो गया! आपकी डिलीवरी {when} के लिए बुक हो गई है।",
        "ta": "முடிந்தது! உங்கள் டெலிவரி {when} நேரத்திற்குப் பதிவு செய்யப்பட்டுள்ளது."},
    "booked_friendly": {
        "en": "All set! Your delivery is booked for {when}.",
        "hinglish": "Sab set hai! Aapki delivery {when} ke liye book ho gayi hai.",
        "hi": "सब तैयार है! आपकी डिलीवरी {when} के लिए बुक हो गई है।",
        "ta": "எல்லாம் தயார்! உங்கள் டெலிவரி {when} நேரத்திற்குப் பதிவு செய்யப்பட்டுள்ளது."},
    "already_booked": {
        "en": "Your delivery is already booked for {when}.",
        "hinglish": "Aapki delivery pehle se {when} ke liye book hai.",
        "hi": "आपकी डिलीवरी पहले से {when} के लिए बुक है।",
        "ta": "உங்கள் டெலிவரி ஏற்கனவே {when} நேரத்திற்குப் பதிவு செய்யப்பட்டுள்ளது."},
    "returned": {
        "en": "Okay. We're sending the parcel back to the seller.",
        "hinglish": "Theek hai. Hum parcel seller ko wapas bhej rahe hain.",
        "hi": "ठीक है। हम पार्सल विक्रेता को लौटा रहे हैं।",
        "ta": "சரி. பார்சலை விற்பனையாளருக்குத் திருப்பி அனுப்புகிறோம்."},
    "already_returned": {
        "en": "This parcel is already going back to the seller, so we can't change it any more. You can order it again.",
        "hinglish": "Yeh parcel ab seller ko wapas ja raha hai, isliye ab hum kuch badal nahi sakte. Aap ise dobara order kar sakte hain.",
        "hi": "यह पार्सल अब विक्रेता के पास लौट रहा है, इसलिए अब हम कुछ बदल नहीं सकते। आप इसे दोबारा ऑर्डर कर सकते हैं।",
        "ta": "இந்தப் பார்சல் விற்பனையாளருக்குத் திருப்பி அனுப்பப்படுகிறது, அதனால் இனி எதையும் மாற்ற முடியாது. நீங்கள் மீண்டும் ஆர்டர் செய்யலாம்."},
    "goodbye": {
        "en": "We're sorry again. We won't ask any more. If you want the parcel, just write to us here.",
        "hinglish": "Ek baar phir maaf kijiye. Hum ab aur nahi poochhenge. Parcel chahiye ho, toh yahin likh dein.",
        "hi": "एक बार फिर माफ़ कीजिए। हम अब और नहीं पूछेंगे। पार्सल चाहिए हो, तो यहीं लिख दें।",
        "ta": "மீண்டும் மன்னிக்கவும். இனி நாங்கள் கேட்க மாட்டோம். பார்சல் வேண்டும் என்றால், இங்கேயே எழுதுங்கள்."},
    "not_done": {
        "en": "Sorry, I couldn't do that just now. I've asked our team to check it for you.",
        "hinglish": "Maaf kijiye, yeh abhi nahi ho paya. Humne apni team se ise check karne ko kaha hai.",
        "hi": "माफ़ कीजिए, यह अभी नहीं हो पाया। हमने अपनी टीम से इसे देखने को कहा है।",
        "ta": "மன்னிக்கவும், அதை இப்போது செய்ய முடியவில்லை. இதைச் சரிபார்க்க எங்கள் குழுவிடம் சொல்லியுள்ளோம்."},
    "not_confirmed": {
        "en": "Sorry, I couldn't confirm your delivery slot. I've asked our team to check it for you.",
        "hinglish": "Maaf kijiye, aapka delivery slot confirm nahi ho paya. Humne apni team se ise check karne ko kaha hai.",
        "hi": "माफ़ कीजिए, आपकी डिलीवरी का समय पक्का नहीं हो पाया। हमने अपनी टीम से इसे देखने को कहा है।",
        "ta": "மன்னிக்கவும், உங்கள் டெலிவரி நேரத்தை உறுதி செய்ய முடியவில்லை. இதைச் சரிபார்க்க எங்கள் குழுவிடம் சொல்லியுள்ளோம்."},

    # Only spoken, on the voice call.
    "call_in_chat": {
        "en": "Let's go on in the chat. Please look there.",
        "hinglish": "Aage ki baat chat mein karte hain. Please chat dekhein.",
        "hi": "आगे की बात चैट में करते हैं। कृपया चैट देखें।",
        "ta": "மீதியைச் சாட்டில் பேசலாம். தயவுசெய்து சாட்டைப் பாருங்கள்."},
    "call_on_screen": {
        "en": "Please look at your screen. Is the new address there right? Say yes to confirm.",
        "hinglish": "Please apni screen dekhiye. Kya wahan naya address sahi hai? Confirm karne ke liye haan boliye.",
        "hi": "कृपया अपनी स्क्रीन देखिए। क्या वहाँ नया पता सही है? पक्का करने के लिए हाँ बोलिए।",
        "ta": "தயவுசெய்து உங்கள் திரையைப் பாருங்கள். அங்கே உள்ள புதிய முகவரி சரியா? உறுதி செய்ய ஆம் என்று சொல்லுங்கள்."},
    "call_link": {
        "en": "The link to pay online is in the chat.",
        "hinglish": "Online payment ka link chat mein hai.",
        "hi": "ऑनलाइन भुगतान का लिंक चैट में है।",
        "ta": "ஆன்லைனில் செலுத்தும் இணைப்பு சாட்டில் உள்ளது."},

    # The TMS said no, and the customer can do something about it.
    "slot_refused": {
        "en": "Sorry, the courier can't come at that time. I've asked our team to find another one for you.",
        "hinglish": "Maaf kijiye, courier us time par nahi aa sakta. Humne apni team se doosra time dekhne ko kaha hai.",
        "hi": "माफ़ कीजिए, कूरियर उस समय नहीं आ सकता। हमने अपनी टीम से दूसरा समय देखने को कहा है।",
        "ta": "மன்னிக்கவும், அந்த நேரத்தில் கூரியர் வர முடியாது. வேறு நேரம் பார்க்க எங்கள் குழுவிடம் சொல்லியுள்ளோம்."},
    "pincode_not_served": {
        "en": "Sorry, we can't deliver to that pincode. We need one that we can deliver to.",
        "hinglish": "Maaf kijiye, hum us pincode par delivery nahi kar sakte. Humein aisa pincode chahiye jahan hum delivery karte hain.",
        "hi": "माफ़ कीजिए, हम उस पिनकोड पर डिलीवरी नहीं कर सकते। हमें ऐसा पिनकोड चाहिए जहाँ हम डिलीवरी करते हैं।",
        "ta": "மன்னிக்கவும், அந்தப் பின்கோடுக்கு எங்களால் டெலிவரி செய்ய முடியாது. நாங்கள் டெலிவரி செய்யும் பின்கோடு தேவை."},
    "pincode_wrong": {
        "en": "Sorry, we can't find that pincode. Please check all 6 digits.",
        "hinglish": "Maaf kijiye, yeh pincode nahi mila. Please saare 6 ank check kar lein.",
        "hi": "माफ़ कीजिए, यह पिनकोड नहीं मिला। कृपया सभी 6 अंक जाँच लें।",
        "ta": "மன்னிக்கவும், அந்தப் பின்கோடு கிடைக்கவில்லை. 6 இலக்கங்களையும் சரிபாருங்கள்."},
    "address_incomplete": {
        "en": "Sorry, that address is not complete. Please send the house number, a landmark and the pincode.",
        "hinglish": "Maaf kijiye, address adhoora hai. Please house number, landmark aur pincode bhejein.",
        "hi": "माफ़ कीजिए, पता अधूरा है। कृपया मकान नंबर, लैंडमार्क और पिनकोड भेजें।",
        "ta": "மன்னிக்கவும், முகவரி முழுமையாக இல்லை. வீட்டு எண், லேண்ட்மார்க், பின்கோடு ஆகியவற்றை அனுப்புங்கள்."},
}
# The reasons a customer can do something about. For any other reason we only say that our team will look.
FOR_NO = {"slot_not_allowed": "slot_refused", "pincode_not_served": "pincode_not_served",
          "pincode_wrong": "pincode_wrong", "address_incomplete": "address_incomplete"}


def _days(today, tomorrow, week):
    return {"today": today, "tomorrow": tomorrow, **dict(enumerate(week.split()))}  # 0 is Monday


DAYS = {"en": _days("today", "tomorrow", "Monday Tuesday Wednesday Thursday Friday Saturday Sunday"),
        "hinglish": _days("aaj", "kal", "Monday Tuesday Wednesday Thursday Friday Saturday Sunday"),
        "hi": _days("आज", "कल", "सोमवार मंगलवार बुधवार गुरुवार शुक्रवार शनिवार रविवार"),
        "ta": _days("இன்று", "நாளை", "திங்கட்கிழமை செவ்வாய்க்கிழமை புதன்கிழமை வியாழக்கிழமை வெள்ளிக்கிழமை சனிக்கிழமை ஞாயிற்றுக்கிழமை")}
SLOTS = {"en": {"morning": "morning", "afternoon": "afternoon", "evening": "evening"},
         "hinglish": {"morning": "subah", "afternoon": "dopahar", "evening": "shaam"},
         "hi": {"morning": "सुबह", "afternoon": "दोपहर", "evening": "शाम"},
         "ta": {"morning": "காலை", "afternoon": "மதியம்", "evening": "மாலை"}}
OR = {"en": "or", "hinglish": "ya", "hi": "या", "ta": "அல்லது"}


def say(name, language, tone="polite", **blanks):
    """If there is no version in the brand's tone, everybody gets the usual one."""
    return SENTENCES.get(f"{name}_{tone}", SENTENCES[name])[language].format(**blanks)


# Why we offer another time than the one they named.
FOR_TIME = {"sunday": "slot_sunday", "too_far": "slot_too_far", "already_passed": "slot_gone"}


def for_no(reason):
    """The name of the sentence for a reason from clear_errors or Write-back."""
    return FOR_NO.get(reason, "not_confirmed")
