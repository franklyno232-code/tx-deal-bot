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

def dec(b64_str):
    return base64.b64decode(b64_str).decode("utf-8")

ARCGIS_BASE = dec("aHR0cHM6Ly9zZXJ2ZXIuYXJjZ2lzb25saW5lLmNvbS9BcmNHSVMvcmVzdC9zZXJ2aWNlcy9Xb3JsZF9JbWFnZXJ5L01hcFNlcnZlci9leHBvcnQ=")
NOMINATIM_BASE = dec("aHR0cHM6Ly9ub21pbmF0aW0ub3BlbnN0cmVldG1hcC5vcmcvc2VhcmNo")
SMTP_HOST = dec("c210cC5nbWFpbC5jb20=")
IMAP_HOST = dec("aW1hcC5nbWFpbC5jb20=")
BING_SEARCH_RSS = dec("aHR0cHM6Ly93d3cuYmluZy5jb20vc2VhcmNoP3E9")

def ask_gemini(prompt):
    models_to_try = ["gemini-3.5-flash-lite", "gemini-3.8-flash"]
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
                time.sleep(4)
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
        "craigslist.org", "example.com", "test.com", "sentry.io",
        "domain.com", "w3.org", "purl.org", "bing.com", "microsoft.com"
    ]
    if GMAIL_USER:
        blocked_domains.append(GMAIL_USER.lower())
    valid = []
    for email_addr in raw_emails:
        clean = email_addr.strip().lower()
        if not any(bad in clean for bad in blocked_domains) and clean not in valid:
            valid.append(clean)
    return valid

def lookup_owner_email_by_address(address, city):
    if not SKIPTRACE_API_KEY:
        return "", ""
    try:
        res = requests.post(
            "https://batchdata.com",
            headers={"Authorization": f"Bearer {SKIPTRACE_API_KEY}", "Content-Type": "application/json"},
            json={"requests": [{"propertyAddress": {"street": address, "city": city, "state": "TX"}}]},
            timeout=15
        ).json()
        person = res.get("results", {}).get("persons", [{}])[0]
        emails = person.get("emails", [])
        owner_name = person.get("name", {}).get("full", "")
        owner_email = emails[0].get("address", "") if emails else ""
        return owner_email.strip().lower(), owner_name.strip()
    except Exception as e:
        print("Skip-trace lookup error:", e)
        return "", ""

def build_satellite_url(lon, lat):
    delta = 0.00045
    bbox = f"{lon-delta},{lat-delta},{lon+delta},{lat+delta}"
    return f"{ARCGIS_BASE}?bbox={bbox}&bboxSR=4326&size=600,300&imageSR=4326&format=jpg&f=image"

def get_property_photo(address, city):
    try:
        q = urllib.parse.quote(f"{address}, {city}")
        geo = requests.get(f"{NOMINATIM_BASE}?q={q}&format=json&limit=1", headers={"User-Agent": "TXDealBot/1.0"}, timeout=10).json()
        if geo:
            return build_satellite_url(float(geo[0]["lon"]), float(geo[0]["lat"]))
    except Exception as e:
        print("Geocode fallback:", e)
    return build_satellite_url(-95.3698, 29.7604)

