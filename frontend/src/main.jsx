import React, { useState, useEffect } from 'react';
import ReactDOM from 'react-dom/client';
import { createClient } from '@supabase/supabase-js';

const supabase = createClient(
  'https://ukwwbqmtmyfrstxvznlo.supabase.co',
  'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InVrd3dicW10bXlmcnN0eHZ6bmxvIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTczOTU3NTUsImV4cCI6MjExMjk3MTc1NX0.9C96extpA59i5jXAql8vRcHTUHVU8u38N1VYhS7Bszw'
);

function App() {
  const [session, setSession] = useState(null);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [leads, setLeads] = useState([]);
  const [manualInput, setManualInput] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    supabase.auth.getSession().then(({ data: { session } }) => {
      setSession(session);
      if (session) fetchLeads();
    });
    const { data: { subscription } } = supabase.auth.onAuthStateChange((_e, session) => {
      setSession(session);
      if (session) fetchLeads();
    });
    return () => subscription.unsubscribe();
  }, []);

  async function handleLogin(e) {
    e.preventDefault();
    const { error } = await supabase.auth.signInWithPassword({ email, password });
    if (error) alert(error.message);
  }

  async function fetchLeads() {
    const { data } = await supabase.from('leads').select('*').order('created_at', { ascending: false });
    if (data) setLeads(data);
  }

  async function addManualLead(e) {
    e.preventDefault();
    if (!manualInput.trim()) return;
    setLoading(true);
    await supabase.from('leads').insert({
      address: manualInput,
      city: 'Manual Entry, TX',
      status: 'Pending AI Review'
    });
    setManualInput('');
    await fetchLeads();
    setLoading(false);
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
          <button type="submit" style={{ width:'100%', padding:'10px', background:'#10b981', color:'#fff', border:'none', borderRadius:'6px', fontWeight:'bold', cursor:'pointer' }}>
            Log In
          </button>
        </form>
      </div>
    );
  }

  return (
    <div style={{ maxWidth:'900px', margin:'0 auto', padding:'20px' }}>
      <div style={{ display:'flex', justifyContent:'space-between', alignItems:'center', marginBottom:'20px' }}>
        <h2 style={{ margin:0 }}>Texas AI Wholesale Deals ({leads.length})</h2>
        <button onClick={() => supabase.auth.signOut()} style={{ padding:'8px 14px', background:'#ef4444', color:'#fff', border:'none', borderRadius:'6px' }}>
          Logout
        </button>
      </div>

      <form onSubmit={addManualLead} style={{ display:'flex', gap:'8px', marginBottom:'24px' }}>
        <input type="text" placeholder="Paste Zillow URL or Texas address to queue..." value={manualInput} onChange={e=>setManualInput(e.target.value)}
          style={{ flex:1, padding:'12px', borderRadius:'8px', border:'none' }} />
        <button type="submit" disabled={loading} style={{ padding:'12px 18px', background:'#3b82f6', color:'#fff', border:'none', borderRadius:'8px', fontWeight:'bold' }}>
          {loading ? 'Adding...' : 'Test Link'}
        </button>
      </form>

      <div style={{ display:'grid', gap:'14px' }}>
        {leads.map(lead => (
          <div key={lead.id} style={{ background:'#1e293b', padding:'16px', borderRadius:'10px', borderLeft:'4px solid #10b981' }}>
            <div style={{ display:'flex', justifyContent:'space-between' }}>
              <strong>{lead.address} ({lead.city})</strong>
              <span style={{ background:'#065f46', padding:'2px 8px', borderRadius:'999px', fontSize:'12px' }}>{lead.status}</span>
            </div>
            <p style={{ margin:'8px 0', color:'#94a3b8', fontSize:'14px' }}>
              Owner: {lead.owner_name || 'Pending'} | ARV: <strong>${lead.estimated_arv || '—'}</strong> | Offer: <strong style={{color:'#34d399'}}>${lead.offer_price || '—'}</strong>
            </p>
            {lead.ai_email_draft && (
              <pre style={{ whiteSpace:'pre-wrap', background:'#0f172a', padding:'10px', borderRadius:'6px', fontSize:'13px', color:'#cbd5e1' }}>
                {lead.ai_email_draft}
              </pre>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

ReactDOM.createRoot(document.getElementById('root')).render(<App />);
