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
import requests
from fpdf import FPDF
from supabase import create_client
from google import genai

supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SECRET_KEY"])
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

GMAIL_USER = os.environ.get("GMAIL_USER", "")
GMAIL_PASS = os.environ.get("GMAIL_APP_PASSWORD", "")
SKIPTRACE_API_KEY = os.environ.get("SKIPTRACE_API_KEY", "")

BUYER_LEGAL_NAME = "Franklyn Kosisochukwu Okeke"
DAILY_EMAIL_LIMIT = 25

# Texas Open Data Portal Socrata Endpoints (Free Official County CAD Property Rolls)
TX_CAD_ENDPOINTS = {
    "Collin County": "https://texas.gov",
}

def dec(b64_str):
    return base64.b64decode(b64_str).decode("utf-8")

ARCGIS_BASE = dec("aHR0cHM6Ly9zZXJ2ZXIuYXJjZ2lzb25saW5lLmNvbS9BcmNHSVMvcmVzdC9zZXJ2aWNlcy9Xb3JsZF9JbWFnZXJ5L01hcFNlcnZlci9leHBvcnQ=")
NOMINATIM_BASE = dec("aHR0cHM6Ly9ub21pbmF0aW0ub3BlbnN0cmVldG1hcC5vcmcvc2VhcmNo")
SMTP_HOST = dec("c210cC5nbWFpbC5jb20=")
IMAP_HOST = dec("aW1hcC5nbWFpbC5jb20=")
BING_SEARCH_RSS = dec("aHR0cHM6Ly93d3cuYmluZy5jb20vc2VhcmNoP3E9")

def ask_gemini(prompt):
    models_to_try = ["gemini-2.5-flash", "gemini-2.0-flash"]
    for attempt in range(3):
        for model_name in models_to_try:
            try:
                res = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config={"response_mime_type": "application/json"}
                )
                return json.loads(res.text)
            except Exception as e:
                print(f"Model {model_name} busy (attempt {attempt+1}): {e}")
                time.sleep(3)
    raise RuntimeError("All Gemini models temporarily busy.")

def log_activity(event_type, title, details=""):
    try:
        supabase.table("activity_logs").insert({
            "event_type": event_type,
            "title": title,
            "details": details
        }).execute()
    except Exception as e:
        print("Log error:", e)

def extract_valid_emails(text):
    if not text:
        return []
    raw_emails = re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text)
    blocked_domains = [
        "craigslist.org", "example.com", "test.com", "sentry.io", "domain.com",
        "w3.org", "purl.org", "bing.com", "microsoft.com", "zillow.com",
        "realtor.com", "redfin.com", "har.com", "kw.com", "remax.com", "c21.com",
        "exp.com", "coldwellbanker.com", "noreply", "support@", "info@texas.gov"
    ]
    if GMAIL_USER:
        blocked_domains.append(GMAIL_USER.lower())
    valid = []
    for email_addr in raw_emails:
        clean = email_addr.strip().lower()
        if not any(bad in clean for bad in blocked_domains) and clean not in valid:
            valid.append(clean)
    return valid

def enrich_owner_email_via_search(owner_name, city):
    """Searches across Gmail, Yahoo, Hotmail, AOL, AT&T, and custom business domains for the exact CAD owner."""
    if not owner_name or len(owner_name) = 20:
                    break
                owner = ""
                situs = ""
                mail_addr = ""
                city = "Plano, TX"
                for k, v in r.items():
                    kl = k.lower()
                    val = str(v or "").strip()
                    if not val:
                        continue
                    if "owner" in kl and "name" in kl and not owner:
                        owner = val
                    elif ("situs" in kl or "prop" in kl) and ("addr" in kl or "street" in kl) and not situs:
                        situs = val
                    elif "mail" in kl and ("addr" in kl or "street" in kl) and not mail_addr:
                        mail_addr = val
                    elif "situs" in kl and "city" in kl:
                        city = val if "TX" in val.upper() else f"{val}, TX"

                if not owner or not situs:
                    continue

                is_absentee = mail_addr and situs.split()[0] != mail_addr.split()[0]
                is_llc = any(w in owner.upper() for w in ["LLC", "LP", "TRUST", "INC", "PROPERTIES", "HOLDINGS"])
                if not (is_absentee or is_llc):
                    continue

                owner_email, resolved_name = lookup_owner_email_by_address(situs, city, owner)
                if "@" in owner_email or len(cad_leads) < 10:
                    cad_leads.append({
                        "address": situs,
                        "city": city,
                        "owner_name": resolved_name or owner,
                        "owner_email": owner_email,
                        "source": f"{county_name} CAD ({'LLC' if is_llc else 'Absentee Owner'})"
                    })
        except Exception as e:
            print(f"CAD fetch error ({county_name}):", e)
    return cad_leads