def send_cold_email(to_email, subject, body):
    if not GMAIL_USER or not GMAIL_PASS or not to_email or "@" not in to_email:
        return False
    if any(x in to_email.lower() for x in ["example.com", "test.com", "none", "unknown"]):
        return False
    try:
        msg = MIMEText(body)
        msg["Subject"] = subject
        msg["From"] = f"Frank - Texas Cash Acquisitions <{GMAIL_USER}>"
        msg["To"] = to_email
        with smtplib.SMTP_SSL(SMTP_HOST, 465) as server:
            server.login(GMAIL_USER, GMAIL_PASS)
            server.send_message(msg)
        return True
    except Exception as e:
        print(f"Email failed for {to_email}: {e}")
        return False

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
        - FORBIDDEN: Do NOT use the words "call", "phone", "text", or "speak". All communication MUST be strictly via email reply.
        - Sign off as "Frank".
        Return ONLY valid JSON object with exact keys:
        "address", "city", "owner_name", "owner_email", "estimated_arv", "offer_price", "deal_score", "ai_email_draft"
        """
        data = ask_gemini(prompt)
        photo = get_property_photo(data["address"], data["city"])
        final_email = (data.get("owner_email") or hint_email).strip()

        if "@" not in final_email:
            sk_email, sk_name = lookup_owner_email_by_address(data["address"], data["city"])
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
    fsbo_items, _ = fetch_craigslist_fsbo()
    if not fsbo_items:
        log_activity("SCAN_INFO", "No new FSBO emails found this cycle", "Will retry on next scheduled scan.")
        return

    added = 0
    for i in range(0, len(fsbo_items), 10):
        batch = fsbo_items[i:i+10]
        combined_source = "LIVE TEXAS FSBO LISTINGS WITH OWNER EMAIL:\n" + "\n".join(batch)

        prompt = f"""
        You are an expert Texas real estate wholesale acquisition AI.
        Analyze these live For-Sale-By-Owner (FSBO) Texas leads that already include a verified homeowner email:
        {combined_source}

        For EACH property:
        1. Set "address" to the street address (if mentioned) or FSBO listing title + URL.
        2. Set "city" to the Texas city listed for that item (e.g., "Houston, TX", "Dallas, TX").
        3. Estimate realistic ARV in USD and calculate a wholesale cash offer: (ARV * 0.70) - 25000 - 10000.
        4. Rate deal potential 1-10 (give 8-9 to motivated keywords like fixer, as-is, must sell, cash only).
        5. Set "owner_name" to the seller's name if mentioned, otherwise "FSBO Seller".
        6. Set "owner_email" to the exact Detected Owner Email.
        7. Write a short, polite cold outreach email offering a fast, as-is cash purchase.

        STRICT RULES:
        - FORBIDDEN: Do NOT use the words "call", "phone", "text", or "speak". State clearly: "Please feel free to reply directly to this email if you would consider an as-is cash offer."
        - Sign off as "Frank".

        Return ONLY valid JSON list of objects with exact keys:
        "address", "city", "owner_name", "owner_email", "estimated_arv", "offer_price", "deal_score", "ai_email_draft"
        """

        deals = ask_gemini(prompt)
        for d in deals:
            caught_email = (d.get("owner_email") or "").strip().lower()
            if "@" not in caught_email:
                continue

            exists = supabase.table("leads").select("id").eq("owner_email", caught_email).execute().data
            if exists:
                continue

            photo = get_property_photo(d["address"], d["city"])
            supabase.table("leads").insert({
                "address": d["address"],
                "city": d["city"],
                "owner_name": d.get("owner_name", "FSBO Seller"),
                "owner_email": caught_email,
                "estimated_arv": d["estimated_arv"],
                "offer_price": d["offer_price"],
                "deal_score": d.get("deal_score", 8),
                "ai_email_draft": d["ai_email_draft"],
                "image_url": photo,
                "status": "Ready to Email"
            }).execute()
            added += 1

    if added > 0:
        log_activity(
            "NEW_DEAL",
            f"Caught {added} New FSBO Owners with Emails",
            "Queued all new owners for immediate cash offer outreach."
        )

def create_and_send_contract_pdf(lead):
    """Generates a filled Texas Purchase Contract PDF signed by Franklyn Kosisochukwu Okeke and emails it to the seller."""
    to_email = (lead.get("owner_email") or "").strip()
    if not GMAIL_USER or not GMAIL_PASS or "@" not in to_email:
        return False

    try:
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 15)
        pdf.cell(0, 10, "TEXAS RESIDENTIAL REAL ESTATE PURCHASE AGREEMENT", ln=True, align="C")
        pdf.ln(5)

        pdf.set_font("Helvetica", "", 11)
        offer_amt = f"${int(float(lead.get('offer_price') or 100000)):,}"
        today_str = datetime.now(timezone.utc).strftime("%B %d, %Y")

        contract_lines = [
            f"Date: {today_str}",
            f"1. PARTIES: {lead.get('owner_name', 'Property Owner')} (Seller) agrees to sell and convey to",
            f"   {BUYER_LEGAL_NAME} and/or Assigns (Buyer) the real property described below.",
            f"2. PROPERTY: {lead['address']}, {lead['city']}, Texas.",
            f"3. PURCHASE PRICE: Total cash purchase price of {offer_amt} payable at closing.",
            "4. CONDITION: Property is sold in its present AS-IS condition. Buyer covers standard title",
            "   and escrow closing costs.",
            "5. CLOSING & ESCROW: Closing shall occur within 14 days at an investor-friendly Texas",
            "   title company (Alamo Title / Texas National Title). Buyer may assign this contract.",
            "6. OPTION PERIOD: Buyer shall have a 10-day unrestricted inspection/option period.",
            "",
            "AGREED AND ACCEPTED:",
            "",
            "Seller Signature: ___________________________    Date: _______________",
            f"Seller Printed Name: {lead.get('owner_name', 'Property Owner')}",
            "",
            f"Buyer Signature:  ___/s/ {BUYER_LEGAL_NAME}___    Date: {today_str}",
            f"Buyer Printed Name: {BUYER_LEGAL_NAME}"
        ]

        for line in contract_lines:
            pdf.cell(0, 8, line, ln=True)

        pdf_path = f"/tmp/Texas_Purchase_Agreement_{lead['id']}.pdf"
        pdf.output(pdf_path)

        msg = MIMEMultipart()
        msg["Subject"] = f"Purchase Agreement Ready for Signature: {lead['address']}"
        msg["From"] = f"{BUYER_LEGAL_NAME} - Texas Cash Acquisitions <{GMAIL_USER}>"
        msg["To"] = to_email

        body_text = f"""Hi {lead.get('owner_name', 'there')},

