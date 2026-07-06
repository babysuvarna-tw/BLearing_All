"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { api, Report } from "@/lib/api";
import UploadZone from "@/components/UploadZone";
import { CheckCircle, ArrowRight } from "lucide-react";

export default function UploadPage() {
  const router = useRouter();
  const [uploading, setUploading] = useState(false);
  const [result, setResult] = useState<Report | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleFile(file: File) {
    setUploading(true);
    setError(null);
    setResult(null);
    try {
      const report = await api.uploadReport(file);
      setResult(report);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="max-w-2xl mx-auto px-6 py-12">
      <h1 className="text-3xl font-bold text-white mb-2">Upload Vulnerability Report</h1>
      <p className="text-slate-400 mb-8">
        Upload a Wiz AWS vulnerability report in CSV or Excel format. The pipeline will
        automatically map assets to repositories and populate the dashboard.
      </p>

      {!result && (
        <UploadZone onFile={handleFile} uploading={uploading} error={error} />
      )}

      {result && (
        <div className="card p-6 border-green-700/40 bg-green-900/10">
          <div className="flex items-center gap-3 mb-4">
            <CheckCircle className="w-6 h-6 text-green-400" />
            <h2 className="text-xl font-semibold text-white">Report Uploaded Successfully</h2>
          </div>
          <dl className="grid grid-cols-2 gap-3 text-sm mb-6">
            <Stat label="File" value={result.original_filename} />
            <Stat label="Status" value={result.status.toUpperCase()} />
            <Stat label="Total Rows" value={result.row_count.toString()} />
            <Stat label="Mapped to Repos" value={result.mapped_count.toString()} />
          </dl>
          <div className="flex gap-3">
            <button
              className="btn-primary flex items-center gap-2"
              onClick={() => router.push("/")}
            >
              View Dashboard <ArrowRight className="w-4 h-4" />
            </button>
            <button
              className="btn-ghost"
              onClick={() => { setResult(null); setError(null); }}
            >
              Upload Another
            </button>
          </div>
        </div>
      )}

      <div className="mt-10 text-sm text-slate-500">
        <p className="font-medium text-slate-400 mb-2">Expected column names (Wiz export):</p>
        <ul className="grid grid-cols-2 gap-1 list-disc list-inside">
          {["CloudProviderURL", "Severity", "Asset Name", "Entity Type", "Package Name",
            "Package Version", "Fix Versions", "CVEs", "Subscription Name", "Cloud Platform"
          ].map(c => <li key={c}>{c}</li>)}
        </ul>
      </div>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-slate-400">{label}</dt>
      <dd className="text-white font-medium truncate">{value}</dd>
    </div>
  );
}
