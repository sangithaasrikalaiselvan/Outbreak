import { useState, useEffect, useCallback } from "react";
import { districtList, getDistrictData, DistrictData } from "@/data/mockData";
import { Send, AlertTriangle, RefreshCw, CheckCircle, Sparkles, Radio } from "lucide-react";
import { STATE_ADMIN_ENDPOINTS, apiCallStateAdmin } from "@/config/api";
import { useToast } from "@/hooks/use-toast";

// Map district riskLevel → form severity
const riskToSeverity: Record<DistrictData["riskLevel"], "LOW" | "MEDIUM" | "HIGH"> = {
  normal: "LOW",
  watch: "LOW",
  warning: "MEDIUM",
  critical: "HIGH",
};

// Build a human-readable auto-suggest message
function buildSuggestedNotice(d: DistrictData, seasonKey: string) {
  const seasonLabel = seasonKey === "sep-dec" ? "Sept–Dec" : seasonKey === "may-aug" ? "May–Aug" : "Jan–Apr";
  const title = `${d.riskLevel === "critical" ? "CRITICAL" : d.riskLevel === "warning" ? "WARNING" : "ADVISORY"}: ${d.dominantCluster} – ${d.name}`;
  const message =
    `[${seasonLabel} season] ${d.name} District reports ${d.feverCases} fever cases this week. ` +
    `ER load is at ${d.erLoad}% and ICU utilisation at ${d.icuUsage}%. ` +
    `${d.explanation} ` +
    `Confidence score: ${d.confidence}%. Immediate review recommended.`;
  return { title, message, severity: riskToSeverity[d.riskLevel], district: d.name };
}

interface ApiAlert {
  id: string;
  scope_type: string;
  scope_id: string | null;
  title: string;
  message: string;
  severity: string;
  category: string;
  actionRequired: boolean;
  createdAt: string;
  read: boolean;
}

interface NoticesAlertsProps {
  seasonKey?: string;
  dayOffset?: number;
}

