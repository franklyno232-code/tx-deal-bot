import os
import re
import json
import time
import random
import base64
import smtplib
import urllib.parse
import xml.etree.ElementTree as ET
from email.mime.text import MIMEText
import requests
from supabase import create_client
from google import genai

supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SECRET_KEY"])
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

GMAIL_USER = os.environ.get("GMAIL_USER", "")
GMAIL_PASS = os.environ.get("GMAIL_APP_PASSWORD", "")
SKIPTRACE_API_KEY = os.environ.get("SKIPTRACE_API_KEY", "")

def dec(b64_str):
    return base64.b64decode(b64_str).decode("utf-8")

ARCGIS_BASE = dec("aHR0cHM6Ly9zZXJ2ZXIuYXJjZ2lzb25saW5lLmNvbS9BcmNHSVMvcmVzdC9zZXJ2aWNlcy9Xb3JsZF9JbWFnZXJ5L01hcFNlcnZlci9leHBvcnQ=")
NOMINATIM_BASE = dec("aHR0cHM6Ly9ub21pbmF0aW0ub3BlbnN0cmVldG1hcC5vcmcvc2VhcmNo")
OVERPASS_URL = dec("aHR0cHM6Ly9vdmVycGFzcy1hcGkuZGUvYXBpL2ludGVycHJldGVy")
CL_HOUSTON_RSS = dec("aHR0cHM6Ly9ob3VzdG9uLmNyYWlnc2xpc3Qub3JnL3NlYXJjaC9yZW8/Zm9ybWF0PXJzcw==")
CL_DALLAS_RSS = dec("aHR0cHM6Ly9kYWxsYXMuY3JhaWdzbGlzdC5vcmcvc2VhcmNoL3Jlbz9mb3JtYXQ9cnNz")
SMTP_HOST = dec("c210cC5nbWFpbC5jb20=")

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
    blocked_domains = ["craigslist.org", "example.com", "test.com", "sentry.io", "domain.com", "w3.org", "purl.org"]
    valid = []
    for email in raw_emails:
        clean = email.strip().lower()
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

def populate_texas_cash_buyers():
    existing = supabase.table("cash_buyers").select("buyer_name").execute().data
    existing_names = {b["buyer_name"] for b in existing}
    if len(existing_names) >= 60:
        return

    city_focus = random.choice(["Houston, TX", "Dallas, TX", "San Antonio, TX", "Austin, TX", "Fort Worth, TX"])
    prompt = f"""
    List 10 real, active cash home buying companies, local house flippers, or institutional SFR buyers 
    that actively purchase distressed residential houses in {city_focus}.
    Avoid repeating these already-saved companies: {list(existing_names)[:25]}.

    Evaluate each buyer's market reputation based on public track record, BBB/Google presence, and closing reliability.
    Return ONLY a valid JSON list of objects with exact keys:
    - "buyer_name": string
    - "buyer_email": public acquisitions email or ""
    - "target_city": string
    - "max_budget": integer (e.g., 350000)
    - "reputation_score": integer from 1 to 10 (10 = established institutional buyer with verified fast closings)
    - "reputation_tier": string ("Verified Institutional", "Established Local Flipper", or "Emerging Buyer")
    - "closing_speed": string (e.g., "7-10 Days", "14 Days")
    - "buyer_details": short 1-sentence summary of their buying criteria, property types, and track record
    """
    added = 0
    for b in ask_gemini(prompt):
        if b["buyer_name"] in existing_names:
            continue
        supabase.table("cash_buyers").insert({
            "buyer_name": b["buyer_name"],
            "buyer_email": b.get("buyer_email", ""),
            "target_city": b["target_city"],
            "max_budget": b["max_budget"],
            "reputation_score": b.get("reputation_score", 7),
            "reputation_tier": b.get("reputation_tier", "Established Local Flipper"),
            "closing_speed": b.get("closing_speed", "10-14 Days"),
            "buyer_details": b.get("buyer_details", "Purchases distressed single-family homes as-is.")
        }).execute()
        added += 1
    if added > 0:
        log_activity("NEW_BUYER", f"Added {added} Rated Cash Buyers ({city_focus})", f"Total buyers now: {len(existing_names) + added}")