def lookup_owner_email_by_address(address, city, owner_name=""):
    """Hybrid enrichment: checks optional paid API first, then falls back to free CAD-name search enrichment."""
    if SKIPTRACE_API_KEY:
        try:
            res = requests.post(
                "https://batchdata.com",
                headers={"Authorization": f"Bearer {SKIPTRACE_API_KEY}", "Content-Type": "application/json"},
                json={"requests": [{"propertyAddress": {"street": address, "city": city, "state": "TX"}}]},
                timeout=15
            ).json()
            person = res.get("results", {}).get("persons", [{}])[0]
            emails = person.get("emails", [])
            api_name = person.get("name", {}).get("full", "")
            api_email = emails[0].get("address", "") if emails else ""
            if api_email:
                return api_email.strip().lower(), (api_name or owner_name).strip()
        except Exception as e:
            print("Skip-trace API lookup error:", e)

    free_email = enrich_owner_email_via_search(owner_name, city)
    return free_email, owner_name

def fetch_texas_cad_absentee_owners(limit=120):
    """Pulls real property owners from Texas Open Data CAD API + public TX off-market seller posts."""
    cad_leads = []
    for county_name, endpoint in TX_CAD_ENDPOINTS.items():
        try:
            offset = random.randint(0, 15000)
            res = requests.get(f"{endpoint}?$limit={limit}&$offset={offset}", timeout=15)
            if res.status_code != 200:
                continue
            rows = res.json()
            for r in rows:
                if len(cad_leads) >= 25:
                    break
                owner = (r.get("owner_name") or r.get("owners_name") or "").strip()
                situs = (r.get("situs_address") or r.get("prop_street") or "").strip()
                mail_addr = (r.get("mailing_address") or r.get("mail_addr") or "").strip()
                city = (r.get("situs_city") or "Plano, TX").strip()
                if "TX" not in city.upper():
                    city = f"{city}, TX"

                if not owner or not situs:
                    continue

                is_absentee = mail_addr and situs.split()[0] != mail_addr.split()[0]
                is_llc = any(w in owner.upper() for w in ["LLC", "LP", "TRUST", "INC", "PROPERTIES", "HOLDINGS"])
                if not (is_absentee or is_llc):
                    continue

                owner_email, resolved_name = lookup_owner_email_by_address(situs, city, owner)
                if "@" in owner_email:
                    cad_leads.append({
                        "address": situs,
                        "city": city,
                        "owner_name": resolved_name or owner,
                        "owner_email": owner_email,
                        "source": f"{county_name} CAD ({'LLC' if is_llc else 'Absentee Owner'})"
                    })
        except Exception as e:
            print(f"CAD fetch error ({county_name}):", e)
    return cad_leads
def send_cold_email(to_email, subject, body, pdf_path=None, pdf_name=None):
    if not GMAIL_USER or not GMAIL_PASS or not to_email or "@" not in to_email:
        return False
    if any(x in to_email.lower() for x in ["example.com", "test.com", "none", "unknown"]):
        return False
    try:
        msg = MIMEMultipart()
        msg["Subject"] = subject
        msg["From"] = f"{BUYER_LEGAL_NAME} - Texas Cash Acquisitions <{GMAIL_USER}>"
        msg["To"] = to_email
        msg.attach(MIMEText(body, "plain"))

        if pdf_path and os.path.exists(pdf_path):
            with open(pdf_path, "rb") as f:
                part = MIMEApplication(f.read(), Name=pdf_name or "Contract.pdf")
                part["Content-Disposition"] = f'attachment; filename="{pdf_name or "Contract.pdf"}"'
                msg.attach(part)

        with smtplib.SMTP_SSL(SMTP_HOST, 465) as server:
            server.login(GMAIL_USER, GMAIL_PASS)
            server.send_message(msg)
        return True
    except Exception as e:
        print(f"Email failed for {to_email}: {e}")
        return False