export default function NoticesAlerts({ seasonKey = "may-aug", dayOffset = 0 }: NoticesAlertsProps) {
  const { toast } = useToast();
  const [suggestIdx, setSuggestIdx] = useState(0); // cycles through districts on repeated clicks
  const [severityFilter, setSeverityFilter] = useState<"ALL" | "HIGH" | "MEDIUM">("ALL");
  const [noticeTarget, setNoticeTarget] = useState(districtList[0]);
  const [noticeSeverity, setNoticeSeverity] = useState<"LOW" | "MEDIUM" | "HIGH">("MEDIUM");
  const [noticeTitle, setNoticeTitle] = useState("");
  const [noticeMessage, setNoticeMessage] = useState("");
  const [apiAlerts, setApiAlerts] = useState<ApiAlert[]>([]);
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const [sendSuccess, setSendSuccess] = useState(false);
  // Per-alert broadcast state: id → "idle" | "sending" | "sent" | "error"
  const [broadcastState, setBroadcastState] = useState<Record<string, "idle" | "sending" | "sent" | "error">>({});

  const fetchAlerts = useCallback(async () => {
    const { data } = await apiCallStateAdmin<{ alerts: ApiAlert[] }>(
      STATE_ADMIN_ENDPOINTS.alerts
    );
    if (data?.alerts) setApiAlerts(data.alerts);
  }, []);

  // Initial load + poll every 5 s
  useEffect(() => {
    fetchAlerts();
    const id = setInterval(fetchAlerts, 5000);
    return () => clearInterval(id);
  }, [fetchAlerts]);

  // SSE subscription — receive all new alerts in real-time (subscribe with "*")
  useEffect(() => {
    const url = `${STATE_ADMIN_ENDPOINTS.noticesStream("*")}`;
    const es = new EventSource(url);

    es.onmessage = (event) => {
      try {
        const incoming: ApiAlert = JSON.parse(event.data);
        setApiAlerts(prev => {
          if (prev.some(a => a.id === incoming.id)) return prev;
          return [incoming, ...prev];
        });
        // Toast notification for new incoming alert
        const isHigh = incoming.severity === "CRITICAL" || incoming.severity === "HIGH";
        const scopeLabel = incoming.scope_type === "STATE"
          ? "All Districts"
          : incoming.scope_id ? `${incoming.scope_id} District` : incoming.scope_type;
        toast({
          title: `${isHigh ? "🚨" : "⚠️"} New Alert — ${scopeLabel}`,
          description: incoming.title,
          variant: isHigh ? "destructive" : "default",
          duration: isHigh ? 12000 : 8000,
        });
      } catch { /* ignore malformed events */ }
    };

    es.onerror = () => { es.close(); };
    return () => es.close();
  }, [toast]);

  const filteredAlerts = apiAlerts.filter(a => {
    if (severityFilter === "ALL") return true;
    return a.severity.toUpperCase() === severityFilter;
  });

  const severityMap: Record<"LOW" | "MEDIUM" | "HIGH", "INFO" | "WARNING" | "CRITICAL"> = {
    LOW: "INFO",
    MEDIUM: "WARNING",
    HIGH: "CRITICAL",
  };

  // Auto-suggest: pick next highest-risk district each time the button is clicked
  const handleSuggest = useCallback(() => {
    const districts = getDistrictData(seasonKey, dayOffset)
      .slice() // don't mutate
      .sort((a, b) => {
        const order = { critical: 0, warning: 1, watch: 2, normal: 3 };
        return order[a.riskLevel] - order[b.riskLevel];
      });
    const d = districts[suggestIdx % districts.length];
    const { title, message, severity, district } = buildSuggestedNotice(d, seasonKey);
    setNoticeTitle(title);
    setNoticeMessage(message);
    setNoticeSeverity(severity);
    setNoticeTarget(district);
    setSuggestIdx(i => i + 1);
  }, [seasonKey, dayOffset, suggestIdx]);

  const handleBroadcast = useCallback(async (alertId: string) => {
    setBroadcastState(prev => ({ ...prev, [alertId]: "sending" }));
    const alert = apiAlerts.find(a => a.id === alertId);
    const { error } = await apiCallStateAdmin(
      STATE_ADMIN_ENDPOINTS.broadcastAlert(alertId),
      { method: "POST" },
    );
    const succeeded = !error;
    setBroadcastState(prev => ({ ...prev, [alertId]: succeeded ? "sent" : "error" }));
    // Toast feedback in state-admin
    if (succeeded) {
      toast({
        title: "📡 Alert Broadcast",
        description: `Sent to ${alert?.scope_id ?? "district"} hospitals successfully.`,
        duration: 6000,
      });
    } else {
      toast({
        title: "Broadcast Failed",
        description: error ?? "Unknown error",
        variant: "destructive",
        duration: 8000,
      });
    }
    // Reset status badge after 3 s
    setTimeout(() => setBroadcastState(prev => ({ ...prev, [alertId]: "idle" })), 3000);
  }, [apiAlerts, toast]);

  const handleSend = async () => {
    const title = noticeTitle.trim() || `${noticeSeverity} Alert: ${noticeTarget}`;
    if (!noticeMessage.trim()) return;
    setSending(true);
    setSendError(null);
    setSendSuccess(false);

    const { error } = await apiCallStateAdmin(STATE_ADMIN_ENDPOINTS.alerts, {
      method: "POST",
      body: JSON.stringify({
        scope_type: "DISTRICT",
        scope_id: noticeTarget,
        title,
        message: noticeMessage.trim(),
        severity: severityMap[noticeSeverity],
        category: "outbreak",
        action_required: noticeSeverity === "HIGH",
      }),
    });

    setSending(false);
    if (error) {
      // error may be a string or a serialised Pydantic detail array — always show as string
      const msg = typeof error === "string" ? error : JSON.stringify(error);
      setSendError(msg);
      toast({ title: "Send Failed", description: msg, variant: "destructive" });
    } else {
      setNoticeMessage("");
      setNoticeTitle("");
      setSendSuccess(true);
      setTimeout(() => setSendSuccess(false), 3000);
      fetchAlerts(); // refresh list immediately
      toast({
        title: "✅ Notice Sent",
        description: `Alert dispatched to ${noticeTarget} District.`,
        duration: 6000,
      });
    }
  };

  return (
    <div className="flex-1 flex flex-col gap-4 animate-fade-in">
      {/* Filter Bar */}
      <div className="flex items-center gap-3">
        <span className="section-title">Severity Filter</span>
        {(["ALL", "HIGH", "MEDIUM"] as const).map(s => (
          <button
            key={s}
            onClick={() => setSeverityFilter(s)}
            className={severityFilter === s ? "control-button-active" : "control-button"}
          >
            {s}
          </button>
        ))}
        <button onClick={fetchAlerts} className="control-button ml-auto flex items-center gap-1.5">
          <RefreshCw className="w-3 h-3" /> Refresh
        </button>
      </div>

      <div className="flex gap-4 flex-1">
        {/* Alert Cards */}
        <div className="flex-1 space-y-3 max-h-[500px] overflow-y-auto pr-2">
          {filteredAlerts.length === 0 && (
            <p className="text-xs text-muted-foreground text-center py-8">No alerts found.</p>
          )}
          {filteredAlerts.map(a => {
            const sev = a.severity.toUpperCase();
            const scopeLabel = a.scope_type === "STATE"
              ? "All Districts"
              : a.scope_id ? `${a.scope_id} District` : a.scope_type;
            return (
              <div key={a.id} className={`glass-card-hover p-4 ${a.read ? "opacity-60" : ""}`}>
                <div className="flex items-start gap-3">
                  <AlertTriangle className={`w-4 h-4 mt-0.5 shrink-0 ${
                    sev === "HIGH" || sev === "CRITICAL" ? "text-risk-critical" : "text-risk-watch"
                  }`} />
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1">
                      <span className={sev === "HIGH" || sev === "CRITICAL" ? "risk-badge-critical" : "risk-badge-watch"}>
                        {a.severity}
                      </span>
                      <span className="text-sm font-semibold text-foreground truncate">{scopeLabel}</span>
                      {a.read && <span className="text-[10px] text-muted-foreground ml-auto">Read</span>}
                    </div>
                    <p className="text-xs font-medium text-foreground/80 mb-0.5">{a.title}</p>
                    <p className="text-xs text-muted-foreground leading-relaxed">{a.message}</p>
                    {/* Send to District button — only for DISTRICT-scoped alerts */}
                    {a.scope_type === "DISTRICT" && a.scope_id && (
                      <button
                        onClick={() => handleBroadcast(a.id)}
                        disabled={broadcastState[a.id] === "sending"}
                        className="mt-2 flex items-center gap-1.5 text-[11px] font-medium px-2 py-1 rounded-md transition-all
                          bg-blue-500/10 hover:bg-blue-500/20 text-blue-400 border border-blue-500/20
                          disabled:opacity-50 disabled:cursor-wait"
                        title={`Push this alert to all hospitals in ${a.scope_id} District`}
                      >
                        {broadcastState[a.id] === "sending" ? (
                          <><RefreshCw className="w-3 h-3 animate-spin" /> Sending…</>
                        ) : broadcastState[a.id] === "sent" ? (
                          <><CheckCircle className="w-3 h-3 text-green-400" /> Sent to {a.scope_id}</>
                        ) : broadcastState[a.id] === "error" ? (
                          <><AlertTriangle className="w-3 h-3 text-red-400" /> Failed</>
                        ) : (
                          <><Radio className="w-3 h-3" /> Send to {a.scope_id} District</>
                        )}
                      </button>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>

        {/* Send Notice Form */}
        <div className="glass-card p-4 w-72 shrink-0 self-start">
          <span className="section-title">Send Notice</span>
          <div className="mt-3 space-y-3">
            <div>
              <label className="text-xs text-muted-foreground block mb-1">Target District</label>
              <select
                value={noticeTarget}
                onChange={e => setNoticeTarget(e.target.value)}
                className="w-full px-3 py-2 text-sm rounded-md bg-secondary text-secondary-foreground border border-border focus:outline-none focus:ring-1 focus:ring-ring"
              >
                {districtList.map(d => <option key={d} value={d}>{d}</option>)}
              </select>
            </div>
            <div>
              <label className="text-xs text-muted-foreground block mb-1">Severity</label>
              <div className="flex gap-2">
                {(["LOW", "MEDIUM", "HIGH"] as const).map(s => (
                  <button
                    key={s}
                    onClick={() => setNoticeSeverity(s)}
                    className={`text-xs px-3 py-1.5 rounded-md transition-all ${
                      noticeSeverity === s ? "control-button-active" : "control-button"
                    }`}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
            {/* Auto-suggest button */}
            <button
              onClick={handleSuggest}
              className="control-button w-full flex items-center justify-center gap-1.5 text-xs"
              title="Auto-fill from highest-risk district data"
            >
              <Sparkles className="w-3 h-3" />
              Suggest from District Data
            </button>

            <div>
              <label className="text-xs text-muted-foreground block mb-1">Title (optional)</label>
              <input
                type="text"
                value={noticeTitle}
                onChange={e => setNoticeTitle(e.target.value)}
                className="w-full px-3 py-2 text-sm rounded-md bg-secondary text-secondary-foreground border border-border focus:outline-none focus:ring-1 focus:ring-ring"
                placeholder="Alert title..."
              />
            </div>
            <div>
              <label className="text-xs text-muted-foreground block mb-1">Message</label>
              <textarea
                value={noticeMessage}
                onChange={e => setNoticeMessage(e.target.value)}
                rows={3}
                className="w-full px-3 py-2 text-sm rounded-md bg-secondary text-secondary-foreground border border-border focus:outline-none focus:ring-1 focus:ring-ring resize-none"
                placeholder="Enter alert message..."
              />
            </div>
            {sendError && (
              <p className="text-xs text-red-400">{sendError}</p>
            )}
            {sendSuccess && (
              <p className="text-xs text-green-400 flex items-center gap-1">
                <CheckCircle className="w-3 h-3" /> Notice sent to hospitals.
              </p>
            )}
            <button
              onClick={handleSend}
              disabled={sending || !noticeMessage.trim()}
              className="control-button-active w-full flex items-center justify-center gap-2 disabled:opacity-50"
            >
              <Send className="w-3.5 h-3.5" />
              {sending ? "Sending..." : "Send Notice"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
