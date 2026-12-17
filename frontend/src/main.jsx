import React, { useState, useEffect } from 'react';
import ReactDOM from 'react-dom/client';
import { createClient } from '@supabase/supabase-js';

const SUPABASE_URL = atob('aHR0cHM6Ly91a3d3YnFtdG15ZnJzdHh2em5sby5zdXBhYmFzZS5jbw==');
const SUPABASE_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InVrd3dicW10bXlmcnN0eHZ6bmxvIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTczOTU3NTUsImV4cCI6MjExMjk3MTc1NX0.9C96extpA59i5jXAql8vRcHTUHVU8u38N1VYhS7Bszw';
const GMAPS_BASE = atob('aHR0cHM6Ly93d3cuZ29vZ2xlLmNvbS9tYXBzL3NlYXJjaC8/YXBpPTEmcXVlcnk9');

const supabase = createClient(SUPABASE_URL, SUPABASE_KEY);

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

  useEffect(() => {
    supabase.auth.getSession().then(({ data: { session } }) => {
      setSession(session);
      if (session) loadAllData();
    });
    const { data: { subscription } } = supabase.auth.onAuthStateChange((_e, session) => {
      setSession(session);
      if (session) loadAllData();
    });
    return () => subscription.unsubscribe();
  }, []);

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
      .limit(30);

    if (leadsData) setLeads(leadsData);
    if (buyersData) setBuyers(buyersData);
    if (logsData) setLogs(logsData);
  }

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
      status: 'Pending AI Review'
    });
    setManualInput('');
    await loadAllData();
    setLoading(false);
    alert('Queued! Run "Run Texas AI Deal Bot" in Actions or wait for next auto-scan.');
  }

  async function queueOwnerEmail(lead) {
    const targetEmail = prompt(
      'Enter Owner or Craigslist/Listing Reply Email for ' + lead.address + ':',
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
    alert('Saved! Bot will automatically email ' + targetEmail + ' and log it in Activity.');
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
function pitchBuyer(buyer) {
    const topDeal = leads[0];
    if (!topDeal) {
      alert('No deals available yet to pitch.');
      return;
    }
    const buyerPrice = (Number(topDeal.offer_price) || 100000) + 10000;
    const pitchText = [
      `Hi ${buyer.buyer_name} Acquisitions Team,`,
      '',
      `We have an off-market Texas wholesale deal matching your ${buyer.target_city} criteria:`,
      `• Property: ${topDeal.address} (${topDeal.city})`,
      `• Estimated ARV: $${topDeal.estimated_arv || 'TBD'}`,
      `• Wholesale Cash Price: $${buyerPrice}`,
      `• Terms: As-is cash purchase, fast close via Texas title company.`,
      '',
      'Please reply directly to this email if you would like the full walkthrough details and contract.',
      '',
      'Best regards,',
      'Frank - Texas Cash Acquisitions'
    ].join('\n');

    navigator.clipboard.writeText(pitchText);
    if (buyer.buyer_email && buyer.buyer_email.includes('@')) {
      const subject = encodeURIComponent(`Off-Market Cash Deal: ${topDeal.address}`);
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

  function generateContract(lead) {
    const buyerPrice = (Number(lead.offer_price) || 100000) + 10000;
    const mapsLink = GMAPS_BASE + encodeURIComponent(lead.address + ', ' + lead.city);
    const contractText = [
      'TEXAS REAL ESTATE WHOLESALE ASSIGNMENT CONTRACT',
      '--------------------------------------------------',
      'Property Address: ' + lead.address + ', ' + lead.city,
      'Google Maps Pin: ' + mapsLink,
      'Seller Name: ' + (lead.owner_name || 'Property Owner'),
      'Assignor (Wholesaler): Frank',
      'Original Purchase Price: $' + (lead.offer_price || 'TBD'),
      'Assignment Fee: $10,000.00',
      'Total Cash Buyer Price: $' + buyerPrice,
      'Closing Agent: Texas Investor-Friendly Title Company (Alamo / Texas National Title)',
      'Terms: Sold AS-IS, 14-day cash close, $1,000 non-refundable earnest money deposit.',
      '--------------------------------------------------'
    ].join('\n');
    navigator.clipboard.writeText(contractText);
    updateDealStage(lead, 'Contract Generated');
    alert('Contract + Google Maps Pin copied! Stage updated to Contract Generated.');
  }

  if (!session) {
    return (
      <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '100vh', padding: '16px' }}>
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
    <div style={{ maxWidth: '900px', margin: '0 auto', padding: '16px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
        <h2 style={{ margin: 0, fontSize: '18px' }}>TX AI Wholesale OS</h2>
        <div style={{ display: 'flex', gap: '8px' }}>
          <button onClick={loadAllData} style={{ padding: '6px 12px', background: '#334155', color: '#fff', border: 'none', borderRadius: '6px' }}>
            Refresh
          </button>
          <button onClick={() => supabase.auth.signOut()} style={{ padding: '6px 12px', background: '#ef4444', color: '#fff', border: 'none', borderRadius: '6px' }}>
            Logout
          </button>
        </div>
      </div>

      <div style={{ display: 'flex', gap: '6px', marginBottom: '16px' }}>
        <button
          onClick={() => setTab('deals')}
          style={{ flex: 1, padding: '10px 6px', background: tab === 'deals' ? '#10b981' : '#1e293b', color: '#fff', border: 'none', borderRadius: '8px', fontWeight: 'bold', fontSize: '13px' }}
        >
          Deals ({leads.length})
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
              placeholder="Paste Zillow/Craigslist URL or Texas address..."
              value={manualInput}
              onChange={e => setManualInput(e.target.value)}
              style={{ flex: 1, padding: '12px', borderRadius: '8px', border: 'none' }}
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
                      Score: {lead.deal_score || 7}/10 • {lead.status}
                    </span>
                  </div>

                  <div style={{ margin: '8px 0', fontSize: '13px' }}>
                    {lead.owner_email ? (
                      <span style={{ color: '#34d399', fontWeight: 'bold' }}>✅ Owner Email Caught: {lead.owner_email}</span>
                    ) : (
                      <span style={{ color: '#fbbf24' }}>⚠️ No Email Yet — Tap "Set Email" to add</span>
                    )}
                  </div>

                  <p style={{ margin: '6px 0 10px', color: '#94a3b8', fontSize: '14px' }}>
                    ARV: <strong>${lead.estimated_arv || '—'}</strong> | Offer: <strong style={{ color: '#34d399' }}>${lead.offer_price || '—'}</strong>
                  </p>

                  <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap', marginBottom: '10px' }}>
                    {['Negotiating', 'Under Contract', 'Buyer Locked'].map(stage => (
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
                    <pre style={{ whiteSpace: 'pre-wrap', background: '#0f172a', padding: '10px', borderRadius: '8px', fontSize: '13px', color: '#cbd5e1', marginBottom: '10px' }}>
                      {lead.ai_email_draft}
                    </pre>
                  )}

                  <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                    <button
                      onClick={() => queueOwnerEmail(lead)}
                                   style={{ padding: '8px 12px', background: '#0284c7', color: '#fff', border: 'none', borderRadius: '6px', fontSize: '13px', fontWeight: 'bold' }}
                    >
                      Set Email & Auto-Send
                    </button>
                    <button
                      onClick={() => openGoogleMaps(lead)}
                      style={{ padding: '8px 12px', background: '#475569', color: '#fff', border: 'none', borderRadius: '6px', fontSize: '13px', fontWeight: 'bold' }}
                    >
                      Google Maps
                    </button>
                    <button
                      onClick={() => generateContract(lead)}
                      style={{ padding: '8px 12px', background: '#8b5cf6', color: '#fff', border: 'none', borderRadius: '6px', fontSize: '13px', fontWeight: 'bold' }}
                    >
                      1-Click Contract ($10k)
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
           

                        