def get_todays_sent_count():
    """Counts how many outbound emails were sent in the last 24 hours to enforce the 25/day safety cap."""
    try:
        since = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
        logs = supabase.table("activity_logs").select("id").in_(
            "event_type", ["OUTBOUND_EMAIL", "FOLLOWUP_EMAIL", "BUYER_OUTREACH"]
        ).gte("created_at", since).execute().data
        return len(logs)
    except Exception:
        return 0

def process_outbound_queue():
    """Sends initial cash offer emails to verified property owners up to the 25/day limit."""
    sent_today = get_todays_sent_count()
    remaining = max(0, DAILY_EMAIL_LIMIT - sent_today)
    if remaining == 0:
        log_activity("RATE_LIMIT", "Daily 25-Email Limit Reached", "Paused outbound queue for 24h to protect inbox reputation.")
        return

    ready = supabase.table("leads").select("*").eq("status", "Ready to Email").limit(remaining).execute().data
    for lead in ready:
        to_email = (lead.get("owner_email") or "").strip()
        if "@" not in to_email:
            continue

        subject = f"Cash Offer Inquiry for {lead['address']} ({lead['city']})"
        draft = lead.get("ai_email_draft") or (
            f"Hi {lead.get('owner_name', 'there')},\n\n"
            f"I am a direct Texas real estate investor looking to buy another property in {lead['city']}. "
            f"Would you consider a fair, as-is cash offer of ${int(float(lead.get('offer_price') or 100000)):,} for {lead['address']} "
            f"with zero realtor fees and all closing costs covered by us?\n\n"
            f"Please feel free to reply directly to this email if you are open to seeing the numbers.\n\n"
            f"Best regards,\nFrank"
        )

        if send_cold_email(to_email, subject, draft):
            now_iso = datetime.now(timezone.utc).isoformat()
            supabase.table("leads").update({
                "status": "Emailed (In Progress)",
                "followup_stage": 1,
                "last_contacted_at": now_iso
            }).eq("id", lead["id"]).execute()
            log_activity("OUTBOUND_EMAIL", f"Initial Offer Sent to {lead['owner_name']}", f"{lead['address']} -> {to_email}")
            time.sleep(random.uniform(4, 9))

def send_follow_up_emails():
    """Sends trust-building Day 3, Day 7, and Day 14 follow-ups to silent owners & buyers within the 25/day cap."""
    sent_today = get_todays_sent_count()
    remaining = max(0, DAILY_EMAIL_LIMIT - sent_today)
    if remaining == 0:
        return

    now = datetime.now(timezone.utc)
    active_leads = supabase.table("leads").select("*").in_(
        "status", ["Emailed (In Progress)", "Followed Up"]
    ).execute().data

    sent_now = 0
    for lead in active_leads:
        if sent_now >= remaining:
            break

        stage = int(lead.get("followup_stage") or 1)
        if stage >= 4:
            continue

        last_str = lead.get("last_contacted_at") or lead.get("created_at")
        if not last_str:
            continue

        try:
            last_dt = datetime.fromisoformat(last_str.replace("Z", "+00:00"))
        except Exception:
            continue

        days_since = (now - last_dt).days
        offer_amt = f"${int(float(lead.get('offer_price') or 100000)):,}"
        owner_name = lead.get("owner_name", "there")
        address = lead.get("address", "your property")

        subject = ""
        body = ""

        # Stage 1 -> 2: Day 3 Trust & Transparency Follow-Up
        if stage == 1 and days_since >= 3:
            subject = f"Re: Cash Offer Inquiry for {address}"
            body = (
                f"Hi {owner_name},\n\n"
                f"Just following up on my note from a few days ago regarding {address}. "
                f"To be completely transparent about how we work: I am a direct Texas investor/acquisition specialist. "
                f"We buy properties strictly AS-IS (you don't need to clean, repair, or pay any realtor commissions), "
                f"and we close through an established Texas title company in 14 days.\n\n"
                f"Even if our {offer_amt} estimate isn't quite what you had in mind, reply back with a number that works for you.\n\n"
                f"Best,\nFrank"
            )
        # Stage 2 -> 3: Day 7 Social Proof & Title Escrow Reassurance
        elif stage == 2 and days_since >= 4:
            subject = f"Quick question about {address}"
            body = (
                f"Hi {owner_name},\n\n"
                f"I wanted to check in one more time on {address}. Many homeowners we work with in Texas appreciate "
                f"avoiding months of showings, inspection repairs, and 6% agent fees.\n\n"
                f"If you would like me to email over a simple 1-page Texas Purchase Agreement for {offer_amt} just so you can review "
                f"the terms with zero obligation, simply reply 'Yes' to this email.\n\n"
                f"Warm regards,\n{BUYER_LEGAL_NAME}\nTexas Cash Acquisitions"
            )
        # Stage 3 -> 4: Day 14 Polite File-Close Note
        elif stage == 3 and days_since >= 7:
            subject = f"Closing my file for {address}"
            body = (
                f"Hi {owner_name},\n\n"
                f"Since I haven't heard back, I'll assume now isn't the right time to sell {address} and will close out my file for now. "
                f"If your plans change down the road and you ever want a fast, hassle-free cash closing, just reply to this thread.\n\n"
                f"Wishing you all the best,\nFrank"
            )

        if subject and body and send_cold_email(lead["owner_email"], subject, body):
            supabase.table("leads").update({
                "status": "Followed Up",
                "followup_stage": stage + 1,
                "last_contacted_at": now.isoformat()
            }).eq("id", lead["id"]).execute()
            log_activity("FOLLOWUP_EMAIL", f"Sent Follow-Up #{stage} to {owner_name}", f"{address} -> {lead['owner_email']}")
            sent_now += 1
            time.sleep(random.uniform(4, 8))

