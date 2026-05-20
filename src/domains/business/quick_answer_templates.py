from src.domains.business.schemas import QuickAnswerTemplateResponse


ALL_ITEM_TYPES = ["food", "bakery", "clothing", "phone", "service", "other"]


_TEMPLATES = [
    {
        "id": "delivery",
        "item_types": ["food", "bakery", "clothing", "phone", "other"],
        "translations": {
            "en": {
                "question": "Do you deliver?",
                "answer": "Yes, we deliver. Delivery fee depends on location.",
            },
            "my": {
                "question": "ပို့ဆောင်ပေးပါသလား?",
                "answer": "ဟုတ်ကဲ့၊ ပို့ဆောင်ပေးပါတယ်။ ပို့ဆောင်ခက နေရာပေါ်မူတည်ပါတယ်။",
            },
        },
    },
    {
        "id": "opening-hours",
        "item_types": ALL_ITEM_TYPES,
        "translations": {
            "en": {
                "question": "What are your opening hours?",
                "answer": "We are open from 9 AM to 6 PM.",
            },
            "my": {
                "question": "ဆိုင်ဖွင့်ချိန်က ဘယ်အချိန်လဲ?",
                "answer": "မနက် ၉ နာရီမှ ညနေ ၆ နာရီအထိ ဖွင့်ပါတယ်။",
            },
        },
    },
    {
        "id": "payment-methods",
        "item_types": ALL_ITEM_TYPES,
        "translations": {
            "en": {
                "question": "What payment methods do you accept?",
                "answer": "We accept cash and mobile payment. Please ask us for the available payment details.",
            },
            "my": {
                "question": "ဘယ်လိုငွေပေးချေမှုတွေ လက်ခံပါသလဲ?",
                "answer": "ငွေသားနဲ့ mobile payment လက်ခံပါတယ်။ အသေးစိတ်ကို မေးမြန်းနိုင်ပါတယ်။",
            },
        },
    },
    {
        "id": "shop-location",
        "item_types": ALL_ITEM_TYPES,
        "translations": {
            "en": {
                "question": "Where is your shop?",
                "answer": "Our shop location can be shared on request. Please tell us where you are contacting from.",
            },
            "my": {
                "question": "ဆိုင်က ဘယ်မှာရှိပါသလဲ?",
                "answer": "ဆိုင်လိပ်စာကို မေးမြန်းနိုင်ပါတယ်။ သင်ဆက်သွယ်နေတဲ့ နေရာကို ပြောပြပေးပါ။",
            },
        },
    },
    {
        "id": "how-to-order",
        "item_types": ALL_ITEM_TYPES,
        "translations": {
            "en": {
                "question": "How can I order?",
                "answer": "Tell us what you want, the quantity, and your contact details. We will confirm availability before finalizing.",
            },
            "my": {
                "question": "ဘယ်လိုမှာယူရမလဲ?",
                "answer": "လိုချင်တဲ့ပစ္စည်း၊ အရေအတွက်နဲ့ ဆက်သွယ်ရန်အချက်အလက်ကို ပြောပြပါ။ အတည်မပြုခင် ရနိုင်မှုကို စစ်ဆေးပေးပါမယ်။",
            },
        },
    },
    {
        "id": "preorder-required",
        "item_types": ["bakery", "food", "service"],
        "translations": {
            "en": {
                "question": "Do I need to preorder?",
                "answer": "Some items require preorder. Please tell us what you need and when you need it, and we will confirm.",
            },
            "my": {
                "question": "ကြိုတင်မှာယူဖို့ လိုပါသလား?",
                "answer": "အချို့ပစ္စည်းတွေက ကြိုတင်မှာယူဖို့ လိုပါတယ်။ လိုချင်တာနဲ့ လိုအပ်တဲ့နေ့ကို ပြောပြပါ၊ အတည်ပြုပေးပါမယ်။",
            },
        },
    },
    {
        "id": "cash-on-delivery",
        "item_types": ["food", "bakery", "clothing", "phone", "other"],
        "translations": {
            "en": {
                "question": "Do you accept cash on delivery?",
                "answer": "Cash on delivery may be available depending on location and order type. We will confirm before delivery.",
            },
            "my": {
                "question": "ပစ္စည်းရောက်မှ ငွေချေလို့ရပါသလား?",
                "answer": "နေရာနဲ့ အော်ဒါအမျိုးအစားပေါ်မူတည်ပြီး ရနိုင်ပါတယ်။ ပို့ဆောင်မပြုခင် အတည်ပြုပေးပါမယ်။",
            },
        },
    },
    {
        "id": "availability-confirmation",
        "item_types": ALL_ITEM_TYPES,
        "translations": {
            "en": {
                "question": "Is this available now?",
                "answer": "Please tell us the item and options you want. We will check and confirm availability.",
            },
            "my": {
                "question": "အခုရနိုင်ပါသလား?",
                "answer": "လိုချင်တဲ့ပစ္စည်းနဲ့ ရွေးချယ်မှုတွေကို ပြောပြပါ။ ရနိုင်မှုကို စစ်ဆေးပြီး အတည်ပြုပေးပါမယ်။",
            },
        },
    },
    {
        "id": "warranty",
        "item_types": ["phone"],
        "translations": {
            "en": {
                "question": "Does this phone have warranty?",
                "answer": "Warranty depends on the model and condition. Please tell us the phone you want, and we will confirm the warranty details.",
            },
            "my": {
                "question": "ဒီဖုန်းမှာ warranty ပါပါသလား?",
                "answer": "Warranty က model နဲ့ condition ပေါ်မူတည်ပါတယ်။ လိုချင်တဲ့ဖုန်းကို ပြောပြပါ၊ warranty အသေးစိတ်ကို အတည်ပြုပေးပါမယ်။",
            },
        },
    },
    {
        "id": "size-color-availability",
        "item_types": ["clothing"],
        "translations": {
            "en": {
                "question": "Do you have my size and color?",
                "answer": "Please tell us the size and color you want. We will ask the shop to confirm availability.",
            },
            "my": {
                "question": "လိုချင်တဲ့ size နဲ့ color ရှိပါသလား?",
                "answer": "လိုချင်တဲ့ size နဲ့ color ကို ပြောပြပါ။ ဆိုင်မှာ ရနိုင်မှုကို စစ်ဆေးအတည်ပြုပေးပါမယ်။",
            },
        },
    },
    {
        "id": "cake-preorder",
        "item_types": ["bakery"],
        "translations": {
            "en": {
                "question": "Can I preorder a cake with a custom message?",
                "answer": "Yes, please tell us the cake size, flavor, message, and pickup or delivery date. We will confirm the preorder.",
            },
            "my": {
                "question": "စာသားထည့်ပြီး ကိတ်ကြိုတင်မှာလို့ရပါသလား?",
                "answer": "ရပါတယ်။ ကိတ် size၊ flavor၊ ထည့်ချင်တဲ့စာသားနဲ့ လိုအပ်တဲ့နေ့ကို ပြောပြပါ။ ကြိုတင်မှာယူမှုကို အတည်ပြုပေးပါမယ်။",
            },
        },
    },
    {
        "id": "service-booking",
        "item_types": ["service"],
        "translations": {
            "en": {
                "question": "Do I need to book this service?",
                "answer": "Some services require booking. Please tell us your preferred date, time, and location so we can confirm.",
            },
            "my": {
                "question": "ဒီ service ကို booking လုပ်ဖို့ လိုပါသလား?",
                "answer": "အချို့ service တွေက booking လိုပါတယ်။ လိုချင်တဲ့နေ့၊ အချိန်နဲ့ နေရာကို ပြောပြပါ၊ အတည်ပြုပေးပါမယ်။",
            },
        },
    },
]


def list_quick_answer_templates(
    *,
    item_type: str | None = None,
) -> list[QuickAnswerTemplateResponse]:
    templates = [
        template
        for template in _TEMPLATES
        if item_type is None or item_type in template["item_types"]
    ]
    return [QuickAnswerTemplateResponse.model_validate(template) for template in templates]
