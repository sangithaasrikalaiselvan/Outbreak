import { Play, Pause, RotateCcw } from "lucide-react";
import { seasons } from "@/data/mockData";

interface TopControlBarProps {
  activeSeason: number;
  onSeasonChange: (index: number) => void;
  isPlaying: boolean;
  onPlay: () => void;
  onPause: () => void;
  onReset: () => void;
  currentDate: Date;
}

export default function TopControlBar({
  activeSeason, onSeasonChange, isPlaying, onPlay, onPause, onReset, currentDate,
}: TopControlBarProps) {
  const dateStr = currentDate.toLocaleDateString("en-GB", {
    day: "2-digit", month: "short", year: "numeric",
  });

  return (
    <div className="glass-card px-6 py-3 flex items-center justify-between gap-6 flex-wrap">
      {/* Season Selector */}
      <div className="flex items-center gap-3">
        <span className="section-title">Season</span>
        <div className="flex gap-2">
          {seasons.map((s, i) => (
            <button
              key={s.months}
              onClick={() => onSeasonChange(i)}
              className={i === activeSeason ? "control-button-active" : "control-button"}
            >
              {s.label}
            </button>
          ))}
        </div>
      </div>

      {/* Simulation Speed & Controls */}
      <div className="flex items-center gap-4">
        <span className="section-title">Simulation</span>
        <span className="mono-text text-xs text-muted-foreground">1 Day = 1 Sec</span>
        <div className="flex gap-1">
          <button
            onClick={isPlaying ? onPause : onPlay}
            className={isPlaying ? "control-button-active" : "control-button"}
            aria-label={isPlaying ? "Pause" : "Play"}
          >
            {isPlaying ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
          </button>
          <button onClick={onReset} className="control-button" aria-label="Reset">
            <RotateCcw className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Current Date */}
      <div className="flex items-center gap-3">
        <span className="section-title">Simulated Date</span>
        <span className="mono-text text-sm font-semibold text-primary">{dateStr}</span>
      </div>
    </div>
  );
}
