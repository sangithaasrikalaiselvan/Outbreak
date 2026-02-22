import { useState, useMemo } from "react";
import { Activity } from "lucide-react";
import TopControlBar from "@/components/dashboard/TopControlBar";
import LeftPanel, { ViewType } from "@/components/dashboard/LeftPanel";
import MapsView from "@/components/dashboard/MapsView";
import OutbreakPredictions from "@/components/dashboard/OutbreakPredictions";
import NoticesAlerts from "@/components/dashboard/NoticesAlerts";
import { useSimulation } from "@/hooks/useSimulation";
import { seasons, getDistrictData } from "@/data/mockData";

const Index = () => {
  const [activeSeason, setActiveSeason] = useState(1);
  const [activeView, setActiveView] = useState<ViewType>("maps");
  const sim = useSimulation();

  const seasonKey = seasons[activeSeason].months;
  const climate = seasons[activeSeason].climate;
  const districts = useMemo(
    () => getDistrictData(seasonKey, sim.dayOffset),
    [seasonKey, sim.dayOffset]
  );

  return (
    <div className="flex flex-col h-screen overflow-hidden bg-background">
      {/* Header */}
      <div className="px-4 pt-3 pb-2 flex items-center gap-3">
        <div className="flex items-center gap-2">
          <Activity className="w-5 h-5 text-primary" />
          <h1 className="text-base font-bold tracking-tight text-foreground">
            Tamil Nadu Health Command Center
          </h1>
        </div>
        <span className="text-xs text-muted-foreground mono-text ml-auto">
          STATE ADMIN DASHBOARD
        </span>
      </div>

      {/* Top Control Bar */}
      <div className="px-4 pb-3">
        <TopControlBar
          activeSeason={activeSeason}
          onSeasonChange={setActiveSeason}
          isPlaying={sim.isPlaying}
          onPlay={sim.play}
          onPause={sim.pause}
          onReset={sim.reset}
          currentDate={sim.currentDate}
        />
      </div>

      {/* Main Content */}
      <div className="flex flex-1 overflow-hidden px-4 pb-4 gap-4">
        <LeftPanel activeView={activeView} onViewChange={setActiveView} />
        <div className="flex-1 flex overflow-auto">
          {activeView === "maps" && (
            <MapsView districts={districts} climate={climate} />
          )}
          {activeView === "predictions" && (
            <OutbreakPredictions seasonKey={seasonKey} dayOffset={sim.dayOffset} />
          )}
          {activeView === "alerts" && <NoticesAlerts />}
        </div>
      </div>
    </div>
  );
};

export default Index;