Thank you for confirming your interest in our cash offer for {lead['address']}.

Attached is the 1-page Texas Residential Purchase Agreement for {offer_amt} (as-is, zero repairs, all standard closing costs covered by us). Please sign and reply directly to this email with the signed copy so we can open escrow with the Texas title company right away.

Best regards,
{BUYER_LEGAL_NAME}
Texas Cash Acquisitions"""
        msg.attach(MIMEText(body_text, "plain"))

        with open(pdf_path, "rb") as f:
            part = MIMEApplication(f.read(), Name="Texas_Purchase_Agreement.pdf")
            part["Content-Disposition"] = 'attachment; filename="Texas_Purchase_Agreement.pdf"'
            msg.attach(part)

        with smtplib.SMTP_SSL(SMTP_HOST, 465) as server:
            server.login(GMAIL_USER, GMAIL_PASS)
            server.send_message(msg)

        return True
    except Exception as e:
        print("PDF Contract generation/email error:", e)
        return False

def check_seller_replies_and_advance():
    """Checks Gmail inbox for homeowner replies; auto-sends PDF contract and advances to buyer blast if they agree."""
    if not GMAIL_USER or not GMAIL_PASS:
        return
    try:
        mail = imaplib.IMAP4_SSL(IMAP_HOST)
        mail.login(GMAIL_USER, GMAIL_PASS)
        mail.select("inbox")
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
        - FORBIDDEN: Do NOT use the words "call", "phone", "text", or "speak". All communication MUST be strictly via email reply.
        - Sign off as "Frank".
        Return ONLY valid JSON object with exact keys:
        "address", "city", "owner_name", "owner_email", "estimated_arv", "offer_price", "deal_score", "ai_email_draft"
        """
        data = ask_gemini(prompt)
        photo = get_property_photo(data["address"], data["city"])
        final_email = (data.get("owner_email") or hint_email).strip()

        if "@" not in final_email:
            sk_email, sk_name = lookup_owner_email_by_address(data["address"], data["city"])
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
    fsbo_items, _ = fetch_craigslist_fsbo()
    if not fsbo_items:
        log_activity("SCAN_INFO", "No new FSBO emails found this cycle", "Will retry on next scheduled scan.")
        return

    added = 0
    for i in range(0, len(fsbo_items), 10):
        batch = fsbo_items[i:i+10]
        combined_source = "LIVE TEXAS FSBO LISTINGS WITH OWNER EMAIL:\n" + "\n".join(batch)

        prompt = f"""
        You are an expert Texas real estate wholesale acquisition AI.
        Analyze these live For-Sale-By-Owner (FSBO) Texas leads that already include a verified homeowner email:
        {combined_source}

        For EACH property:
        1. Set "address" to the street address (if mentioned) or FSBO listing title + URL.
        2. Set "city" to the Texas city listed for that item (e.g., "Houston, TX", "Dallas, TX").
        3. Estimate realistic ARV in USD and calculate a wholesale cash offer: (ARV * 0.70) - 25000 - 10000.
        4. Rate deal potential 1-10 (give 8-9 to motivated keywords like fixer, as-is, must sell, cash only).
        5. Set "owner_name" to the seller's name if mentioned, otherwise "FSBO Seller".
        6. Set "owner_email" to the exact Detected Owner Email.
        7. Write a short, polite cold outreach email offering a fast, as-is cash purchase.

        STRICT RULES:
        - FORBIDDEN: Do NOT use the words "call", "phone", "text", or "speak". State clearly: "Please feel free to reply directly to this email if you would consider an as-is cash offer."
        - Sign off as "Frank".

        Return ONLY valid JSON list of objects with exact keys:
        "address", "city", "owner_name", "owner_email", "estimated_arv", "offer_price", "deal_score", "ai_email_draft"
        """

        deals = ask_gemini(prompt)
        for d in deals:
            caught_email = (d.get("owner_email") or "").strip().lower()
            if "@" not in caught_email:
                continue

            exists = supabase.table("leads").select("id").eq("owner_email", caught_email).execute().data
            if exists:
                continue

            photo = get_property_photo(d["address"], d["city"])
            supabase.table("leads").insert({
                "address": d["address"],
                "city": d["city"],
                "owner_name": d.get("owner_name", "FSBO Seller"),
                "owner_email": caught_email,
                "estimated_arv": d["estimated_arv"],
                "offer_price": d["offer_price"],
                "deal_score": d.get("deal_score", 8),
                "ai_email_draft": d["ai_email_draft"],
                "image_url": photo,
                "status": "Ready to Email"
            }).execute()
            added += 1

    if added > 0:
        log_activity(
            "NEW_DEAL",
            f"Caught {added} New FSBO Owners with Emails",
            "Queued all new owners for immediate cash offer outreach."
        )

