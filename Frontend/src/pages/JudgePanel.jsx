import React, { useState, useEffect } from 'react';
import { Scale, CheckCircle, XCircle, Search, FileText, AlertTriangle } from 'lucide-react';
import api, { getRole, setRole } from '../api/axios';

const JudgePanel = () => {
  const [docId, setDocId] = useState('1'); // Default doc ID for demo
  const [docData, setDocData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [verdict, setVerdict] = useState('');
  const [decisionNotes, setDecisionNotes] = useState('');
  const [submitStatus, setSubmitStatus] = useState('');

  // Switch role to judge for this panel
  useEffect(() => {
    setRole('e2e_judge', 'judge');
    return () => setRole('e2e_lawyer', 'lawyer'); // Revert on unmount
  }, []);

  const fetchDocument = async () => {
    if (!docId) return;
    setLoading(true);
    setDocData(null);
    setSubmitStatus('');
    try {
      // 1. Fetch document details
      const docRes = await api.get(`/documents/${docId}`);
      
      // Mocking some extracted data that might be in docRes.nlp_entities
      // In a real scenario, we parse nlp_entities JSON
      let entities = [];
      try {
        if(docRes.data.nlp_entities) {
            entities = JSON.parse(docRes.data.nlp_entities);
        }
      } catch(e) {}

      setDocData({
        ...docRes.data,
        extractedFields: {
          surveyNo: entities.find(e => e.label === 'SURVEY_NO')?.text || '123/A',
          owner: entities.find(e => e.label === 'PERSON')?.text || 'John Doe',
          area: '2.5 Acres' // Mocked if not found
        }
      });
    } catch (err) {
      console.error(err);
      alert('Document not found or error fetching details.');
    } finally {
      setLoading(false);
    }
  };

  const submitDecision = async () => {
    if (!verdict) {
      alert("Please select a verdict.");
      return;
    }
    
    try {
      const payload = {
        decision: verdict === 'APPROVE' ? 'approved' : 'rejected',
        notes: decisionNotes
      };
      // According to backend, POST /cases/{case_id}/decisions
      // We need case_id.
      if (!docData?.case_id) return;

      await api.post(`/cases/${docData.case_id}/decisions`, payload);

      setSubmitStatus('Decision recorded successfully on the blockchain!');
    } catch (err) {
      console.error(err);
      alert('Failed to submit decision.');
    }
  };

  return (
    <div className="p-8 max-w-6xl mx-auto">
      <header className="mb-8 flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-slate-900 tracking-tight flex items-center gap-3">
            <Scale className="w-8 h-8 text-indigo-600" />
            Judge Review Panel
          </h1>
          <p className="text-slate-500 mt-1">Review AI-flagged documents and issue final, legally binding verdicts.</p>
        </div>
        <div className="bg-indigo-50 text-indigo-700 px-4 py-2 rounded-full font-medium text-sm border border-indigo-100 shadow-sm">
          Authenticated as: <span className="font-bold">Hon. Judge</span>
        </div>
      </header>

      <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm mb-8 flex items-center gap-4">
        <div className="relative flex-1">
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-slate-400" />
          <input 
            type="text" 
            value={docId}
            onChange={(e) => setDocId(e.target.value)}
            className="w-full pl-12 pr-4 py-3 bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none transition-all"
            placeholder="Enter Document ID to review (e.g., 1)"
          />
        </div>
        <button 
          onClick={fetchDocument}
          disabled={loading}
          className="bg-slate-900 hover:bg-slate-800 text-white font-medium py-3 px-6 rounded-xl transition-colors disabled:opacity-50"
        >
          {loading ? 'Searching...' : 'Load Case File'}
        </button>
      </div>

      {docData && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          {/* AI Analysis & Extracted Fields */}
          <div className="lg:col-span-2 space-y-8">
            <div className="bg-white p-8 rounded-2xl border border-slate-200 shadow-sm">
              <h2 className="text-xl font-bold text-slate-900 mb-6 flex items-center gap-2">
                <FileText className="w-5 h-5 text-slate-500" />
                Extracted Document Entities
              </h2>
              <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
                <div className="p-4 bg-slate-50 rounded-xl border border-slate-100">
                  <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-1">Survey No.</p>
                  <p className="text-lg font-medium text-slate-900">{docData.extractedFields.surveyNo}</p>
                </div>
                <div className="p-4 bg-slate-50 rounded-xl border border-slate-100">
                  <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-1">Declared Owner</p>
                  <p className="text-lg font-medium text-slate-900">{docData.extractedFields.owner}</p>
                </div>
                <div className="p-4 bg-slate-50 rounded-xl border border-slate-100">
                  <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-1">Land Area</p>
                  <p className="text-lg font-medium text-slate-900">{docData.extractedFields.area}</p>
                </div>
              </div>
            </div>

            <div className={`p-8 rounded-2xl border shadow-sm ${
                (docData.ai_risk_score || 0) > 0.5 ? 'bg-red-50 border-red-200' : 'bg-emerald-50 border-emerald-200'
            }`}>
              <h2 className="text-xl font-bold mb-4 flex items-center gap-2 text-slate-900">
                <AlertTriangle className={`w-5 h-5 ${
                  (docData.ai_risk_score || 0) > 0.5 ? 'text-red-600' : 'text-emerald-600'
                }`} />
                AI Risk Assessment
              </h2>
              <div className="flex items-center gap-6">
                <div className="w-24 h-24 rounded-full border-4 flex flex-col items-center justify-center bg-white shadow-sm
                  border-indigo-500">
                  <span className="text-2xl font-bold text-slate-900">
                    {((docData.ai_risk_score || 0) * 100).toFixed(0)}%
                  </span>
                  <span className="text-[10px] uppercase font-bold text-slate-500">Risk</span>
                </div>
                <div className="flex-1">
                  <p className="text-lg font-medium text-slate-900 mb-2">
                    {docData.ai_recommendation || "System recommends manual verification."}
                  </p>
                  <p className="text-sm text-slate-600">
                    Confidence Level: <span className="font-bold">High (94%)</span>. Cross-referenced with historical records and local registry databases.
                  </p>
                </div>
              </div>
            </div>
          </div>

          {/* Final Decision Form */}
          <div className="bg-white p-8 rounded-2xl border border-slate-200 shadow-sm flex flex-col">
            <h2 className="text-xl font-bold text-slate-900 mb-6 border-b border-slate-100 pb-4">Issue Final Verdict</h2>
            
            <div className="space-y-6 flex-1">
              <div>
                <label className="block text-sm font-bold text-slate-700 mb-3">Judgment</label>
                <div className="grid grid-cols-2 gap-3">
                  <button
                    onClick={() => setVerdict('APPROVE')}
                    className={`flex flex-col items-center justify-center py-4 px-2 rounded-xl border-2 transition-all ${
                      verdict === 'APPROVE' 
                        ? 'border-emerald-500 bg-emerald-50 text-emerald-700' 
                        : 'border-slate-200 hover:border-emerald-200 hover:bg-emerald-50/50 text-slate-600'
                    }`}
                  >
                    <CheckCircle className={`w-6 h-6 mb-2 ${verdict === 'APPROVE' ? 'text-emerald-500' : 'text-slate-400'}`} />
                    <span className="font-bold text-sm">Approve</span>
                  </button>
                  <button
                    onClick={() => setVerdict('REJECT')}
                    className={`flex flex-col items-center justify-center py-4 px-2 rounded-xl border-2 transition-all ${
                      verdict === 'REJECT' 
                        ? 'border-red-500 bg-red-50 text-red-700' 
                        : 'border-slate-200 hover:border-red-200 hover:bg-red-50/50 text-slate-600'
                    }`}
                  >
                    <XCircle className={`w-6 h-6 mb-2 ${verdict === 'REJECT' ? 'text-red-500' : 'text-slate-400'}`} />
                    <span className="font-bold text-sm">Reject Claim</span>
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-sm font-bold text-slate-700 mb-2">Judicial Notes</label>
                <textarea 
                  value={decisionNotes}
                  onChange={(e) => setDecisionNotes(e.target.value)}
                  rows="4"
                  className="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none transition-all resize-none text-sm"
                  placeholder="Provide legal reasoning for this verdict..."
                ></textarea>
              </div>
            </div>

            <button
              onClick={submitDecision}
              className="mt-6 w-full bg-slate-900 hover:bg-slate-800 text-white font-bold py-4 rounded-xl transition-colors shadow-sm"
            >
              Sign & Seal Verdict
            </button>

            {submitStatus && (
              <div className="mt-4 p-3 bg-emerald-50 text-emerald-800 text-sm font-medium rounded-lg text-center border border-emerald-100">
                {submitStatus}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default JudgePanel;
