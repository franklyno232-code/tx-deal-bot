import React, { useState, useEffect } from 'react';
import ReactDOM from 'react-dom/client';
import { createClient } from '@supabase/supabase-js';

const SUPABASE_URL = atob('aHR0cHM6Ly91a3d3YnFtdG15ZnJzdHh2em5sby5zdXBhYmFzZS5jbw==');
const SUPABASE_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InVrd3dicW10bXlmcnN0eHZ6bmxvIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTczOTU3NTUsImV4cCI6MjExMjk3MTc1NX0.9C96extpA59i5jXAql8vRcHTUHVU8u38N1VYhS7Bszw';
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
    const { data: leadsData } = await supabase.from('leads').select('*').order('created_at', { ascending: false });
    const { data: buyersData } = await supabase.from('cash_buyers').select('*').order('created_at', { ascending: false });
    const { data: logsData } = await supabase.from('activity_logs').select('*').order('created_at', { ascending: false }).limit(30);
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
      address: manualInput,
      city: 'Texas (Queued)',
      status: 'Pending AI Review'
    });
    setManualInput('');
    await loadAllData();
    setLoading(false);
    alert('Queued! Run "Run Texas AI Deal Bot" in Actions or wait for next auto-scan.');
  }

  async function queueOwnerEmail(lead) {
    const targetEmail = prompt('Enter Owner or Craigslist/Listing Reply Email for ' + lead.address + ':', lead.owner_email || '');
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

  function generateContract(lead) {
    const buyerPrice = (Number(lead.offer_price) || 100000) + 10000;
    const contractText = [
      'TEXAS REAL ESTATE WHOLESALE ASSIGNMENT CONTRACT',
      '--------------------------------------------------',
      'Property Address: ' + lead.address + ', ' + lead.city,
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
    alert('Texas Assignment Contract copied to clipboard!');
  }

  if (!session) {
    return (
      <div style={{ display:'flex', justifyContent:'center', alignItems:'center', height:'100vh', padding:'16px' }}>
        <form onSubmit={handleLogin} style={{ background:'#1e293b', padding:'24px', borderRadius:'12px', width:'100%', maxWidth:'360px' }}>
          <h2 style={{ marginTop:0 }}>TX AI Deal Portal</h2>
          <input type="email" placeholder="Email" value={email} onChange={e=>setEmail(e.target.value)} required
            style={{ width:'100%', padding:'10px', marginBottom:'12px', borderRadius:'6px', border:'none', boxSizing:'border-box' }} />
          <input type="password" placeholder="Password" value={password} onChange={e=>setPassword(e.target.value)} required
            style={{ width:'100%', padding:'10px', marginBottom:'16px', borderRadius:'6px', border:'none', boxSizing:'border-box' }} />
          <button type="submit" style={{ width:'100%', padding:'10px', background:'#10b981', color:'#fff', border:'none', borderRadius:'6px', fontWeight:'bold' }}>
            Log In
          </button>
        </form>
      </div>
    );
  }

  return (
    <div style={{ maxWidth:'900px', margin:'0 auto', padding:'16px' }}>
      <div style={{ display:'flex', justifyContent:'space-between', alignItems:'center', marginBottom:'16px' }}>
        <h2 style={{ margin:0, fontSize:'18px' }}>TX AI Wholesale OS</h2>
        <div style={{ display:'flex', gap:'8px' }}>
          <button onClick={loadAllData} style={{ padding:'6px 12px', background:'#334155', color:'#fff', border:'none', borderRadius:'6px' }}>Refresh</button>
          <button onClick={() => supabase.auth.signOut()} style={{ padding:'6px 12px', background:'#ef4444', color:'#fff', border:'none', borderRadius:'6px' }}>Logout</button>
        </div>
      </div>

      <div style={{ display:'flex', gap:'6px', marginBottom:'16px' }}>
        <button onClick={() => setTab('deals')} style={{ flex:1, padding:'10px 6px', background: tab==='deals' ? '#10b981' : '#1e293b', color:'#fff', border:'none', borderRadius:'8px', fontWeight:'bold', fontSize:'13px' }}>
          Deals ({leads.length})
        </button>
        <button onClick={() => setTab('buyers')} style={{ flex:1, padding:'10px 6px', background: tab==='buyers' ? '#3b82f6' : '#1e293b', color:'#fff', border:'none', borderRadius:'8px', fontWeight:'bold', fontSize:'13px' }}>
          Buyers ({buyers.length})
        </button>
        <button onClick={() => setTab('activity')} style={{ flex:1, padding:'10px 6px', background: tab==='activity' ? '#f59e0b' : '#1e293b', color:'#fff', border:'none', borderRadius:'8px', fontWeight:'bold', fontSize:'13px' }}>
          Activity ({logs.length})
        </button>
      </div>

      {tab === 'deals' && (
        <div>
          <form onSubmit={addManualLead} style={{ display:'flex', gap:'8px', marginBottom:'20px' }}>
            <input type="text" placeholder="Paste Zillow/Craigslist URL or Texas address..." value={manualInput} onChange={e=>setManualInput(e.target.value)}
              style={{ flex:1, padding:'12px', borderRadius:'8px', border:'none' }} />
            <button type="submit" disabled={loading} style={{ padding:'12px 16px', background:'#3b82f6', color:'#fff', border:'none', borderRadius:'8px', fontWeight:'bold' }}>
              {loading ? '...' : 'Scan'}
            </button>
          </form>

          <div style={{ display:'grid', gap:'16px' }}>
            {leads.map(lead => (
              <div key={lead.id} style={{ background:'#1e293b', borderRadius:'12px', overflow:'hidden', borderLeft:'4px solid #10b981' }}>
                {lead.image_url && (
                  <img src={lead.image_url} alt={lead.address} onError={(e) => { e.target.style.display = 'none'; }}
                    style={{ width:'100%', height:'165px', objectFit:'cover' }} />
                )}
                <div style={{ padding:'16px' }}>
                  <div style={{ display:'flex', justifyContent:'space-between', alignItems:'center', gap:'8px' }}>
                    <strong>{lead.address} ({lead.city})</strong>
                    <span style={{ background:'#065f46', padding:'3px 10px', borderRadius:'999px', fontSize:'12px' }}>
                      Score: {lead.deal_score || 7}/10 • {lead.status}
                    </span>
                  </div>
                  <p style={{ margin:'8px 0', color:'#94a3b8', fontSize:'14px' }}>
                    {lead.owner_name || 'Pending'} {lead.owner_email ? '(' + lead.owner_email + ')' : ''} | ARV: <strong>${lead.estimated_arv || '—'}</strong> | Offer: <strong style={{color:'#34d399'}}>${lead.offer_price || '—'}</strong>
                  </p>
                  {lead.ai_email_draft && (
                    <pre style={{ whiteSpace:'pre-wrap', background:'#0f172a', padding:'10px', borderRadius:'8px', fontSize:'13px', color:'#cbd5e1', marginBottom:'10px' }}>
                      {lead.ai_email_draft}
                    </pre>
                  )}
                  <div style={{ display:'flex', gap:'8px', flexWrap:'wrap' }}>
                    <button onClick={() => queueOwnerEmail(lead)}
                      style={{ padding:'8px 12px', background:'#0284c7', color:'#fff', border:'none', borderRadius:'6px', fontSize:'13px', fontWeight:'bold' }}>
                      Set Email & Auto-Send
                    </button>
                    {lead.ai_email_draft && (
                      <button onClick={() => { navigator.clipboard.writeText(lead.ai_email_draft); alert('Email copied!'); }}
                        style={{ padding:'8px 12px', background:'#10b981', color:'#fff', border:'none', borderRadius:'6px', fontSize:'13px', fontWeight:'bold' }}>
                        Copy Pitch
                      </button>
                    )}
                    <button onClick={() => generateContract(lead)}
                      style={{ padding:'8px 12px', background:'#8b5cf6', color:'#fff', border:'none', borderRadius:'6px', fontSize:'13px', fontWeight:'bold' }}>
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
        <div style={{ display:'grid', gap:'12px' }}>
          {buyers.map(b => (
            <div key={b.id} style={{ background:'#1e293b', padding:'16px', borderRadius:'10px', borderLeft:'4px solid #3b82f6' }}>
              <strong>{b.buyer_name}</strong>
              <p style={{ margin:'6px 0 0', color:'#94a3b8', fontSize:'14px' }}>
                Market: {b.target_city} | Max Budget: <strong style={{color:'#60a5fa'}}>${b.max_budget}</strong>
              </p>
            </div>
          ))}
        </div>
      )}

      {tab === 'activity' && (
        <div style={{ display:'grid', gap:'10px' }}>
          {logs.length === 0 ? (
            <p style={{ color:'#94a3b8' }}>No activity logs yet. Run the bot or queue an email to see live updates here!</p>
          ) : logs.map(item => (
            <div key={item.id} style={{ background:'#1e293b', padding:'14px', borderRadius:'10px', borderLeft:'4px solid #f59e0b' }}>
              <div style={{ display:'flex', justifyContent:'space-between', fontSize:'12px', color:'#fbbf24', marginBottom:'4px' }}>
                <strong>{item.event_type}</strong>
                <span>{new Date(item.created_at).toLocaleString()}</span>
              </div>
              <strong style={{ display:'block', marginBottom:'4px' }}>{item.title}</strong>
              <span style={{ color:'#94a3b8', fontSize:'13px' }}>{item.details}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

ReactDOM.createRoot(document.getElementById('root')).render(<App />);
