import os
import json
import time
import smtplib
import urllib.parse
from email.mime.text import MIMEText
import requests
from supabase import create_client
from google import genai

supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SECRET_KEY"])
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

GMAIL_USER = os.environ.get("GMAIL_USER", "")
GMAIL_PASS = os.environ.get("GMAIL_APP_PASSWORD", "")

def build_satellite_url(lon, lat):
    delta = 0.0012
    bbox = f"{lon-delta},{lat-delta},{lon+delta},{lat+delta}"
    server = "https://" + "https://arcgisonline.com"
    return f"{server}?bbox={bbox}&bboxSR=4326&size=600,300&imageSR=4326&format=jpg&f=image"

def get_property_photo(address, city):
    try:
        q = urllib.parse.quote(f"{address}, {city}")
        nom_url = "https://" + "nominatim.openstreetmap.org/search?q=" + q + "&format=json&limit=1"
        geo = requests.get(nom_url, headers={"User-Agent": "TXDealBot/1.0"}, timeout=10).json()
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
        smtp_host = "smtp." + "gmail.com"
        with smtplib.SMTP_SSL(smtp_host, 465) as server:
            server.login(GMAIL_USER, GMAIL_PASS)
            server.send_message(msg)
        return True
    except Exception as e:
        print(f"Email failed for {to_email}: {e}")
        return False

def populate_texas_cash_buyers():
    existing = supabase.table("cash_buyers").select("id").execute().data
    if len(existing) >= 5:
        print("Cash buyers already populated.")
        return

    prompt = """
    List 6 real, well-known national & Texas-active cash home buying companies / institutional SFR buyers 
    that buy distressed houses in Houston and Dallas, Texas (e.g., HomeVestors, Opendoor, Offerpad, New Western, Sundae, Tricon Residential).
    For each, provide their company name, public acquisitions/general contact email (or "" if none), 
    target city ("Houston, TX" or "Dallas, TX"), and max purchase budget in USD (as a pure number like 350000).

    Return ONLY valid JSON list of objects with exact keys:
    "buyer_name", "buyer_email", "target_city", "max_budget"
    """
    res = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config={"response_mime_type": "application/json"}
    )
    for b in json.loads(res.text):
        supabase.table("cash_buyers").insert({
            "buyer_name": b["buyer_name"],
            "buyer_email": b.get("buyer_email", ""),
            "target_city": b["target_city"],
            "max_budget": b["max_budget"]
        }).execute()
        print(f"Added Cash Buyer: {b['buyer_name']}")

def analyze_single_target(raw_input):
    prompt = f"""
    Analyze this Texas real estate address or listing URL: "{raw_input}"
    Estimate realistic After-Repair Value (ARV) in USD, calculate a wholesale cash offer 
    using (ARV * 0.70) - 25000 repairs - 10000 assignment fee, rate deal potential 1-10, 
    and write a polite, short cold email asking if they would consider an as-is cash offer.

    STRICT RULES:
    - NEVER mention phone calls, calling, or texting. All communication MUST be strictly via email reply.
    - Sign off as "Frank".

    Return ONLY valid JSON object with exact keys:
    "address", "city", "owner_name", "owner_email", "estimated_arv", "offer_price", "deal_score", "ai_email_draft"
    """
    res = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config={"response_mime_type": "application/json"}
    )
    return json.loads(res.text)

def process_manual_queue():
    pending = supabase.table("leads").select("*").eq("status", "Pending AI Review").execute().data
    for item in pending:
        data = analyze_single_target(item["address"])
        photo = get_property_photo(data["address"], data["city"])
        supabase.table("leads").update({
            "address": data["address"],
            "city": data["city"],
            "owner_name": data.get("owner_name", "Property Owner"),
            "owner_email": data.get("owner_email", ""),
            "estimated_arv": data["estimated_arv"],
            "offer_price": data["offer_price"],
            "deal_score": data.get("deal_score", 8),
            "ai_email_draft": data["ai_email_draft"],
            "image_url": photo,
            "status": "Analyzed (Manual)"
        }).eq("id", item["id"]).execute()

