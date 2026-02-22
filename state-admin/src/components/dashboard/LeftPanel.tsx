import { Map, TrendingUp, Bell } from "lucide-react";

export type ViewType = "maps" | "predictions" | "alerts";

interface LeftPanelProps {
  activeView: ViewType;
  onViewChange: (view: ViewType) => void;
}

const views: { key: ViewType; label: string; icon: React.ReactNode }[] = [
  { key: "maps", label: "Maps & Visualizations", icon: <Map className="w-4 h-4" /> },
  { key: "predictions", label: "Outbreak Predictions", icon: <TrendingUp className="w-4 h-4" /> },
  { key: "alerts", label: "Notices & Alerts", icon: <Bell className="w-4 h-4" /> },
];

export default function LeftPanel({ activeView, onViewChange }: LeftPanelProps) {
  return (
    <div className="flex flex-col gap-2 w-56 shrink-0">
      <span className="section-title px-2 mb-1">Command Views</span>
      {views.map(v => (
        <button
          key={v.key}
          onClick={() => onViewChange(v.key)}
          className={activeView === v.key ? "nav-button-active" : "nav-button"}
        >
          <span className="flex items-center gap-2">
            {v.icon}
            {v.label}
          </span>
        </button>
      ))}
    </div>
  );
}
