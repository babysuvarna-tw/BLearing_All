"use client";

import { useEffect, useRef, useState } from "react";
import { Terminal, CheckCircle, XCircle, Loader2 } from "lucide-react";
import { AgentEvent } from "@/lib/api";
import { EVENT_ICONS } from "@/lib/utils";
import { cn } from "@/lib/utils";

interface Props {
  runId: number;
  onComplete?: () => void;
}

export default function AgentLogPanel({ runId, onComplete }: Props) {
  const [events, setEvents] = useState<AgentEvent[]>([]);
  const [status, setStatus] = useState<"running" | "completed" | "error">("running");
  const logRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const es = new EventSource(`/api/remediation/stream/${runId}`);

    es.onmessage = (e) => {
      try {
        const event: AgentEvent = JSON.parse(e.data);
        setEvents((prev) => [...prev, event]);

        if (event.type === "complete") {
          setStatus("completed");
          es.close();
          onComplete?.();
        } else if (event.type === "error") {
          setStatus("error");
          es.close();
        }
      } catch {}
    };

    es.onerror = () => {
      setStatus("error");
      es.close();
    };

    return () => es.close();
  }, [runId, onComplete]);

  // Auto-scroll to bottom
  useEffect(() => {
    if (logRef.current) {
      logRef.current.scrollTop = logRef.current.scrollHeight;
    }
  }, [events]);

  const statusIcon = {
    running: <Loader2 className="w-4 h-4 text-blue-400 animate-spin" />,
    completed: <CheckCircle className="w-4 h-4 text-green-400" />,
    error: <XCircle className="w-4 h-4 text-red-400" />,
  }[status];

  return (
    <div className="card overflow-hidden">
      {/* Header */}
      <div className="flex items-center gap-2 px-4 py-3 border-b border-slate-700/50 bg-slate-900/40">
        <Terminal className="w-4 h-4 text-slate-400" />
        <span className="text-sm font-medium text-slate-300">Remidio Agent · Run #{runId}</span>
        <div className="ml-auto flex items-center gap-1.5">
          {statusIcon}
          <span className="text-xs text-slate-400 capitalize">{status}</span>
        </div>
      </div>

      {/* Log */}
      <div
        ref={logRef}
        className="h-72 overflow-y-auto p-4 space-y-2 font-mono text-xs bg-slate-950/40"
      >
        {events.map((ev, i) => (
          <LogLine key={i} event={ev} />
        ))}
        {status === "running" && (
          <div className="flex items-center gap-2 text-slate-500">
            <span className="inline-block w-1.5 h-3.5 bg-slate-400 animate-pulse rounded-sm" />
          </div>
        )}
      </div>
    </div>
  );
}

function LogLine({ event }: { event: AgentEvent }) {
  const icon = EVENT_ICONS[event.type] ?? "·";
  const time = new Date(event.timestamp).toLocaleTimeString();

  const lineColor: Record<string, string> = {
    start: "text-blue-300",
    step: "text-cyan-300 font-semibold",
    info: "text-slate-300",
    analysis: "text-yellow-200",
    pr_created: "text-purple-300",
    jira: "text-pink-300",
    complete: "text-green-300 font-semibold",
    error: "text-red-400",
  };

  // Pretty-print JSON data for analysis / pr_created events
  let displayData = event.data;
  if (["analysis", "pr_created", "jira"].includes(event.type)) {
    try {
      const parsed = JSON.parse(event.data);
      if (event.type === "analysis") {
        displayData = `${parsed.package}  ${parsed.current} → ${parsed.recommended}  [${parsed.risk}] ${parsed.reason}`;
      } else if (event.type === "pr_created") {
        if (parsed.type === "HIGH") {
          displayData = `[HIGH] ${parsed.package}: ${parsed.current} → ${parsed.recommended}  PR: ${parsed.pr_url}`;
        } else {
          displayData = `[LOW BULK] ${parsed.count} packages  PR: ${parsed.pr_url}`;
        }
      } else if (event.type === "jira") {
        displayData = parsed.message;
      }
    } catch {}
  }

  return (
    <div className={cn("flex items-start gap-2 leading-relaxed", lineColor[event.type] ?? "text-slate-400")}>
      <span className="flex-shrink-0 w-4 text-center">{icon}</span>
      <span className="flex-1 break-all">{displayData}</span>
      <span className="flex-shrink-0 text-slate-600 text-[10px] mt-0.5">{time}</span>
    </div>
  );
}
