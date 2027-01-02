import os
import re
import json
import time
import random
import base64
import smtplib
import imaplib
import email as py_email
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication

import pandas as pd
import requests
from fpdf import FPDF
from supabase import create_client
from google import genai
from homeharvest import scrape_property

# ==============================================================================
# 1. INITIALIZATION & ENVIRONMENT CONFIG
# ==============================================================================
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SECRET_KEY"])
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

GMAIL_USER = os.environ.get("GMAIL_USER", "").strip()
GMAIL_PASS = os.environ.get("GMAIL_APP_PASSWORD", "").strip()

RAPIDAPI_KEYS_LIST = [k.strip() for k in os.environ.get("RAPIDAPI_KEY", "").split(",") if k.strip()]
ALTERLAB_API_KEY = os.environ.get("ALTERLAB_API_KEY", "").strip()
BLITZ_API_KEY = os.environ.get("BLITZ_API_KEY", "").strip()
CONTEXT_API_KEY = os.environ.get("CONTEXT_API_KEY", "").strip()
FIRECRAWL_API_KEY = os.environ.get("FIRECRAWL_API_KEY", "").strip()
APOLLO_API_KEY = os.environ.get("APOLLO_API_KEY", "").strip()
PROSPEO_API_KEY = os.environ.get("PROSPEO_API_KEY", "").strip()
LINKFINDER_API_KEY = os.environ.get("LINKFINDER_API_KEY", "").strip()
GAMALOGIC_API_KEY = os.environ.get("GAMALOGIC_API_KEY", "").strip()
SCRAPERAPI_KEY = os.environ.get("SCRAPERAPI_KEY", "").strip()
ZENROWS_API_KEY = os.environ.get("ZENROWS_API_KEY", "").strip()
SCRAPINGBEE_API_KEY = os.environ.get("SCRAPINGBEE_API_KEY", "").strip()
DECODO_PROXY_URL = os.environ.get("DECODO_PROXY_URL", "").strip()

EXHAUSTED_RAPIDAPI_KEYS = set()

def dec(s: str) -> str:
    return base64.b64decode(s).decode("utf-8")

RAPIDAPI_HOST = dec("c2tpcC10cmFjaW5nLXdvcmtpbmctYXBpLnAucmFwaWRhcGkuY29t")
FIRECRAWL_SCRAPE_URL = dec("aHR0cHM6Ly9hcGkuZmlyZWNyYXdsLmRldi92Mi9zY3JhcGU=")
ALTERLAB_SCRAPE_URL = dec("aHR0cHM6Ly9hcGkuYWx0ZXJsYWIuaW8vdjEvc2NyYXBl")
BLITZ_ENRICH_URL = dec("aHR0cHM6Ly9hcGkuYmxpdHotYXBpLmFpL3YyL2VucmljaG1lbnQvcGVyc29u")
CONTEXT_SEARCH_URL = dec("aHR0cHM6Ly9hcGkuY29udGV4dC5kZXYvdjEvc2VhcmNo")
ZILLOW_BASE = dec("aHR0cHM6Ly93d3cuemlsbG93LmNvbQ==")
FSBO_BY_OWNER_BASE = dec("aHR0cHM6Ly93d3cuZm9yc2FsZWJ5b3duZXIuY29t")
FSBO_COM_BASE = dec("aHR0cHM6Ly93d3cuZnNiby5jb20=")
ARCGIS_BASE = dec("aHR0cHM6Ly9zZXJ2ZXIuYXJjZ2lzb25saW5lLmNvbS9BcmNHSVMvcmVzdC9zZXJ2aWNlcy9Xb3JsZF9JbWFnZXJ5L01hcFNlcnZlci9leHBvcnQ=")
NOMINATIM_BASE = dec("aHR0cHM6Ly9ub21pbmF0aW0ub3BlbnN0cmVldG1hcC5vcmcvc2VhcmNo")
APOLLO_MATCH_URL = dec("aHR0cHM6Ly9hcGkuYXBvbGxvLmlvL2FwaS92MS9wZW9wbGUvbWF0Y2g=")
LINKFINDER_API_URL = dec("aHR0cHM6Ly9hcGkubGlua2ZpbmRlcmFpLmNvbQ==")
PROSPEO_LINKEDIN_URL = dec("aHR0cHM6Ly9hcGkucHJvc3Blby5pby9saW5rZWRpbi1lbWFpbC1maW5kZXI=")
PROSPEO_EMAIL_URL = dec("aHR0cHM6Ly9hcGkucHJvc3Blby5pby9lbWFpbC1maW5kZXI=")
GAMALOGIC_FIND_URL = dec("aHR0cHM6Ly9hcGkuZ2FtYWxvZ2ljLmNvbS9lbWFpbC1kaXNjb3Zlcnkv")
SCRAPERAPI_BASE_URL = dec("aHR0cHM6Ly9hcGkuc2NyYXBlcmFwaS5jb20v")
ZENROWS_BASE_URL = dec("aHR0cHM6Ly9hcGkuemVucm93cy5jb20vdjEv")
DDG_HTML_URL = dec("aHR0cHM6Ly9odG1sLmR1Y2tkdWNrZ28uY29tL2h0bWwvP3E9")
SCRAPINGBEE_BASE_URL = dec("aHR0cHM6Ly9hcHAuc2NyYXBpbmdiZWUuY29tL2FwaS92MS8=")

DAILY_EMAIL_LIMIT = int(os.environ.get("DAILY_EMAIL_LIMIT", "25"))
BUYER_DAILY_LIMIT = int(os.environ.get("BUYER_DAILY_LIMIT", "25"))

SENDER_SHORT_NAME = os.environ.get("SENDER_SHORT_NAME", "Alex")
BUYER_LEGAL_NAME = os.environ.get("BUYER_LEGAL_NAME", "Alexander Somtoochukwu Okeke")
SMTP_HOST = os.environ.get("SMTP_HOST", "smtp" + ".gmail.com")
IMAP_HOST = os.environ.get("IMAP_HOST", "imap" + ".gmail.com")

BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}


def log_activity(event_type: str, title: str, details: str = ""):
    print(f"[{event_type}] {title}: {details}")
    try:
        supabase.table("activity_logs").insert({
            "event_type": event_type,
            "title": title,
            "details": str(details)[:1000],
        }).execute()
    except Exception as e:
        print("Activity log DB error:", e)


def ask_gemini(prompt: str):
    """Calls Gemini with automatic retry on temporary 503 overload."""
    for attempt in range(2):
        try:
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
            )
            raw_text = (response.text or "").strip()
            cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text)
            try:
                return json.loads(cleaned)
            except json.JSONDecodeError:
                return raw_text
        except Exception as e:
            if "503" in str(e) and attempt == 0:
                time.sleep(3)
                continue
            raise


EXHAUSTED_PROXIES = set()


def _fetch_via_proxy_pool(target_url: str, render_js: bool = False) -> str:
    """Rotates ZenRows -> ScrapingBee -> ScraperAPI -> Decodo and skips timed-out providers."""
    is_zillow = "zillow.com" in target_url.lower()
    use_js = render_js or is_zillow

    providers = [
        (
            "ZenRows",
            ZENROWS_API_KEY,
            ZENROWS_BASE_URL,
            {
                "apikey": ZENROWS_API_KEY,
                "url": target_url,
                **({"js_render": "true", "premium_proxy": "true"} if use_js else {}),
            },
            45 if use_js else 15,
        ),
        (
            "ScrapingBee",
            SCRAPINGBEE_API_KEY,
            SCRAPINGBEE_BASE_URL,
            {
                "api_key": SCRAPINGBEE_API_KEY,
                "url": target_url,
                "render_js": "true" if use_js else "false",
                **({"premium_proxy": "true"} if is_zillow else {}),
            },
            45 if use_js else 15,
        ),
        (
            "ScraperAPI",
            SCRAPERAPI_KEY,
            SCRAPERAPI_BASE_URL,
            {
                "api_key": SCRAPERAPI_KEY,
                "url": target_url,
                **({"render": "true", "premium": "true"} if use_js else {}),
            },
            45 if use_js else 10,
        ),
    ]
    for name, key, base, params, req_timeout in providers:
        if not key or name in EXHAUSTED_PROXIES:
            continue
        try:
            res = requests.get(base, params=params, timeout=req_timeout)
            if res.status_code == 200 and len(res.text) > 400:
                return res.text
            if res.status_code in (401, 402, 403, 429):
                EXHAUSTED_PROXIES.add(name)
            log_activity("DEBUG_INFO", f"{name} HTTP {res.status_code}", f"Trying next proxy for {target_url[:60]}")
        except Exception as e:
            EXHAUSTED_PROXIES.add(name)
            log_activity("DEBUG_ERROR", f"{name} Disabled for Cycle", str(e)[:120])

    if DECODO_PROXY_URL and "://" in DECODO_PROXY_URL:
        try:
            res = requests.get(
                target_url,
                headers=BROWSER_HEADERS,
                proxies={"http": DECODO_PROXY_URL, "https": DECODO_PROXY_URL},
                timeout=30 if use_js else 15,
            )
            if res.status_code == 200 and len(res.text) > 400:
                return res.text
        except Exception as e:
            log_activity("DEBUG_ERROR", "Decodo Proxy Error", str(e)[:120])

    return ""