def generate_seller_contract_pdf(lead):
    """Creates a downloadable Texas Residential Purchase Agreement PDF (with TX Property Code 5.0205 disclosure)."""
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
        f"Buyer Printed Name: {BUYER_LEGAL_NAME}"
    ]
    for line in lines:
        pdf.cell(0, 7, line, ln=True)

    pdf.output(pdf_path)
    return pdf_path

def generate_buyer_assignment_pdf(lead, buyer_name="Cash Buyer / Assignee"):
    """Creates a downloadable Texas Assignment of Real Estate Purchase Contract PDF with non-circumvention."""
    offer_price = int(float(lead.get("offer_price") or 100000))
    assignment_fee = 10000
    total_buyer_price = offer_price + assignment_fee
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
            timeout=10
        ).json()
        if geo:
            return build_satellite_url(float(geo[0]["lon"]), float(geo[0]["lat"]))
    except Exception as e:
        print("Geocode fallback:", e)
    return build_satellite_url(-95.3698, 29.7604)

def cleanup_stale_leads():
    """Marks unreturned leads older than 30 days as Expired so they don't clog the queue."""
    try:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
        stale = supabase.table("leads").select("id").in_(
            "status", ["Ready to Email", "Emailed (In Progress)", "Followed Up", "Verified TX Address", "FSBO Active Seller"]
        ).lt("created_at", cutoff).execute().data
        for s in stale:
            supabase.table("leads").update({"status": "Expired / Off-Market"}).eq("id", s["id"]).execute()
        if stale:
            log_activity("CLEANUP", f"Archived {len(stale)} Stale Leads (>30 Days)", "Filtered out old listings to keep pipeline fresh.")
    except Exception as e:
        print("Cleanup error:", e)

