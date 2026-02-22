import { useState } from "react";
import { alerts, districtList, AlertData } from "@/data/mockData";
import { Send, AlertTriangle } from "lucide-react";

export default function NoticesAlerts() {
  const [severityFilter, setSeverityFilter] = useState<"ALL" | "HIGH" | "MEDIUM">("ALL");
  const [noticeTarget, setNoticeTarget] = useState(districtList[0]);
  const [noticeSeverity, setNoticeSeverity] = useState<"LOW" | "MEDIUM" | "HIGH">("MEDIUM");
  const [noticeMessage, setNoticeMessage] = useState("");
  const [sentNotices, setSentNotices] = useState<AlertData[]>([]);

  const filteredAlerts = alerts.filter(a =>
    severityFilter === "ALL" ? true : a.severity === severityFilter
  );

  const allAlerts = [...sentNotices, ...filteredAlerts];

  const handleSend = () => {
    if (!noticeMessage.trim()) return;
    setSentNotices(prev => [
      {
        id: `sent-${Date.now()}`,
        severity: noticeSeverity === "LOW" ? "MEDIUM" : noticeSeverity,
        district: noticeTarget,
        message: noticeMessage,
      },
      ...prev,
    ]);
    setNoticeMessage("");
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
      </div>

      <div className="flex gap-4 flex-1">
        {/* Alert Cards */}
        <div className="flex-1 space-y-3 max-h-[500px] overflow-y-auto pr-2">
          {allAlerts.map(a => (
            <div key={a.id} className="glass-card-hover p-4">
              <div className="flex items-start gap-3">
                <AlertTriangle className={`w-4 h-4 mt-0.5 shrink-0 ${a.severity === "HIGH" ? "text-risk-critical" : "text-risk-watch"}`} />
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <span className={a.severity === "HIGH" ? "risk-badge-critical" : "risk-badge-watch"}>
                      {a.severity}
                    </span>
                    <span className="text-sm font-semibold text-foreground">{a.district} District</span>
                  </div>
                  <p className="text-xs text-muted-foreground leading-relaxed">{a.message}</p>
                </div>
              </div>
            </div>
          ))}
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
            <button onClick={handleSend} className="control-button-active w-full flex items-center justify-center gap-2">
              <Send className="w-3.5 h-3.5" />
              Send Notice
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