# ==============================================================================
# 2. OUTBOUND EMAIL, RATE LIMITING & 3-DAY FOLLOW-UP ENGINE
# ==============================================================================
def send_cold_email(to_email: str, subject: str, body: str, pdf_path: str = None, pdf_name: str = None) -> bool:
    if not GMAIL_USER or not GMAIL_PASS:
        log_activity("EMAIL_ERROR", "Missing Gmail Credentials", "Check GMAIL_USER and GMAIL_APP_PASSWORD in GitHub Secrets.")
        return False
    if not to_email or "@" not in to_email:
        return False

    clean_to = to_email.strip().lower()
    domain = clean_to.split("@")[-1]
    if domain in ("example.com", "test.com", "none", "unknown", "domain.com"):
        return False

    try:
        msg = MIMEMultipart()
        msg["Subject"] = subject
        msg["From"] = f"{BUYER_LEGAL_NAME} - Texas Cash Acquisitions <{GMAIL_USER}>"
        msg["To"] = clean_to
        msg.attach(MIMEText(body, "plain"))

        if pdf_path and os.path.exists(pdf_path):
            with open(pdf_path, "rb") as f:
                part = MIMEApplication(f.read(), Name=pdf_name or "Contract.pdf")
                part["Content-Disposition"] = f'attachment; filename="{pdf_name or "Contract.pdf"}"'
                msg.attach(part)

        with smtplib.SMTP_SSL(SMTP_HOST, 465, timeout=20) as server:
            server.login(GMAIL_USER, GMAIL_PASS)
            server.send_message(msg)
        return True
    except Exception as e:
        log_activity("EMAIL_ERROR", f"SMTP Failed for {clean_to}", str(e)[:250])
        return False


def get_todays_sent_count(event_types=None) -> int:
    """Counts outbound emails sent in the last 24 hours for the given event types."""
    if event_types is None:
        event_types = ["OUTBOUND_EMAIL", "FOLLOWUP_EMAIL"]
    try:
        since = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
        logs = supabase.table("activity_logs").select("id").in_(
            "event_type", event_types
        ).gte("created_at", since).execute().data
        return len(logs)
    except Exception:
        return 0


def process_outbound_queue():
    """Sends initial cash offer emails to 'Ready to Email' property owners up to 25/day."""
    sent_today = get_todays_sent_count()
    remaining = max(0, DAILY_EMAIL_LIMIT - sent_today)
    if remaining == 0:
        log_activity("RATE_LIMIT", "Daily 25-Email Limit Reached", "Paused outbound queue for 24h.")
        return

    try:
        ready = supabase.table("leads").select("*").eq("status", "Ready to Email").limit(remaining).execute().data
    except Exception as e:
        log_activity("DB_ERROR", "Failed fetching Ready to Email leads", str(e)[:200])
        return

    for lead in ready:
        to_email = (lead.get("owner_email") or "").strip()
        if "@" not in to_email or ".." in to_email or "*" in to_email:
            supabase.table("leads").update({"status": "Bounced / Invalid Email"}).eq("id", lead["id"]).execute()
            log_activity("EMAIL_BOUNCED", f"Cleared Masked Email ({to_email})", f"Lead: {lead.get('address', 'Unknown')}")
            continue

        subject = f"Cash Offer Inquiry for {lead['address']} ({lead['city']})"
        draft = lead.get("ai_email_draft") or (
            f"Hi {lead.get('owner_name', 'there')},\n\n"
            f"I am a direct Texas real estate investor looking to buy another property in {lead['city']}. "
            f"Would you consider a fair, as-is cash offer of ${int(float(lead.get('offer_price') or 100000)):,} for {lead['address']} "
            f"with zero realtor fees and all closing costs covered by us?\n\n"
            f"Please feel free to reply directly to this email if you are open to seeing the numbers.\n\n"
            f"Best regards,\n{SENDER_SHORT_NAME}"
        )

        if send_cold_email(to_email, subject, draft):
            now_iso = datetime.now(timezone.utc).isoformat()
            try:
                supabase.table("leads").update({
                    "status": "Emailed (In Progress)",
                    "followup_stage": 1,
                    "last_contacted_at": now_iso,
                }).eq("id", lead["id"]).execute()
            except Exception as db_err:
                log_activity("DB_ERROR", f"Email sent but DB update failed for ID {lead['id']}", str(db_err)[:200])
                supabase.table("leads").update({"status": "Emailed (In Progress)"}).eq("id", lead["id"]).execute()

            log_activity("OUTBOUND_EMAIL", f"Initial Offer Sent to {lead.get('owner_name', 'Owner')}", f"{lead['address']} -> {to_email}")
            time.sleep(random.uniform(4, 8))


def send_follow_up_emails():     
    """Sends Day 3, Day 7, and Day 14 follow-ups to silent owners within the 25/day cap."""
    sent_today = get_todays_sent_count()
    remaining = max(0, DAILY_EMAIL_LIMIT - sent_today)
    if remaining == 0:
        return

    now = datetime.now(timezone.utc)
    try:
        active_leads = supabase.table("leads").select("*").not_.in_(
            "status",
            ["Ready to Email", "Pending AI Review", "Analyzed (Manual)", "Under Contract",
             "Negotiating", "Pitched to Buyers", "Assigned / Closing", "Bounced / Invalid Email", "Expired / Off-Market"]
        ).execute().data
        log_activity("DEBUG_INFO", f"Follow-Up Check: {len(active_leads)} contacted leads in pipeline", "Checking 70h/94h/166h timers...")
    except Exception as e:
        log_activity("DB_ERROR", "Failed fetching leads for follow-up", str(e)[:200])
        return

    sent_now = 0
    for lead in active_leads:
        if sent_now >= remaining:
            break

        to_email = (lead.get("owner_email") or "").strip()
        if "@" not in to_email or ".." in to_email or "*" in to_email:
            continue

        stage = int(lead.get("followup_stage") or 1)
        if stage >= 4:
            continue

        last_str = lead.get("last_contacted_at") or lead.get("created_at")
        if not last_str:
            continue

        try:
            last_dt = datetime.fromisoformat(str(last_str).replace("Z", "+00:00"))
            if last_dt.tzinfo is None:
                last_dt = last_dt.replace(tzinfo=timezone.utc)
        except Exception:
            log_activity("DEBUG_ERROR", f"Bad timestamp on lead {lead.get('id')}", str(last_str))
            continue

        hours_since = (now - last_dt).total_seconds() / 3600.0
        offer_amt = f"${int(float(lead.get('offer_price') or 100000)):,}"
        owner_name = lead.get("owner_name", "there")
        address = lead.get("address", "your property")

        subject = ""
        body = ""

        # Stage 1 -> Follow-Up #1 at ~3 Days (70 hours)
        if stage == 1 and hours_since >= 70:
            subject = f"Re: Cash Offer Inquiry for {address}"
            body = (
                f"Hi {owner_name},\n\n"
                f"Just following up on my note from a few days ago regarding {address}. "
                f"To be completely transparent about how we work: I am a direct Texas investor/acquisition specialist. "
                f"We buy properties strictly AS-IS (you don't need to clean, repair, or pay any realtor commissions), "
                f"and we close through an established Texas title company in 14 days.\n\n"
                f"Even if our {offer_amt} estimate isn't quite what you had in mind, reply back with a number that works for you.\n\n"
                f"Best,\n{SENDER_SHORT_NAME}"
            )
        # Stage 2 -> Follow-Up #2 at ~7 Days (94 hours after Follow-Up #1)
        elif stage == 2 and hours_since >= 94:
            subject = f"Quick question about {address}"
            body = (
                f"Hi {owner_name},\n\n"
                f"I wanted to check in one more time on {address}. Many homeowners we work with in Texas appreciate "
                f"avoiding months of showings, inspection repairs, and 6% agent fees.\n\n"
                f"If you would like me to email over a simple 1-page Texas Purchase Agreement for {offer_amt} just so you can review "
                f"the terms with zero obligation, simply reply 'Yes' to this email.\n\n"
                f"Warm regards,\n{BUYER_LEGAL_NAME}\nTexas Cash Acquisitions"
            )
        # Stage 3 -> Follow-Up #3 at ~14 Days (166 hours after Follow-Up #2)
        elif stage == 3 and hours_since >= 166:
            subject = f"Closing my file for {address}"
            body = (
                f"Hi {owner_name},\n\n"
                f"Since I haven't heard back, I'll assume now isn't the right time to sell {address} and will close out my file for now. "
                f"If your plans change down the road and you ever want a fast, hassle-free cash closing, just reply to this thread.\n\n"
                f"Wishing you all the best,\n{SENDER_SHORT_NAME}"
            )

        if subject and body and send_cold_email(to_email, subject, body):
            try:
                supabase.table("leads").update({
                    "status": "Followed Up",
                    "followup_stage": stage + 1,
                    "last_contacted_at": now.isoformat(),
                }).eq("id", lead["id"]).execute()
            except Exception as db_err:
                log_activity("DB_ERROR", f"Follow-up sent but DB update failed for ID {lead['id']}", str(db_err)[:200])
                supabase.table("leads").update({"status": "Followed Up"}).eq("id", lead["id"]).execute()

            
            log_activity("FOLLOWUP_EMAIL", f"Sent Follow-Up #{stage} to {owner_name}", f"{address} -> {to_email}")
            sent_now += 1
            time.sleep(random.uniform(4, 8))

    # 👇 PASTE UPDATE 1 RIGHT HERE (4 spaces indented, aligned with `for lead in active_leads:`) 👇
    if sent_now == 0 and active_leads:
        summary = []
        for l in active_leads[:6]:
            ts = l.get("last_contacted_at") or l.get("created_at")
            if ts:
                dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                hrs = round((now - dt).total_seconds() / 3600.0, 1)
                summary.append(f"{l.get('address', '?')[:20]} (S{l.get('followup_stage', 1)}: {hrs}h)")
        if summary:
            log_activity("DEBUG_INFO", "Follow-Up Timers Status", " | ".join(summary))
    # 👆 END OF UPDATE 1 👆

