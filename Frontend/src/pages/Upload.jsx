import React, { useState } from 'react';
import { UploadCloud, AlertOctagon, Loader2, Shield } from 'lucide-react';
import api from '../api/axios';

const Upload = () => {
  const [file, setFile] = useState(null);
  const [caseId, setCaseId] = useState('1');
  const [status, setStatus] = useState('idle');
  const [result, setResult] = useState(null);
  const [errorMsg, setErrorMsg] = useState('');

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0]);
    }
  };

  const handleUpload = async () => {
    if (!file) return;
    setStatus('uploading');
    setErrorMsg('');
    setResult(null);

    const formData = new FormData();
    formData.append('file', file);

    try {
      const uploadRes = await api.post(`/cases/${caseId}/documents`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });
      const docId = uploadRes.data.id;

      setStatus('processing');

      const analyzeRes = await api.post(`/documents/${docId}/process-all`);

      const riskScore = analyzeRes.data.risk_score || 0;
      const conflictsData = analyzeRes.data.conflicts || [];
      const conflictCount = Array.isArray(conflictsData) ? conflictsData.length : conflictsData;
      // Use the backend's tamper detection (cross-document hash + content comparison)
      const isTampered = analyzeRes.data.is_tampered || false;

      setResult({
        risk_score: riskScore,
        recommendation: analyzeRes.data.recommendation || 'No recommendation available.',
        conflicts: conflictCount,
        blockchainStatus: isTampered ? 'TAMPERED' : 'AUTHENTIC',
        blockchainMessage: isTampered 
          ? 'Document content differs from reference. Tampering detected!' 
          : 'Hash Matches On-Chain Record'
      });
      setStatus('complete');

    } catch (err) {
      console.error("Upload error:", err);
      setStatus('error');
      const detail = err.response?.data?.detail;
      if (typeof detail === 'string') {
        setErrorMsg(detail);
      } else {
        setErrorMsg(err.message || "An error occurred during upload/processing.");
      }
    }
  };

  const getButtonText = () => {
    if (status === 'uploading') return 'Uploading...';
    if (status === 'processing') return 'AI & Blockchain Processing...';
    return 'Submit for Verification';
  };

  return (
    <div className="p-8 max-w-4xl mx-auto">
      <header className="mb-8">
        <h1 className="text-3xl font-bold text-slate-900 tracking-tight">Upload Document</h1>
        <p className="text-slate-500 mt-1">Submit legal land documents for immediate blockchain verification and AI analysis.</p>
      </header>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
        {/* Upload Section */}
        <div className="bg-white p-8 rounded-2xl border border-slate-200 shadow-sm">
          <div className="mb-4">
            <label className="block text-sm font-medium text-slate-700 mb-1">Case ID</label>
            <input 
              type="text" 
              value={caseId}
              onChange={(e) => setCaseId(e.target.value)}
              className="w-full px-4 py-2 border border-slate-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none transition-all"
              placeholder="e.g., 1"
            />
          </div>

          <div 
            className="mt-6 flex justify-center px-6 pt-10 pb-12 border-2 border-slate-300 border-dashed rounded-xl relative group hover:bg-slate-50 transition-colors"
          >
            <div className="space-y-2 text-center">
              <UploadCloud className="mx-auto h-12 w-12 text-slate-400 group-hover:text-indigo-500 transition-colors" />
              <div className="flex text-sm text-slate-600 justify-center">
                <label htmlFor="file-upload" className="relative cursor-pointer rounded-md font-medium text-indigo-600 hover:text-indigo-500 focus-within:outline-none">
                  <span>Upload a file</span>
                  <input id="file-upload" name="file-upload" type="file" className="sr-only" onChange={handleFileChange} accept=".pdf,.png,.jpg,.jpeg" />
                </label>
                <p className="pl-1">or drag and drop</p>
              </div>
              <p className="text-xs text-slate-500">PDF, PNG, JPG up to 10MB</p>
            </div>
          </div>

          {file && (
            <div className="mt-4 p-3 bg-indigo-50 rounded-lg flex items-center justify-between">
              <span className="text-sm font-medium text-indigo-900 truncate pr-4">{file.name}</span>
              <button onClick={() => { setFile(null); setStatus('idle'); setResult(null); }} className="text-indigo-500 hover:text-indigo-700 text-sm font-bold">X</button>
            </div>
          )}

          <button
            onClick={handleUpload}
            disabled={!file || status === 'uploading' || status === 'processing'}
            className="w-full mt-6 bg-indigo-600 hover:bg-indigo-700 text-white font-medium py-3 px-4 rounded-xl transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center"
          >
            {(status === 'uploading' || status === 'processing') && <Loader2 className="w-5 h-5 mr-2 animate-spin" />}
            {getButtonText()}
          </button>

          {status === 'error' && (
            <div className="mt-4 p-4 bg-red-50 text-red-700 rounded-lg text-sm border border-red-100">
              {errorMsg}
            </div>
          )}
        </div>

        {/* Results Section */}
        {result && (
          <div className="bg-white p-8 rounded-2xl border border-slate-200 shadow-sm flex flex-col justify-center">
            <h3 className="text-lg font-bold text-slate-900 mb-6 border-b border-slate-100 pb-2">Verification Results</h3>
            
            <div className="space-y-6">
              <div>
                <p className="text-sm font-medium text-slate-500 mb-2">Blockchain Status</p>
                {result.blockchainStatus === 'AUTHENTIC' ? (
                  <div className="flex items-start gap-3 p-4 bg-emerald-50 rounded-xl border border-emerald-100">
                    <Shield className="w-6 h-6 text-emerald-600 flex-shrink-0" />
                    <div>
                      <p className="font-bold text-emerald-900">AUTHENTIC</p>
                      <p className="text-sm text-emerald-700 mt-1">{result.blockchainMessage}</p>
                    </div>
                  </div>
                ) : (
                  <div className="flex items-start gap-3 p-4 bg-red-50 rounded-xl border border-red-100">
                    <AlertOctagon className="w-6 h-6 text-red-600 flex-shrink-0" />
                    <div>
                      <p className="font-bold text-red-900">TAMPERED</p>
                      <p className="text-sm text-red-700 mt-1">{result.blockchainMessage}</p>
                    </div>
                  </div>
                )}
              </div>

              <div>
                <p className="text-sm font-medium text-slate-500 mb-2">AI Risk Assessment</p>
                <div className="flex items-center justify-between p-4 bg-slate-50 rounded-xl border border-slate-100">
                  <div>
                    <p className="font-bold text-slate-900">Conflict Risk</p>
                    <p className="text-sm text-slate-600 mt-1">{String(result.conflicts)} conflicts detected</p>
                  </div>
                  <div className={`px-4 py-2 rounded-lg font-bold text-sm ${
                    result.risk_score < 0.3 ? 'bg-emerald-100 text-emerald-800' :
                    result.risk_score < 0.7 ? 'bg-amber-100 text-amber-800' :
                    'bg-red-100 text-red-800'
                  }`}>
                    {result.risk_score < 0.3 ? 'Low Risk' : result.risk_score < 0.7 ? 'Medium Risk' : 'High Risk'}
                    {' '}({(result.risk_score * 100).toFixed(0)}%)
                  </div>
                </div>
              </div>

              <div className="bg-indigo-50 p-4 rounded-xl border border-indigo-100">
                <p className="text-sm font-bold text-indigo-900 mb-1">AI Recommendation</p>
                <p className="text-sm text-indigo-800">{result.recommendation}</p>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default Upload;