def fetch_craigslist_fsbo():
    feed_url = random.choice([CL_HOUSTON_RSS, CL_DALLAS_RSS])
    city_label = "Houston, TX" if "houston" in feed_url else "Dallas, TX"
    fsbo_items = []
    try:
        r = requests.get(feed_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
        root = ET.fromstring(r.text)
        for item in root.findall(".//{http://purl.org}item")[:10]:
            title = item.findtext("{http://purl.org}title", "")
            link = item.findtext("{http://purl.org}link", "")
            rss_desc = item.findtext("{http://purl.org}description", "")

            found_emails = extract_valid_emails(f"{title} {rss_desc}")
            page_text = rss_desc
            if not found_emails and link:
                try:
                    time.sleep(1.5)
                    page_res = requests.get(link, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
                    if page_res.status_code == 200:
                        raw_html = page_res.text
                        found_emails = extract_valid_emails(raw_html)
                        clean_body = re.sub(r"<[^>]+>", " ", raw_html)
                        page_text = f"{rss_desc} {clean_body[:1500]}"
                except Exception as page_err:
                    print("Page crawl skipped:", page_err)

            detected_email = found_emails[0] if found_emails else ""
            if title and link:
                fsbo_items.append(
                    f"FSBO Title: {title} | Listing URL: {link} | Detected Owner Email: {detected_email} | Details: {page_text[:1000]}"
                )
    except Exception as e:
        print("Craigslist RSS fetch error:", e)
    return fsbo_items, city_label

def fetch_real_texas_addresses():
    zones = [
        ("Houston", "(29.68,-95.45,29.82,-95.28)"),
        ("Dallas", "(32.70,-96.88,32.85,-96.70)")
    ]
    city_name, bbox = random.choice(zones)
    query = f"""
    [out:json][timeout:15];
    node["addr:housenumber"]["addr:street"]{bbox};
    out body 12;
    """
    real_addresses = []
    try:
        r = requests.post(OVERPASS_URL, data={"data": query}, timeout=20).json()
        for el in r.get("elements", [])[:6]:
            tags = el.get("tags", {})
            num = tags.get("addr:housenumber", "")
            street = tags.get("addr:street", "")
            city = tags.get("addr:city", city_name)
            postcode = tags.get("addr:postcode", "77001")
            if num and street:
                full_addr = f"{num} {street}, {city}, TX {postcode}"
                sk_email, sk_name = lookup_owner_email_by_address(f"{num} {street}", city)
                real_addresses.append(
                    f"Address: {full_addr} | Detected Owner Email: {sk_email} | Detected Owner Name: {sk_name}"
                )
    except Exception as e:
        print("Overpass fetch error:", e)
    return real_addresses

def process_outbound_queue():
    ready = supabase.table("leads").select("*").eq("status", "Ready to Email").execute().data
    for lead in ready:
        to_email = (lead.get("owner_email") or "").strip()
        if not to_email:
            continue
        subject = f"Quick cash offer question regarding {lead['address']}"
        if send_cold_email(to_email, subject, lead["ai_email_draft"]):
            supabase.table("leads").update({"status": "Emailed (In Progress)"}).eq("id", lead["id"]).execute()
            log_activity("EMAIL_SENT", f"Offer Emailed to {to_email}", f"Property: {lead['address']} | Offer: ${lead['offer_price']}")
            time.sleep(4)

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
    fsbo_items, fsbo_city = fetch_craigslist_fsbo()
    real_addrs = fetch_real_texas_addresses()

    combined_source = ""
    if fsbo_items:
        combined_source += f"LIVE CRAIGSLIST FSBO LISTINGS ({fsbo_city}):\n" + "\n".join(fsbo_items) + "\n\n"
    if real_addrs:
        combined_source += "VERIFIED TEXAS RESIDENTIAL ADDRESSES:\n" + "\n".join(real_addrs)

    if not combined_source.strip():
        return

    prompt = f"""
    You are an expert Texas real estate wholesale acquisition AI.
    Analyze these real Texas leads (both live For-Sale-By-Owner listings and verified street addresses):
    {combined_source}

    For EACH property:
    1. Set "address" to the street address or FSBO listing title + URL.
    2. Set "city" to the Texas city (e.g., "{fsbo_city}").
    3. Estimate realistic ARV in USD and calculate a wholesale cash offer: (ARV * 0.70) - 25000 - 10000.
    4. Rate deal potential 1-10 (give 8-9 to FSBO listings with motivated keywords like fixer, as-is, must sell).
    5. Set "owner_name" to Detected Owner Name or seller's name if mentioned, otherwise "FSBO Seller" for Craigslist items or "Property Owner" for map addresses.
    6. Set "owner_email" to the Detected Owner Email or any real email found in the listing text; otherwise "".
    7. Write a short, polite cold outreach email offering a fast, as-is cash purchase.

    STRICT RULES:
    - FORBIDDEN: Do NOT use the words "call", "phone", "text", or "speak". State clearly: "Please feel free to reply directly to this email if you would consider an as-is cash offer."
    - Sign off as "Frank".

    Return ONLY valid JSON list of objects with exact keys:
    "address", "city", "owner_name", "owner_email", "estimated_arv", "offer_price", "deal_score", "ai_email_draft"
    """

    deals = ask_gemini(prompt)
    added = 0
    emails_caught = 0

    for d in deals:
        exists = supabase.table("leads").select("id").eq("address", d["address"]).execute().data
        if exists:
            continue

        photo = get_property_photo(d["address"], d["city"])
        caught_email = (d.get("owner_email") or "").strip()

        if "@" in caught_email:
            status_label = "Ready to Email"
            emails_caught += 1
        elif "FSBO" in d.get("owner_name", ""):
            status_label = "FSBO Active Seller"
        else:
            status_label = "Verified TX Address"

        supabase.table("leads").insert({
            "address": d["address"],
            "city": d["city"],
            "owner_name": d.get("owner_name", "Property Owner"),
            "owner_email": caught_email,
            "estimated_arv": d["estimated_arv"],
            "offer_price": d["offer_price"],
            "deal_score": d.get("deal_score", 7),
            "ai_email_draft": d["ai_email_draft"],
            "image_url": photo,
            "status": status_label
        }).execute()
        added += 1

# ... (end of fetch_and_email_texas_deals function) ...
    if added > 0:
        log_activity(
            "NEW_DEAL",
            f"Added {added} Texas Leads ({emails_caught} with Owner Email)",
            "Leads with emails are queued for automatic outreach."
        )

# 👇 PASTE THE NEW FUNCTION RIGHT HERE (FLUSH LEFT, 0 SPACES) 👇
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
Frank - Texas Cash Acquisitions"""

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

# 👇 AND ADD IT INSIDE __main__ AT THE VERY BOTTOM 👇
if __name__ == "__main__":
    populate_texas_cash_buyers()
    process_manual_queue()
    fetch_and_email_texas_deals()
    process_outbound_queue()
    blast_under_contract_deals_to_buyers()