# ==============================================================================
# 3. SKIP-TRACING & MULTI-API OWNER EMAIL LOOKUP
# ==============================================================================
def _clean_owner_name(raw_name: str) -> str:
    if not raw_name:
        return ""
    cleaned = re.sub(
        r"\b(LLC|INC|CORP|TRUST|ESTATE|LP|LLP|LTD|ET AL|REVOCABLE|LIVING)\b\.?",
        "",
        str(raw_name),
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"[^A-Za-z\s\-]", " ", cleaned)
    return " ".join(cleaned.split()).strip().title()


def extract_valid_emails(text: str):
    if not text:
        return list()
    raw_emails = re.findall(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", str(text))
    blocked_domains = (
        "example.com", "test.com", "sentry.io", "wixpress.com",
        "craigslist.org", "zillow.com", "rapidapi.com", "alterlab.io",
        "firecrawl.dev", "supabase.co", "noreply", "no-reply", "domain.com",
        "zenrows.com", "scraperapi.com", "scrapingbee.com",
        "duckduckgo.com", "duckduckgo.co", "fastpeoplesearch.com",
    )
    valid = list()
    for email_addr in raw_emails:
        e_lower = email_addr.lower().strip(".")
        e_lower = re.sub(r"\.(com|net|org|edu|gov|io|co)[a-z]+$", r".\1", e_lower)
        e_lower = re.sub(r"@(gmail|yahoo|hotmail|outlook|aol|icloud|sbcglobal|att|comcast)\.co$", r"@\1.com", e_lower)
        if e_lower.endswith(".co"):
            continue
        if ".." in e_lower or "*" in e_lower:
            continue
        if any(bad in e_lower for bad in blocked_domains):
            continue
        if e_lower.endswith((".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js")):
            continue
        if e_lower not in valid:
            valid.append(e_lower)
    return valid


def _fetch_rapidapi_person_email(person_id: str, api_key: str, full_name: str = "") -> str:
    headers = {"x-rapidapi-key": api_key, "x-rapidapi-host": RAPIDAPI_HOST}
    try:
        clean_id = person_id.strip("/").split("/")[-1]
        if clean_id:
            res = requests.get(
                f"https://{RAPIDAPI_HOST}/person_details_by_ID",
                headers=headers,
                params={"peo_id": clean_id},
                timeout=12,
            )
            if res.status_code == 200:
                emails = extract_valid_emails(json.dumps(res.json()))
                if emails:
                    return emails[0]
            elif res.status_code == 429:
                EXHAUSTED_RAPIDAPI_KEYS.add(api_key)

        if full_name and api_key not in EXHAUSTED_RAPIDAPI_KEYS:
            res2 = requests.get(
                f"https://{RAPIDAPI_HOST}/search/byname",
                headers=headers,
                params={"name": full_name, "page": "1"},
                timeout=12,
            )
            if res2.status_code == 200:
                emails = extract_valid_emails(json.dumps(res2.json()))
                if emails:
                    return emails[0]
    except Exception:
        pass
    return ""


def _lookup_via_apollo(full_name: str) -> str:
    if not APOLLO_API_KEY or not full_name or full_name.lower() == "property owner":
        return ""
    parts = full_name.strip().split()
    if len(parts) < 2:
        return ""
    try:
        res = requests.post(
            APOLLO_MATCH_URL,
            headers={"Content-Type": "application/json", "Cache-Control": "no-cache", "X-Api-Key": APOLLO_API_KEY},
            json={
                "first_name": parts[0],
                "last_name": parts[-1],
                "state": "Texas",
                "country": "United States",
                "reveal_personal_emails": True,
            },
            timeout=15,
        )
        if res.status_code == 200:
            person = res.json().get("person") or {}
            email_val = (person.get("email") or "").strip().lower()
            if "@" in email_val and "email_not_unlocked" not in email_val and ".." not in email_val:
                return email_val
            personal = person.get("personal_emails") or []
            if personal and "@" in str(personal[0]) and ".." not in str(personal[0]):
                return str(personal[0]).strip().lower()
    except Exception as e:
        log_activity("DEBUG_ERROR", "Apollo Error", str(e)[:120])
    return ""


def _lookup_via_linkfinder_and_prospeo(full_name: str, city_state: str) -> str:
    if not full_name or full_name.lower() == "property owner":
        return ""
    linkedin_url = ""
    if LINKFINDER_API_KEY:
        try:
            lf_res = requests.post(
                LINKFINDER_API_URL,
                headers={"Authorization": f"Bearer {LINKFINDER_API_KEY}", "Content-Type": "application/json"},
                json={"type": "lead_full_name_to_linkedin_url", "input_data": f"{full_name} {city_state}".strip()},
                timeout=15,
            )
            if lf_res.status_code == 200:
                li_match = re.search(r"https?://(?:www\.)?linkedin\.com/in/[A-Za-z0-9\-_%]+", json.dumps(lf_res.json()))
                if li_match:
                    linkedin_url = li_match.group(0)
        except Exception:
            pass

    if PROSPEO_API_KEY:
        try:
            payload = {"linkedin_url": linkedin_url} if linkedin_url else {"full_name": full_name, "company": "Texas"}
            endpoint = PROSPEO_LINKEDIN_URL if linkedin_url else PROSPEO_EMAIL_URL
            pr_res = requests.post(
                endpoint,
                headers={"Content-Type": "application/json", "X-KEY": PROSPEO_API_KEY},
                json=payload,
                timeout=15,
            )
            if pr_res.status_code == 200:
                emails = extract_valid_emails(json.dumps(pr_res.json()))
                if emails:
                    return emails[0]
        except Exception:
            pass
    return ""


def _lookup_via_blitz(full_name: str, city_state: str) -> str:
    if not BLITZ_API_KEY or not full_name or full_name.lower() == "property owner":
        return ""
    try:
        res = requests.post(
            BLITZ_ENRICH_URL,
            headers={"x-api-key": BLITZ_API_KEY, "Content-Type": "application/json"},
            json={"full_name": full_name, "location": city_state},
            timeout=15,
        )
        if res.status_code == 200:
            emails = extract_valid_emails(json.dumps(res.json()))
            if emails:
                return emails[0]
    except Exception:
        pass
    return ""


def _lookup_via_gamalogic(full_name: str) -> str:
    if not GAMALOGIC_API_KEY or not full_name or full_name.lower() == "property owner":
        return ""
    parts = full_name.strip().split()
    if len(parts) < 2:
        return ""
    # Expanded to top Texas homeowner personal email providers
    for dom in ["gmail.com", "yahoo.com", "hotmail.com", "aol.com", "att.net", "sbcglobal.net", "icloud.com"]:
        try:
            res = requests.get(
                GAMALOGIC_FIND_URL,
                params={"apikey": GAMALOGIC_API_KEY, "firstname": parts[0], "lastname": parts[-1], "domain": dom},
                timeout=10,
            )
            if res.status_code == 200:
                records = res.json().get("gamalogic_emailid_vrfy") or [{}]
                status = str(records[0].get("message", "")).lower()
                found_email = str(records[0].get("emailid", "")).strip().lower()
                if "@" in found_email and ".." not in found_email and status in ("valid", "catch all", "deliverable"):
                    return found_email
        except Exception:
            break
    return ""

def _lookup_via_context(full_name: str, street: str, city_state: str) -> str:
    if not CONTEXT_API_KEY:
        return ""
    queries = []
    if full_name and full_name.lower() != "property owner":
        queries.append(f'"{full_name}" "{city_state}" email')
    queries.append(f'"{street}" "{city_state}" email')

    for q in queries:
        try:
            res = requests.post(
                CONTEXT_SEARCH_URL,
                headers={"Authorization": f"Bearer {CONTEXT_API_KEY}", "x-api-key": CONTEXT_API_KEY, "Content-Type": "application/json"},
                json={"query": q, "limit": 5},
                timeout=15,
            )
            if res.status_code in (200, 201):
                emails = extract_valid_emails(json.dumps(res.json()))
                if emails:
                    return emails[0]
        except Exception:
            pass
    return ""

def _lookup_via_proxy_and_alterlab(full_name: str, street: str, city_state: str) -> str:
    """Uses AlterLab + Proxy Pool (ScraperAPI -> ZenRows -> ScrapingBee -> Decodo) across name+city and street+city."""
    search_queries = []
    if full_name and full_name.lower() != "property owner":
        search_queries.append(f'"{full_name}" "{city_state}" email OR "@gmail.com" OR "@yahoo.com" OR "@hotmail.com"')
    search_queries.append(f'"{street}" "{city_state}" email OR "@gmail.com" OR "@yahoo.com"')

    for raw_q in search_queries:
        search_url = f"{DDG_HTML_URL}{urllib.parse.quote(raw_q)}"

        if ALTERLAB_API_KEY:
            try:
                al_res = requests.post(
                    ALTERLAB_SCRAPE_URL,
                    headers={"Authorization": f"Bearer {ALTERLAB_API_KEY}", "Content-Type": "application/json"},
                    json={"url": search_url},
                    timeout=20,
                )
                if al_res.status_code == 200:
                    emails = extract_valid_emails(al_res.text)
                    if emails:
                        return emails[0]
            except Exception:
                pass

        if SCRAPERAPI_KEY or ZENROWS_API_KEY or SCRAPINGBEE_API_KEY or (DECODO_PROXY_URL and "://" in DECODO_PROXY_URL):
            html = _fetch_via_proxy_pool(search_url, render_js=False)
            if html:
                emails = extract_valid_emails(html)
                if emails:
                    return emails[0]

    return ""

def lookup_owner_email_by_address(address: str, city: str, owner_name: str = "") -> tuple[str, str]:
    formatted_name = _clean_owner_name(owner_name)
    if not address:
        return "", formatted_name

    clean_street = re.split(r"[,#]|\b(?:apt|unit|ste|suite|lot)\b", address, flags=re.IGNORECASE)[0].strip()
    citystatezip = city if "TX" in city.upper() else f"{city}, TX"
    city_only_tx = f"{citystatezip.split(',')[0].strip()}, TX"

    # 1. RapidAPI Pool
    for idx, api_key in enumerate(list(RAPIDAPI_KEYS_LIST)):
        if api_key in EXHAUSTED_RAPIDAPI_KEYS:
            continue
        try:
            time.sleep(1.0)
            res = requests.get(
                f"https://{RAPIDAPI_HOST}/search/byaddress",
                headers={"x-rapidapi-key": api_key, "x-rapidapi-host": RAPIDAPI_HOST},
                params={"street": clean_street, "citystatezip": citystatezip.strip()},
                timeout=12,
            )
            if res.status_code == 429:
                EXHAUSTED_RAPIDAPI_KEYS.add(api_key)
                continue
            if res.status_code == 200:
                data = res.json()
                people = data.get("PeopleDetails") or (data.get("Records") if isinstance(data.get("Records"), list) else [])
                if people and isinstance(people, list):
                    top = people[0]
                    formatted_name = _clean_owner_name(top.get("Name") or top.get("name") or formatted_name)
                    direct = extract_valid_emails(json.dumps(top))
                    if direct:
                        return direct[0], formatted_name
                    pid = top.get("Person ID") or top.get("ID") or top.get("peo_id") or top.get("id") or top.get("Link")
                    if pid:
                        detail_em = _fetch_rapidapi_person_email(str(pid), api_key, formatted_name)
                        if detail_em:
                            return detail_em, formatted_name
                break
        except Exception:
            pass

    # 2A. Resolve Owner Name via Context.dev + Gemini
    if not formatted_name and CONTEXT_API_KEY:
        try:
            name_res = requests.post(
                CONTEXT_SEARCH_URL,
                headers={"Authorization": f"Bearer {CONTEXT_API_KEY}", "x-api-key": CONTEXT_API_KEY, "Content-Type": "application/json"},
                json={"query": f'"{clean_street}" "{city_only_tx}" property owner OR resident', "limit": 3},
                timeout=15,
            )
            if name_res.status_code == 200:
                raw_txt = json.dumps(name_res.json())
                direct_em = extract_valid_emails(raw_txt)
                if direct_em:
                    return direct_em[0], "Property Owner"
                extracted_name = ask_gemini(
                    f'Extract ONLY the homeowner/resident full name (First Last) for {clean_street}, {city_only_tx} from this text, or return "NONE": {raw_txt[:1500]}'
                )
                if isinstance(extracted_name, str) and extracted_name.strip().upper() != "NONE" and len(extracted_name.split()) >= 2:
                    formatted_name = _clean_owner_name(extracted_name)
        except Exception:
            pass

    # 2B. Resolve Owner Name & Email via Bing + DuckDuckGo (ScraperAPI/ZenRows/ScrapingBee)
    if not formatted_name and (SCRAPERAPI_KEY or ZENROWS_API_KEY or SCRAPINGBEE_API_KEY):
        q_records = urllib.parse.quote(f'"{clean_street}" "{city_only_tx}" (site:fastpeoplesearch.com OR site:truepeoplesearch.com OR site:cyberbackgroundchecks.com OR "property owner")')
        q_general = urllib.parse.quote(f'"{clean_street}" "{city_only_tx}" resident OR owner')
        bing_records_url = dec("aHR0cHM6Ly93d3cuYmluZy5jb20vc2VhcmNoP3E9") + q_records
        bing_general_url = dec("aHR0cHM6Ly93d3cuYmluZy5jb20vc2VhcmNoP3E9") + q_general
        ddg_url = f"{DDG_HTML_URL}{q_general}"

        for target in (bing_records_url, bing_general_url, ddg_url):
            html = _fetch_via_proxy_pool(target, render_js=False)
            if not html:
                continue
            direct_em = extract_valid_emails(html)
            if direct_em:
                log_activity("DEBUG_INFO", f"Direct Proxy Match: {clean_street}", direct_em[0])
                return direct_em[0], formatted_name or "Property Owner"
            clean_snip = " ".join(re.sub(r"<[^>]+>", " ", html).split())[:3500]
            try:
                extracted_name = ask_gemini(
                    f'Extract ONLY the current homeowner/resident full name (First Last) for {clean_street}, {city_only_tx} from this search snippet, or return "NONE": {clean_snip}'
                )
                if isinstance(extracted_name, str) and extracted_name.strip().upper() != "NONE" and len(extracted_name.split()) >= 2:
                    formatted_name = _clean_owner_name(extracted_name)
                    log_activity("DEBUG_INFO", f"Resolved Name via Proxy Pool: {clean_street}", formatted_name)
                    break
            except Exception:
                pass

    # 3. Enrichment & Proxy Pool Fallbacks
    for source_tag, fn in [
        ("Apollo", lambda: _lookup_via_apollo(formatted_name)),
        ("Prospeo", lambda: _lookup_via_linkfinder_and_prospeo(formatted_name, city_only_tx)),
        ("Blitz", lambda: _lookup_via_blitz(formatted_name, city_only_tx)),
        ("Gamalogic", lambda: _lookup_via_gamalogic(formatted_name)),
        ("Context", lambda: _lookup_via_context(formatted_name, clean_street, city_only_tx)),
        ("ProxyPool/AlterLab", lambda: _lookup_via_proxy_and_alterlab(formatted_name, clean_street, city_only_tx)),
    ]:
        found = fn()
        if found:
            log_activity("DEBUG_INFO", f"Matched Email via {source_tag}", f"{clean_street} -> {found}")
            return found, formatted_name

    log_activity("DEBUG_INFO", f"Skip-Trace Miss: {clean_street}", f"Resolved Name: '{formatted_name or 'NONE'}' | RapidAPI Exhausted: {len(EXHAUSTED_RAPIDAPI_KEYS)}/{len(RAPIDAPI_KEYS_LIST)}")
    return "", formatted_name

def _fetch_listings_step1(city_state: str) -> tuple[list, str]:
    city_only = city_state.split(",")[0].strip()
    city_slug = city_only.lower().replace(" ", "-")

    # Fast, low-block FSBO sites first -> Zillow fallback
    fsbo_targets = [
        ("ForSaleByOwner", f"{FSBO_BY_OWNER_BASE}/search/list/{city_slug}-texas", False),
        ("FSBO.com", f"{FSBO_COM_BASE}/listings/search/results/?search_city={urllib.parse.quote(city_only)}&search_state=TX", False),
        ("Zillow", f"{ZILLOW_BASE}/{city_slug}-tx/fsbo/", True),
    ]

    motivated_keywords = [
        "fsbo", "for sale by owner", "as-is", "as is", "investor",
        "handyman", "tlc", "fixer", "motivated", "cash only",
        "needs work", "estate", "probate", "vacant", "below market",
        "price reduced", "must sell", "distressed",
    ]

    fsbo_listings = []
    hh_listings = []
    sources_used = []

    def _safe_str(val) -> str:
        return "" if (val is None or pd.isna(val)) else str(val).strip()

    # 1A & 1B. FSBO Discovery (Firecrawl -> Proxy Pool Rotation)
    for source_name, target_url, needs_js in fsbo_targets:
        if len(fsbo_listings) >= 6:
            break

        # 1A. Firecrawl v2 Structured JSON
        if FIRECRAWL_API_KEY and source_name in ("ForSaleByOwner", "Zillow"):
            try:
                fc_res = requests.post(
                    FIRECRAWL_SCRAPE_URL,
                    headers={"Authorization": f"Bearer {FIRECRAWL_API_KEY}", "Content-Type": "application/json"},
                    json={
                        "url": target_url,
                        "formats": [{
                            "type": "json",
                            "prompt": f"Extract all For Sale By Owner (FSBO) houses in {city_state} listed on this page with their street address, city, zip code, and numeric asking price.",
                            "schema": {
                                "type": "object",
                                "properties": {
                                    "listings": {
                                        "type": "array",
                                        "items": {
                                            "type": "object",
                                            "properties": {
                                                "street": {"type": "string"},
                                                "city": {"type": "string"},
                                                "zip": {"type": "string"},
                                                "price": {"type": "number"},
                                            },
                                            "required": ["street"],
                                        },
                                    }
                                },
                                "required": ["listings"],
                            },
                        }],
                    },
                    timeout=30,
                )
                if fc_res.status_code == 200:
                    extracted = fc_res.json().get("data", {}).get("json", {}).get("listings", [])
                    new_hits = [
                        {
                            "addressStreet": str(it.get("street") or "").strip(),
                            "addressCity": str(it.get("city") or city_only).strip(),
                            "addressZipcode": str(it.get("zip") or "").strip(),
                            "price": it.get("price") or 0,
                            "statusText": f"{source_name} FSBO (Firecrawl JSON)",
                        }
                        for it in extracted[:6] if len(str(it.get("street") or "").strip()) >= 5
                    ]
                    if new_hits:
                        fsbo_listings.extend(new_hits)
                        sources_used.append(f"{source_name} FC ({len(new_hits)})")
                        continue
            except Exception as e:
                log_activity("DEBUG_ERROR", f"{source_name} Firecrawl Error", str(e)[:120])

        # 1B. Proxy Pool Rotation (ZenRows -> ScrapingBee -> ScraperAPI -> Decodo)
        if SCRAPERAPI_KEY or ZENROWS_API_KEY or SCRAPINGBEE_API_KEY or (DECODO_PROXY_URL and "://" in DECODO_PROXY_URL):
            html = _fetch_via_proxy_pool(target_url, render_js=needs_js)
            if html:
                next_data_match = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.DOTALL)
                if next_data_match:
                    payload_text = next_data_match.group(1)[:25000]
                else:
                    clean_text = " ".join(re.sub(r"<[^>]+>", " ", html).split())
                    payload_text = clean_text[1500:18000] if len(clean_text) > 2000 else clean_text

                try:
                    parsed = ask_gemini(
                        f'Extract up to 6 For Sale By Owner (FSBO) residential listings in {city_state} from this {source_name} page data. '
                        f'Return ONLY a valid JSON list of objects with keys "street", "city", "zip", "price" (number): {payload_text}'
                    )
                    if isinstance(parsed, list):
                        new_hits = [
                            {
                                "addressStreet": str(it.get("street") or "").strip(),
                                "addressCity": str(it.get("city") or city_only).strip(),
                                "addressZipcode": str(it.get("zip") or "").strip(),
                                "price": it.get("price") or 0,
                                "statusText": f"{source_name} FSBO (Proxy Pool)",
                            }
                            for it in parsed[:6] if len(str(it.get("street") or "").strip()) >= 5
                        ]
                        if new_hits:
                            fsbo_listings.extend(new_hits)
                            sources_used.append(f"{source_name} ({len(new_hits)})")
                except Exception as e:
                    log_activity("DEBUG_ERROR", f"{source_name} Parse Error", str(e)[:120])

    # 1C. HomeHarvest Multi-Site Pull (Redfin + Realtor + Zillow)
    try:
            df = scrape_property(
            location=city_state,
            listing_type="for_sale",
            past_days=14,
        )
        if df is not None and not df.empty:
            motivated_hits, regular_hits = [], []
            for _, row in df.iterrows():
                street_raw = _safe_str(row.get("street")) or _safe_str(row.get("full_street_line"))
                if len(street_raw) < 5:
                    continue
                desc_text = _safe_str(row.get("text")).lower()
                matched_kw = [kw for kw in motivated_keywords if kw in desc_text]
                raw_price = row.get("list_price")
                item = {
                    "addressStreet": street_raw,
                    "addressCity": _safe_str(row.get("city")) or city_only,
                    "addressZipcode": _safe_str(row.get("zip_code")),
                    "price": 0 if (raw_price is None or pd.isna(raw_price)) else raw_price,
                    "statusText": (
                        f"Motivated ({', '.join(matched_kw[:3])}): {desc_text[:120]}"
                        if matched_kw else f"Active TX For-Sale: {desc_text[:120]}"
                    ),
                }
                (motivated_hits if matched_kw else regular_hits).append(item)

            hh_listings = (motivated_hits + regular_hits)[:6]
            if hh_listings:
                sources_used.append(f"HomeHarvest ({len(motivated_hits)} Motivated)")
    except Exception as e:
        log_activity("DEBUG_ERROR", "HomeHarvest Error", str(e)[:120])

    # Deduplicate by street address before returning
    seen_streets = set()
    combined = []
    for prop in (fsbo_listings + hh_listings):
        street_key = prop["addressStreet"].lower()
        if street_key not in seen_streets:
            seen_streets.add(street_key)
            combined.append(prop)
        if len(combined) >= 10:
            break

    if combined:
        return combined, " + ".join(sources_used)

    return [], "None"

