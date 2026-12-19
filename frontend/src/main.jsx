import React, { useState, useEffect } from 'react';
import ReactDOM from 'react-dom/client';
import { createClient } from '@supabase/supabase-js';

const SUPABASE_URL = atob('aHR0cHM6Ly91a3d3YnFtdG15ZnJzdHh2em5sby5zdXBhYmFzZS5jbw==');
const SUPABASE_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InVrd3dicW10bXlmcnN0eHZ6bmxvIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTczOTU3NTUsImV4cCI6MjExMjk3MTc1NX0.9C96extpA59i5jXAql8vRcHTUHVU8u38N1VYhS7Bszw';
const GMAPS_BASE = atob('aHR0cHM6Ly93d3cuZ29vZ2xlLmNvbS9tYXBzL3NlYXJjaC8/YXBpPTEmcXVlcnk9');
const BUYER_LEGAL_NAME = 'Franklyn Kosisochukwu Okeke';

const supabase = createClient(SUPABASE_URL, SUPABASE_KEY);

// Auto-configure Progressive Web App (PWA) so user can tap "Add to Home Screen" as a standalone mobile app
function setupMobileAppPWA() {
  if (typeof document === 'undefined') return;

  // 1. Mobile Web App Meta Tags
  const metaTags = [
    { name: 'apple-mobile-web-app-capable', content: 'yes' },
    { name: 'apple-mobile-web-app-status-bar-style', content: 'black-translucent' },
    { name: 'apple-mobile-web-app-title', content: 'TX Wholesale OS' },
    { name: 'mobile-web-app-capable', content: 'yes' },
    { name: 'theme-color', content: '#0f172a' }
  ];
  metaTags.forEach(({ name, content }) => {
    if (!document.querySelector(`meta[name="${name}"]`)) {
      const m = document.createElement('meta');
      m.name = name;
      m.content = content;
      document.head.appendChild(m);
    }
  });

  // 2. Dynamic SVG App Icon + Web Manifest
  const svgIcon = `<svg xmlns="http://w3.org" viewBox="0 0 512 512"><rect width="512" height="512" rx="110" fill="#0f172a"/><path d="M256 110L100 240h45v160h85V295h52v105h85V240h45L256 110z" fill="#10b981"/><text x="256" y="468" font-family="Arial,sans-serif" font-size="54" font-weight="bold" fill="#f8fafc" text-anchor="middle">TX AI</text></svg>`;
  const iconUrl = 'data:image/svg+xml;base64,' + btoa(svgIcon);

  if (!document.querySelector('link[rel="apple-touch-icon"]')) {
    const appleIcon = document.createElement('link');
    appleIcon.rel = 'apple-touch-icon';
    appleIcon.href = iconUrl;
    document.head.appendChild(appleIcon);
  }

  if (!document.querySelector('link[rel="manifest"]')) {
    const manifest = {
      name: 'TX AI Wholesale OS',
      short_name: 'TX Wholesale',
      start_url: window.location.pathname || '/',
      display: 'standalone',
      background_color: '#0f172a',
      theme_color: '#0f172a',
      icons: [{ src: iconUrl, sizes: '512x512', type: 'image/svg+xml', purpose: 'any maskable' }]
    };
    const blob = new Blob([JSON.stringify(manifest)], { type: 'application/json' });
    const link = document.createElement('link');
    link.rel = 'manifest';
    link.href = URL.createObjectURL(blob);
    document.head.appendChild(link);
  }

  // 3. Lightweight Inline Service Worker for Android Chrome Install Prompt
  if ('serviceWorker' in navigator) {
    const swCode = `self.addEventListener('fetch', e => {});`;
    const swBlob = new Blob([swCode], { type: 'application/javascript' });
    navigator.serviceWorker.register(URL.createObjectURL(swBlob)).catch(() => {});
  }
}
// Fallback pure-JS real PDF generator if backend base64 PDF hasn't synced yet
function buildInstantPdfBlob(title, lines) {
  const esc = s => String(s).replace(/\\/g, '\\\\').replace(/\(/g, '\\(').replace(/\)/g, '\\)');
  let contentStream = `BT /F1 13 Tf 40 750 Td (${esc(title)}) Tj /F1 10 Tf 0 -24 Td `;
  lines.forEach(line => {
    contentStream += `(${esc(line)}) Tj 0 -15 Td `;
  });
  contentStream += 'ET';

  const objects = [
    '1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj',
    '2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj',
    '3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj',
    `4 0 obj << /Length ${contentStream.length} >> stream\n${contentStream}\nendstream endobj`,
    '5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj'
  ];

  let pdf = '%PDF-1.4\n';
const offsets = new Array(1).fill(0);
  objects.forEach(obj => {
    offsets.push(pdf.length);
    pdf += obj + '\n';
  });
  const xrefPos = pdf.length;
  pdf += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
  offsets.slice(1).forEach(off => {
    pdf += String(off).padStart(10, '0') + ' 00000 n \n';
  });
  pdf += `trailer << /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xrefPos}\n%%EOF`;
  return new Blob([pdf], { type: 'application/pdf' });
}

function triggerBlobDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}
setupMobileAppPWA();

function App() {
  const [session, setSession] = useState(null);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [tab, setTab] = useState('deals');
  const [leads, setLeads] = useState([]);
  const [buyers, setBuyers] = useState([]);
  const [logs, setLogs] = useState([]);
  const [manualInput, setManualInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [deferredPrompt, setDeferredPrompt] = useState(null);
  const [isInstalled, setIsInstalled] = useState(false);

  useEffect(() => {
    if (window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone) {
      setIsInstalled(true);
    }
    const handleBeforeInstall = e => {
      e.preventDefault();
      setDeferredPrompt(e);
    };
    window.addEventListener('beforeinstallprompt', handleBeforeInstall);

    supabase.auth.getSession().then(({ data: { session } }) => {
      setSession(session);
      if (session) loadAllData();
    });
    const { data: { subscription } } = supabase.auth.onAuthStateChange((_e, session) => {
      setSession(session);
      if (session) loadAllData();
    });

    return () => {
      window.removeEventListener('beforeinstallprompt', handleBeforeInstall);
      subscription.unsubscribe();
    };
  }, []);

  async function installToHomeScreen() {
    if (deferredPrompt) {
      deferredPrompt.prompt();
      const { outcome } = await deferredPrompt.userChoice;
      if (outcome === 'accepted') setIsInstalled(true);
      setDeferredPrompt(null);
    } else {
      alert(
        'To install TX Wholesale OS as an app:\n\n' +
        '• iPhone (Safari): Tap the Share icon (square with arrow) at the bottom -> scroll down -> tap "Add to Home Screen".\n\n' +
        '• Android (Chrome): Tap the 3 dots (⋮) at top right -> tap "Add to Home Screen" or "Install App".'
      );
    }
  }

  async function loadAllData() {
    const { data: leadsData } = await supabase
      .from('leads')
      .select('*')
      .order('created_at', { ascending: false });

    const { data: buyersData } = await supabase
      .from('cash_buyers')
      .select('*')
      .order('reputation_score', { ascending: false })
      .order('created_at', { ascending: false });

    const { data: logsData } = await supabase
      .from('activity_logs')
      .select('*')
      .order('created_at', { ascending: false })
      .limit(50);

    if (leadsData) setLeads(leadsData);
    if (buyersData) setBuyers(buyersData);
    if (logsData) setLogs(logsData);
  }

  // Count outbound emails sent in the last 24h against the 25/day limit
  const sentLast24h = logs.filter(l => {
    const isOutbound = ['OUTBOUND_EMAIL', 'FOLLOWUP_EMAIL', 'FOLLOW_UP_SENT', 'BUYER_OUTREACH'].includes(l.event_type);
    if (!isOutbound || !l.created_at) return false;
    return (Date.now() - new Date(l.created_at).getTime()) < 24 * 60 * 60 * 1000;
  }).length;

  async function handleLogin(e) {
    e.preventDefault();
    const { error } = await supabase.auth.signInWithPassword({ email, password });
    if (error) alert(error.message);
  }

  async function addManualLead(e) {
    e.preventDefault();
    if (!manualInput.trim()) return;
    setLoading(true);
    await supabase.from('leads').insert({
      address: manualInput.trim(),
      city: 'Texas (Queued)',
      status: 'Pending AI Review',
      followup_stage: 0
    });
    setManualInput('');
    await loadAllData();
    setLoading(false);
    alert('Queued! Run your bot or wait for next auto-scan to extract CAD/owner details & generate PDFs.');
  }

  async function queueOwnerEmail(lead) {
    const targetEmail = prompt(
      'Enter Owner or Listing Reply Email for ' + lead.address + ':',
      lead.owner_email || ''
    );
    if (!targetEmail || !targetEmail.includes('@')) return;
    await supabase.from('leads').update({
      owner_email: targetEmail.trim(),
      status: 'Ready to Email'
    }).eq('id', lead.id);

    await supabase.from('activity_logs').insert({
      event_type: 'EMAIL_QUEUED',
      title: 'Queued Offer Email for ' + lead.address,
      details: 'Recipient: ' + targetEmail.trim()
    });
    await loadAllData();
    alert('Saved! Bot will email ' + targetEmail + ' within the 25/day safe limit and run Day 3/7/14 follow-ups.');
  }

  async function updateDealStage(lead, newStage) {
    await supabase.from('leads').update({ status: newStage }).eq('id', lead.id);
    await supabase.from('activity_logs').insert({
      event_type: newStage.toUpperCase(),
      title: lead.address + ' -> ' + newStage,
      details: 'Offer: $' + (lead.offer_price || 'TBD') + ' | Assignment Fee: $10,000'
    });
    await loadAllData();
  }

  // Download Real Seller Purchase Agreement PDF (from backend Base64 or instant client PDF)
  function downloadSellerContractPDF(lead) {
    const safeAddr = (lead.address || 'Property').replace(/[^a-zA-Z0-9]/g, '_').slice(0, 25);
    const filename = `Seller_Purchase_Agreement_${safeAddr}.pdf`;

    if (lead.seller_pdf_b64) {
      const byteChars = atob(lead.seller_pdf_b64);
      const byteNums = new Array(byteChars.length);
      for (let i = 0; i < byteChars.length; i++) byteNums[i] = byteChars.charCodeAt(i);
      const blob = new Blob([new Uint8Array(byteNums)], { type: 'application/pdf' });
      triggerBlobDownload(blob, filename);
      return;
    }

    const offerAmt = `$${Number(lead.offer_price || 100000).toLocaleString()}`;
    const todayStr = new Date().toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' });
    const lines = [
      `Date: ${todayStr}`,
      `1. SELLER: ${lead.owner_name || 'Property Owner'}`,
      `2. BUYER: ${BUYER_LEGAL_NAME} and/or Assigns`,
      `3. PROPERTY: ${lead.address}, ${lead.city}, Texas`,
      `4. CASH PURCHASE PRICE: ${offerAmt} USD payable at closing.`,
      `5. CONDITION: Sold strictly AS-IS. Buyer pays all standard title & escrow fees.`,
      `6. CLOSING: Within 14 days at a licensed Texas Title Company (10-day option period).`,
      `7. TX PROP. CODE SEC. 5.0205 DISCLOSURE: Buyer is acquiring an equitable interest`,
      `   in this contract and may assign this agreement to a cash investor prior to closing.`,
      ``,
      `Seller Signature: _________________________   Date: ______________`,
      `Buyer Signature:  /s/ ${BUYER_LEGAL_NAME}   Date: ${todayStr}`
    ];
    const blob = buildInstantPdfBlob('TEXAS RESIDENTIAL REAL ESTATE PURCHASE AGREEMENT', lines);
    triggerBlobDownload(blob, filename);
  }

  // Download Real Buyer Assignment Agreement PDF (with $10k fee & non-circumvention)
  function downloadBuyerContractPDF(lead) {
    const safeAddr = (lead.address || 'Property').replace(/[^a-zA-Z0-9]/g, '_').slice(0, 25);
    const filename = `Buyer_Assignment_Contract_${safeAddr}.pdf`;

    if (lead.buyer_pdf_b64) {
      const byteChars = atob(lead.buyer_pdf_b64);
      const byteNums = new Array(byteChars.length);
      for (let i = 0; i < byteChars.length; i++) byteNums[i] = byteChars.charCodeAt(i);
      const blob = new Blob([new Uint8Array(byteNums)], { type: 'application/pdf' });
      triggerBlobDownload(blob, filename);
      updateDealStage(lead, 'Contract Generated');
      return;
    }

    const offerPrice = Number(lead.offer_price || 100000);
    const fee = 10000;
    const totalBuyerPrice = offerPrice + fee;
    const todayStr = new Date().toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' });
    const lines = [
      `Date: ${todayStr}`,
      `1. ASSIGNOR: ${BUYER_LEGAL_NAME}`,
      `2. ASSIGNEE (END CASH BUYER): ____________________________________`,
      `3. PROPERTY: ${lead.address}, ${lead.city}, Texas`,
      `4. TOTAL WHOLESALE PRICE: $${totalBuyerPrice.toLocaleString()} ($${offerPrice.toLocaleString()} + $${fee.toLocaleString()} Assignment Fee)`,
      `5. EARNEST MONEY: $3,000 non-refundable earnest money deposited within 24 hours.`,
      `6. NON-CIRCUMVENTION: Assignee shall NOT contact Seller directly for 12 months.`,
      `   Breach incurs liquidated damages of $${fee.toLocaleString()} plus legal fees.`,
      ``,
      `Assignor Signature: /s/ ${BUYER_LEGAL_NAME}   Date: ${todayStr}`,
      `Assignee Signature: _________________________   Date: ______________`
    ];
    const blob = buildInstantPdfBlob('TEXAS ASSIGNMENT OF REAL ESTATE PURCHASE CONTRACT', lines);
    triggerBlobDownload(blob, filename);
    updateDealStage(lead, 'Contract Generated');
  }

  // Trust-Builder for Skeptical Homeowners
  function sendSellerTrustProof(lead) {
    const offerAmt = `$${Number(lead.offer_price || 100000).toLocaleString()}`;
    const trustText = [
      `Hi ${lead.owner_name || 'there'},`,
      '',
      `To answer your question transparently about how our closing works for ${lead.address}:`,
      `1. Direct Cash Acquisition: I am a Texas real estate investor/acquisition specialist (${BUYER_LEGAL_NAME}). I buy directly for cash or alongside my vetted Texas investment partners.`,
      `2. Zero Cost to You: You pay $0 in realtor commissions, $0 in repairs (we buy strictly AS-IS), and we cover standard title & escrow closing fees.`,
      `3. 100% Title Company Protection: You never sign over your deed until the licensed Texas Title Company wires your ${offerAmt} directly to your bank account at closing.`,
      '',
      `Reply "Yes" if you would like me to send the 1-page Texas Purchase Agreement for your review.`,
      '',
      `Best regards,`,
      `${BUYER_LEGAL_NAME}`,
      `Texas Cash Acquisitions`
    ].join('\n');

    navigator.clipboard.writeText(trustText);
    if (lead.owner_email && lead.owner_email.includes('@')) {
      const subj = encodeURIComponent(`How Our Texas Title Escrow Protects You - ${lead.address}`);
    navigator.clipboard.writeText(trustText);
    if (lead.owner_email && lead.owner_email.includes('@')) {
      const subj = encodeURIComponent(`How Our Texas Title Escrow Protects You - ${lead.address}`);
      window.open(`mailto:${lead.owner_email}?subject=${subj}&body=${encodeURIComponent(trustText)}`, '_blank');
    } else {
      alert('Seller Trust & Title Escrow Breakdown copied to clipboard!');
    }
  }

  async function rateBuyer(buyer) {
    const input = prompt(
      `Rate reputation for ${buyer.buyer_name} (1-10):`,
      buyer.reputation_score || 7
    );
    if (!input) return;
    const score = Math.min(10, Math.max(1, parseInt(input, 10) || 7));
    const tier =
      score >= 9
        ? 'Verified Institutional'
        : score >= 7
        ? 'Established Local Flipper'
        : 'Emerging Buyer';

    await supabase
      .from('cash_buyers')
      .update({ reputation_score: score, reputation_tier: tier })
      .eq('id', buyer.id);

    await supabase.from('activity_logs').insert({
      event_type: 'BUYER_RATED',
      title: `Updated ${buyer.buyer_name} Reputation to ${score}/10`,
      details: `Tier: ${tier}`
    });
    await loadAllData();
  }

  function pitchBuyer(buyer, specificDeal = null) {
    const topDeal = specificDeal || leads[0];
    if (!topDeal) {
      alert('No deals available yet to pitch.');
      return;
    }
    const buyerPrice = (Number(topDeal.offer_price) || 100000) + 10000;
    const pitchText = [
      `Hi ${buyer.buyer_name} Acquisitions Team,`,
      '',
      `We have an off-market Texas wholesale deal locked up matching your ${buyer.target_city} criteria:`,
      `• Property: ${topDeal.address} (${topDeal.city})`,
      `• Estimated ARV: $${topDeal.estimated_arv || 'TBD'}`,
      `• Wholesale Cash Price: $${buyerPrice.toLocaleString()}`,
      `• Terms: As-is cash purchase, fast 14-day close via Texas title company.`,
      '',
      'Reply "Send" directly to this email and we will send over the Assignment Contract and title info.',
      '',
      'Best regards,',
      `${BUYER_LEGAL_NAME} - Texas Cash Acquisitions`
    ].join('\n');

    navigator.clipboard.writeText(pitchText);
    if (buyer.buyer_email && buyer.buyer_email.includes('@')) {
      const subject = encodeURIComponent(`Off-Market Cash Deal: ${topDeal.address} ($${buyerPrice.toLocaleString()})`);
      const body = encodeURIComponent(pitchText);
      window.open(`mailto:${buyer.buyer_email}?subject=${subject}&body=${body}`, '_blank');
    } else {
      alert('Deal pitch copied to clipboard! (No public email on file for this buyer.)');
    }
  }

  function openGoogleMaps(lead) {
    const q = encodeURIComponent(lead.address + ', ' + lead.city);
    window.open(GMAPS_BASE + q, '_blank');
  }

  function emailTitleCompany(lead) {
    downloadBuyerContractPDF(lead);
    const titleEmail = prompt(
      'Enter Texas Title Company Escrow Officer Email (e.g., closing@alamotitle.com):',
      ''
    );
    if (titleEmail && titleEmail.includes('@')) {
      const subject = encodeURIComponent(`New Wholesale Assignment Contract: ${lead.address}`);
      const body = encodeURIComponent(
        `Hi Escrow Team,\n\nPlease open title and escrow for our Texas wholesale assignment on ${lead.address}, ${lead.city}.\n\nSeller Email: ${lead.owner_email || 'See attached PDF'}\nPurchase Price: $${lead.offer_price}\nAssignment Fee: $10,000\n\nBoth PDF contracts have been downloaded to my device and can be attached immediately. Please reply with wiring and earnest money instructions.\n\nBest regards,\n${BUYER_LEGAL_NAME}`
      );
      window.open(`mailto:${titleEmail.trim()}?subject=${subject}&body=${body}`, '_blank');
    }
  }

  function getFollowUpLabel(stage) {
    const s = Number(stage || 0);
    if (s === 0) return '⏳ Queued (Initial)';
    if (s === 1) return '📨 Touch 1 Sent (Day 3 Next)';
    if (s === 2) return '🛡️ Touch 2 Sent (Day 7 Next)';
    if (s === 3) return '📋 Touch 3 Sent (Day 14 Next)';
    return '✅ Full 4-Touch Sequence Done';
  }

  if (!session) {
    return (
      <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '100vh', padding: '16px', background: '#0f172a', color: '#fff' }}>
        <form onSubmit={handleLogin} style={{ background: '#1e293b', padding: '24px', borderRadius: '12px', width: '100%', maxWidth: '360px' }}>
          <h2 style={{ marginTop: 0 }}>TX AI Deal Portal</h2>
          <input
            type="email"
            placeholder="Email"
            value={email}
            onChange={e => setEmail(e.target.value)}
            required
            style={{ width: '100%', padding: '10px', marginBottom: '12px', borderRadius: '6px', border: 'none', boxSizing: 'border-box' }}
          />
          <input
            type="password"
            placeholder="Password"
            value={password}
            onChange={e => setPassword(e.target.value)}
            required
            style={{ width: '100%', padding: '10px', marginBottom: '16px', borderRadius: '6px', border: 'none', boxSizing: 'border-box' }}
          />
          <button type="submit" style={{ width: '100%', padding: '10px', background: '#10b981', color: '#fff', border: 'none', borderRadius: '6px', fontWeight: 'bold' }}>
            Log In
          </button>
        </form>
      </div>
    );
  }

  return (
    <div style={{ maxWidth: '900px', margin: '0 auto', padding: '16px', fontFamily: 'system-ui, -apple-system, sans-serif', color: '#f8fafc' }}>
      {/* Header + Home Screen App Installer */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px', flexWrap: 'wrap', gap: '8px' }}>
        <div>
          <h2 style={{ margin: 0, fontSize: '18px' }}>TX AI Wholesale OS</h2>
          <span style={{ fontSize: '11px', color: '#94a3b8' }}>
            Daily Outreach Cap: <strong style={{ color: sentLast24h >= 25 ? '#f87171' : '#34d399' }}>{sentLast24h}/25 emails</strong> sent (24h)
          </span>
        </div>
        <div style={{ display: 'flex', gap: '6px' }}>
          {!isInstalled && (
            <button onClick={installToHomeScreen} style={{ padding: '6px 10px', background: '#10b981', color: '#fff', border: 'none', borderRadius: '6px', fontSize: '12px', fontWeight: 'bold' }}>
              📲 Add to Home Screen
            </button>
          )}
          <button onClick={loadAllData} style={{ padding: '6px 10px', background: '#334155', color: '#fff', border: 'none', borderRadius: '6px', fontSize: '12px' }}>
            Refresh
          </button>
          <button onClick={() => supabase.auth.signOut()} style={{ padding: '6px 10px', background: '#ef4444', color: '#fff', border: 'none', borderRadius: '6px', fontSize: '12px' }}>
            Logout
          </button>
        </div>
      </div>

      {/* Navigation Tabs */}
      <div style={{ display: 'flex', gap: '6px', marginBottom: '16px' }}>
        <button
          onClick={() => setTab('deals')}
          style={{ flex: 1, padding: '10px 6px', background: tab === 'deals' ? '#10b981' : '#1e293b', color: '#fff', border: 'none', borderRadius: '8px', fontWeight: 'bold', fontSize: '13px' }}
        >
          Owners / Deals ({leads.length})
        </button>
        <button
          onClick={() => setTab('buyers')}
          style={{ flex: 1, padding: '10px 6px', background: tab === 'buyers' ? '#3b82f6' : '#1e293b', color: '#fff', border: 'none', borderRadius: '8px', fontWeight: 'bold', fontSize: '13px' }}
        >
          Buyers ({buyers.length})
        </button>
        <button
          onClick={() => setTab('activity')}
          style={{ flex: 1, padding: '10px 6px', background: tab === 'activity' ? '#f59e0b' : '#1e293b', color: '#fff', border: 'none', borderRadius: '8px', fontWeight: 'bold', fontSize: '13px' }}
        >
          Activity ({logs.length})
        </button>
      </div>

      {tab === 'deals' && (
        <div>
          <form onSubmit={addManualLead} style={{ display: 'flex', gap: '8px', marginBottom: '20px' }}>
            <input
              type="text"
              placeholder="Paste Texas address, CAD owner name, or FSBO URL..."
              value={manualInput}
              onChange={e => setManualInput(e.target.value)}
              style={{ flex: 1, padding: '12px', borderRadius: '8px', border: 'none', background: '#1e293b', color: '#fff' }}
            />
            <button type="submit" disabled={loading} style={{ padding: '12px 16px', background: '#3b82f6', color: '#fff', border: 'none', borderRadius: '8px', fontWeight: 'bold' }}>
              {loading ? '...' : 'Scan'}
            </button>
          </form>

          <div style={{ display: 'grid', gap: '16px' }}>
            {leads.map(lead => (
              <div key={lead.id} style={{ background: '#1e293b', borderRadius: '12px', overflow: 'hidden', borderLeft: '4px solid #10b981' }}>
                {lead.image_url && (
                  <div onClick={() => openGoogleMaps(lead)} style={{ position: 'relative', cursor: 'pointer' }}>
                    <img
                      src={lead.image_url}
                      alt={lead.address}
                      onError={e => { e.target.style.display = 'none'; }}
                      style={{ width: '100%', height: '165px', objectFit: 'cover', display: 'block' }}
                    />
                    <span style={{ position: 'absolute', bottom: '8px', right: '8px', background: 'rgba(15,23,42,0.85)', color: '#38bdf8', padding: '4px 10px', borderRadius: '6px', fontSize: '12px', fontWeight: 'bold' }}>
                      📍 Tap for Exact Google Maps Pin
                    </span>
                  </div>
                )}

                <div style={{ padding: '16px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                    <strong>{lead.address} ({lead.city})</strong>
                    <span style={{ background: '#065f46', padding: '3px 10px', borderRadius: '999px', fontSize: '12px' }}>
                      Score: {lead.deal_score || 8}/10 • {lead.status}
                    </span>
                  </div>

                  {/* Owner & Follow-Up Stage Info */}
                  <div style={{ margin: '8px 0', fontSize: '13px', display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '6px' }}>
                    {lead.owner_email ? (
                      <span style={{ color: '#34d399', fontWeight: 'bold' }}>✅ {lead.owner_name || 'Owner'}: {lead.owner_email}</span>
                    ) : (
                      <span style={{ color: '#fbbf24' }}>⚠️ No Email Yet — Tap "Set Email"</span>
                    )}
                    <span style={{ background: '#0f172a', color: '#38bdf8', padding: '2px 8px', borderRadius: '6px', fontSize: '11px' }}>
                      {getFollowUpLabel(lead.followup_stage)}
                    </span>
                  </div>

                  <p style={{ margin: '6px 0 10px', color: '#94a3b8', fontSize: '14px' }}>
                    ARV: <strong>${lead.estimated_arv || '—'}</strong> | Offer: <strong style={{ color: '#34d399' }}>${lead.offer_price || '—'}</strong> | Buyer Price: <strong style={{ color: '#60a5fa' }}>${(Number(lead.offer_price || 100000) + 10000).toLocaleString()}</strong>
                  </p>

                  {/* Pipeline Stage Buttons */}
                  <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap', marginBottom: '10px' }}>
                    {['Negotiating', 'Under Contract', 'Pitched to Buyers', 'Assigned / Closing'].map(stage => (
                      <button
                        key={stage}
                        onClick={() => updateDealStage(lead, stage)}
                        style={{ padding: '5px 9px', background: lead.status === stage ? '#f59e0b' : '#334155', color: '#fff', border: 'none', borderRadius: '6px', fontSize: '11px', fontWeight: 'bold' }}
                      >
                        {stage}
                      </button>
                    ))}
                  </div>

                  {lead.ai_email_draft && (
                    <pre style={{ whiteSpace: 'pre-wrap', background: '#0f172a', padding: '10px', borderRadius: '8px', fontSize: '13px', color: '#cbd5e1', marginBottom: '12px' }}>
                      {lead.ai_email_draft}
                    </pre>
                  )}

                  {/* Downloadable Contract PDFs Row */}
                  <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', marginBottom: '8px' }}>
                    <button
                      onClick={() => downloadSellerContractPDF(lead)}
                      style={{ flex: 1, minWidth: '160px', padding: '9px 12px', background: '#7c3aed', color: '#fff', border: 'none', borderRadius: '6px', fontSize: '12px', fontWeight: 'bold' }}
                    >
                      📄 Download Owner Purchase PDF
                    </button>
                    <button
                      onClick={() => downloadBuyerContractPDF(lead)}
                      style={{ flex: 1, minWidth: '160px', padding: '9px 12px', background: '#2563eb', color: '#fff', border: 'none', borderRadius: '6px', fontSize: '12px', fontWeight: 'bold' }}
                    >
                      📄 Download Buyer Assignment PDF
                    </button>
                  </div>

                  {/* Outreach & Trust Action Row */}
                  <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                    <button
                      onClick={() => queueOwnerEmail(lead)}
                      style={{ padding: '8px 12px', background: '#0284c7', color: '#fff', border: 'none', borderRadius: '6px', fontSize: '12px', fontWeight: 'bold' }}
                    >
                      Set Email & Auto-Send
                    </button>
                    <button
                      onClick={() => sendSellerTrustProof(lead)}
                      style={{ padding: '8px 12px', background: '#0d9488', color: '#fff', border: 'none', borderRadius: '6px', fontSize: '12px', fontWeight: 'bold' }}
                    >
                      🛡️ Send Seller Trust Proof
                    </button>
                    <button
                      onClick={() => emailTitleCompany(lead)}
                      style={{ padding: '8px 12px', background: '#059669', color: '#fff', border: 'none', borderRadius: '6px', fontSize: '12px', fontWeight: 'bold' }}
                    >
                      Email Title Co.
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === 'buyers' && (
        <div style={{ display: 'grid', gap: '12px' }}>
          {buyers.map(b => {
            const score = b.reputation_score || 7;
            const badgeBg = score >= 9 ? '#065f46' : score >= 7 ? '#1e40af' : '#78350f';
            return (
              <div key={b.id} style={{ background: '#1e293b', padding: '16px', borderRadius: '10px', borderLeft: '4px solid #3b82f6' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                  <strong style={{ fontSize: '15px' }}>{b.buyer_name}</strong>
                  <span style={{ background: badgeBg, color: '#fff', padding: '3px 10px', borderRadius: '999px', fontSize: '11px', fontWeight: 'bold' }}>
                    ⭐ {score}/10 • {b.reputation_tier || 'Established Local Flipper'}
                  </span>
                </div>

                <p style={{ margin: '8px 0 4px', color: '#94a3b8', fontSize: '13px' }}>
                  Market: <strong style={{ color: '#e2e8f0' }}>{b.target_city}</strong> | Max Budget: <strong style={{ color: '#60a5fa' }}>${b.max_budget}</strong> | Close: <strong style={{ color: '#34d399' }}>⚡ {b.closing_speed || '10-14 Days'}</strong>
                </p>

                {b.buyer_details && (
                  <p style={{ margin: '4px 0', color: '#cbd5e1', fontSize: '13px' }}>{b.buyer_details}</p>
                )}

                <div style={{ margin: '6px 0 12px', fontSize: '12px', color: b.buyer_email ? '#38bdf8' : '#64748b' }}>
                  {b.buyer_email ? `📧 Acquisitions Email: ${b.buyer_email}` : '📧 No public acquisitions email listed'}
                </div>

                <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                  <button
                    onClick={() => pitchBuyer(b)}
                    style={{ padding: '7px 12px', background: '#2563eb', color: '#fff', border: 'none', borderRadius: '6px', fontSize: '12px', fontWeight: 'bold' }}
                  >
                    Pitch Latest Deal
                  </button>
                  <button
                    onClick={() => rateBuyer(b)}
                    style={{ padding: '7px 12px', background: '#334155', color: '#fff', border: 'none', borderRadius: '6px', fontSize: '12px', fontWeight: 'bold' }}
                  >
                    Update Reputation
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {tab === 'activity' && (
        <div style={{ display: 'grid', gap: '10px' }}>
          {logs.length === 0 ? (
            <p style={{ color: '#94a3b8' }}>No activity logs yet. Run the bot or queue an email to see live updates here!</p>
          ) : (
            logs.map(item => (
              <div key={item.id} style={{ background: '#1e293b', padding: '14px', borderRadius: '10px', borderLeft: '4px solid #f59e0b' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px', color: '#fbbf24', marginBottom: '4px' }}>
                  <strong>{item.event_type}</strong>
                  <span>{new Date(item.created_at).toLocaleString()}</span>
                </div>
                <strong style={{ display: 'block', marginBottom: '4px' }}>{item.title}</strong>
                <span style={{ color: '#94a3b8', fontSize: '13px' }}>{item.details}</span>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}

ReactDOM.createRoot(document.getElementById('root')).render(<App />);

                  
      