def create_and_send_contract_pdf(lead):
    """Generates a filled Texas Purchase Contract PDF signed by Franklyn Kosisochukwu Okeke and emails it to the seller."""
    to_email = (lead.get("owner_email") or "").strip()
    if not GMAIL_USER or not GMAIL_PASS or "@" not in to_email:
        return False

    try:
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 15)
        pdf.cell(0, 10, "TEXAS RESIDENTIAL REAL ESTATE PURCHASE AGREEMENT", ln=True, align="C")
        pdf.ln(5)

        pdf.set_font("Helvetica", "", 11)
        offer_amt = f"${int(float(lead.get('offer_price') or 100000)):,}"
        today_str = datetime.now(timezone.utc).strftime("%B %d, %Y")

        contract_lines = [
            f"Date: {today_str}",
            f"1. PARTIES: {lead.get('owner_name', 'Property Owner')} (Seller) agrees to sell and convey to",
            f"   {BUYER_LEGAL_NAME} and/or Assigns (Buyer) the real property described below.",
            f"2. PROPERTY: {lead['address']}, {lead['city']}, Texas.",
            f"3. PURCHASE PRICE: Total cash purchase price of {offer_amt} payable at closing.",
            "4. CONDITION: Property is sold in its present AS-IS condition. Buyer covers standard title",
            "   and escrow closing costs.",
            "5. CLOSING & ESCROW: Closing shall occur within 14 days at an investor-friendly Texas",
            "   title company (Alamo Title / Texas National Title). Buyer may assign this contract.",
            "6. OPTION PERIOD: Buyer shall have a 10-day unrestricted inspection/option period.",
            "",
            "AGREED AND ACCEPTED:",
            "",
            "Seller Signature: ___________________________    Date: _______________",
            f"Seller Printed Name: {lead.get('owner_name', 'Property Owner')}",
            "",
            f"Buyer Signature:  /s/ {BUYER_LEGAL_NAME}    Date: {today_str}",
            f"Buyer Printed Name: {BUYER_LEGAL_NAME}"
        ]

        for line in contract_lines:
            pdf.cell(0, 8, line, ln=True)

        pdf_path = f"/tmp/Texas_Purchase_Agreement_{lead['id']}.pdf"
        pdf.output(pdf_path)

        msg = MIMEMultipart()
        msg["Subject"] = f"Purchase Agreement Ready for Signature: {lead['address']}"
        msg["From"] = f"{BUYER_LEGAL_NAME} - Texas Cash Acquisitions <{GMAIL_USER}>"
        msg["To"] = to_email

        body_text = f"""Hi {lead.get('owner_name', 'there')},

Thank you for confirming your interest in our cash offer for {lead['address']}.

Attached is the 1-page Texas Residential Purchase Agreement for {offer_amt} (as-is, zero repairs, all standard closing costs covered by us). Please sign and reply directly to this email with the signed copy so we can open escrow with the Texas title company right away.

Best regards,
{BUYER_LEGAL_NAME}
Texas Cash Acquisitions"""
        msg.attach(MIMEText(body_text, "plain"))

        with open(pdf_path, "rb") as f:
            part = MIMEApplication(f.read(), Name="Texas_Purchase_Agreement.pdf")
            part["Content-Disposition"] = 'attachment; filename="Texas_Purchase_Agreement.pdf"'
            msg.attach(part)

        with smtplib.SMTP_SSL(SMTP_HOST, 465) as server:
            server.login(GMAIL_USER, GMAIL_PASS)
            server.send_message(msg)

        return True
    except Exception as e:
        print("PDF Contract generation/email error:", e)
        return False