def fetch_tx_for_sale_and_skip_trace(limit=10):
    enriched_leads = []
    target_cities = [
        "Houston, TX", "Dallas, TX", "San Antonio, TX",
        "Austin, TX", "Fort Worth, TX", "Plano, TX", "Arlington, TX",
    ]
    random.shuffle(target_cities)

    listings, source_name, city_state = [], "None", target_cities[0]
    for candidate_city in target_cities[:3]:
        city_state = candidate_city
        listings, source_name = _fetch_listings_step1(city_state)
        if listings:
            break

    log_activity("DEBUG_INFO", f"Step 1 ({source_name}): {len(listings)} properties in {city_state}", "Running skip-trace...")
    if not listings:
        return []

    for prop in listings:
        if len(enriched_leads) >= limit:
            break
        street = str(prop.get("addressStreet") or "").strip()
        city_val = str(prop.get("addressCity") or city_state.split(",")[0]).strip()
        zip_code = str(prop.get("addressZipcode") or prop.get("zip") or "").strip()
        list_price = prop.get("price") or 0

        if len(street) < 5:
            continue

        city_zip = f"{city_val}, TX {zip_code}".strip()
        owner_email, resolved_name = lookup_owner_email_by_address(street, city_zip)
        if "@" in owner_email:
            enriched_leads.append({
                "address": street,
                "city": f"{city_val}, TX",
                "list_price": list_price,
                "owner_name": resolved_name or "Property Owner",
                "owner_email": owner_email,
                "source": f"{source_name} + SkipTrace",
                "notes": str(prop.get("statusText") or "Active TX FSBO")[:200],
            })
        time.sleep(0.4)

    return enriched_leads


