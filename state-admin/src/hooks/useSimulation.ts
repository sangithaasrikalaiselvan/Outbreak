import { useState, useEffect, useRef, useCallback } from "react";
import { STATE_ADMIN_ENDPOINTS } from "@/config/api";

interface SimulationState {
  isPlaying: boolean;
  dayOffset: number;
  baseDate: Date;   // the epoch date this simulation run counts from
  currentDate: Date;
  speed: number;
}

const START_DATE = new Date(2026, 1, 1); // Feb 1, 2026 (default)

// Start dates for each season index (0 = Jan–Apr, 1 = May–Aug, 2 = Sep–Dec)
export const SEASON_START_DATES = [
  new Date(2026, 0, 1),  // Jan 1
  new Date(2026, 4, 1),  // May 1
  new Date(2026, 8, 1),  // Sep 1
];

export function useSimulation() {
  const [state, setState] = useState<SimulationState>({
    isPlaying: false,
    dayOffset: 0,
    baseDate: new Date(START_DATE),
    currentDate: new Date(START_DATE),
    speed: 1000, // 1 day = 1 second
  });
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const play = useCallback(() => setState(s => ({ ...s, isPlaying: true })), []);
  const pause = useCallback(() => setState(s => ({ ...s, isPlaying: false })), []);
  const reset = useCallback(() => {
    setState(s => ({
      isPlaying: false,
      dayOffset: 0,
      baseDate: new Date(s.baseDate),   // reset to same season start, not Feb
      currentDate: new Date(s.baseDate),
      speed: 1000,
    }));
  }, []);
  // Jump to an arbitrary start date (used when switching seasons)
  const jumpToDate = useCallback((date: Date) => {
    setState({
      isPlaying: false,
      dayOffset: 0,
      baseDate: new Date(date),
      currentDate: new Date(date),
      speed: 1000,
    });
  }, []);

  // Push current simulated date to backend every tick so the auto-intelligence
  // loop aggregates at the correct simulated timestamp.
  useEffect(() => {
    if (!state.isPlaying) return;
    fetch(STATE_ADMIN_ENDPOINTS.simulationControl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        action: "SET_TIME",
        simulated_time: state.currentDate.toISOString(),
      }),
    }).catch(() => { /* fire-and-forget */ });
  }, [state.currentDate, state.isPlaying]);

  useEffect(() => {
    if (state.isPlaying) {
      intervalRef.current = setInterval(() => {
        setState(s => {
          const newOffset = s.dayOffset + 1;
          const newDate = new Date(s.baseDate);          // ← use baseDate, not START_DATE
          newDate.setDate(newDate.getDate() + newOffset);
          return { ...s, dayOffset: newOffset, currentDate: newDate };
        });
      }, state.speed);
    } else if (intervalRef.current) {
      clearInterval(intervalRef.current);
    }
    return () => { if (intervalRef.current) clearInterval(intervalRef.current); };
  }, [state.isPlaying, state.speed]);

  return { ...state, play, pause, reset, jumpToDate };
}