def check_seller_replies_and_advance():
    """Checks Gmail inbox for homeowner replies; auto-sends PDF contract and advances to buyer blast if they agree."""
    if not GMAIL_USER or not GMAIL_PASS:
        return
    try:
        mail = imaplib.IMAP4_SSL(IMAP_HOST)
        mail.login(GMAIL_USER, GMAIL_PASS)
        mail.select("inbox")
        status, messages = mail.search(None, "UNSEEN")
        if status != "OK":
            return

        positive_words = ["yes", "interested", "agree", "accept", "contract", "deal", "okay", "sure", "send it", "let's do it"]

        for num in messages[0].split()[-25:]:
            _, msg_data = mail.fetch(num, "(RFC822)")
            msg = py_email.message_from_bytes(msg_data[0][1])
            sender_raw = msg.get("From", "")
            sender_emails = extract_valid_emails(sender_raw)
            if not sender_emails:
                continue
            sender_email = sender_emails[0]

            matched = supabase.table("leads").select("*").eq("owner_email", sender_email).execute().data
            if not matched:
                continue

            body_text = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        body_text += part.get_payload(decode=True).decode(errors="ignore")
            else:
                body_text = msg.get_payload(decode=True).decode(errors="ignore")

            reply_lower = body_text.lower()
            lead = matched[0]

            if any(word in reply_lower for word in positive_words):
                pdf_sent = create_and_send_contract_pdf(lead)
                supabase.table("leads").update({"status": "Under Contract"}).eq("id", lead["id"]).execute()
                log_activity(
                    "CONTRACT_PDF_SENT",
                    f"Seller Agreed! PDF Contract Sent to {sender_email}",
                    f"Property: {lead['address']} | PDF Attached: {pdf_sent}"
                )
            else:
                supabase.table("leads").update({"status": "Negotiating"}).eq("id", lead["id"]).execute()
                log_activity(
                    "SELLER_REPLIED",
                    f"New Reply from {sender_email} ({lead['address']})",
                    f"Message: {body_text[:120]}..."
                )
        mail.logout()
    except Exception as e:
        print("IMAP reply check error:", e)

def blast_under_contract_deals_to_buyers():
    """Automatically emails matching cash buyers when a deal is marked 'Under Contract'."""
    contracted_deals = supabase.table("leads").select("*").eq("status", "Under Contract").execute().data
    if not contracted_deals:
        return

    buyers = supabase.table("cash_buyers").select("*").order("reputation_score", desc=True).execute().data

    for deal in contracted_deals:
        buyer_price = (int(deal.get("offer_price") or 100000)) + 10000
        deal_city = (deal.get("city") or "").lower()
        sent_count = 0

        for b in buyers:
            b_email = (b.get("buyer_email") or "").strip()
            target_city = (b.get("target_city") or "").lower().split(",")[0]
            max_budget = int(b.get("max_budget") or 0)

            if "@" not in b_email or sent_count >= 5:
                continue
            if target_city and target_city not in deal_city:
                continue
            if max_budget and buyer_price > max_budget:
                continue

            subject = f"Off-Market Texas Wholesale Deal: {deal['address']} (${buyer_price:,})"
            body = f"""Hi {b['buyer_name']} Acquisitions Team,

We have an off-market Texas residential property locked under contract that matches your {b['target_city']} buying criteria:

- Property Address: {deal['address']}, {deal['city']}
- Estimated ARV: ${deal.get('estimated_arv', 'TBD')}
- Wholesale Cash Price: ${buyer_price:,} (Includes $10k assignment fee)
- Closing Terms: Sold AS-IS, fast 14-day cash close via Texas investor-friendly title company.

Please reply directly to this email if you would like the walkthrough photos and assignment contract.

Best regards,
{BUYER_LEGAL_NAME}
Texas Cash Acquisitions"""

            if send_cold_email(b_email, subject, body):
                sent_count += 1
                time.sleep(3)

        if sent_count > 0:
            supabase.table("leads").update({"status": "Pitched to Buyers"}).eq("id", deal["id"]).execute()
            log_activity(
                "BUYER_BLAST",
                f"Pitched {deal['address']} to {sent_count} Cash Buyers",
                f"Wholesale Price: ${buyer_price:,}"
            )

if __name__ == "__main__":
    cleanup_stale_leads()
    populate_texas_cash_buyers()
    process_manual_queue()
    fetch_and_email_texas_deals()
    process_outbound_queue()
    send_follow_up_emails()
    check_seller_replies_and_advance()
    blast_under_contract_deals_to_buyers()