def fetch_craigslist_fsbo():
    tx_cities = [
        ("houston", "Houston, TX"), ("dallas", "Dallas, TX"),
        ("austin", "Austin, TX"), ("sanantonio", "San Antonio, TX"),
        ("fortworth", "Fort Worth, TX"), ("elpaso", "El Paso, TX"),
        ("mcallen", "McAllen, TX"), ("waco", "Waco, TX"),
        ("corpuschristi", "Corpus Christi, TX"), ("lubbock", "Lubbock, TX"),
    ]
    random.shuffle(tx_cities)
    fsbo_items = []
    agent_red_flags = [
        "realtor", "brokerage", "mls#", "trec", "licensed agent",
        "century 21", "keller williams", "re/max", "exp realty",
    ]

    for subdomain, city_label in tx_cities[:5]:
        try:
            rss_url = f"https://{subdomain}.craigslist.org/search/reo?format=rss&purveyor=owner"
            res = requests.get(rss_url, headers=BROWSER_HEADERS, timeout=10)
            if res.status_code != 200:
                continue
            root = ET.fromstring(res.text)
            items = [el for el in root.iter() if el.tag.endswith("item")]
            for item in items[:15]:
                title = next((c.text or "" for c in item if c.tag.endswith("title")), "")
                link = next((c.text or "" for c in item if c.tag.endswith("link")), "")
                desc = next((c.text or "" for c in item if c.tag.endswith("description")), "")
                combined = f"{title} {desc}".lower()

                if any(flag in combined for flag in agent_red_flags):
                    continue

                emails = [e for e in extract_valid_emails(combined) if "craigslist.org" not in e.lower()]
                if not emails and link:
                    try:
                        detail = requests.get(link, headers=BROWSER_HEADERS, timeout=8)
                        if detail.status_code == 200:
                            emails = [e for e in extract_valid_emails(detail.text) if "craigslist.org" not in e.lower()]
                    except Exception:
                        pass

                resolved_owner = "Property Owner"
                if not emails:
                    addr_match = re.search(
                        r"\b\d{2,6}\s+[A-Za-z0-9\s]+(?:St|Street|Ave|Avenue|Rd|Road|Dr|Drive|Ln|Lane|Blvd|Ct|Court|Way|Cir|Pl)\b",
                        f"{title} {desc}",
                        re.IGNORECASE,
                    )
                    if addr_match:
                        sk_email, sk_name = lookup_owner_email_by_address(addr_match.group(0), city_label)
                        if "@" in sk_email:
                            emails = [sk_email]
                            resolved_owner = sk_name or resolved_owner

                if emails:
                    fsbo_items.append(
                        f"City: {city_label} | Owner: {resolved_owner} | Title: {title} | URL: {link} | Detected Owner Email: {emails[0]} | Notes: {desc[:250]}"
                    )
        except Exception:
            pass

    if len(fsbo_items) < 10:
        try:
            api_leads = fetch_tx_for_sale_and_skip_trace(limit=10)
            for lead in api_leads:
                fsbo_items.append(
                    f"City: {lead['city']} | Owner: {lead['owner_name']} | Title: {lead['address']} (${lead['list_price']}) | URL: {lead['source']} | Detected Owner Email: {lead['owner_email']} | Notes: {lead['notes']}"
                )
        except Exception as e:
            log_activity("DEBUG_ERROR", "TX Pipeline Error", str(e)[:140])

    return fsbo_items, len(fsbo_items)