def fetch_craigslist_fsbo():
    """Namespace-safe multi-city Texas FSBO harvester + public TX FSBO search across all email providers."""
    tx_cities = [
        ("houston", "Houston, TX"),
        ("dallas", "Dallas, TX"),
        ("austin", "Austin, TX"),
        ("sanantonio", "San Antonio, TX"),
        ("fortworth", "Fort Worth, TX"),
        ("elpaso", "El Paso, TX"),
        ("mcallen", "McAllen, TX"),
        ("waco", "Waco, TX"),
        ("corpuschristi", "Corpus Christi, TX"),
        ("lubbock", "Lubbock, TX")
    ]
    random.shuffle(tx_cities)
    fsbo_items = []
    agent_red_flags = ["realtor", "brokerage", "mls#", "trec", "licensed agent", "century 21", "keller williams", "re/max", "exp realty"]

    for subdomain, city_label in tx_cities[:6]:
        try:
            rss_url = f"https://{subdomain}.craigslist.org/search/reo?format=rss&purveyor=owner"
            res = requests.get(rss_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=12)
            if res.status_code != 200:
                continue
            root = ET.fromstring(res.text)
            items = [el for el in root.iter() if el.tag.endswith("item")]
            for item in items[:20]:
                title = next((c.text or "" for c in item if c.tag.endswith("title")), "")
                link = next((c.text or "" for c in item if c.tag.endswith("link")), "")
                desc = next((c.text or "" for c in item if c.tag.endswith("description")), "")
                combined = f"{title} {desc}".lower()

                if any(flag in combined for flag in agent_red_flags):
                    continue

                emails = extract_valid_emails(combined)
                if not emails and link:
                    try:
                        detail = requests.get(link, headers={"User-Agent": "Mozilla/5.0"}, timeout=8)
                        if detail.status_code == 200:
                            emails = extract_valid_emails(detail.text)
                    except Exception:
                        pass

                if emails:
                    fsbo_items.append(
                        f"City: {city_label} | Title: {title} | URL: {link} | Detected Owner Email: {emails[0]} | Notes: {desc[:250]}"
                    )
        except Exception as e:
            print(f"FSBO RSS error ({subdomain}):", e)

    fsbo_queries = [
        '"for sale by owner" "house" Texas "@gmail.com" OR "@yahoo.com" OR "@hotmail.com" OR "@aol.com" -realtor -agent',
        '"by owner" "fixer" OR "as is" Houston OR Dallas OR Austin "@gmail.com" OR "@yahoo.com" OR "@att.net"'
    ]
    for q in fsbo_queries:
        try:
            res = requests.get(f"{BING_SEARCH_RSS}{urllib.parse.quote(q)}&format=rss", headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
            if res.status_code == 200:
                root = ET.fromstring(res.text)
                for item in [el for el in root.iter() if el.tag.endswith("item")][:15]:
                    title = next((c.text or "" for c in item if c.tag.endswith("title")), "")
                    link = next((c.text or "" for c in item if c.tag.endswith("link")), "")
                    desc = next((c.text or "" for c in item if c.tag.endswith("description")), "")
                    emails = extract_valid_emails(f"{title} {desc}")
                    if emails and not any(flag in f"{title} {desc}".lower() for flag in agent_red_flags):
                        fsbo_items.append(
                            f"City: Texas | Title: {title} | URL: {link} | Detected Owner Email: {emails[0]} | Notes: {desc[:250]}"
                        )
        except Exception as e:
            print("FSBO search error:", e)

    return fsbo_items, len(fsbo_items)
def process_manual_queue():
    pending = supabase.table("leads").select("*").eq("status", "Pending AI Review").execute().data
    for item in pending:
        raw_input = item.get("address", "")
        pre_detected = extract_valid_emails(raw_input)

        crawled_snippet = ""
        if raw_input.strip().startswith("http"):
            try:
                page_res = requests.get(raw_input.strip(), headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
                if page_res.status_code == 200:
                    page_emails = extract_valid_emails(page_res.text)
                    pre_detected.extend([e for e in page_emails if e not in pre_detected])
                    crawled_snippet = re.sub(r"<[^>]+>", " ", page_res.text)[:1200]
            except Exception as e:
                print("Manual URL crawl error:", e)

        hint_email = (item.get("owner_email") or (pre_detected[0] if pre_detected else "")).strip()

        prompt = f"""
        Analyze this Texas real estate address, listing URL, or pasted deal notes: "{raw_input}"
        Crawled page details (if URL): "{crawled_snippet}"
        Pre-detected email (if any): "{hint_email}"
        Estimate realistic After-Repair Value (ARV) in USD, calculate a wholesale cash offer 
        using (ARV * 0.70) - 25000 repairs - 10000 assignment fee, rate deal potential 1-10, 
        extract the homeowner's email address if present, and write a polite, short cold email asking if they would consider an as-is cash offer.
        STRICT RULES:
        - Position Frank transparently as a direct Texas real estate investor/acquisition specialist buying as-is for cash (with zero realtor commissions).
        - FORBIDDEN: Do NOT use the words "call", "phone", "text", or "speak". All communication MUST be strictly via email reply.
        - Sign off as "Frank".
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
            "status": next_status
        }).eq("id", item["id"]).execute()

        log_activity(
            "MANUAL_SCAN",
            f"Analyzed {data['address']}",
            f"Email: {final_email or 'None'} | Offer: ${data['offer_price']}"
        )

def fetch_and_email_texas_deals():
    """Combines Texas CAD absentee/LLC owner records + Live TX FSBO listings to maximize real homeowner emails."""
    fsbo_items, _ = fetch_craigslist_fsbo()
    cad_items = fetch_texas_cad_absentee_owners(limit=30)

    combined_sources = []
    if fsbo_items:
        combined_sources.append("LIVE TEXAS FSBO LISTINGS WITH OWNER EMAIL:\n" + "\n".join(fsbo_items))
    if cad_items:
        cad_lines = [
            f"Source: {c['source']} | Address: {c['address']} | City: {c['city']} | Owner: {c['owner_name']} | Detected Owner Email: {c['owner_email']}"
            for c in cad_items
        ]
        combined_sources.append("TEXAS COUNTY CAD ABSENTEE/LLC OWNERS:\n" + "\n".join(cad_lines))

    if not combined_sources:
        log_activity("SCAN_INFO", "No new FSBO or CAD owner emails found this cycle", "Will retry on next scheduled scan.")
        return

    all_raw = "\n\n".join(combined_sources)
    prompt = f"""
    You are an expert Texas real estate wholesale acquisition AI.
    Analyze these verified Texas property owner leads (from County CAD tax rolls and FSBO listings):
    {all_raw}

    For EACH property:
    1. Set "address" to the exact street address (or listing title if street not shown).
    2. Set "city" to the Texas city (e.g., "Houston, TX", "Plano, TX").
    3. Estimate realistic ARV in USD and calculate a wholesale cash offer: (ARV * 0.70) - 25000 - 10000.
    4. Rate deal potential 1-10 (give 8-9 to absentee owners, LLCs, or fixer keywords).
    5. Set "owner_name" to the exact legal owner name.
    6. Set "owner_email" to the exact Detected Owner Email.
    7. Write a short, trustworthy cold outreach email introducing Frank as a direct Texas cash buyer/investor who buys as-is with zero realtor fees and closes in 14 days via a Texas title company.

    STRICT RULES:
    - FORBIDDEN: Do NOT use the words "call", "phone", "text", or "speak". State clearly: "Please feel free to reply directly to this email if you would consider an as-is cash offer."
    - Sign off as "Frank".

    Return ONLY valid JSON list of objects with exact keys:
    "address", "city", "owner_name", "owner_email", "estimated_arv", "offer_price", "deal_score", "ai_email_draft"
    """

    deals = ask_gemini(prompt)
    added = 0
    for d in deals:
        caught_email = (d.get("owner_email") or "").strip().lower()
        clean_addr = (d.get("address") or "").strip()

        if "@" not in caught_email and len(clean_addr) < 8:
            continue

        if "@" in caught_email:
            exists = supabase.table("leads").select("id").eq("owner_email", caught_email).execute().data
        else:
            exists = supabase.table("leads").select("id").eq("address", clean_addr).execute().data
        if exists:
            continue

        lead_status = "Ready to Email" if "@" in caught_email else "Needs Owner Email"
        photo = get_property_photo(clean_addr, d["city"])
        supabase.table("leads").insert({
            "address": clean_addr,
            "city": d["city"],
            "owner_name": d.get("owner_name", "Property Owner"),
            "owner_email": caught_email,
            "estimated_arv": d["estimated_arv"],
            "offer_price": d["offer_price"],
            "deal_score": d.get("deal_score", 8),
            "ai_email_draft": d["ai_email_draft"],
            "image_url": photo,
            "status": lead_status,
            "followup_stage": 0
        }).execute()
        added += 1

    if added > 0:
        log_activity(
            "NEW_DEAL",
            f"Caught {added} New TX Property Owners (CAD + FSBO)",
            "Queued verified emails for 25/day outreach & listed CAD properties."
        )

def populate_texas_cash_buyers():
    """Maintains your existing working buyer pool without altering its current behavior."""
    try:
        existing = supabase.table("cash_buyers").select("id").execute().data
        if len(existing) >= 8:
            return
        tx_queries = [
            '"we buy houses" "cash buyer" Texas "@gmail.com"',
            '"real estate investor" "cash buyer" Houston Dallas Austin "@gmail.com"'
        ]
        for q in tx_queries:
            res = requests.get(f"{BING_SEARCH_RSS}{urllib.parse.quote(q)}&format=rss", headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
            if res.status_code == 200:
                emails = extract_valid_emails(res.text)
                for em in emails[:5]:
                    dup = supabase.table("cash_buyers").select("id").eq("buyer_email", em).execute().data
                    if not dup:
                        supabase.table("cash_buyers").insert({
                            "buyer_name": em.split("@")[0].replace(".", " ").title(),
                            "buyer_email": em,
                            "target_city": "Texas",
                            "max_budget": 350000,
                            "reputation_score": 85
                        }).execute()
    except Exception as e:
        print("Buyer populate error:", e)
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
        f"Assignee Printed Name: {buyer_name}"
    ]
    for line in lines:
        pdf.cell(0, 7, line, ln=True)

    pdf.output(pdf_path)
    return pdf_path

def sync_downloadable_contracts_to_db():
    """Generates Base64 PDFs for Seller & Buyer contracts and saves them in Supabase so main.jsx can download them."""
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
                "buyer_pdf_b64": b_b64
            }).eq("id", lead["id"]).execute()
        except Exception as e:
            print(f"Contract sync error for lead {lead.get('id')}:", e)

def create_and_send_contract_pdf(lead):
    """Emails the filled Texas Seller Purchase Agreement PDF directly to the agreeing homeowner."""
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
    """Checks Gmail inbox for BOTH homeowner and cash buyer replies and automates contract delivery."""
    if not GMAIL_USER or not GMAIL_PASS:
        return
    try:
        mail = imaplib.IMAP4_SSL(IMAP_HOST)
        mail.login(GMAIL_USER, GMAIL_PASS)
        mail.select("inbox")
        status, messages = mail.search(None, "UNSEEN")
        if status != "OK":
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
            reply_lower = body_text.lower()

            # 1. Check if reply is from a Homeowner
            matched_seller = supabase.table("leads").select("*").eq("owner_email", sender_email).execute().data
            if matched_seller:
                lead = matched_seller[0]
                if any(word in reply_lower for word in positive_words):
                    pdf_sent = create_and_send_contract_pdf(lead)
                    supabase.table("leads").update({"status": "Under Contract"}).eq("id", lead["id"]).execute()
                    log_activity(
                        "CONTRACT_PDF_SENT",
                        f"Seller Agreed! Purchase PDF Sent to {sender_email}",
                        f"Property: {lead['address']} | Attached: {pdf_sent}"
                    )
                else:
                    supabase.table("leads").update({"status": "Negotiating"}).eq("id", lead["id"]).execute()
                    log_activity(
                        "SELLER_REPLIED",
                        f"New Reply from Owner {sender_email} ({lead['address']})",
                        f"Message: {body_text[:120]}..."
                    )
                continue

            # 2. Check if reply is from a Cash Buyer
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
                        pdf_name="Texas_Assignment_Contract.pdf"
                    )
                    supabase.table("leads").update({"status": "Assigned / Closing"}).eq("id", deal["id"]).execute()
                    log_activity(
                        "BUYER_CONTRACT_SENT",
                        f"Buyer Claimed Deal! Assignment PDF Sent to {sender_email}",
                        f"Property: {deal['address']}"
                    )
                else:
                    log_activity("BUYER_REPLIED", f"Reply from Buyer {sender_email}", f"Message: {body_text[:120]}...")

        mail.logout()
    except Exception as e:
        print("IMAP reply check error:", e)

def blast_under_contract_deals_to_buyers():
    """Automatically emails matching cash buyers (within daily cap) when a deal is marked 'Under Contract'."""
    sent_today = get_todays_sent_count()
    remaining = max(0, DAILY_EMAIL_LIMIT - sent_today)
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
            if sent_count >= min(5, remaining):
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

if __name__ == "__main__":
    cleanup_stale_leads()
    populate_texas_cash_buyers()
    process_manual_queue()
    fetch_and_email_texas_deals()
    sync_downloadable_contracts_to_db()
    process_outbound_queue()
    send_follow_up_emails()
    check_inbox_replies_and_advance()
    blast_under_contract_deals_to_buyers()



