from typing import Literal

from pydantic import BaseModel, Field


class DetailExtraction(BaseModel):
    appliance_problem: str | None = None
    address_landmark: str | None = None
    preferred_time_slot: str | None = None
    availability: Literal["available", "unavailable", "unclear"] = "unclear"
    urgency: Literal["normal", "high"] = "normal"
    safety_concern: bool = False
    unsupported_question: bool = False
    do_not_call: bool = False
    source_language: Literal["en", "hi", "mixed"] = "en"
    customer_questions: list[str] = Field(default_factory=list)
    clarification_required: bool = False
    issues: list[str] = Field(default_factory=list)


class DeterministicDetailAdapter:
    """Development adapter; no model or LLM call is made in Milestone 2."""

    def extract(self, text: str | None) -> DetailExtraction:
        value = (text or "").strip()
        lower = value.lower()
        is_hindi = any(token in value for token in ("घर", "गैस", "ठंडा", "जलने", "बाद", "नहीं"))
        has_english = any(character.isascii() and character.isalpha() for character in value)
        source_language = "mixed" if is_hindi and has_english else "hi" if is_hindi else "en"
        result = DetailExtraction(source_language=source_language)
        if any(token in lower for token in ("burning", "smell", "smoke", "जलने", "धुआँ", "आग")):
            result.appliance_problem = value
            result.urgency = "high"
            result.safety_concern = True
            result.issues.append("safety concern requires immediate human escalation")
        if "?" in value or any(
            token in lower
            for token in (
                "how much",
                "price",
                "cost",
                "payment",
                "warranty",
                "coverage",
                "कितना",
                "कीमत",
                "भुगतान",
            )
        ):
            result.customer_questions.append(value)
        if any(
            token in lower for token in ("cost", "price", "how much", "कितना", "कीमत")
        ) and not any(token in lower for token in ("inspection", "visit charge", "जांच शुल्क")):
            result.unsupported_question = True
            result.issues.append("unsupported repair-cost question")
        if any(
            token in lower
            for token in ("do not call", "don't call", "stop calling", "कॉल मत", "फोन मत")
        ):
            result.do_not_call = True
        if any(token in lower for token in ("not be home", "not home", "घर पर नहीं", "घर पे नहीं")):
            result.availability = "unavailable"
            result.issues.append("customer unavailable for the confirmed visit")
        elif any(token in lower for token in ("available", "yes", "हां", "हाँ")):
            result.availability = "available"
        if any(
            token in lower for token in ("after lunch", "post lunch", "दोपहर के बाद", "लंच के बाद")
        ):
            # A broad availability statement is not a schedulable slot.
            result.clarification_required = True
            result.issues.append("broad time preference needs confirmation")
        for slot in ("09:00", "11:00", "13:00", "15:00"):
            if slot in lower or slot.replace(":", "") in lower:
                result.preferred_time_slot = f"{slot}-{int(slot[:2]) + 2:02d}:00"
                break
        if (
            result.appliance_problem is None
            and not result.unsupported_question
            and not result.do_not_call
        ):
            if value:
                result.appliance_problem = value
            else:
                result.issues.append("missing customer detail")
        if "landmark" in lower:
            result.address_landmark = value.split("landmark", 1)[-1].strip(" :,-") or None
        elif "near " in lower:
            result.address_landmark = value[lower.index("near ") + 5 :].strip(" :,-") or None
        if (
            result.availability == "unclear"
            and not result.preferred_time_slot
            and not result.safety_concern
            and not result.unsupported_question
            and not result.do_not_call
        ):
            result.issues.append("availability or preferred slot is ambiguous")
            result.clarification_required = True
        return result