def build_satellite_url(lon, lat):
    delta = 0.00045
    bbox = f"{lon-delta},{lat-delta},{lon+delta},{lat+delta}"
    return f"{ARCGIS_BASE}?bbox={bbox}&bboxSR=4326&size=600,300&imageSR=4326&format=jpg&f=image"


def get_property_photo(address, city):
    try:
        q = urllib.parse.quote(f"{address}, {city}")
        geo = requests.get(
            f"{NOMINATIM_BASE}?q={q}&format=json&limit=1",
            headers={"User-Agent": "TXDealBot/1.0"},
            timeout=8,
        ).json()
        if geo:
            return build_satellite_url(float(geo[0]["lon"]), float(geo[0]["lat"]))
    except Exception:
        pass
    return build_satellite_url(-95.3698, 29.7604)


def cleanup_stale_leads():
    try:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
        stale = supabase.table("leads").select("id").in_(
            "status", ["Ready to Email", "Emailed (In Progress)", "Followed Up", "Verified TX Address", "FSBO Active Seller"]
        ).lt("created_at", cutoff).execute().data
        for s in stale:
            supabase.table("leads").update({"status": "Expired / Off-Market"}).eq("id", s["id"]).execute()
        if stale:
            log_activity("CLEANUP", f"Archived {len(stale)} Stale Leads (>30 Days)", "Filtered out old listings.")
    except Exception as e:
        print("Cleanup error:", e)


def process_manual_queue():
    pending = supabase.table("leads").select("*").eq("status", "Pending AI Review").execute().data
    for item in pending:
        raw_input = item.get("address", "")
        pre_detected = extract_valid_emails(raw_input)
        crawled_snippet = ""
        if raw_input.strip().startswith("http"):
            try:
                page_res = requests.get(raw_input.strip(), headers=BROWSER_HEADERS, timeout=10)
                if page_res.status_code == 200:
                    page_emails = extract_valid_emails(page_res.text)
                    pre_detected.extend([e for e in page_emails if e not in pre_detected])
                    crawled_snippet = re.sub(r"<[^>]+>", " ", page_res.text)[:1200]
            except Exception:
                pass

        hint_email = (item.get("owner_email") or (pre_detected[0] if pre_detected else "")).strip()
        prompt = f"""
        Analyze this Texas real estate address, listing URL, or pasted deal notes: "{raw_input}"
        Crawled page details (if URL): "{crawled_snippet}"
        Pre-detected email (if any): "{hint_email}"
        Estimate realistic After-Repair Value (ARV) in USD, calculate a wholesale cash offer
        using (ARV * 0.70) - 25000 repairs - 10000 assignment fee, rate deal potential 1-10,
        extract the homeowner's email address if present, and write a polite, short cold email asking if they would consider an as-is cash offer.
        STRICT RULES:
        - Position {SENDER_SHORT_NAME} transparently as a direct Texas real estate investor/acquisition specialist buying as-is for cash (with zero realtor commissions).
        - FORBIDDEN: Do NOT use the words "call", "phone", "text", or "speak". All communication MUST be strictly via email reply.
        - Sign off as "{SENDER_SHORT_NAME}".
        Return ONLY valid JSON object with exact keys:
        "address", "city", "owner_name", "owner_email", "estimated_arv", "offer_price", "deal_score", "ai_email_draft"
        """
        data = ask_gemini(prompt)
        photo = get_property_photo(data["address"], data["city"])
        final_email = (data.get("owner_email") or hint_email).strip()

        if "@" not in final_email:
            sk_email, sk_name = lookup_owner_email_by_address(
                data["address"], data["city"], data.get("owner_name", "")
            )
            if sk_email:
                final_email = sk_email
            if sk_name and data.get("owner_name") in ["", "Property Owner"]:
                data["owner_name"] = sk_name

        next_status = "Ready to Email" if "@" in final_email else "Analyzed (Manual)"
        supabase.table("leads").update({
            "address": data["address"],
            "city": data["city"],
            "owner_name": data.get("owner_name", "Property Owner"),
            "owner_email": final_email,
            "estimated_arv": data["estimated_arv"],
            "offer_price": data["offer_price"],
            "deal_score": data.get("deal_score", 8),
            "ai_email_draft": data["ai_email_draft"],
            "image_url": photo,
            "status": next_status,
        }).eq("id", item["id"]).execute()

        log_activity("MANUAL_SCAN", f"Analyzed {data['address']}", f"Email: {final_email or 'None'} | Offer: ${data['offer_price']}")

