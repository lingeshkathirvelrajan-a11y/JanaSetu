"""Verified, bilingual (English / Tamil) JanaSetu knowledge base for Module 15.

Every fact in this file is derived strictly from the existing JanaSetu source
code and documentation (`issue_state_service.py`, `file_validation.py`,
`feedback_dispute_service.py`, `routing_service.py`, `ReportIssuePage.tsx`,
`CitizenDashboardPage.tsx`, and `docs/API_DOCUMENTATION.md`).

Guarantee:
- Contains ZERO invented government regulations, official deadlines, legal
  guarantees, or real-world department commitments.
- Explicitly notes that JanaSetu is an academic prototype using simulated
  Coimbatore, Tamil Nadu pilot data.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

LanguageCode = Literal["en", "ta"]


@dataclass(frozen=True)
class KnowledgeEntry:
    id: str
    title_en: str
    title_ta: str
    keywords_en: tuple[str, ...]
    keywords_ta: tuple[str, ...]
    content_en: str
    content_ta: str


VERIFIED_KNOWLEDGE_BASE: tuple[KnowledgeEntry, ...] = (
    KnowledgeEntry(
        id="register_issue",
        title_en="How to Report a Civic Issue",
        title_ta="குடிமைப் பிரச்சினையைப் புகாரளிப்பது எப்படி",
        keywords_en=(
            "report",
            "register",
            "submit",
            "file",
            "complaint",
            "issue",
            "pothole",
            "drainage",
            "streetlight",
            "water",
            "waste",
            "garbage",
            "new",
            "create",
            "how",
        ),
        keywords_ta=(
            "புகார்",
            "பதிவு",
            "சமர்ப்பி",
            "பள்ளம்",
            "சாலை",
            "வடிகால்",
            "தெருவிளக்கு",
            "குடிநீர்",
            "குப்பை",
            "எப்படி",
            "அளிக்க",
        ),
        content_en=(
            "To submit a non-emergency civic issue in JanaSetu:\n"
            "1. Sign in with a Registered Citizen account and open **Citizen Portal → Report an Issue** (`/citizen/report`).\n"
            "2. Enter a clear **title**, **detailed description**, **issue category**, and **region/zone/ward**.\n"
            "3. Optionally choose a **road/asset type hint** to help accurate jurisdiction routing, and tick **safety hazard** if the issue poses a safety risk.\n"
            "4. Pin the location on the interactive map (address/landmark details are optional).\n"
            "5. Optionally attach an evidence photo (JPEG, PNG, or WebP, up to 5 MB) and click **Submit Report**.\n"
            "After submission, the backend automatically routes the issue using jurisdiction rules (exact asset → wildcard region → manual district triage) and generates a reference code in the format `JS-CBE-YYYY-NNNNNN`."
        ),
        content_ta=(
            "ஜனசேதுவில் அவசரமற்ற குடிமைப் பிரச்சினையைப் புகாரளிக்க:\n"
            "1. பதிவுசெய்யப்பட்ட குடிமக்கள் கணக்கில் உள்நுழைந்து **குடிமக்கள் தளம் → புகார் அளிக்கவும்** (`/citizen/report`) என்பதைத் திறக்கவும்.\n"
            "2. தெளிவான **தலைப்பு**, **விரிவான விளக்கம்**, **புகார் வகை**, மற்றும் **மண்டலம்/வார்டு** ஆகியவற்றை உள்ளிடவும்.\n"
            "3. துல்லியமான துறை ஒதுக்கீட்டிற்கு **சாலை/சொத்து வகை குறிப்பை**த் தேர்ந்தெடுக்கலாம்; பாதுகாப்பு ஆபத்து இருந்தால் **பாதுகாப்பு ஆபத்து** பெட்டியைத் தேர்வு செய்யவும்.\n"
            "4. வரைபடத்தில் இடத்தைக் குறிக்கவும் (முகவரி/அடையாளக் குறிப்பு விருப்பத்திற்குரியது).\n"
            "5. விருப்பப்பட்டால் ஆதாரப் புகைப்படத்தை (JPEG, PNG அல்லது WebP, அதிகபட்சம் 5 MB) இணைத்து **புகாரைச் சமர்ப்பி** என்பதைக் கிளிக் செய்யவும்.\n"
            "சமர்ப்பித்த பிறகு, பின்புலம் தானாகவே துறையை ஒதுக்கி `JS-CBE-YYYY-NNNNNN` வடிவில் குறிப்பு எண்ணை உருவாக்கும்."
        ),
    ),
    KnowledgeEntry(
        id="track_issue",
        title_en="How to Track Your Report",
        title_ta="புகார் நிலையைக் கண்காணிப்பது எப்படி",
        keywords_en=(
            "track",
            "tracking",
            "status",
            "progress",
            "timeline",
            "my reports",
            "reference",
            "message",
            "update",
            "check",
            "where",
        ),
        keywords_ta=(
            "கண்காணி",
            "நிலை",
            "முன்னேற்றம்",
            "காலவரிசை",
            "எனது புகார்கள்",
            "குறிப்பு எண்",
            "செய்தி",
            "புதுப்பிப்பு",
        ),
        content_en=(
            "You can track your own submitted complaints on the **Citizen Dashboard** (`/citizen`) under **My Recent Reports**:\n"
            "- Click **View Details** on any report to open `/citizen/issues/:id`.\n"
            "- Review the **current status**, **priority level/score**, **assigned simulated department**, chronological **Status Timeline**, and **Private Evidence Photos**.\n"
            "- Use the **Public Communication** section to exchange public messages with officials (internal staff notes are never visible to citizens).\n"
            "- Check the **Notifications** page (`/notifications`) or header bell icon for alerts about submissions, assignments, status changes, public responses, verification decisions, and dispute reviews.\n"
            "Note: For privacy, this assistant cannot look up individual issue records or real-time statuses."
        ),
        content_ta=(
            "நீங்கள் சமர்ப்பித்த புகார்களை **குடிமக்கள் முகப்புப் பலகையில்** (`/citizen`) உள்ள **எனது சமீபத்திய புகார்கள்** பகுதியில் கண்காணிக்கலாம்:\n"
            "- எந்தவொரு புகாரிலும் **விவரம் காண்க** என்பதைக் கிளிக் செய்து `/citizen/issues/:id` பக்கத்தைத் திறக்கவும்.\n"
            "- **தற்போதைய நிலை**, **முன்னுரிமை**, **ஒதுக்கப்பட்ட மாதிரி துறை**, **நிலை காலவரிசை**, மற்றும் **தனிப்பட்ட ஆதாரப் புகைப்படங்கள்** ஆகியவற்றைப் பார்வையிடலாம்.\n"
            "- **பொதுத் தகவல் தொடர்பு** பகுதியில் அதிகாரிகளுடன் பொதுச் செய்திகளைப் பரிமாறலாம் (உள் துறைக் குறிப்புகள் குடிமக்களுக்குக் காட்டப்படாது).\n"
            "- புதிய புதுப்பிப்புகளுக்கு **அறிவிப்புகள்** (`/notifications`) பக்கத்தைப் பார்வையிடவும்.\n"
            "குறிப்பு: தனியுரிமை காரணங்களால், இந்த உதவியாளரால் தனிப்பட்ட புகார் நிலைகளை நேரடியாகத் தேட இயலாது."
        ),
    ),
    KnowledgeEntry(
        id="issue_statuses",
        title_en="Canonical Complaint Status Definitions",
        title_ta="அதிகாரப்பூர்வ புகார் நிலை விளக்கங்கள்",
        keywords_en=(
            "status",
            "statuses",
            "meaning",
            "submitted",
            "under_review",
            "under review",
            "assigned",
            "in_progress",
            "in progress",
            "pending_verification",
            "pending verification",
            "resolved",
            "closed",
            "disputed",
            "reopened",
            "duplicate",
            "rejected",
            "lifecycle",
        ),
        keywords_ta=(
            "நிலை",
            "நிலைகள்",
            "அர்த்தம்",
            "சமர்ப்பிக்கப்பட்டது",
            "ஆய்வில்",
            "ஒதுக்கப்பட்டது",
            "நடவடிக்கையில்",
            "சரிபார்ப்பிற்காக",
            "தீர்க்கப்பட்டது",
            "மூடப்பட்டது",
            "ஆட்சேபனை",
            "மீண்டும் திறக்கப்பட்டது",
            "நகல்",
            "நிராகரிக்கப்பட்டது",
        ),
        content_en=(
            "JanaSetu uses **11 canonical issue statuses**:\n"
            "- **Submitted** (`submitted`): Report received and awaiting review or routing.\n"
            "- **Under Review** (`under_review`): Being reviewed for triage or duplicate checks.\n"
            "- **Assigned** (`assigned`): Assigned to a simulated department or staff member.\n"
            "- **In Progress** (`in_progress`): Work is underway.\n"
            "- **Pending Verification** (`pending_verification`): Resolution evidence submitted and awaiting independent human verification.\n"
            "- **Resolved** (`resolved`): Work independently verified; eligible for citizen feedback, closure confirmation, or dispute.\n"
            "- **Closed** (`closed`): Final closed state after resolution/confirmation or dismissed dispute.\n"
            "- **Disputed** (`disputed`): Reporter raised a dispute on a `pending_verification` or `resolved` issue.\n"
            "- **Reopened** (`reopened`): An authorized supervisor upheld a dispute and reopened the issue for rework.\n"
            "- **Duplicate** (`duplicate`): Marked as a confirmed duplicate of another report (final state).\n"
            "- **Rejected** (`rejected`): Closed without action as invalid/out of scope (final state)."
        ),
        content_ta=(
            "ஜனசேது **11 அதிகாரப்பூர்வ புகார் நிலைகளைப்** பயன்படுத்துகிறது:\n"
            "- **சமர்ப்பிக்கப்பட்டது** (`submitted`): புகார் பெறப்பட்டு ஆய்வுக்காகக் காத்திருக்கிறது.\n"
            "- **ஆய்வில் உள்ளது** (`under_review`): வகைப்பாடு அல்லது நகல் புகார் ஆய்வில் உள்ளது.\n"
            "- **ஒதுக்கப்பட்டது** (`assigned`): மாதிரி துறை அல்லது பணியாளருக்கு ஒதுக்கப்பட்டுள்ளது.\n"
            "- **நடவடிக்கையில் உள்ளது** (`in_progress`): பணிகள் நடைபெற்று வருகின்றன.\n"
            "- **சரிபார்ப்பிற்காக நிலுவையில்** (`pending_verification`): தீர்வு ஆதாரம் சமர்ப்பிக்கப்பட்டு சுயாதீன மனித சரிபார்ப்பிற்காகக் காத்திருக்கிறது.\n"
            "- **தீர்க்கப்பட்டது** (`resolved`): பணி சுயாதீனமாகச் சரிபார்க்கப்பட்டது; கருத்து, மூடல் உறுதிப்படுத்தல் அல்லது ஆட்சேபனைக்குத் தகுதியானது.\n"
            "- **மூடப்பட்டது** (`closed`): உறுதிப்படுத்தலுக்குப் பிறகு அல்லது ஆட்சேபனை நிராகரிக்கப்பட்ட பிறகு இறுதி மூடல் நிலை.\n"
            "- **ஆட்சேபனை செய்யப்பட்டது** (`disputed`): `pending_verification` அல்லது `resolved` புகாரில் குடிமகன் ஆட்சேபனை எழுப்பியுள்ளார்.\n"
            "- **மீண்டும் திறக்கப்பட்டது** (`reopened`): ஆட்சேபனை ஏற்கப்பட்டு மறுபணிக்காக மீண்டும் திறக்கப்பட்டது.\n"
            "- **நகல் புகார்** (`duplicate`): மற்றொரு புகாரின் நகலாக உறுதிப்படுத்தப்பட்டது.\n"
            "- **நிராகரிக்கப்பட்டது** (`rejected`): செல்லாதது அல்லது வரம்பிற்கு அப்பாற்பட்டது என இறுதியாக மூடப்பட்டது."
        ),
    ),
    KnowledgeEntry(
        id="evidence_upload",
        title_en="Evidence Photo Upload Guidelines",
        title_ta="ஆதாரப் புகைப்படப் பதிவேற்ற வழிகாட்டுதல்கள்",
        keywords_en=(
            "evidence",
            "photo",
            "image",
            "upload",
            "file",
            "jpeg",
            "jpg",
            "png",
            "webp",
            "size",
            "5 mb",
            "5mb",
            "mb",
            "format",
            "private",
            "sha",
            "hash",
        ),
        keywords_ta=(
            "ஆதாரம்",
            "புகைப்படம்",
            "படம்",
            "பதிவேற்றம்",
            "கோப்பு",
            "வடிவம்",
            "அளவு",
            "தனிப்பட்ட",
        ),
        content_en=(
            "JanaSetu enforces strict image validation and privacy controls:\n"
            "- **Allowed formats:** JPEG (`.jpg`, `.jpeg`), PNG (`.png`), and WebP (`.webp`) only.\n"
            "- **Maximum file size:** **5 MB** per image.\n"
            "- Actual image bytes are decoded and verified with Pillow (file extension alone is not trusted).\n"
            "- Each image receives a **SHA-256 hash fingerprint** to detect exact image reuse.\n"
            "- Photos are stored in a **private Supabase Storage bucket** (`janasetu-evidence-private`) and viewed only via short-lived signed URLs (maximum 300 seconds) for authorized users."
        ),
        content_ta=(
            "ஜனசேது கடுமையான படச் சரிபார்ப்பு மற்றும் தனியுரிமைப் பாதுகாப்பைப் பின்பற்றுகிறது:\n"
            "- **அனுமதிக்கப்பட்ட வடிவங்கள்:** JPEG (`.jpg`, `.jpeg`), PNG (`.png`), மற்றும் WebP (`.webp`) மட்டும்.\n"
            "- **அதிகபட்ச கோப்பு அளவு:** ஒரு படத்திற்கு **5 MB**.\n"
            "- கோப்பு நீட்டிப்பை மட்டும் நம்பாமல், Pillow மூலம் உண்மையான படத் தரவு சரிபார்க்கப்படுகிறது.\n"
            "- ஒரே படம் மீண்டும் பயன்படுத்தப்படுவதைக் கண்டறிய **SHA-256 ஹேஷ்** கணக்கிடப்படுகிறது.\n"
            "- புகைப்படங்கள் **தனிப்பட்ட சேமிப்பகத்தில்** பாதுகாக்கப்பட்டு, அங்கீகரிக்கப்பட்ட பயனர்களுக்குக் குறுகிய கால இணைப்பு (அதிகபட்சம் 300 வினாடிகள்) மூலம் மட்டுமே காட்டப்படும்."
        ),
    ),
    KnowledgeEntry(
        id="feedback",
        title_en="Feedback & Closure Confirmation Procedures",
        title_ta="கருத்து மற்றும் மூடல் உறுதிப்படுத்தல் நடைமுறை",
        keywords_en=(
            "feedback",
            "rate",
            "rating",
            "satisfied",
            "satisfaction",
            "confirm",
            "close",
            "closure",
            "community",
            "review",
        ),
        keywords_ta=(
            "கருத்து",
            "மதிப்பீடு",
            "திருப்தி",
            "உறுதிப்படுத்து",
            "மூட",
            "சமூகக் கருத்து",
        ),
        content_en=(
            "JanaSetu supports two feedback flows:\n"
            "- **Reporter feedback** (on `/citizen/issues/:id`): Eligible when your own issue is in `resolved` or `closed` status. You can record satisfaction and optionally confirm closure on a `resolved` issue (only when satisfaction is not marked false).\n"
            "- **Independent community feedback**: Authenticated citizens can submit privacy-safe feedback on publicly `resolved` or `closed` issues.\n"
            "Note: Submitting feedback never modifies or deletes prior verification records."
        ),
        content_ta=(
            "ஜனசேது இரண்டு கருத்து நடைமுறைகளை ஆதரிக்கிறது:\n"
            "- **புகார்தாரர் கருத்து** (`/citizen/issues/:id`): உங்கள் புகார் `resolved` அல்லது `closed` நிலையில் இருக்கும்போது கருத்து வழங்கலாம். `resolved` நிலையில் திருப்தியாக இருந்தால் மூடலை உறுதிப்படுத்தலாம்.\n"
            "- **சுயாதீன சமூகக் கருத்து**: பொதுவில் `resolved` அல்லது `closed` நிலையில் உள்ள புகார்களுக்கு அங்கீகரிக்கப்பட்ட குடிமக்கள் தனியுரிமை பாதுகாக்கப்பட்ட கருத்துகளை வழங்கலாம்.\n"
            "குறிப்பு: கருத்து சமர்ப்பிப்பது முந்தைய சரிபார்ப்புப் பதிவுகளை மாற்றாது."
        ),
    ),
    KnowledgeEntry(
        id="disputes",
        title_en="How to Raise a Dispute",
        title_ta="ஆட்சேபனை (Dispute) எழுப்புவது எப்படி",
        keywords_en=(
            "dispute",
            "disputes",
            "reopen",
            "contest",
            "unhappy",
            "not fixed",
            "incomplete",
            "appeal",
            "challenge",
            "upheld",
            "dismissed",
        ),
        keywords_ta=(
            "ஆட்சேபனை",
            "மறுதிறப்பு",
            "திறக்க",
            "சரியாகவில்லை",
            "முடியவில்லை",
            "மேல்முறையீடு",
        ),
        content_en=(
            "If you believe a reported fix is incomplete or unresolved:\n"
            "- Open your issue detail page (`/citizen/issues/:id`) and use the **Feedback & Dispute** section.\n"
            "- Disputes are eligible when an issue is in **`pending_verification`** or **`resolved`** status.\n"
            "- Raising a dispute moves the issue to **`disputed`** while keeping all prior resolution evidence and verification records completely intact.\n"
            "- An authorized supervisor or admin (never `platform_admin`-only) reviews the dispute within scope. Decisions move the issue to **`reopened`** (`upheld_reopened`) for rework or **`closed`** (`dismissed`)."
        ),
        content_ta=(
            "தீர்வு முழுமையற்றதாகவோ அல்லது சரிசெய்யப்படாமலோ இருந்தால்:\n"
            "- உங்கள் புகார் விவரப் பக்கத்தை (`/citizen/issues/:id`) திறந்து **கருத்து மற்றும் ஆட்சேபனை** பகுதியைப் பயன்படுத்தவும்.\n"
            "- புகார் **`pending_verification`** அல்லது **`resolved`** நிலையில் இருக்கும்போது ஆட்சேபனை எழுப்பலாம்.\n"
            "- ஆட்சேபனை எழுப்பும்போது புகார் **`disputed`** நிலைக்கு மாறும்; முந்தைய ஆதாரங்களும் சரிபார்ப்புப் பதிவுகளும் அப்படியே பாதுகாக்கப்படும்.\n"
            "- அங்கீகரிக்கப்பட்ட மேற்பார்வையாளர் அல்லது நிர்வாகி ஆய்வு செய்து **`reopened`** (`upheld_reopened`) அல்லது **`closed`** (`dismissed`) என முடிவெடுப்பார்."
        ),
    ),
    KnowledgeEntry(
        id="citizen_services",
        title_en="Available Citizen Services & Portals",
        title_ta="கிடைக்கும் குடிமக்கள் சேவைகள் மற்றும் தளங்கள்",
        keywords_en=(
            "service",
            "services",
            "portal",
            "features",
            "transparency",
            "map",
            "projects",
            "notifications",
            "language",
            "tamil",
            "english",
            "help",
            "hello",
            "hi",
            "what can you do",
            "where",
            "page",
            "route",
            "link",
            "navigate",
            "navigation",
            "dashboard",
            "menu",
            "login",
            "register",
            "sign in",
        ),
        keywords_ta=(
            "சேவை",
            "சேவைகள்",
            "தளம்",
            "வசதிகள்",
            "வெளிப்படைத்தன்மை",
            "வரைபடம்",
            "திட்டங்கள்",
            "அறிவிப்புகள்",
            "மொழி",
            "தமிழ்",
            "ஆங்கிலம்",
            "உதவி",
            "வணக்கம்",
            "பக்கம்",
            "வழி",
            "முகப்பு",
            "உள்நுழை",
        ),
        content_en=(
            "Available JanaSetu citizen and public features:\n"
            "- **Citizen Portal** (`/citizen`): Submit complaints (`/citizen/report`), track progress (`/citizen/issues/:id`), view private evidence, exchange public messages, and submit feedback/disputes.\n"
            "- **Public Transparency Portal** (`/transparency`): View anonymised civic statistics, interactive map (`/transparency/map`), public issue list (`/transparency/issues`), and simulated pilot projects (`/transparency/projects`).\n"
            "- **Notifications Centre** (`/notifications`): In-app alerts with unread badge and mark-as-read actions.\n"
            "- **Bilingual Interface**: Switch between **English** and **Tamil (தமிழ்)** from the header language switcher."
        ),
        content_ta=(
            "ஜனசேதுவில் கிடைக்கும் குடிமக்கள் மற்றும் பொது சேவைகள்:\n"
            "- **குடிமக்கள் தளம்** (`/citizen`): புகார் அளித்தல் (`/citizen/report`), முன்னேற்றக் கண்காணிப்பு (`/citizen/issues/:id`), தனிப்பட்ட ஆதாரப் பார்வை, பொதுச் செய்திகள் மற்றும் கருத்து/ஆட்சேபனை.\n"
            "- **பொது வெளிப்படைத்தன்மை தளம்** (`/transparency`): பெயர்நீக்கப்பட்ட புள்ளிவிவரங்கள், பொது வரைபடம் (`/transparency/map`), பொது புகார் பட்டியல் (`/transparency/issues`), மற்றும் மாதிரித் திட்டங்கள் (`/transparency/projects`).\n"
            "- **அறிவிப்புகள் மையம்** (`/notifications`): படிக்காத அறிவிப்பு எண்ணிக்கை மற்றும் படித்ததாகக் குறிக்கும் வசதி.\n"
            "- **இருமொழி இடைமுகம்**: தலைப்புப் பட்டியிலிருந்து **ஆங்கிலம்** மற்றும் **தமிழ்** மொழிகளுக்கு மாற்றலாம்."
        ),
    ),
    KnowledgeEntry(
        id="limitations",
        title_en="Advisory Scope & Prototype Limitations",
        title_ta="ஆலோசனை வரம்பு மற்றும் மாதிரித் திட்டக் குறிப்பு",
        keywords_en=(
            "deadline",
            "guarantee",
            "law",
            "regulation",
            "policy",
            "sla",
            "emergency",
            "official",
            "government",
            "real",
            "promise",
        ),
        keywords_ta=(
            "காலக்கெடு",
            "உத்தரவாதம்",
            "சட்டம்",
            "விதி",
            "கொள்கை",
            "அவசரம்",
            "அரசு",
            "உண்மையான",
        ),
        content_en=(
            "Important notice about JanaSetu:\n"
            "- JanaSetu is an **academic prototype** using simulated Coimbatore, Tamil Nadu demonstration data — it is **not** connected to any real government authority.\n"
            "- This assistant provides **advisory portal guidance only**. It does **not** issue legal advice, official government regulations, guaranteed resolution deadlines, or real-time personal complaint status.\n"
            "- For genuine emergencies, please contact official local emergency services directly rather than using this non-emergency prototype."
        ),
        content_ta=(
            "ஜனசேது பற்றிய முக்கியக் குறிப்பு:\n"
            "- ஜனசேது என்பது மாதிரி கோயம்புத்தூர், தமிழ்நாடு தரவுகளைப் பயன்படுத்தும் **கல்வி மாதிரித் திட்டம்** — இது எந்த உண்மையான அரசுத் துறையுடனும் இணைக்கப்படவில்லை.\n"
            "- இந்த உதவியாளர் **வழிகாட்டுதல் ஆலோசனைகளை மட்டுமே** வழங்கும். சட்ட ஆலோசனை, அதிகாரப்பூர்வ அரசு விதிகள், உறுதியான காலக்கெடு அல்லது தனிப்பட்ட புகார் நிலைகளை வழங்காது.\n"
            "- உண்மையான அவசர நிலைகளில், இந்த அவசரமற்ற மாதிரித் தளத்திற்குப் பதிலாக அதிகாரப்பூர்வ அவசர சேவைகளை நேரடியாகத் தொடர்பு கொள்ளவும்."
        ),
    ),
)

_TOKEN_RE = re.compile(r"[^\w\u0B80-\u0BFF]+", re.UNICODE)

# Short follow-up cues indicating the citizen may be referring to the previous turn.
_FOLLOW_UP_CUES = frozenset({
    "it",
    "that",
    "this",
    "them",
    "those",
    "more",
    "next",
    "after",
    "details",
    "explain",
    "again",
    "elaborate",
    "அது",
    "அதை",
    "இதை",
    "இது",
    "மேலும்",
    "அடுத்து",
    "பிறகு",
    "விளக்கு",
    "விவரம்",
})


def _tokenize(text: str) -> set[str]:
    return {tok for tok in _TOKEN_RE.split(text.lower()) if len(tok) >= 2}


def _score_entries(cleaned: str, query_tokens: set[str], language: LanguageCode) -> list[tuple[int, int, KnowledgeEntry]]:
    scored: list[tuple[int, int, KnowledgeEntry]] = []
    for idx, entry in enumerate(VERIFIED_KNOWLEDGE_BASE):
        keywords = (
            entry.keywords_ta + entry.keywords_en
            if language == "ta"
            else entry.keywords_en + entry.keywords_ta
        )
        score = 0
        for kw in keywords:
            kw_low = kw.lower()
            if " " in kw_low:
                if kw_low in cleaned:
                    score += 3
            elif kw_low in query_tokens:
                score += 2
            elif len(kw_low) >= 4 and kw_low in cleaned:
                score += 1
        if score > 0:
            scored.append((score, -idx, entry))
    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return scored


def match_knowledge_entries(
    query: str,
    language: LanguageCode = "en",
    *,
    max_entries: int = 3,
    recent_context: str = "",
) -> list[KnowledgeEntry]:
    """Score verified knowledge-base entries against `query`, using recent context only for vague follow-ups."""
    cleaned = query.strip().lower()
    if not cleaned:
        return []

    query_tokens = _tokenize(cleaned)
    direct = _score_entries(cleaned, query_tokens, language)
    if direct:
        return [entry for _, _, entry in direct[: max(1, max_entries)]]

    # Only fall back to recent conversation context when the current turn is a short follow-up
    # with anaphoric cues (e.g. "Explain it more", "What next?", "மேலும் விளக்கு").
    # Unrelated new queries with no KB match stay honest and uncontaminated.
    if recent_context.strip() and (query_tokens & _FOLLOW_UP_CUES) and len(query_tokens) <= 8:
        ctx_clean = recent_context.strip().lower()
        ctx_tokens = _tokenize(ctx_clean)
        contextual = _score_entries(ctx_clean, ctx_tokens, language)
        if contextual:
            return [entry for _, _, entry in contextual[: max(1, max_entries)]]

    return []


def format_knowledge_context(entries: list[KnowledgeEntry], language: LanguageCode = "en") -> str:
    """Format verified knowledge entries into a compact system-instruction context block."""
    selected = entries if entries else list(VERIFIED_KNOWLEDGE_BASE)
    parts: list[str] = []
    for entry in selected:
        title = entry.title_ta if language == "ta" else entry.title_en
        body = entry.content_ta if language == "ta" else entry.content_en
        parts.append(f"[{entry.id}] {title}\n{body}")
    return "\n\n".join(parts)


def build_fallback_reply(
    query: str,
    language: LanguageCode = "en",
    *,
    recent_context: str = "",
) -> tuple[str, list[KnowledgeEntry]]:
    """Build an honest, deterministic fallback response strictly from verified JanaSetu facts."""
    matched = match_knowledge_entries(
        query,
        language,
        max_entries=2,
        recent_context=recent_context,
    )
    if matched:
        sections = [
            (
                f"**{entry.title_ta if language == 'ta' else entry.title_en}**\n"
                f"{entry.content_ta if language == 'ta' else entry.content_en}"
            )
            for entry in matched
        ]
        return "\n\n".join(sections), matched

    if language == "ta":
        default_text = (
            "இந்த குறிப்பிட்ட கேள்விக்கு சரிபார்க்கப்பட்ட ஜனசேது தகவல் என்னிடம் இல்லை.\n\n"
            "நீங்கள் பின்வரும் சரிபார்க்கப்பட்ட தலைப்புகளில் கேள்விகள் கேட்கலாம்:\n"
            "- குடிமைப் பிரச்சினையைப் புகாரளிப்பது எப்படி (`/citizen/report`)\n"
            "- புகார் நிலையைக் கண்காணிப்பது எப்படி (`/citizen`)\n"
            "- 11 அதிகாரப்பூர்வ புகார் நிலைகளின் விளக்கம்\n"
            "- ஆதாரப் புகைப்பட விதிகள் (JPEG/PNG/WebP, அதிகபட்சம் 5 MB)\n"
            "- கருத்து மற்றும் ஆட்சேபனை (dispute) நடைமுறைகள்\n"
            "- பொது வெளிப்படைத்தன்மை தளம் மற்றும் அறிவிப்புகள்"
        )
    else:
        default_text = (
            "I do not have verified JanaSetu information for that specific question.\n\n"
            "You can ask me about these verified topics:\n"
            "- How to report a civic issue (`/citizen/report`)\n"
            "- How to track your submitted reports (`/citizen`)\n"
            "- Definitions of the 11 canonical complaint statuses\n"
            "- Evidence photo upload rules (JPEG/PNG/WebP, max 5 MB)\n"
            "- Feedback, closure confirmation, and dispute procedures\n"
            "- Available citizen services, transparency map, and notifications"
        )
    return default_text, []
