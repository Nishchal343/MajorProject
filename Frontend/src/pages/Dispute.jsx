import React, { useState } from 'react';
import { ShieldAlert, Send, Clock, FileText } from 'lucide-react';

const Dispute = () => {
  const [docId, setDocId] = useState('');
  const [reason, setReason] = useState('');

  const handleDisputeSubmit = (e) => {
    e.preventDefault();
    alert(`Dispute filed for Document ID: ${docId}`);
    setDocId('');
    setReason('');
  };

  const timelineEvents = [
    { date: 'Oct 24, 2023', title: 'Dispute Filed', desc: 'Case #1021 opened by John Doe.', status: 'completed' },
    { date: 'Oct 25, 2023', title: 'AI Analysis Complete', desc: 'High conflict risk detected. Flagged for review.', status: 'completed' },
    { date: 'Oct 26, 2023', title: 'Pending Judge Review', desc: 'Awaiting manual verification by assigned judge.', status: 'current' },
    { date: 'TBD', title: 'Final Verdict', desc: 'Decision will be recorded on the blockchain.', status: 'upcoming' },
  ];

  return (
    <div className="p-8 max-w-7xl mx-auto">
      <header className="mb-8">
        <h1 className="text-3xl font-bold text-slate-900 tracking-tight">File a Dispute</h1>
        <p className="text-slate-500 mt-1">Initiate a formal legal claim against a potentially fraudulent land document.</p>
      </header>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        <div className="bg-white p-8 rounded-2xl border border-slate-200 shadow-sm">
          <div className="flex items-center gap-3 mb-6 pb-4 border-b border-slate-100">
            <div className="w-10 h-10 rounded-full bg-rose-50 flex items-center justify-center">
              <ShieldAlert className="w-5 h-5 text-rose-600" />
            </div>
            <h2 className="text-xl font-bold text-slate-900">Dispute Details</h2>
          </div>

          <form onSubmit={handleDisputeSubmit}>
            <div className="space-y-5">
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Document ID</label>
                <input 
                  type="text" 
                  value={docId}
                  onChange={(e) => setDocId(e.target.value)}
                  className="w-full px-4 py-2 border border-slate-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none transition-all"
                  placeholder="e.g., DOC-88392"
                  required
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Reason for Dispute</label>
                <textarea 
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  rows="4"
                  className="w-full px-4 py-2 border border-slate-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none transition-all resize-none"
                  placeholder="Explain the conflict (e.g., area mismatch, false ownership claim...)"
                  required
                ></textarea>
              </div>

              <button
                type="submit"
                className="w-full bg-indigo-600 hover:bg-indigo-700 text-white font-medium py-3 px-4 rounded-xl transition-colors flex items-center justify-center"
              >
                <Send className="w-4 h-4 mr-2" />
                Submit Dispute Claim
              </button>
            </div>
          </form>
        </div>

        <div className="bg-slate-50 p-8 rounded-2xl border border-slate-200 shadow-sm">
          <h2 className="text-xl font-bold text-slate-900 mb-6">Case Timeline Example</h2>
          <div className="relative pl-8 space-y-8 before:absolute before:inset-0 before:ml-[1.1rem] before:-translate-x-px md:before:mx-auto md:before:translate-x-0 before:h-full before:w-0.5 before:bg-gradient-to-b before:from-transparent before:via-slate-300 before:to-transparent">
            {timelineEvents.map((event, idx) => (
              <div key={idx} className="relative flex items-start gap-6 group">
                <div className={`absolute left-0 -ml-8 flex items-center justify-center w-6 h-6 rounded-full border-2 bg-white ring-4 ring-slate-50 ${
                  event.status === 'completed' ? 'border-indigo-600' :
                  event.status === 'current' ? 'border-amber-500' : 'border-slate-300'
                }`}>
                  {event.status === 'completed' && <div className="w-2 h-2 rounded-full bg-indigo-600"></div>}
                  {event.status === 'current' && <div className="w-2 h-2 rounded-full bg-amber-500 animate-pulse"></div>}
                </div>
                <div className="flex-1 -mt-1">
                  <div className="flex items-center justify-between mb-1">
                    <h3 className={`font-bold ${event.status === 'upcoming' ? 'text-slate-400' : 'text-slate-900'}`}>{event.title}</h3>
                    <time className="text-xs font-medium text-slate-500">{event.date}</time>
                  </div>
                  <p className={`text-sm ${event.status === 'upcoming' ? 'text-slate-400' : 'text-slate-600'}`}>{event.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};

export default Dispute;