def fetch_and_email_texas_deals():
    try:
        fsbo_items, _ = fetch_craigslist_fsbo()
    except Exception as e:
        log_activity("SCAN_ERROR", "TX FSBO + SkipTrace fetch failed", str(e)[:140])
        fsbo_items = []

    if not fsbo_items:
        log_activity("SCAN_INFO", "No new FSBO or skip-traced owner emails found this cycle", "Will retry on next scheduled scan.")
        return

    all_raw = "LIVE & SKIP-TRACED TEXAS PROPERTY OWNER LEADS:\n" + "\n".join(str(item) for item in fsbo_items[:20])
    prompt = f"""
    You are an expert Texas real estate wholesale acquisition AI.
    Analyze these verified Texas property owner leads (from FSBO listings and skip-traced for-sale properties):
    {all_raw}

    For EACH property:
    1. Set "address" to the exact street address (or listing title if street not shown).
    2. Set "city" to the Texas city (e.g., "Houston, TX", "Plano, TX").
    3. Estimate realistic ARV in USD and calculate a wholesale cash offer: (ARV * 0.70) - 25000 - 10000.
    4. Rate deal potential 1-10 (give 8-9 to FSBO, fixer, or motivated seller keywords).
    5. Set "owner_name" to the exact legal owner name.
    6. Set "owner_email" to the exact Detected Owner Email (or empty string "" if none).
    7. Write a short, trustworthy cold outreach email introducing {SENDER_SHORT_NAME} as a direct Texas cash buyer/investor who buys as-is with zero realtor fees and closes in 14 days via a Texas title company.

    STRICT RULES:
    - FORBIDDEN: Do NOT use the words "call", "phone", "text", or "speak". State clearly: "Please feel free to reply directly to this email if you would consider an as-is cash offer."
    - Sign off as "{SENDER_SHORT_NAME}".

    Return ONLY a valid JSON list of objects with exact keys:
    "address", "city", "owner_name", "owner_email", "estimated_arv", "offer_price", "deal_score", "ai_email_draft"
    """

    raw_response = ask_gemini(prompt)
    if isinstance(raw_response, str):
        cleaned_json = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_response.strip())
        try:
            deals = json.loads(cleaned_json)
        except json.JSONDecodeError as e:
            log_activity("AI_PARSE_ERROR", "Failed to parse Gemini JSON output", str(e)[:140])
            return
    else:
        deals = raw_response

    if not isinstance(deals, list):
        log_activity("AI_PARSE_ERROR", "Gemini returned unexpected format", str(type(deals)))
        return

    added = 0
    forbidden_pattern = re.compile(r"\b(call|phone|text|speak)\b", re.IGNORECASE)

    for d in deals:
        if not isinstance(d, dict) or added >= 30:
            continue

        caught_email = str(d.get("owner_email") or "").strip().lower()
        clean_addr = str(d.get("address") or "").strip()
        city = str(d.get("city") or "Texas").strip()

        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", caught_email):
            continue

        try:
            exists_em = supabase.table("leads").select("id").eq("owner_email", caught_email).execute().data
            exists_addr = supabase.table("leads").select("id").ilike("address", clean_addr).execute().data
            if exists_em or exists_addr:
                continue

            try:
                estimated_arv = float(str(d.get("estimated_arv", 0)).replace("$", "").replace(",", ""))
            except ValueError:
                estimated_arv = 0.0

            offer_price = max(0.0, round((estimated_arv * 0.70) - 35000, 2)) if estimated_arv > 0 else 0.0
            email_draft = forbidden_pattern.sub("reach out", str(d.get("ai_email_draft") or "").strip())
            photo = get_property_photo(clean_addr, city)

            supabase.table("leads").insert({
                "address": clean_addr,
                "city": city,
                "owner_name": str(d.get("owner_name") or "Property Owner").strip(),
                "owner_email": caught_email,
                "estimated_arv": estimated_arv,
                "offer_price": offer_price,
                "deal_score": int(d.get("deal_score") or 8),
                "ai_email_draft": email_draft,
                "image_url": photo,
                "status": "Ready to Email",
                "followup_stage": 0,
            }).execute()
            added += 1
        except Exception as e:
            log_activity("DB_INSERT_ERROR", f"Failed processing lead {clean_addr}", str(e)[:140])
            continue

    if added > 0:
        log_activity("NEW_DEAL", f"Caught {added} New TX Property Owners", "Queued verified homeowner emails for outreach.")

# ==============================================================================
# 5. CASH BUYERS, CONTRACTS & INBOX AUTOMATION
# ==============================================================================
def populate_texas_cash_buyers():
    try:
        existing = supabase.table("cash_buyers").select("id").execute().data
        if len(existing) >= 8:
            return
        tx_queries = [
            '"we buy houses" "cash buyer" Texas "@gmail.com"',
            '"real estate investor" "cash buyer" Houston Dallas Austin "@gmail.com"',
        ]
        for q in tx_queries:
            res = requests.get(
                f"https://duckduckgo.com{urllib.parse.quote(q)}",
                headers=BROWSER_HEADERS,
                timeout=10,
            )
            if res.status_code != 200:
                continue
            for em in extract_valid_emails(res.text)[:5]:
                dup = supabase.table("cash_buyers").select("id").eq("buyer_email", em).execute().data
                if not dup:
                    supabase.table("cash_buyers").insert({
                        "buyer_name": em.split("@")[0].replace(".", " ").title(),
                        "buyer_email": em,
                        "target_city": "Texas",
                        "max_budget": 350000,
                        "reputation_score": 85,
                    }).execute()
    except Exception:
        pass

def generate_seller_contract_pdf(lead):
    offer_amt = f"${int(float(lead.get('offer_price') or 100000)):,}"
    today_str = datetime.now(timezone.utc).strftime("%B %d, %Y")
    pdf_path = f"/tmp/Seller_Purchase_Agreement_{lead['id']}.pdf"

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 10, "TEXAS RESIDENTIAL REAL ESTATE PURCHASE & SALE AGREEMENT", ln=True, align="C")
    pdf.ln(4)

    pdf.set_font("Helvetica", "", 10)
    lines = [
        f"Effective Date: {today_str}",
        f"1. PARTIES: {lead.get('owner_name', 'Property Owner')} ('Seller') agrees to sell and convey to",
        f"   {BUYER_LEGAL_NAME} and/or Assigns ('Buyer') the real property described below.",
        f"2. PROPERTY: {lead['address']}, {lead['city']}, State of Texas.",
        f"3. PURCHASE PRICE: Total all-cash purchase price of {offer_amt} USD payable at closing.",
        "4. AS-IS CONDITION: Property is sold in its present AS-IS, WHERE-IS condition without warranty.",
        "   Seller is not required to perform any repairs or cleaning prior to closing.",
        "5. CLOSING COSTS & TITLE: Buyer shall pay all standard title policy and escrow closing fees.",
        "   Closing shall occur within 14 days at a licensed Texas title company.",
        "6. OPTION PERIOD: Buyer shall have a 10-day unrestricted inspection/option period.",
        "7. ASSIGNABILITY & TEXAS STATUTORY DISCLOSURE (TX Prop. Code Sec. 5.0205): Buyer may",
        "   assign this contract to a third-party cash investor. Seller is hereby notified in writing",
        "   that Buyer is acquiring an equitable interest in this contract and may assign that interest",
        "   prior to closing for a profit.",
        "",
        "EXECUTED AND AGREED BY:",
        "",
        "Seller Signature: ___________________________    Date: _______________",
        f"Seller Printed Name: {lead.get('owner_name', 'Property Owner')}",
        "",
        f"Buyer Signature:  /s/ {BUYER_LEGAL_NAME}    Date: {today_str}",
        f"Buyer Printed Name: {BUYER_LEGAL_NAME}",
    ]
    for line in lines:
        pdf.cell(0, 7, line, ln=True)

    pdf.output(pdf_path)
    return pdf_path


def generate_buyer_assignment_pdf(lead, buyer_name="Cash Buyer / Assignee"):
    offer_price = int(float(lead.get("offer_price") or 100000))
    assignment_fee = 10000
    total_buyer_price = offer_price + assignment_fee
    today_str = datetime.now(timezone.utc).strftime("%B %d, %Y")
    pdf_path = f"/tmp/Buyer_Assignment_Agreement_{lead['id']}.pdf"

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 10, "TEXAS ASSIGNMENT OF REAL ESTATE PURCHASE CONTRACT", ln=True, align="C")
    pdf.ln(4)

    pdf.set_font("Helvetica", "", 10)
    lines = [
        f"Date: {today_str}",
        f"1. ASSIGNOR: {BUYER_LEGAL_NAME} ('Assignor')",
        f"2. ASSIGNEE: {buyer_name} ('Assignee / End Cash Buyer')",
        f"3. UNDERLYING CONTRACT: Purchase Agreement dated {today_str} between Assignor and",
        f"   {lead.get('owner_name', 'Property Owner')} ('Seller') for {lead['address']}, {lead['city']}, TX.",
        f"4. ASSIGNMENT CONSIDERATION: Assignee agrees to pay a total wholesale price of",
        f"   ${total_buyer_price:,} USD (comprising ${offer_price:,} contract price + ${assignment_fee:,} assignment fee).",
        "5. NON-REFUNDABLE EARNEST MONEY: Assignee shall deposit $3,000 non-refundable earnest money",
        "   with the designated Texas Title Company within 24 hours of signing.",
        "6. NON-CIRCUMVENTION: Assignee strictly agrees NOT to contact Seller directly or circumvent",
        "   Assignor regarding this property for 12 months. Violation triggers liquidated damages",
        f"   equal to ${assignment_fee:,} plus legal fees.",
        "",
        "EXECUTED AND AGREED BY:",
        "",
        f"Assignor Signature: /s/ {BUYER_LEGAL_NAME}    Date: {today_str}",
        "",
        "Assignee Signature: ___________________________    Date: _______________",
        f"Assignee Printed Name: {buyer_name}",
    ]
    for line in lines:
        pdf.cell(0, 7, line, ln=True)

    pdf.output(pdf_path)
    return pdf_path