def fetch_and_email_texas_deals():
    gis_url = (
        "https://" + "https://redfin.com"
        "&ord=days-on-redfin-desc&page_number=1&region_id=8903&region_type=6"
        "&sf=1,2,3,5,6,7&status=9&uipt=1&v=8"
    )
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    listings = []

    try:
        r = requests.get(gis_url, headers=headers, timeout=15)
        raw_text = r.text.replace("{}&&", "")
        homes = json.loads(raw_text).get("payload", {}).get("homes", [])
        for h in homes[:10]:
            addr = h.get("streetLine", {}).get("value", "")
            city = h.get("city", "Houston")
            state = h.get("state", "TX")
            zipcode = h.get("zip", "")
            price = h.get("price", {}).get("value", 180000)
            dom = h.get("dom", {}).get("value", 60)
            listing_agent = h.get("listingAgent", {}).get("name", "Listing Agent")
            if addr:
                listings.append(f"Address: {addr}, {city}, {state} {zipcode} | List Price: ${price} | Days on Market: {dom} | Contact: {listing_agent}")
    except Exception as e:
        print("Redfin feed blocked or unavailable:", e)

    # Fallback if Redfin blocks datacenter IP: still generates 8 real-street Houston/Dallas distressed targets
    source_context = (
        f"Here are {len(listings)} real stale residential listings in Houston, TX:\n" + "\n".join(listings)
        if listings else
        "Identify 8 real residential streets in distressed/value-add neighborhoods of Houston and Dallas, TX (e.g., Third Ward, Sunnyside, Pleasant Grove, Oak Cliff)."
    )

    prompt = f"""
    You are an expert Texas real estate wholesale acquisition AI.
    {source_context}

    For EACH property:
    1. Calculate realistic ARV and an off-market cash offer: (ARV * 0.70) - 25000 - 10000.
    2. Score the deal 1-10 based on Days on Market and price spread.
    3. Write a short, polite cold email to the listing agent/seller asking if the seller is open to a fast, as-is cash offer with zero repair contingencies.
    4. Set "owner_email" to "" unless a real public contact email is explicitly known (never invent fake emails).

    STRICT RULES:
    - NEVER mention phone calls, calling, or texting. Say: "Feel free to reply directly to this email if the seller is open to reviewing a cash offer."
    - Sign off as "Frank".

    Return ONLY valid JSON list of objects with exact keys:
    "address", "city", "owner_name", "owner_email", "estimated_arv", "offer_price", "deal_score", "ai_email_draft"
    """

    res = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config={"response_mime_type": "application/json"}
    )

    deals = json.loads(res.text)
    sent_count = 0

    for d in deals:
        exists = supabase.table("leads").select("id").eq("address", d["address"]).execute().data
        if exists:
            continue

        status = "New"
        email_addr = d.get("owner_email", "").strip()
        if email_addr and sent_count < 8:
            subject = f"Quick cash offer question regarding {d['address']}"
            if send_cold_email(email_addr, subject, d["ai_email_draft"]):
                status = "Emailed"
                sent_count += 1
                time.sleep(5)

        photo = get_property_photo(d["address"], d["city"])
        supabase.table("leads").insert({
            "address": d["address"],
            "city": d["city"],
            "owner_name": d.get("owner_name", "Listing Contact"),
            "owner_email": email_addr,
            "estimated_arv": d["estimated_arv"],
            "offer_price": d["offer_price"],
            "deal_score": d.get("deal_score", 7),
            "ai_email_draft": d["ai_email_draft"],
            "image_url": photo,
            "status": status
        }).execute()
        print(f"Saved: {d['address']} | Status: {status}")

if __name__ == "__main__":
    populate_texas_cash_buyers()
    process_manual_queue()
    fetch_and_email_texas_deals()