def sync_downloadable_contracts_to_db():
    leads = supabase.table("leads").select("*").not_.in_("status", ["Pending AI Review", "Expired / Off-Market"]).execute().data
    for lead in leads:
        if lead.get("seller_pdf_b64") and lead.get("buyer_pdf_b64"):
            continue
        try:
            s_path = generate_seller_contract_pdf(lead)
            b_path = generate_buyer_assignment_pdf(lead)
            with open(s_path, "rb") as sf, open(b_path, "rb") as bf:
                s_b64 = base64.b64encode(sf.read()).decode("utf-8")
                b_b64 = base64.b64encode(bf.read()).decode("utf-8")

            supabase.table("leads").update({
                "seller_pdf_b64": s_b64,
                "buyer_pdf_b64": b_b64,
            }).eq("id", lead["id"]).execute()
        except Exception as e:
            print(f"Contract sync error for lead {lead.get('id')}:", e)


def create_and_send_contract_pdf(lead):
    to_email = (lead.get("owner_email") or "").strip()
    if "@" not in to_email:
        return False

    offer_amt = f"${int(float(lead.get('offer_price') or 100000)):,}"
    pdf_path = generate_seller_contract_pdf(lead)
    subject = f"Purchase Agreement Ready for Signature: {lead['address']}"
    body_text = (
        f"Hi {lead.get('owner_name', 'there')},\n\n"
        f"Thank you for confirming your interest in our cash offer for {lead['address']}.\n\n"
        f"Attached is the 1-page Texas Residential Purchase Agreement for {offer_amt} "
        f"(as-is, zero repairs, all standard closing costs covered by us). Please sign and reply directly "
        f"to this email with the signed copy so we can open escrow with the Texas title company right away.\n\n"
        f"Best regards,\n{BUYER_LEGAL_NAME}\nTexas Cash Acquisitions"
    )
    return send_cold_email(to_email, subject, body_text, pdf_path=pdf_path, pdf_name="Texas_Purchase_Agreement.pdf")


def check_inbox_replies_and_advance():
    if not GMAIL_USER or not GMAIL_PASS:
        return
    try:
        mail = imaplib.IMAP4_SSL(IMAP_HOST)
        mail.login(GMAIL_USER, GMAIL_PASS)
        mail.select("inbox")
        status, messages = mail.search(None, "UNSEEN")
        if status != "OK" or not messages[0]:
            mail.logout()
            return

        positive_words = ["yes", "interested", "agree", "accept", "contract", "deal", "okay", "sure", "send it", "let's do it", "send"]

        for num in messages[0].split()[-30:]:
            _, msg_data = mail.fetch(num, "(RFC822)")
            msg = py_email.message_from_bytes(msg_data[0][1])
            sender_emails = extract_valid_emails(msg.get("From", ""))
            if not sender_emails:
                continue
            sender_email = sender_emails[0]

            body_text = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        body_text += part.get_payload(decode=True).decode(errors="ignore")
            else:
                body_text = msg.get_payload(decode=True).decode(errors="ignore")

            if "mailer-daemon" in sender_email or "postmaster" in sender_email:
                for b_addr in extract_valid_emails(body_text):
                    supabase.table("leads").update({"status": "Bounced / Invalid Email"}).eq("owner_email", b_addr).execute()
                    log_activity("EMAIL_BOUNCED", f"Marked {b_addr} as Invalid", "Stopped future follow-ups.")
                continue

            reply_lower = body_text.lower()

            matched_seller = supabase.table("leads").select("*").eq("owner_email", sender_email).execute().data
            if matched_seller:
                lead = matched_seller[0]
                if any(word in reply_lower for word in positive_words):
                    pdf_sent = create_and_send_contract_pdf(lead)
                    supabase.table("leads").update({"status": "Under Contract"}).eq("id", lead["id"]).execute()
                    log_activity("CONTRACT_PDF_SENT", f"Seller Agreed! Purchase PDF Sent to {sender_email}", f"Property: {lead['address']} | Attached: {pdf_sent}")
                else:
                    supabase.table("leads").update({"status": "Negotiating"}).eq("id", lead["id"]).execute()
                    log_activity("SELLER_REPLIED", f"New Reply from Owner {sender_email} ({lead['address']})", f"Message: {body_text[:120]}...")
                continue

            matched_buyer = supabase.table("cash_buyers").select("*").eq("buyer_email", sender_email).execute().data
            if matched_buyer:
                buyer = matched_buyer[0]
                pitched = supabase.table("leads").select("*").eq("status", "Pitched to Buyers").limit(1).execute().data
                if pitched and any(word in reply_lower for word in positive_words):
                    deal = pitched[0]
                    b_pdf = generate_buyer_assignment_pdf(deal, buyer_name=buyer.get("buyer_name", "Cash Buyer"))
                    send_cold_email(
                        sender_email,
                        f"Assignment Contract Ready: {deal['address']}",
                        f"Hi {buyer.get('buyer_name', 'there')},\n\nAttached is the Texas Assignment of Contract for {deal['address']}. "
                        f"Please sign and return so we can submit to title.\n\nBest,\n{BUYER_LEGAL_NAME}",
                        pdf_path=b_pdf,
                        pdf_name="Texas_Assignment_Contract.pdf",
                    )
                    supabase.table("leads").update({"status": "Assigned / Closing"}).eq("id", deal["id"]).execute()
                    log_activity("BUYER_CONTRACT_SENT", f"Buyer Claimed Deal! Assignment PDF Sent to {sender_email}", f"Property: {deal['address']}")
                else:
                    log_activity("BUYER_REPLIED", f"Reply from Buyer {sender_email}", f"Message: {body_text[:120]}...")

        mail.logout()
    except Exception as e:
        log_activity("IMAP_ERROR", "Inbox Reply Check Failed", str(e)[:160])


def blast_under_contract_deals_to_buyers():
    sent_today = get_todays_sent_count(["BUYER_OUTREACH"])
    remaining = max(0, BUYER_DAILY_LIMIT - sent_today)
    if remaining == 0:
        return

    contracted_deals = supabase.table("leads").select("*").eq("status", "Under Contract").execute().data
    if not contracted_deals:
        return

    buyers = supabase.table("cash_buyers").select("*").order("reputation_score", desc=True).execute().data

    for deal in contracted_deals:
        buyer_price = int(float(deal.get("offer_price") or 100000)) + 10000
        deal_city = (deal.get("city") or "").lower()
        sent_count = 0

        for b in buyers:
            if sent_count >= min(25, remaining):
                break
            b_email = (b.get("buyer_email") or "").strip()
            target_city = (b.get("target_city") or "").lower().split(",")[0]
            max_budget = int(b.get("max_budget") or 0)

            if "@" not in b_email:
                continue
            if target_city and target_city != "texas" and target_city not in deal_city:
                continue
            if max_budget and buyer_price > max_budget:
                continue

            subject = f"Off-Market Texas Wholesale Deal: {deal['address']} (${buyer_price:,})"
            body = (
                f"Hi {b['buyer_name']} Acquisitions Team,\n\n"
                f"We have an off-market Texas residential property locked under contract that matches your {b['target_city']} buying criteria:\n\n"
                f"- Property Address: {deal['address']}, {deal['city']}\n"
                f"- Estimated ARV: ${deal.get('estimated_arv', 'TBD')}\n"
                f"- Wholesale Cash Price: ${buyer_price:,} (Includes $10k assignment fee)\n"
                f"- Closing Terms: Sold AS-IS, fast 14-day cash close via Texas investor-friendly title company.\n\n"
                f"Reply 'Send' to this email and our system will immediately send over the Assignment Contract.\n\n"
                f"Best regards,\n{BUYER_LEGAL_NAME}\nTexas Cash Acquisitions"
            )

            if send_cold_email(b_email, subject, body):
                sent_count += 1
                remaining -= 1
                log_activity("BUYER_OUTREACH", f"Pitched {deal['address']} to {b['buyer_name']}", b_email)
                time.sleep(random.uniform(3, 6))

        if sent_count > 0:
            supabase.table("leads").update({"status": "Pitched to Buyers"}).eq("id", deal["id"]).execute()


# ==============================================================================
# 6. MAIN RUNNER (OUTBOUND & FOLLOW-UPS FIRST, SCRAPING SECOND)
# ==============================================================================
if __name__ == "__main__":
    cleanup_stale_leads()
    check_inbox_replies_and_advance()
    process_outbound_queue()
    send_follow_up_emails()
    blast_under_contract_deals_to_buyers()
    populate_texas_cash_buyers()
    process_manual_queue()
    fetch_and_email_texas_deals()
    process_outbound_queue()
    sync_downloadable_contracts_to_db()
